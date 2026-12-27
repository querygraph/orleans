#!/usr/bin/env python3
"""Recreate the 41 scope and limit files sent to the Orleans session in chapter 9."""
import argparse
import csv
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tarfile

BOOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BOOK.parent / "tests/oracle"))
from whole import Case, CASES, HUGE, make

LIMITS = {"limit_fun", "limit_pi", "real_limit_fun", "real_limit_pi"}


def local(f, t, v, body, name="j"):
    return f.expr(letE=dict(type=t, value=v, body=body, name=f.name(name), nondep=False))


def identity(kind, correct):
    f = Case()
    a = f.A
    same = f.fun(a, f.var(0))
    y = f.var(1)
    if kind == "self":
        y = f.of(same, y)
    codomain = local(f, a, y, a) if kind != "plain" else a
    expected = f.pi(a, codomain)
    binder = f.fun(a, local(f, expected, same, f.var(1)))
    reuse = f.of(same, f.a if correct else f.p)
    f.definition("probe", a, local(f, f.pi(a, a), binder, reuse))
    return f


def power(kind, exponent, diff, prefix=None):
    f = Case()
    if prefix:
        make.File.__init__(f, prefix)
        f.known = {}
        f.prop = f.sort(0)
    else:
        f.nat()
    nat = f.const("Nat")
    name = "Review.g" if prefix else "g"
    sees = "Review.sees" if prefix else "sees"
    if prefix or kind in ("fun", "eta", "beta"):
        arrow = f.pi(nat, nat)
    if kind in ("fun", "eta", "beta", "zeta", "ignored"):
        f.axiom(sees, f.pi(arrow, f.prop))
        body = f.fun(nat, f.huge(f.var(1)))
        if kind == "ignored":
            body = f.fun(nat, f.var(1))
        if kind == "eta":
            body = f.of("Nat.pow", f.number(2))
        if kind not in ("beta", "zeta"):
            f.definition(name, f.pi(nat, arrow), f.fun(nat, body), hints="abbrev")

        def at(x):
            if kind == "beta":
                return f.of(sees, f.of(f.fun(nat, body), x))
            if kind == "zeta":
                return f.of(sees, local(f, nat, x, body, "x"))
            return f.of(sees, f.of(name, x))
    else:
        if prefix:
            f.axiom(sees, f.pi(nat, f.prop))
        else:
            sees = "N"
        if kind == "pi":
            inner = f.of(sees, f.huge(f.var(1)))
            body = f.fun(nat, f.pi(nat if prefix else f.Pa, inner))
            f.definition(name, f.pi(nat, f.prop), body, hints="abbrev")

            def at(x):
                return f.of(name, x)
        else:
            f.definition(name, f.pi(nat, nat), f.fun(nat, f.huge(f.var(0))), hints="abbrev")

            def at(x):
                return f.of(sees, f.of(name, x))

    given = at(f.number(exponent))
    if prefix:
        f.axiom("Review.given", given)
    wanted = at(f.of("Nat.add", f.number(exponent - 1), f.number(1 + diff)))
    if prefix:
        f.theorem("Review.asked", wanted, f.const("Review.given"))
    else:
        f.by(given, wanted)
    return f


def questions():
    for kind in ("simple", "self", "plain"):
        for label in ("good", "bad"):
            yield f"{label}_{kind}", identity(kind, label == "good")
    for name, fixture in [("bad_held", "bad_held_too_large"), ("bad_slower", "bad_slower_power")]:
        f = Case()
        CASES[fixture](f)
        yield name, f
    with tarfile.open(BOOK.parent / "tests/review2/cases.tar.xz") as archive:
        prefix = archive.extractfile("4.38.0-rc2.pow.ndjson").read().decode().splitlines()[:-1]
    for pre, forms in [(None, "fun pi eta alias beta"), (prefix, "fun pi alias beta zeta ignored")]:
        for kind in forms.split():
            for n, diff, tag in [(12, 0, "good"), (12, 1, "bad"), (HUGE, 0, "limit")]:
                yield ("real_" if pre else "") + tag + "_" + kind, power(kind, n, diff, pre)


def exhibits():
    """Attach the verdicts only to the exact bytes on which they were recorded."""
    with (BOOK / "sources/closures.tsv").open(newline="") as source:
        table = list(csv.DictReader(source, delimiter="\t"))
    differing = set()
    for (name, f), row in zip(questions(), table, strict=True):
        data = ("\n".join(f.lines) + "\n").encode()
        if row["name"] != name or hashlib.sha256(data).hexdigest() != row["file_sha256"]:
            raise ValueError(f"changed file {name}")
        lean, slow = row["lean438rc2"], row["9c51276_k0"]
        first, careful = row["9c51276_first"], row["cdbd67e_first"]
        if lean != slow or first != careful or {lean, first} - {"accept", "reject"}:
            raise ValueError(f"changed comparison {name}")
        if lean != first:
            if lean != "reject":
                raise ValueError(f"unexpected rejection by K2 in {name}")
            differing.add(name)
        yield name, data, [lean, slow, first]
    if len(table) != 41 or differing != LIMITS:
        raise ValueError("different comparison set")


def generate(folder):
    folder.mkdir(parents=True, exist_ok=False)
    sheet = ["name\tlean438rc2\tk0\tk2_first"]
    for name, data, results in exhibits():
        (folder / f"{name}.ndjson").write_bytes(data)
        sheet.append("\t".join([name, *results]))
    (folder / "expected.tsv").write_text("\n".join(sheet) + "\n", encoding="utf-8")


def compare(folder, exe):
    """Compare both modes of the *historical* 9c51276, never a patched binary."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("ORLEANS_")}
    for line in (folder / "expected.tsv").read_text().splitlines()[1:]:
        name, _, slow, first = line.split("\t")
        for mode, expected in [("k0", slow), ("first", first)]:
            use = dict(env, ORLEANS_KERNELS="k0") if mode == "k0" else env
            answer = subprocess.run([exe, "check", folder / f"{name}.ndjson", "1", "--lean=4.38"],
                                    capture_output=True, text=True, env=use, timeout=30)
            log = (answer.stdout + answer.stderr).strip()
            ok = (answer.returncode == 0 and log == "accepted" if expected == "accept"
                  else answer.returncode == 1 and "rejected:" in log)
            if not ok:
                raise ValueError(f"{name} {mode} expected {expected}, got exit {answer.returncode}\n{log}")
    print("82 answers from 9c51276 matched, including the four differences.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder", type=Path, help="New directory to create.")
    ap.add_argument("--orleans", type=Path, help="Optional path to the historical 9c51276 x86-64 Linux binary.")
    args = ap.parse_args()
    generate(args.folder)
    print("41 files and expected.tsv in", args.folder)
    if args.orleans:
        compare(args.folder, args.orleans.resolve())
