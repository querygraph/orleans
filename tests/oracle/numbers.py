#!/usr/bin/env python3
"""Writes cases about arithmetic in open terms, each a question for Lean's own checker.

    python3 -I tests/oracle/numbers.py PREFIX.ndjson DIRECTORY

Lean 4.38's `whnf` computes with numbers wherever both arguments reduce to literals, also if a
variable stands in them that they don't need, and its `lazy_delta_reduction` does so in closed terms
only. PREFIX.ndjson is an export with the real `Nat` and its functions whose last line is a
declaration that isn't wanted: `4.38.0-rc2.pow.ndjson` of tests/review2.
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make

BIG = 2 ** 64


class Case(make.File):
    def __init__(self, prefix):
        super().__init__(prefix)
        self.nat = self.const("Nat")
        self.bool = self.const("Bool")
        zero = 0
        self.one = self.level(succ=zero)
        # `second n x` is `x`, and has the variable `n`.
        self.definition("second", self.pi(self.nat, self.pi(self.nat, self.nat)),
                        self.fun(self.nat, self.fun(self.nat, self.expr(bvar=0))))

    def pi(self, a, b):
        return self.binder("forallE", "x", a, b)

    def fun(self, a, b):
        return self.binder("lam", "x", a, b)

    def number(self, n):
        return self.expr(natVal=str(n))

    def of(self, f, *xs):
        f = self.const(f) if isinstance(f, str) else f
        for x in xs:
            f = self.app(f, x)
        return f

    def hidden(self, n):
        return self.of("second", self.expr(bvar=0), self.number(n))

    def ask(self, left, right, type):
        """`∀ n, left = right`, by `rfl` on the right."""
        eq = self.of(self.const("Eq", [self.one]), type, left, right)
        refl = self.of(self.const("Eq.refl", [self.one]), type, right)
        self.theorem("asked", self.pi(self.nat, eq), self.fun(self.nat, refl))


OPS = {
    "Nat.add": lambda a, b: a + b,
    "Nat.sub": lambda a, b: max(a - b, 0),
    "Nat.mul": lambda a, b: a * b,
    "Nat.mod": lambda a, b: a % b if b else a,
    "Nat.pow": lambda a, b: a ** b,
}
PAIRS = [(BIG - 1, BIG - 2), (3, 5), (5, 3), (BIG, 7), (2, 100), (0, 0), (10 ** 30, 0)]

if __name__ == "__main__":
    prefix = open(sys.argv[1]).read().splitlines()[:-1]
    where, count = sys.argv[2], 0
    for op, does in OPS.items():
        for k, (a, b) in enumerate(PAIRS):
            if op == "Nat.pow" and b > 1000 or op in ("Nat.add", "Nat.mul") and b > 1000:
                continue
            for hides in ("first", "second", "both"):
                for right in (True, False):
                    f = Case(prefix)
                    x = f.hidden(a) if hides != "second" else f.number(a)
                    y = f.hidden(b) if hides != "first" else f.number(b)
                    f.ask(f.of(op, x, y), f.number(does(a, b) + (0 if right else 1)), f.nat)
                    name = "%s_open_%s_%d_%s" % ("good" if right else "bad", op.split(".")[1], k, hides)
                    with open(os.path.join(where, name + ".ndjson"), "w") as to:
                        to.write("\n".join(f.lines) + "\n")
                    count += 1
    for right in (True, False):
        for name, left, value in (("succ", lambda f: f.of("Nat.succ", f.hidden(BIG - 1)), BIG),
                                  ("zero", lambda f: f.of("Nat.add", f.expr(bvar=0), f.number(0)), None),
                                  ("offset", lambda f: f.of("Nat.add", f.expr(bvar=0), f.number(3)), "+3")):
            f = Case(prefix)
            if value is None:
                to = f.expr(bvar=0) if right else f.of("Nat.succ", f.expr(bvar=0))
            elif value == "+3":
                to = f.expr(bvar=0)
                for _ in range(3 if right else 4):
                    to = f.of("Nat.succ", to)
            else:
                to = f.number(value + (0 if right else 1))
            f.ask(left(f), to, f.nat)
            with open(os.path.join(where, "%s_open_%s.ndjson" % ("good" if right else "bad", name)), "w") as out:
                out.write("\n".join(f.lines) + "\n")
            count += 1
    print(count, "cases")
