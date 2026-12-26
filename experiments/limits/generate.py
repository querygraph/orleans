"""Make small variants of the repository's Lean 4.38 power fixture."""
import hashlib
import json
from pathlib import Path
import sys
import tarfile


CASES = [
    # file stem, base, exponent, expression shape
    ("meta", 1, 2**32, "meta"),
    ("meta-ok", 1, 3, "meta"),
    ("capture", 1, 2**32, "capture"),
    ("capture-ok", 1, 3, "capture"),
    ("both", 1, 2**32, "both"),
    ("abbrev", 1, 2**32, "abbrev"),
    ("regular", 1, 2**32, "regular"),
    ("nested", 1, 2**32, "nested"),
    ("false", 2, 4, "different"),
    ("small", 2, 3, "beta"),
    ("boundary", 1, 2**32 - 1, "beta"),
    ("count", 1, 2**32, "beta"),
    ("budget", 2, 2**24 + 1, "beta"),
    ("identical", 1, 2**32, "identical"),
    ("different", 1, 2**32, "different"),
    ("direct", 1, 2**32, "direct"),
    ("base-zero", 0, 2**32, "beta"),
]


def theorem(base, exponent, mode):
    rows = []
    ids = iter(range(4510, 4600))

    def term(**fields):
        i = next(ids)
        rows.append(dict(ie=i, **fields))
        return i

    def app(f, x):
        return term(app=dict(fn=f, arg=x))

    def lam(body):
        return term(lam=dict(name=8, binderInfo="default", type=43, body=body))

    # 43 is Nat. Terms 1 and 2 are de Bruijn variables 0 and 1.
    a = term(natVal=str(base))
    n = term(natVal=str(exponent))
    ident = lam(1)
    fn = app(4509, a)
    if mode in ("abbrev", "regular"):
        rows.append({"in": 1006, "str": dict(pre=0, str="powAlias")})
        hints = "abbrev" if mode == "abbrev" else dict(regular=4)
        alias = dict(all=[1006], hints=hints, levelParams=[], name=1006,
                     safety="safe", type=44, value=fn)
        rows.append({"def": alias})
        fn = term(const=dict(name=1006, us=[]))

    lhs = app(fn, n)
    alt = app(ident, n)
    rhs = app(fn, alt)
    # 164 = Eq.{1} Nat and 3778 = rfl.{1} Nat.
    eq, refl = 164, 3778
    if mode == "both":
        lhs = app(fn, app(ident, alt))
    elif mode == "nested":
        lhs, rhs = app(fn, lhs), app(fn, rhs)
    elif mode == "different":
        rhs = app(fn, term(natVal="3"))
    elif mode == "identical":
        rhs = lhs
    elif mode == "direct":
        rhs = a
    elif mode == "meta":
        rhs = app(fn, term(mdata=dict(expr=n, data={})))
    elif mode == "capture":
        # Compare closures differing only in the captured exponent.
        # 44 = Nat -> Nat, 163 = Eq.{1}, 2358 = rfl.{1}.
        g = lam(lam(app(fn, 2)))
        lhs, rhs = app(g, n), app(g, alt)
        eq, refl = app(163, 44), app(2358, 44)

    ty = app(app(eq, lhs), rhs)
    proof = app(refl, lhs)
    rows.append(dict(thm=dict(all=[1005], name=1005, levelParams=[], type=ty, value=proof)))
    return b"".join(json.dumps(r, separators=(",", ":")).encode() + b"\n" for r in rows)


def main(out):
    out.mkdir(exist_ok=True, parents=True)
    with tarfile.open("tests/review2/cases.tar.xz") as tar:
        original = tar.extractfile("4.38.0-rc2.powbig.ndjson").read()
    if not hashlib.sha256(original).hexdigest().startswith("062cbb7484d93fd9"):
        raise ValueError("Power fixture changed. Check the term references.")
    # Preserve the actual Nat.pow declaration, standard prelude and test name.
    prefix = original.split(b'{"ie":4510,')[0]
    assert prefix.endswith(b'{"const":{"name":679,"us":[]},"ie":4509}\n')
    for name, base, exponent, mode in CASES:
        (out / (name + ".ndjson")).write_bytes(prefix + theorem(base, exponent, mode))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
