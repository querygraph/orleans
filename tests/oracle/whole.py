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
# An exponent for which Lean computes no power.
HUGE = 1 << 40


class Case(proofs.Case):
    """`A : Type` with `a` and `b`, `P : A → Prop` with `p : P a`, and what a case adds; or that alone, if it is `bare`."""

    def __init__(self, bare=False):
        make.File.__init__(self)
        self.known = {}
        self.one = self.level(succ=0)
        self.prop, self.type = self.sort(0), self.sort(self.one)
        if bare:
            return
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
        """`k (of (slow + x))` and `k (of (slow + y))`, where `k` gives 0 whatever it gets."""
        nat = self.const("Nat")
        lit = lambda n: self.expr(natVal=str(n))
        self.definition("k", self.pi(nat, nat), self.fun(nat, lit(0)), hints=REGULAR)
        self.slow_number(parts)
        at = lambda n: self.of("N", self.of("k", of(self.of("Nat.add", self.const("slow"), lit(n)))))
        self.axiom("n", at(x))
        self.theorem("asked", at(y), self.const("n"))

    def slow_number(self, parts, steps=40000):
        """`slow` is a sum of so many numbers, each found in so many steps: 0, 1, 2 …"""
        nat = self.const("Nat")
        lit = lambda n: self.expr(natVal=str(n))
        rec = self.const("Nat.rec", [self.one])
        number = lambda n: self.of(rec, self.fun(nat, nat), lit(n), self.fun(nat, nat, self.var(0)), lit(steps))
        slow = number(0)
        for n in range(1, parts):
            slow = self.of("Nat.add", number(n), slow)
        self.definition("slow", nat, slow, hints=REGULAR)

    def sum(self, exponent):
        """A proof of `N (2 ^ exponent + 1)` as one of `N (2 ^ exponent + (0 + 1))`."""
        lit = lambda n: self.expr(natVal=str(n))
        power = self.of("Nat.pow", lit(2), lit(exponent))
        self.axiom("n", self.of("N", self.of("Nat.add", power, self.of("Nat.add", lit(0), lit(1)))))
        self.theorem("asked", self.of("N", self.of("Nat.add", power, lit(1))), self.const("n"))

    def number(self, n):
        return self.expr(natVal=str(n))

    def huge(self, exponent=None):
        """`2 ^ HUGE`, or that power with another term for the exponent."""
        return self.of("Nat.pow", self.number(2), exponent or self.number(HUGE))

    def huge_sum(self):
        """The same number, with a sum for the exponent."""
        return self.huge(self.of("Nat.add", self.number(HUGE - 1), self.number(1)))

    def by(self, given, asked):
        """A proof of `asked` as one of `given`."""
        self.axiom("n", given)
        self.theorem("asked", asked, self.const("n"))

    def forgets(self):
        """`f x` is `u` for every number `x`."""
        nat = self.const("Nat")
        self.axiom("u", nat)
        self.definition("f", self.pi(nat, nat), self.fun(nat, self.const("u")), hints=REGULAR)


CASES = {}
BARE = set()


def case(f):
    CASES[f.__name__] = f


def bare(f):
    BARE.add(f.__name__)
    return f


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


@case
@bare
def good_slow_last(f):
    # The last record that is looked at, the smallest one, needs more steps for a number than K0 takes before it looks
    # for another way. K0's patience may end meanwhile, and nothing waits behind it.
    f.nat()
    nat = f.const("Nat")
    f.definition("k", f.pi(nat, nat), f.fun(nat, f.number(0)), hints=REGULAR)
    f.slow_number(1, 700)
    at = lambda n: f.of("N", f.of("k", f.of("Nat.add", f.const("slow"), f.number(n))))
    f.definition("Q", f.prop, at(6), hints=REGULAR)
    f.axiom("n", at(5))
    f.theorem("asked", f.const("Q"), f.const("n"))


