#!/usr/bin/env python3
"""Writes the small files that `rat test -p orleans` takes from their bytes to a verdict.

    python3 -I tests/oracle/whole.py cli/src/cases

One file for each way through the program that has gone wrong once, or could without any other test
seeing it. Lean accepts `good_` ones and refuses `bad_` ones: ask it again after any change here
(`leanchecker --from-export FILE`, 4.38), and list a new file in `cli/src/verdicts.rt`.
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make
import proofs

REGULAR = {"regular": 1}


class Case(proofs.Case):
    """`A : Type` with `a` and `b`, `P : A → Prop` with `p : P a`, and what a case adds."""

    def __init__(self):
        make.File.__init__(self)
        self.known = {}
        self.one = self.level(succ=0)
        self.prop, self.type = self.sort(0), self.sort(self.one)
        self.axiom("A", self.type)
        self.A = self.const("A")
        self.axiom("a", self.A), self.axiom("b", self.A)
        self.a, self.b = self.const("a"), self.const("b")
        self.axiom("P", self.pi(self.A, self.prop))
        self.Pa, self.Pb = self.of("P", self.a), self.of("P", self.b)
        self.axiom("p", self.Pa)
        self.p = self.const("p")

    def block(self, name, ctors, type=None, params=0, nested=0, recursive=False, eta=False, recs=()):
        """An inductive type of `Type`, its constructors given as (name, type, fields)."""
        n = self.name(name)
        named = [self.name(name + "." + c[0]) for c in ctors]
        self.put({"inductive": {
            "types": [{"all": [n], "ctors": named, "hasEta": eta, "hasLargeElim": True, "hasProjections": eta,
                       "isImpredicative": False, "isK": False, "isRec": recursive, "isUnsafe": False, "levelParams": [],
                       "name": n, "numIndices": 0, "numNested": nested, "numParams": params, "type": type or self.type}],
            "ctors": [{"cidx": i, "induct": n, "isUnsafe": False, "levelParams": [], "name": named[i], "numFields": c[2],
                       "numParams": params, "type": c[1]} for i, c in enumerate(ctors)],
            "recs": list(recs)}})

    def nat(self):
        """The numbers and their powers, which Lean computes by the name, and a `String` made of one: what a file's
        `String` needs, Lean takes first, and only if that has all of `Nat` is there a short plan (`replay::plan`)."""
        nat = self.const("Nat")
        self.block("Nat", [("zero", nat, 0), ("succ", self.pi(nat, nat), 1)], recursive=True, recs=[self.nat_rec(nat)])
        x, y, lit = self.var(1), self.var(0), lambda n: self.expr(natVal=str(n))
        # Under the recursor's own two: what it gives for the number before, and `x`.
        for op, zero, succ in (("add", x, lambda ih, x: self.of("Nat.succ", ih)),
                               ("mul", lit(0), lambda ih, x: self.of("Nat.add", ih, x)),
                               ("pow", lit(1), lambda ih, x: self.of("Nat.mul", ih, x))):
            by = self.of(self.const("Nat.rec", [self.one]), self.fun(nat, nat), zero, self.fun(nat, nat, succ(self.var(0), self.var(3))), y)
            self.definition("Nat." + op, self.pi(nat, nat, nat), self.fun(nat, nat, by), hints=REGULAR)
        self.block("String", [("mk", self.pi(nat, self.const("String")), 1)])
        self.axiom("N", self.pi(nat, self.prop))

    def nat_rec(self, nat):
        """The recursor of the numbers, as Lean writes it."""
        u = self.name("u")
        v = self.var
        motive, zero = self.pi(nat, self.sort(self.level(param=u))), self.of(v(0), self.const("Nat.zero"))
        succ = self.pi(nat, self.of(v(2), v(0)), self.of(v(3), self.of("Nat.succ", v(1))))
        again = self.of(self.const("Nat.rec", [self.l]), v(3), v(2), v(1), v(0))
        rules = [("Nat.zero", 0, self.fun(motive, zero, succ, v(1))),
                 ("Nat.succ", 1, self.fun(motive, zero, succ, nat, self.of(v(1), v(0), again)))]
        return {"all": [self.name("Nat")], "isUnsafe": False, "k": False, "levelParams": [u], "name": self.name("Nat.rec"),
                "numIndices": 0, "numMinors": 2, "numMotives": 1, "numParams": 0,
                "rules": [{"ctor": self.name(c), "nfields": n, "rhs": rhs} for c, n, rhs in rules],
                "type": self.pi(motive, zero, succ, nat, self.of(v(3), v(0)))}

    def power(self, exponent, x, y):
        """A proof of `N (2 ^ (x + y))` as one of `N (2 ^ exponent)`."""
        lit = lambda n: self.expr(natVal=str(n))
        self.axiom("n", self.of("N", self.of("Nat.pow", lit(2), self.of("Nat.add", lit(x), lit(y)))))
        self.theorem("asked", self.of("N", self.of("Nat.pow", lit(2), lit(exponent))), self.const("n"))

    def slow(self, of, x, y, parts=1):
        """`k (of (slow + x))` and `k (of (slow + y))`, where `k` gives 0 whatever it gets, and `slow` is a sum of so many
        numbers, each found in 40,000 steps."""
        nat = self.const("Nat")
        lit = lambda n: self.expr(natVal=str(n))
        self.definition("k", self.pi(nat, nat), self.fun(nat, lit(0)), hints=REGULAR)
        rec = self.const("Nat.rec", [self.one])
        number = lambda n: self.of(rec, self.fun(nat, nat), lit(n), self.fun(nat, nat, self.var(0)), lit(40000))
        slow = number(0)
        for n in range(1, parts):
            slow = self.of("Nat.add", number(n), slow)
        self.definition("slow", nat, slow, hints=REGULAR)
        at = lambda n: self.of("N", self.of("k", of(self.of("Nat.add", self.const("slow"), lit(n)))))
        self.axiom("n", at(x))
        self.theorem("asked", at(y), self.const("n"))

    def sum(self, exponent):
        """A proof of `N (2 ^ exponent + 1)` as one of `N (2 ^ exponent + (0 + 1))`."""
        lit = lambda n: self.expr(natVal=str(n))
        power = self.of("Nat.pow", lit(2), lit(exponent))
        self.axiom("n", self.of("N", self.of("Nat.add", power, self.of("Nat.add", lit(0), lit(1)))))
        self.theorem("asked", self.of("N", self.of("Nat.add", power, lit(1))), self.const("n"))


CASES = {}


def case(f):
    CASES[f.__name__] = f


@case
def good_theorem(f):
    f.definition("same", f.pi(f.A, f.A), f.fun(f.A, f.var(0)), hints=REGULAR)
    f.theorem("asked", f.of("P", f.of("same", f.a)), f.p)


@case
def bad_theorem(f):
    f.definition("same", f.pi(f.A, f.A), f.fun(f.A, f.var(0)), hints=REGULAR)
    f.theorem("asked", f.of("P", f.of("same", f.b)), f.p)


@case
def good_out_of_order(f):
    # Lean takes the declarations of a file by what they name.
    f.theorem("asked", f.Pa, f.const("later"))
    f.theorem("later", f.Pa, f.p)


@case
def bad_later_one(f):
    f.theorem("asked", f.Pa, f.const("later"))
    f.theorem("later", f.Pb, f.p)


@case
def bad_proves_itself(f):
    f.theorem("asked", f.Pb, f.const("asked"))


@case
def bad_circle(f):
    f.theorem("one", f.Pb, f.const("other"))
    f.theorem("other", f.Pb, f.const("one"))


@case
def bad_grows(f):
    # `grows a` is `grows a a`, that is `grows a a a`, and so on. The theorem is the larger one, so it's checked first.
    f.definition("same", f.pi(f.A, f.A), f.fun(f.A, f.var(0)), hints=REGULAR)
    f.definition("grows", f.pi(f.A, f.A), f.fun(f.A, f.of("grows", f.var(0), f.var(0))), hints=REGULAR)
    x = f.a
    for _ in range(40):
        x = f.of("same", x)
    f.theorem("asked", f.of("P", f.of("grows", x)), f.p)


@case
def bad_theorem_of_data(f):
    f.theorem("asked", f.A, f.a)


@case
def bad_missing(f):
    f.theorem("asked", f.Pb, f.const("nowhere"))


@case
def bad_universe(f):
    f.definition("asked", f.type, f.type)


def box(f):
    # inductive Box (α : Type) : Type | mk (x : α) : Box α
    f.block("Box", [("mk", f.pi(f.type, f.var(0), f.of("Box", f.var(1))), 1)], type=f.pi(f.type, f.type), params=1)


@case
def good_nested_without_recursors(f):
    # Lean makes the recursors itself: of `Tree`, and of the `Box Tree` in it.
    box(f)
    tree = f.const("Tree")
    f.block("Tree", [("leaf", tree, 0), ("node", f.pi(f.of("Box", tree), tree), 1)], nested=1, recursive=True)
    f.theorem("asked", f.Pa, f.p)


@case
def bad_nested_negative(f):
    box(f)
    tree = f.const("Tree")
    f.block("Tree", [("node", f.pi(f.pi(f.of("Box", tree), f.A), tree), 1)], nested=1, recursive=True)


@case
def bad_negative(f):
    tree = f.const("Tree")
    f.block("Tree", [("node", f.pi(f.pi(tree, f.A), tree), 1)], recursive=True)


@case
def good_power(f):
    f.nat()
    f.power(100, 99, 1)


@case
def bad_power(f):
    f.nat()
    f.power(100, 99, 2)


@case
def bad_power_too_large(f):
    # True, and Lean refuses to compute it.
    f.nat()
    f.power(1 << 40, (1 << 40) - 1, 1)


@case
def good_sum(f):
    f.nat()
    f.sum(100)


@case
def bad_sum_too_large(f):
    # True by its arguments, and Lean refuses to compute one of them.
    f.nat()
    f.sum(1 << 40)


@case
def good_slow_sum(f):
    f.nat()
    f.slow(lambda x: f.of("Nat.add", x, f.expr(natVal="7")), 5, 6)


@case
def bad_slow_power(f):
    # True, for `k` has no use for what it gets. Lean computes that first, which takes 40,000 steps, and then
    # refuses the size of a power. Whoever loses patience before and unfolds `k` doesn't see it.
    f.nat()
    f.slow(lambda x: f.of("Nat.pow", f.expr(natVal="2"), x), 1 << 32, (1 << 32) + 1)


@case
def bad_slower_power(f):
    # The same after 640,000 steps, which are more than K2 has for a declaration. Its second try unfolds `k` first.
    f.nat()
    f.slow(lambda x: f.of("Nat.pow", f.expr(natVal="2"), x), 1 << 32, (1 << 32) + 1, 16)


def main(out):
    os.makedirs(out, exist_ok=True)
    for name in CASES:
        f = Case()
        CASES[name](f)
        with open(os.path.join(out, name + ".ndjson"), "w") as file:
            file.write("\n".join(f.lines) + "\n")
    print("%d cases" % len(CASES))


if __name__ == "__main__":
    main(sys.argv[1])
