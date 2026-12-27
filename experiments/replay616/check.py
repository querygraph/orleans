#!/usr/bin/env python3
"""Compare nested inductives in the parallel replay with Lean 4.38.0-rc2.

From this checkout while holding the bench turn, run
    docker exec -i orleans-bench python3 - /work/bin/orleans < experiments/replay616/check.py
"""
import argparse
import copy
import json
import os
from pathlib import Path
import subprocess
import tempfile

# The replay uses at most 1 + floor(units/256) threads. Each case can use all eight.
EXTRA = 2048


def fresh(atoms, count, prefix):
    start = max(row.get("in", 0) for row in atoms) + 1
    ids = range(start, start + count)
    atoms.extend({"in": n, "str": {"pre": 0, "str": f"{prefix}{n}"}} for n in ids)
    return ids


def padding(atoms, universe):
    return [{"axiom": {"name": n, "levelParams": [], "type": universe, "isUnsafe": False}}
            for n in fresh(atoms, EXTRA, "Padding")]


def split(source):
    atoms, blocks = [], {}
    names = {0: ""}
    for row in map(json.loads, source.read_text().splitlines()):
        if "in" in row:
            part = row["str"] if "str" in row else row["num"]
            last = part["str"] if "str" in part else str(part["i"])
            names[row["in"]] = (names[part["pre"]] + "." + last).lstrip(".")
        if "inductive" in row:
            blocks[names[row["inductive"]["types"][0]["name"]]] = row
        elif row.keys() & {"meta", "in", "il", "ie"}:
            atoms.append(row)
    return atoms, blocks


def delayed(source):
    """Box must fail before translating Rose can consume the entire budget."""
    atoms, blocks = split(source)
    if list(blocks) != ["Box", "Rose"] or {"ie": 0, "sort": 1} not in atoms:
        raise ValueError("expected Box and Rose in nested-in-nonuniform")
    extra = padding(atoms, 0)
    for pos, tag in enumerate(("before", "between", "after")):
        decls = list(blocks.values())
        yield f"box-{tag}", atoms + decls[:pos] + extra + decls[pos:], "Box"


def cycles(source):
    """Tree.node takes Hollow Tree. Put a reference back from Hollow to Tree.

    Hollow's domain is ((fun _ : Type => Type) X). It always reduces to Type.
    X is Bool in the controls and Tree in the cycles, directly or through
    definitions that alias X. A type checker must check the unused argument.
    """
    atoms, blocks = split(source)
    hollow = blocks["Hollow"]["inductive"]["types"][0]
    tree = blocks["Tree"]["inductive"]["types"][0]
    boolean = blocks["Bool"]["inductive"]["types"][0]
    exprs = {r["ie"]: r for r in atoms if "ie" in r}
    pi = exprs[hollow["type"]]["forallE"]
    universe = tree["type"]
    if not (tree["numNested"] == 1 and pi["type"] == pi["body"] == universe == boolean["type"]):
        raise ValueError("expected Hollow : Type -> Type and the nested Tree")
    extra = padding(atoms, universe)
    for length in (0, 1, 32):
        for cycle in (False, True):
            rows = atoms.copy()
            next_expr = max(exprs) + 1

            def expr(**fields):
                nonlocal next_expr
                rows.append({"ie": next_expr, **fields})
                next_expr += 1
                return next_expr - 1

            arg = expr(const={"name": (tree if cycle else boolean)["name"], "us": []})
            aliases = []
            for i in fresh(rows, length, "Bridge"):
                aliases.append({"def": {"all": [i], "hints": "abbrev", "levelParams": [],
                                        "name": i, "safety": "safe", "type": universe, "value": arg}})
                arg = expr(const={"name": i, "us": []})
            domain = expr(app={"fn": expr(lam=pi), "arg": arg})
            changed = copy.deepcopy(blocks["Hollow"])
            changed["inductive"]["types"][0]["type"] = expr(forallE={**pi, "type": domain})
            # The recursor repeats this binder. Lean compares its declared type
            # with the generated one structurally, including the domain.
            rec = changed["inductive"]["recs"][0]
            rec_pi = exprs[rec["type"]]["forallE"]
            if rec_pi["type"] != universe:
                raise ValueError("unexpected domain of Hollow.rec")
            rec["type"] = expr(forallE={**rec_pi, "type": domain})
            one = [blocks["Bool"], *aliases, changed, *extra, blocks["Tree"]]
            for direction, decls in (("forward", one), ("reverse", list(reversed(one)))):
                tag = "cycle" if cycle else "control"
                yield f"{tag}-{length}-{direction}", rows + decls, "*" if cycle else None


def run(command, expected, env=None):
    result = subprocess.run(command, text=True, capture_output=True, timeout=30, env=env)
    if result.returncode != expected:
        raise RuntimeError(f"{command} expected {expected}, got {result.returncode}\n"
                           f"{result.stdout}\n{result.stderr}")
    return result.stdout.strip(), result.stderr.strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("orleans", type=Path)
    parser.add_argument("--lean", default="/work/lean/lean-4.38.0-rc2-linux/bin/leanchecker")
    parser.add_argument("--arena", type=Path, default=Path("/work/arena/tests"))
    parser.add_argument("--rounds", type=int, default=3)
    args = parser.parse_args()
    if args.rounds < 1:
        parser.error("--rounds must be positive")
    cases = [*delayed(args.arena / "bugs/nested-in-nonuniform.ndjson"),
             *cycles(args.arena / "other/nested-empty-container.ndjson")]
    with tempfile.TemporaryDirectory() as directory:
        for tag, rows, fault in cases:
            file = Path(directory) / f"{tag}.ndjson"
            file.write_text("".join(json.dumps(row, separators=(",", ":")) + "\n" for row in rows))
            expected = int(fault is not None)
            lean, err = run([args.lean, "--from-export", file], expected)
            if expected and "kernel" not in (lean + err).lower():
                raise RuntimeError(f"{tag} Lean did not reach the kernel\n{lean}\n{err}")
            for threads in ("1", "8"):
                for kernel in ("default", "K0"):
                    env = {k: v for k, v in os.environ.items() if not k.startswith("ORLEANS_")}
                    if kernel == "K0":
                        env["ORLEANS_KERNELS"] = "k0"  # Always runs the full plan.
                    for _ in range(1 if threads == "1" else args.rounds):
                        message, stderr = run([args.orleans.resolve(), "check", file, threads,
                                               "--lean=format"], expected, env)
                        # A reader error has exit code 1 as well. Require a
                        # declaration verdict, including the right prerequisite.
                        if fault:
                            prefix = "rejected: Box " if fault == "Box" else "rejected: "
                            ok = message.startswith(prefix) and " (declaration " in message
                        else:
                            ok = message == "accepted"
                        if not ok:
                            raise RuntimeError(f"{file} {kernel} {threads} threads\n{message}\n{stderr}")
            print(tag, "rejected" if expected else "accepted", flush=True)
    print(f"{len(cases)} Lean verdicts, {len(cases) * 2 * (1 + args.rounds)} Orleans verdicts")


if __name__ == "__main__":
    main()