@case
def bad_endless_behind_slow(f):
    # `cast X Y` is wrong, and is found so when 280,000 steps have said which of the two a type is. Who takes it for right meanwhile has
    # a `Type` that holds its own functions, one of them applied to itself, and never finds out whether `c` is a type.
    # So who puts off the first has to put off the second as well. `asked` is small, and so it's the last that is looked at.
    f.nat()
    f.slow_number(7)
    endless(f)


@case
def bad_endless_behind_quick(f):
    # The same, and the first is found wrong after 300 steps: few enough to try every end of K0's patience.
    f.nat()
    f.slow_number(2, 150)
    endless(f)


def endless(f):
    nat, x = f.const("Nat"), f.var
    two = f.level(succ=f.one)
    large = f.sort(two)
    # Under `X` and `Y`: `X`, because `slow` isn't 0.
    which = f.of(f.const("Nat.rec", [f.level(succ=two)]), f.fun(nat, large), x(0), f.fun(nat, large, x(3)), f.const("slow"))
    f.definition("cast", f.pi(large, large, x(1), x(1)), f.fun(large, large, which, x(0)), hints=REGULAR)
    ops = f.pi(f.type, f.type)
    held = f.of("cast", ops, f.type, f.fun(f.type, f.of("cast", f.type, ops, x(0), x(0))))
    f.definition("loops", f.type, f.of("cast", f.type, ops, held, held), hints=REGULAR)
    f.axiom("c", f.const("loops"))
    f.axiom("asked", f.const("c"))


# In what follows two terms are equal, and are found so without the power that is in both. Lean computes it before it
# looks for anything else, and refuses its size.


@case
def bad_name_too_large(f):
    f.nat()
    f.definition("g", f.const("Nat"), f.huge(), hints={"regular": 2})
    f.by(f.of("N", f.huge()), f.of("N", f.const("g")))


@case
def bad_slow_sum_too_large(f):
    # The power is an argument of a sum, and takes 40,000 steps before its exponent is a number.
    f.nat()
    nat, number = f.const("Nat"), f.number
    slow = f.of(f.const("Nat.rec", [f.one]), f.fun(nat, nat), number(0), f.fun(nat, nat, f.var(0)), number(40000))
    f.definition("slow", nat, slow, hints=REGULAR)
    power = f.huge(f.of("Nat.add", f.const("slow"), number(HUGE)))
    f.by(f.of("N", f.of("Nat.add", power, f.of("Nat.add", number(0), number(1)))), f.of("N", f.of("Nat.add", power, number(1))))


@case
def bad_value_too_large(f):
    # `(fun x => x) HUGE` has the value of `HUGE`.
    f.nat()
    f.by(f.of("N", f.huge(f.of(f.fun(f.const("Nat"), f.var(0)), f.number(HUGE)))), f.of("N", f.huge()))


@case
def bad_held_too_large(f):
    # `N 0 → N (2 ^ x)` at two terms for `x`.
    f.nat()
    says = lambda x: f.of(f.fun(f.const("Nat"), f.pi(f.of("N", f.number(0)), f.of("N", f.huge(f.var(1))))), x)
    f.by(says(f.number(HUGE)), says(f.of("Nat.add", f.number(HUGE - 1), f.number(1))))


@case
def bad_proofs_too_large(f):
    # Two proofs of one proposition, which has the power in it.
    f.nat()
    f.forgets()
    f.axiom("D", f.pi(f.const("Nat"), f.of("N", f.var(0)), f.prop))
    f.axiom("one", f.of("N", f.of("f", f.huge())))
    f.axiom("other", f.of("N", f.of("f", f.huge_sum())))
    f.by(f.of("D", f.const("u"), f.const("one")), f.of("D", f.const("u"), f.const("other")))


@case
def bad_classes_too_large(f):
    # `N u` is found equal to two propositions, and then these to each other.
    f.nat()
    f.forgets()
    one, other = f.of("N", f.of("f", f.huge())), f.of("N", f.of("f", f.huge_sum()))
    f.axiom("r", f.of("N", f.const("u")))
    f.axiom("q", one)
    f.axiom("c", f.pi(one, other, other, f.Pb))
    f.theorem("asked", f.Pb, f.of("c", f.const("r"), f.const("r"), f.const("q")))


def joined(f):
    """`F (g A)` is `F (g B)` by the arguments, and that is `F (h B)` because `g` and `h` hold one term. Between the first and the
    last only the power says it, which Lean refuses to compute. Whoever joins what was found equal doesn't see it."""
    f.nat()
    nat = f.const("Nat")
    f.definition("M", f.type, nat, hints=REGULAR)
    f.definition("g", f.pi(nat, nat, nat), f.fun(nat, nat, f.huge(f.var(1))), hints=REGULAR)
    f.definition("h", f.pi(nat, nat, nat), f.fun(nat, f.const("M"), f.huge(f.var(1))), hints=REGULAR)
    f.axiom("F", f.pi(f.pi(nat, nat), f.prop))
    a, b = f.number(HUGE), f.of("Nat.add", f.number(HUGE - 1), f.number(1))
    f.x, f.y, f.z = (f.of("F", f.of(*of)) for of in (("g", a), ("g", b), ("h", b)))
    f.axiom("ax", f.x), f.axiom("ay", f.y)


def heavier(f, name, type, value):
    """The same proof with more to write, so that it is looked at before one that has less."""
    for _ in range(4):
        value = f.of(f.fun(type, f.var(0)), value)
    f.theorem(name, type, value)


@case
def bad_joined(f):
    joined(f)
    f.axiom("c", f.pi(f.y, f.z, f.z, f.Pb))
    f.theorem("asked", f.Pb, f.of("c", f.const("ax"), f.const("ay"), f.const("ax")))


@case
def bad_joined_by_others(f):
    joined(f)
    heavier(f, "one", f.y, f.const("ax"))
    heavier(f, "two", f.z, f.const("ay"))
    f.theorem("asked", f.z, f.const("ax"))


@case
def bad_joined_by_type(f):
    # The function was found to have the type `F (g B) → P a` by the one, and is asked for `F (h B) → P a` by the other.
    joined(f)
    proof = f.fun(f.x, f.p)
    heavier(f, "one", f.pi(f.y, f.Pa), proof)
    f.theorem("asked", f.pi(f.z, f.Pa), proof)


@case
def bad_unit_too_large(f):
    # All terms of a structure without fields are equal.
    f.nat()
    nat, unit = f.const("Nat"), f.const("U")
    f.block("U", [("mk", unit, 0)], eta=True)
    f.axiom("c", f.pi(nat, nat, unit))
    f.axiom("Q", f.pi(unit, f.prop))
    f.by(f.of("Q", f.of("c", f.huge(), f.number(0))), f.of("Q", f.of("c", f.huge_sum(), f.number(1))))


def field(f, exponent):
    # `Pow.pow inst 2 exponent`, where `inst` is `⟨Nat.pow⟩`.
    nat, of = f.const("Nat"), f.const("Pow")
    op = f.pi(nat, nat, nat)
    f.block("Pow", [("mk", f.pi(op, of), 1)], eta=True)
    f.definition("Pow.pow", f.pi(of, op), f.fun(of, f.expr(proj={"typeName": f.name("Pow"), "idx": 0, "struct": f.var(0)})), hints="abbrev")
    f.definition("inst", of, f.of("Pow.mk", f.const("Nat.pow")), hints="abbrev")
    power = lambda e: f.of("Pow.pow", f.const("inst"), f.number(2), e)
    f.by(f.of("N", power(f.number(exponent))), f.of("N", power(f.of("Nat.add", f.number(exponent - 1), f.number(1)))))


@case
def good_field(f):
    f.nat()
    field(f, 100)


@case
def bad_field_too_large(f):
    f.nat()
    field(f, HUGE)


def main(out):
    os.makedirs(out, exist_ok=True)
    for name in CASES:
        f = Case(name in BARE)
        CASES[name](f)
        with open(os.path.join(out, name + ".ndjson"), "w") as file:
            file.write("\n".join(f.lines) + "\n")
    print("%d cases" % len(CASES))


if __name__ == "__main__":
    main(sys.argv[1])
