#!/usr/bin/env python3
"""Writes the small files that `rat test -p orleans` takes from their bytes to a verdict.

    python3 -I tests/oracle/whole.py cli/src/cases

One file for each way through the program that has gone wrong once, or could without any other test
seeing it. Lean accepts `good_` ones and refuses `bad_` ones: ask it again after any change here
(`leanchecker --from-export FILE`, 4.38), and list a new file in `cli/src/verdicts.rt`. Of an `unsure_` one, which Lean refuses,
Orleans says nothing. Those in `left/` are true, and
K2 takes them though Lean refuses them for the size of a number.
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

    def block(self, name, ctors, type=None, params=0, nested=0, recursive=False, eta=False, recs=(), under=None):
        """An inductive type of `Type`, its constructors given as (name, type, fields). Their names are under the type's, or `under`."""
        n = self.name(name)
        named = [self.name((under or name) + "." + c[0]) for c in ctors]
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
LEFT = {}
BARE = set()


def case(f):
    CASES[f.__name__] = f
    return f


def left(f):
    LEFT[f.__name__] = f
    return f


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


def box(f, under=None):
    # inductive Box (α : Type) : Type | mk (x : α) : Box α
    f.block("Box", [("mk", f.pi(f.type, f.var(0), f.of("Box", f.var(1))), 1)], type=f.pi(f.type, f.type), params=1, under=under)


def tree(f):
    # inductive Tree : Type | leaf : Tree | node (x : Box Tree) : Tree
    tree = f.const("Tree")
    f.block("Tree", [("leaf", tree, 0), ("node", f.pi(f.of("Box", tree), tree), 1)], nested=1, recursive=True)
    f.theorem("asked", f.Pa, f.p)


@case
def good_nested_without_recursors(f):
    # Lean makes the recursors itself: of `Tree`, and of the `Box Tree` in it.
    box(f)
    tree(f)


@case
def bad_nested_named_elsewhere(f):
    # Lean gives the constructor of the copied `Box` a name of its own by its type's name. One that isn't named after its type, as a private
    # one isn't, keeps its name, and that is declared already.
    box(f, under="Elsewhere")
    tree(f)


def taken(f):
    # So Lean calls the constructor of the `Box` that it copies for `Tree`.
    f.axiom("_nested.Box_1.mk", f.A)
    f.definition("taken", f.A, f.const("_nested.Box_1.mk"))


@case
def unsure_nested_name_taken(f):
    # Lean refuses `Tree`, for the name is declared already: `Tree` needs it, so that Lean's replay comes to it first.
    taken(f)
    box(f)
    tree = f.const("Tree")
    f.block("Tree", [("node", f.pi(f.of("P", f.const("taken")), f.of("Box", tree), tree), 2)], nested=1, recursive=True)


@case
def bad_nested_name_taken(f):
    # Whatever Lean says of the name, this block is wrong by itself.
    taken(f)
    bad_nested_negative(f)


@case
def bad_nested_negative(f):
    box(f)
    tree = f.const("Tree")
    f.block("Tree", [("node", f.pi(f.pi(f.of("Box", tree), f.A), tree), 1)], nested=1, recursive=True)


@case
def bad_names_a_constructor(f):
    # inductive T : Type | one (x : A) : T | two (x : (fun _ : T => A) (T.one a)) : T
    # The type of `two` is right as soon as there is a `one`, but `T` has none yet. The theorem has the same terms, and more of them than the
    # block, so it is looked at first.
    f.nat()
    t, of, pi, fun, x = f.const("T"), f.of, f.pi, f.fun, f.var
    field = f.app(fun(t, f.A), of("T.one", f.a))
    f.block("T", [("one", pi(f.A, t), 1), ("two", pi(field, t), 1)], recursive=True)
    all = f.Pa
    for _ in range(40):
        all = pi(field, all)
    f.theorem("asked", pi(all, all), fun(all, x(0)))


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


def dropped(f, x, y):
    """`N (x + first 1 HUGE)` and `N (y + first 1 HUGER)`: each number takes a step for each unit, and `first` drops the power."""
    f.nat()
    nat, number, var = f.const("Nat"), f.number, f.var
    f.definition("first", f.pi(nat, nat, nat), f.fun(nat, nat, var(1)), hints=REGULAR)
    counted = lambda n, start: f.of(f.const("Nat.rec", [f.one]), f.fun(nat, nat), number(start), f.fun(nat, nat, f.of("Nat.succ", var(0))), number(n - start))
    side = lambda n, start, exponent: f.of("N", f.of("Nat.add", counted(n, start), f.of("first", number(1), f.huge(number(exponent)))))
    f.axiom("n", side(x, 0, HUGE))
    f.theorem("asked", side(y, 1, 2 * HUGE), f.const("n"))


@case
def good_powers_dropped(f):
    # Lean computes both sums, and never meets a power. K0 first compares the arguments of a sum that takes so many steps, which is a guess, and
    # what the guess refuses, the two different powers, Lean needn't.
    dropped(f, 601, 601)


@case
def bad_powers_dropped(f):
    dropped(f, 602, 601)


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
    f.a_side, f.b_side = a, b = f.number(HUGE), f.of("Nat.add", f.number(HUGE - 1), f.number(1))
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


def related(f):
    """`joined`, with `F (h A)` for a fourth. Of the four each is the next, and the last the first, without the power; the first and
    the third are equal by it alone, and so are the second and the fourth. `R T x` says something of `x : T`."""
    joined(f)
    f.w = f.of("F", f.of("h", f.number(HUGE)))
    f.axiom("az", f.z), f.axiom("aw", f.w)
    v = f.name("v")
    f.axiom("R", f.pi(f.sort(f.level(param=v)), f.var(0), f.prop), [v])
    f.r = lambda x: f.of(f.const("R", [0]), f.x, x)


@case
def bad_other_way_round(f):
    # `one` asks whether `t` is `s`, and finds it: a variable has the type that the left one gives it. `two` asks whether `s` is `t`, for
    # which K2 needs the power. Lean refuses `two`, for the proofs `ax` and `az`.
    related(f)
    nat = f.const("Nat")
    f.axiom("S", f.pi(f.y, f.prop))
    f.axiom("Both", f.pi(f.prop, f.prop, f.prop))
    t = f.pi(f.x, f.of("Both", f.r(f.var(0)), f.of("S", f.const("ax"))))
    s = f.pi(f.y, f.of("Both", f.r(f.const("aw")), f.of("S", f.const("az"))))
    f.definition("k", f.pi(f.prop, nat, f.prop), f.fun(f.prop, nat, f.of("N", f.var(0))), hints="abbrev")
    f.axiom("kt", f.pi(nat, f.of("k", t, f.var(0))))
    f.axiom("cs", s)
    heavier(f, "one", f.pi(nat, f.of("k", s, f.var(0))), f.const("kt"))
    f.theorem("two", t, f.const("cs"))


@case
def bad_after_second_try(f):
    # `one` needs 640,000 steps in Lean's order, more than K2 has. Its second try finds on a short way that `f (g A)` is `f (h B)`,
    # which Lean never asks for `one`. It is what `two` asks, and Lean refuses that for the power.
    joined(f)
    nat, number, functions = f.const("Nat"), f.number, f.pi(f.const("Nat"), f.const("Nat"))
    f.axiom("u", nat), f.axiom("c", f.pi(nat, nat, nat)), f.axiom("Both", f.pi(f.prop, f.prop, f.prop))
    f.definition("f", f.pi(functions, nat), f.fun(functions, f.const("u")), hints=REGULAR)
    f.definition("e", f.pi(nat, nat), f.fun(nat, f.const("u")), hints=REGULAR)
    f.slow_number(16)
    # It has no use for its first argument. The second takes longer to compare than a short way has, which is 256 steps, and
    # less than the arguments of one definition get in a second try, so that these are compared.
    f.definition("last", f.pi(nat, nat, nat, f.prop), f.fun(nat, nat, nat, f.of("N", f.of("c", f.var(1), f.var(0)))), hints="abbrev")
    f.axiom("d", f.pi(*[nat] * 9))

    def parts(name):
        for part in range(8):
            f.definition("%s%d.0" % (name, part), nat, number(part), hints=REGULAR)
            for i in range(1, 24):
                f.definition("%s%d.%d" % (name, part, i), nat, f.const("%s%d.%d" % (name, part, i - 1)), hints={"regular": i + 1})
        return f.of("d", *[f.const("%s%d.23" % (name, part)) for part in range(8)])

    x, y = f.of("f", f.of("g", number(HUGE))), f.of("f", f.of("h", f.of("Nat.add", number(HUGE - 1), number(1))))
    # The last argument is compared first.
    says = lambda n, at, of: f.pi(nat, f.of("Both", f.of("last", at, of, f.var(0)), f.of("N", f.of("e", f.of("Nat.add", f.const("slow"), number(n))))))
    f.axiom("n1", says(1, x, parts("p")))
    f.axiom("n2", f.of("N", x))
    heavier(f, "one", says(2, y, parts("q")), f.const("n1"))
    f.theorem("two", f.of("N", y), f.const("n2"))


@case
def bad_domain(f):
    # In both, the function is the one value `fun r : R Z ax => q`. In `one` it is checked against a type whose domain is the function's own as a
    # value, for `x` is `ax` there and a proof of `Y`. In `two` it stands alone, and `ax` is a proof of `X`: Lean needs the power for `R Z ax`.
    related(f)
    rz = lambda x: f.of(f.const("R", [0]), f.z, x)
    f.axiom("q", f.Pb)
    f.axiom("use", f.pi(f.y, f.pi(rz(f.var(0)), f.Pb), f.Pa))
    f.axiom("k", f.pi(f.y, rz(f.var(0))))
    function = f.fun(rz(f.var(0)), f.const("q"))
    let = lambda type, body: f.expr(letE={"name": f.name("x"), "type": type, "value": f.const("ax"), "body": body, "nondep": False})
    two = let(f.x, f.of(function, f.of("k", f.var(0))))
    heavier(f, "one", f.Pa, let(f.y, f.of("use", f.var(0), function)))
    f.theorem("two", f.Pb, two)


@case
def bad_domain_no_type(f):
    # Whether `S y` is a type Lean asks only for the domain in `two`. For that it computes `Eq.rec` at `y`, which it may if `h B` and `g B` are equal, and
    # takes the type of `y` as `ax` has it: `h B` and `g A`. `one` says of `D ax` no more than that it is well typed.
    joined(f)
    equality(f)
    nat, x, of, pi, fun = f.const("Nat"), f.var, f.of, f.pi, f.fun
    line = pi(nat, nat)
    eq = lambda *sides: of(f.const("Eq", [f.one]), line, *sides)
    ga, gb, hb = of("g", f.a_side), of("g", f.b_side), of("h", f.b_side)
    y = eq(hb, gb)
    two = f.level(succ=f.one)
    f.definition("S", pi(y, f.type), fun(y, of(f.const("Eq.rec", [two, f.one]), line, hb, fun(line, eq(hb, x(0)), f.type), f.prop, gb, x(0))), hints=REGULAR)
    f.axiom("ap", eq(hb, ga))
    f.axiom("D", pi(y, of("S", x(0))))
    f.axiom("T", pi(y, of("S", x(0)), f.prop))
    f.axiom("t", pi(y, of("S", x(0)), of("T", x(1), x(0))))
    f.axiom("q", f.Pb)
    f.axiom("use", pi(y, pi(of("D", x(0)), f.Pb), f.Pa))
    d = of("D", f.const("ap"))
    last = of("use", f.const("ap"), fun(d, f.const("q")))
    heavier(f, "one", of("T", f.const("ap"), d), of("t", f.const("ap"), d))
    f.theorem("two", f.Pa, last)


@case
def bad_domain_alone(f):
    related(f)
    rz = lambda x: f.of(f.const("R", [0]), f.z, x)
    f.axiom("q", f.Pb)
    f.axiom("use", f.pi(f.y, f.pi(rz(f.var(0)), f.Pb), f.Pa))
    f.theorem("asked", f.Pa, f.of("use", f.const("ax"), f.fun(rz(f.const("ax")), f.const("q"))))


def eagerly(f):
    """Lean's `eagerReduce`, which computes with numbers in terms that have variables too while its type is compared."""
    w = f.name("w")
    f.lw = f.level(param=w)
    s, n = f.sort(f.lw), f.name("eagerReduce")
    f.put({"def": {"all": [n], "hints": "abbrev", "levelParams": [w], "name": n, "safety": "safe",
                   "type": f.pi(s, f.var(0), f.var(1)), "value": f.fun(s, f.var(0), f.var(0))}})
    f.eagerly = lambda p, x: f.of(f.const("eagerReduce", [0]), p, x)


@case
def bad_eager_pair(f):
    # `one` finds the two powers equal by their exponents. In `two` Lean computes both, though they have a variable.
    f.nat()
    eagerly(f)
    nat = f.const("Nat")
    f.definition("c", f.pi(nat, nat), f.fun(nat, f.number(HUGE)), hints=REGULAR)
    f.definition("d", f.pi(nat, nat), f.fun(nat, f.of("Nat.add", f.number(HUGE - 1), f.number(1))), hints=REGULAR)
    at = lambda g: f.of("N", f.huge(f.of(g, f.var(0))))
    f.axiom("n", f.pi(nat, at("c")))
    f.axiom("use", f.pi(nat, at("d"), f.Pb))
    two = f.pi(nat, f.Pb), f.fun(nat, f.of("use", f.var(0), f.eagerly(at("c"), f.of("n", f.var(0)))))
    heavier(f, "one", f.pi(nat, at("d")), f.const("n"))
    f.theorem("two", *two)


@case
def bad_eager_closed_pair(f):
    # The same with nothing that has a variable until somebody goes under a binder: `one` has done so.
    f.nat()
    eagerly(f)
    nat = f.const("Nat")
    f.definition("c", f.pi(nat, nat), f.fun(nat, f.number(HUGE)), hints=REGULAR)
    f.definition("d", f.pi(nat, nat), f.fun(nat, f.of("Nat.add", f.number(HUGE - 1), f.number(1))), hints=REGULAR)
    all_ = lambda g: f.pi(nat, f.of("N", f.huge(f.of(g, f.var(0)))))
    f.axiom("n", all_("c"))
    f.axiom("use", f.pi(all_("d"), f.Pb))
    two = f.of("use", f.eagerly(all_("c"), f.const("n")))
    heavier(f, "one", all_("d"), f.const("n"))
    f.theorem("two", f.Pb, two)


def equality(f):
    """`Eq` of Lean's prelude, with its recursor, which has rule K."""
    u, v = f.name("u"), f.name("u_1")
    lu, lv = f.level(param=u), f.level(param=v)
    su, x, of, pi, fun = f.sort(lu), f.var, f.of, f.pi, f.fun
    eq, refl = f.const("Eq", [lu]), f.const("Eq.refl", [lu])
    n, c = f.name("Eq"), f.name("Eq.refl")
    motive = pi(x(1), of(eq, x(2), x(1), x(0)), f.sort(lv))
    minor = of(x(0), x(1), of(refl, x(2), x(1)))
    f.put({"inductive": {
        "types": [{"all": [n], "ctors": [c], "hasEta": False, "hasLargeElim": True, "hasProjections": False, "isImpredicative": False,
                   "isK": True, "isRec": False, "isUnsafe": False, "levelParams": [u], "name": n, "numIndices": 1, "numNested": 0,
                   "numParams": 2, "type": pi(su, x(0), x(1), f.prop)}],
        "ctors": [{"cidx": 0, "induct": n, "isUnsafe": False, "levelParams": [u], "name": c, "numFields": 0, "numParams": 2,
                   "type": pi(su, x(0), of(eq, x(1), x(0), x(0)))}],
        "recs": [{"all": [n], "isUnsafe": False, "k": True, "levelParams": [v, u], "name": f.name("Eq.rec"), "numIndices": 1, "numMinors": 1,
                  "numMotives": 1, "numParams": 2, "rules": [{"ctor": c, "nfields": 0, "rhs": fun(su, x(0), motive, minor, x(0))}],
                  "type": pi(su, x(0), motive, minor, x(3), of(eq, x(4), x(3), x(0)), of(x(3), x(1), x(0)))}]}})


def by_rule_k(f, a, b):
    """5 by `Eq.rec` at `q x : a x = b x`, which computes if the two are equal. `a` and `b` make the sides, for a variable so many binders out."""
    nat, x, of = f.const("Nat"), f.var, f.of
    same = lambda *sides: of(f.const("Eq", [f.one]), nat, *sides)
    f.axiom("q", f.pi(nat, same(a(0), b(0))))
    return of(f.const("Eq.rec", [f.one, f.one]), nat, a(0), f.fun(nat, same(a(1), x(0)), nat), f.number(5), b(0), of("q", x(0)))


@case
def bad_eager_reduct(f):
    # With `eagerReduce` both sides of `q x` are computed, 10 and 10, and what stands on it is 5. Without, Lean compares what is multiplied, and
    # there meets the power.
    related(f)
    eagerly(f)
    equality(f)
    nat, x, of, pi, fun = f.const("Nat"), f.var, f.of, f.pi, f.fun
    f.definition("e", pi(nat, nat), fun(nat, f.number(2)), hints=REGULAR)
    f.definition("five", pi(pi(nat, nat), nat), fun(pi(nat, nat), f.number(5)), hints=REGULAR)
    a = lambda k: of("Nat.mul", of("e", x(k)), of("five", of("g", f.number(HUGE))))
    b = lambda k: of("Nat.mul", of("e", x(k)), of("five", of("h", of("Nat.add", f.number(HUGE - 1), f.number(1)))))
    v, five = by_rule_k(f, a, b), of("N", f.number(5))
    f.axiom("n", five)
    f.axiom("use", pi(nat, of("N", v), f.Pb))
    heavier(f, "one", pi(nat, f.Pb), fun(nat, of("use", x(0), f.eagerly(five, f.const("n")))))
    f.theorem("two", pi(nat, of("N", v)), fun(nat, f.const("n")))


@case
def bad_eager_hidden(f):
    # What stands on `q x` doesn't compute: 1 isn't 2. To find that with `eagerReduce`, Lean computes a power first. Without, it doesn't, and what is
    # kept of that says that there is nothing to compute. A power stands on either side of the 1, for K2 begins at the last argument.
    related(f)
    eagerly(f)
    equality(f)
    nat, x, of, pi, fun, lit = f.const("Nat"), f.var, f.of, f.pi, f.fun, f.number
    f.definition("c", pi(nat, nat), fun(nat, lit(HUGE)), hints=REGULAR)
    f.definition("d", pi(nat, nat), fun(nat, of("Nat.add", lit(HUGE - 1), lit(1))), hints=REGULAR)
    f.axiom("s", pi(nat, nat, nat, nat))
    a = lambda k: of("s", f.huge(of("c", x(k))), lit(1), f.huge(of("c", x(k))))
    b = lambda k: of("s", f.huge(of("d", x(k))), lit(2), f.huge(of("d", x(k))))
    v = by_rule_k(f, a, b)
    f.definition("v", pi(nat, nat), fun(nat, v), hints=REGULAR), f.definition("w", pi(nat, nat), fun(nat, v), hints=REGULAR)
    f.axiom("m", pi(nat, of("N", of("v", x(0))))), f.axiom("n", pi(nat, of("N", of("w", x(0)))))
    f.axiom("use", pi(nat, of("N", v), f.Pb))
    heavier(f, "one", pi(nat, of("N", v)), f.const("m"))
    f.theorem("two", pi(nat, f.Pb), fun(nat, of("use", x(0), f.eagerly(of("N", of("w", x(0))), of("n", x(0))))))


# K2 takes these, by a third type: a value has its own type, and not the one that it was wanted to have.


@left
def bad_by_argument(f):
    related(f)
    f.theorem("asked", f.w, f.of(f.fun(f.y, f.var(0)), f.const("ax")))


@left
def bad_by_let(f):
    related(f)
    f.theorem("asked", f.w, f.expr(letE={"name": f.name("x"), "type": f.y, "value": f.const("ax"), "body": f.var(0), "nondep": False}))


@left
def bad_by_variable(f):
    # A variable has the type that the left one gives it; in Lean, that of the right one.
    related(f)
    f.axiom("r", f.pi(f.x, f.r(f.var(0))))
    f.theorem("asked", f.pi(f.y, f.r(f.const("aw"))), f.const("r"))


@left
def bad_by_function(f):
    related(f)
    f.axiom("r", f.pi(f.x, f.r(f.var(0))))
    f.theorem("asked", f.pi(f.y, f.r(f.const("aw"))), f.fun(f.x, f.of("r", f.var(0))))


@left
def bad_by_proof(f):
    # Proofs among the arguments aren't compared, nor their types.
    related(f)
    f.axiom("S", f.pi(f.y, f.prop))
    f.by(f.of("S", f.const("ax")), f.of("S", f.const("az")))


@case
def bad_eager_closed_reduct(f):
    # `one` finds that `Eq.rec` at `e` computes, for the two functions are equal by the exponents. In `two` Lean finds that again, while
    # `eagerReduce` is compared, and computes both powers. What is kept of it is what it computes to, which doesn't say how.
    f.nat()
    equality(f)
    eagerly(f)
    nat, x, of, pi, fun, five = f.const("Nat"), f.var, f.of, f.pi, f.fun, f.of("N", f.number(5))
    f.definition("c", pi(nat, nat), fun(nat, f.number(HUGE)), hints=REGULAR)
    f.definition("d", pi(nat, nat), fun(nat, of("Nat.add", f.number(HUGE - 1), f.number(1))), hints=REGULAR)
    line, power = pi(nat, nat), lambda g: fun(nat, f.huge(of(g, x(0))))
    eq = lambda *sides: of(f.const("Eq", [f.one]), line, *sides)
    f.axiom("e", eq(power("c"), power("d")))
    rec = of(f.const("Eq.rec", [f.one, f.one]), line, power("c"), fun(line, eq(power("c"), x(0)), nat), f.number(5), power("d"), f.const("e"))
    f.axiom("n", five)
    f.axiom("use", pi(of("N", rec), f.Pb))
    two = of("use", f.eagerly(five, f.const("n")))
    heavier(f, "one", of("N", rec), f.const("n"))
    f.theorem("two", f.Pb, two)


@left
def bad_by_rule_k(f):
    # `T x` has the type `Prop` by `Eq.rec` at `q x`, so whether `P` is a proposition takes the two powers, under its binder. `one` finds that by the
    # exponents, and K2 keeps it. In `two` the proofs of `P` are compared under `eagerReduce`, and Lean computes the powers.
    f.nat()
    equality(f)
    eagerly(f)
    nat, x, of, pi, fun = f.const("Nat"), f.var, f.of, f.pi, f.fun
    f.definition("c", pi(nat, nat), fun(nat, f.number(HUGE)), hints=REGULAR)
    f.definition("d", pi(nat, nat), fun(nat, of("Nat.add", f.number(HUGE - 1), f.number(1))), hints=REGULAR)
    eq = lambda *sides: of(f.const("Eq", [f.one]), nat, *sides)
    power = lambda g, k: f.huge(of(g, x(k)))
    f.axiom("q", pi(nat, eq(power("c", 0), power("d", 0))))
    kind = of(f.const("Eq.rec", [f.level(succ=f.one), f.one]), nat, power("c", 0), fun(nat, eq(power("c", 1), x(0)), f.type), f.prop, power("d", 0),
              of("q", x(0)))
    f.axiom("T", pi(nat, kind))
    p = pi(nat, of("T", x(0)))
    f.axiom("S", pi(p, f.prop))
    f.axiom("p1", p), f.axiom("p2", p)
    f.axiom("s1", of("S", f.const("p1")))
    f.axiom("use", pi(of("S", f.const("p2")), f.Pb))
    two = of("use", f.eagerly(of("S", f.const("p1")), f.const("s1")))
    heavier(f, "one", of("S", f.const("p2")), f.const("s1"))
    f.theorem("two", f.Pb, two)


def by_a_comparison(f, value, type):
    """`value : type` by `Eq.rec` at `q x : 2 ^ c x = 2 ^ d x`, for the variable `x` of the binder next to it."""
    f.nat()
    equality(f)
    eagerly(f)
    nat, x, of, pi, fun = f.const("Nat"), f.var, f.of, f.pi, f.fun
    f.definition("c", pi(nat, nat), fun(nat, f.number(HUGE)), hints=REGULAR)
    f.definition("d", pi(nat, nat), fun(nat, of("Nat.add", f.number(HUGE - 1), f.number(1))), hints=REGULAR)
    eq = lambda *sides: of(f.const("Eq", [f.one]), nat, *sides)
    power = lambda g, k: f.huge(of(g, x(k)))
    f.axiom("q", pi(nat, eq(power("c", 0), power("d", 0))))
    two = f.level(succ=f.one)
    return of(f.const("Eq.rec", [two, f.one]), nat, power("c", 0), fun(nat, eq(power("c", 1), x(0)), type), value, power("d", 0), of("q", x(0)))


def use_eagerly(f, first, second):
    """`two` makes a proof of `S second` from one of `S first`, under `eagerReduce`."""
    f.axiom("use", f.pi(f.of("S", second), f.Pb))
    f.theorem("two", f.Pb, f.of("use", f.eagerly(f.of("S", first), f.const("s"))))


@left
def bad_by_rule_k_a_sort(f):
    # The same with what `P` itself is: `one` has it for a hypothesis, and K2 keeps its sort. `two` is about two proofs of it that nobody has met.
    kind = by_a_comparison(f, f.prop, f.type)
    nat, x, of, pi, fun = f.const("Nat"), f.var, f.of, f.pi, f.fun
    f.axiom("T", pi(nat, kind))
    p = pi(nat, of("T", x(0)))
    f.axiom("S", pi(p, f.prop))
    f.axiom("g", p), f.axiom("h", p)
    f.axiom("s", of("S", f.const("g"))), f.axiom("pb", f.Pb)
    heavier(f, "one", pi(p, f.Pb), fun(p, f.const("pb")))
    use_eagerly(f, f.const("g"), f.const("h"))


@left
def bad_by_rule_k_one_value(f):
    # The same with `K x`, which is `One` by the powers: a type with one value. So `(x : Nat) → K x` has one value too, and K2 keeps that.
    u, one = f.name("u"), f.const("One")
    su, x, of, pi, fun = f.sort(f.level(param=u)), f.var, f.of, f.pi, f.fun
    motive, minor = pi(one, su), of(x(0), f.const("One.mk"))
    f.block("One", [("mk", one, 0)], eta=True, recs=[{
        "all": [f.name("One")], "isUnsafe": False, "k": False, "levelParams": [u], "name": f.name("One.rec"), "numIndices": 0, "numMinors": 1,
        "numMotives": 1, "numParams": 0, "rules": [{"ctor": f.name("One.mk"), "nfields": 0, "rhs": fun(motive, minor, x(0))}],
        "type": pi(motive, minor, one, of(x(2), x(0)))}])
    t = pi(f.const("Nat"), by_a_comparison(f, one, f.type))
    f.axiom("S", pi(t, f.prop))
    f.axiom("g", t), f.axiom("h", t)
    f.axiom("s", of("S", f.const("g")))
    heavier(f, "one", of("S", f.const("h")), f.const("s"))
    use_eagerly(f, f.const("g"), f.const("h"))


@left
def bad_by_let_eagerly(f):
    # The argument of `use` is a variable, whose value begins with `eagerReduce`. Lean looks at the argument as it is written, and compares without.
    # There it computes both sides first, and meets the power. K2 has the value.
    joined(f)
    eagerly(f)
    nat, x, of, pi, fun = f.const("Nat"), f.var, f.of, f.pi, f.fun
    f.definition("two", pi(nat, nat), fun(nat, f.number(2)), hints=REGULAR)
    f.definition("five", pi(pi(nat, nat), nat), fun(pi(nat, nat), f.number(5)), hints=REGULAR)
    side = lambda g, k: of("N", of("Nat.mul", of("two", x(k)), of("five", g)))
    a, b = f.a_side, f.b_side
    f.axiom("n", pi(nat, side(of("g", a), 0)))
    f.axiom("use", pi(nat, side(of("h", b), 0), f.Pb))
    value = f.eagerly(side(of("g", a), 0), of("n", x(0)))
    body = f.expr(letE={"name": f.name("z"), "type": side(of("g", a), 0), "value": value, "body": of("use", x(1), x(0)), "nondep": False})
    f.theorem("asked", pi(nat, f.Pb), fun(nat, body))


def by_order(f):
    # Nothing in `G` can be unfolded. There Lean compares the first arguments first, and meets the power. K2 begins at the last, 1 and 2, and then
    # unfolds `f`, which is 5 whatever it gets.
    joined(f)
    nat, number = f.const("Nat"), f.number
    f.axiom("G", f.pi(f.pi(nat, nat), nat, nat))
    f.definition("f", f.pi(nat, nat), f.fun(nat, number(5)), hints=REGULAR)
    at = lambda g, k: f.of("N", f.of("f", f.of("G", g, number(k))))
    return at(f.of("g", number(HUGE)), 1), at(f.of("h", f.of("Nat.add", number(HUGE - 1), number(1))), 2)


@left
def bad_by_order(f):
    f.by(*by_order(f))


@left
def bad_by_order_in_a_block(f):
    # The same in the type of a constructor's field: inductive T : Type | mk (y : (fun _ : asked => A) n) : T
    given, asked = by_order(f)
    f.axiom("n", given)
    u, t, x, of, pi, fun = f.name("u"), f.const("T"), f.var, f.of, f.pi, f.fun
    field = f.app(fun(asked, f.A), f.const("n"))
    motive, minor = pi(t, f.sort(f.level(param=u))), pi(field, of(x(1), of("T.mk", x(0))))
    f.block("T", [("mk", pi(field, t), 1)], recs=[{
        "all": [f.name("T")], "isUnsafe": False, "k": False, "levelParams": [u], "name": f.name("T.rec"), "numIndices": 0, "numMinors": 1,
        "numMotives": 1, "numParams": 0, "rules": [{"ctor": f.name("T.mk"), "nfields": 1, "rhs": fun(motive, minor, field, of(x(1), x(0)))}],
        "type": pi(motive, minor, t, of(x(2), x(0)))}])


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


def structure(f, fields, by_the_rule):
    """`T` holds a number. Its constructor says that it has so many fields, and its recursor's rule the other number. A larger theorem, which is looked at
    before that block, has `T.rec` at a variable, where the constructor is made with its fields."""
    f.nat()
    nat, x, of, pi, fun, t = f.const("Nat"), f.var, f.of, f.pi, f.fun, f.const("T")
    u = f.name("u")
    motive, minor = pi(t, f.sort(f.level(param=u))), pi(nat, of(x(1), of("T.mk", x(0))))
    rule = {"ctor": f.name("T.mk"), "nfields": by_the_rule, "rhs": fun(motive, minor, nat, of(x(1), x(0)))}
    f.block("T", [("mk", pi(nat, t), fields)], eta=True, recs=[{
        "all": [f.name("T")], "isUnsafe": False, "k": False, "levelParams": [u], "name": f.name("T.rec"), "numIndices": 0, "numMinors": 1,
        "numMotives": 1, "numParams": 0, "rules": [rule], "type": pi(motive, minor, t, of(x(2), x(0)))}])
    seven = of(f.const("T.rec", [f.one]), fun(t, nat), fun(nat, f.number(7)), x(0))
    for _ in range(60):
        seven = of("Nat.add", f.number(0), seven)
    f.axiom("n", of("N", f.number(7)))
    f.theorem("asked", pi(t, of("N", seven)), fun(t, f.const("n")))


@case
def good_structure(f):
    structure(f, 1, 1)


@case
def bad_many_fields(f):
    structure(f, (1 << 29) - 1, (1 << 32) - 1)


@case
def bad_many_fields_by_the_rule(f):
    structure(f, 1, (1 << 32) - 1)


@case
def bad_short_recursor(f):
    # The recursor says that it has a motive and two minor premises, and its type has one binder. Whoever goes down four finds the upper half of the
    # literal where a term should be. The theorem is looked at before the block.
    f.nat()
    nat, x, of, pi, fun, t = f.const("Nat"), f.var, f.of, f.pi, f.fun, f.const("T")
    f.block("T", [("mk", t, 0)], recs=[{
        "all": [f.name("T")], "isUnsafe": False, "k": False, "levelParams": [f.name("u")], "name": f.name("T.rec"), "numIndices": 0, "numMinors": 2,
        "numMotives": 1, "numParams": 0, "rules": [{"ctor": f.name("T.mk"), "nfields": 0, "rhs": fun(nat, x(0))}],
        "type": pi(nat, of(fun(nat, nat), f.number(4000000000 << 32)))}])
    three = of(f.const("T.rec", [f.one]), f.number(3))
    for _ in range(60):
        three = of("Nat.add", f.number(0), three)
    f.axiom("n", of("N", f.number(7)))
    f.theorem("asked", of("N", three), f.const("n"))


def without_lift(f):
    """`Eq`, for which the kernel makes the recursor, and three of the quotient's four records."""
    u, prop, x, of, pi = f.name("u"), f.prop, f.var, f.of, f.pi
    lu = f.level(param=u)
    su, eq, quot, mk = f.sort(lu), f.const("Eq", [lu]), f.const("Quot", [lu]), f.const("Quot.mk", [lu])
    n, refl = f.name("Eq"), f.name("Eq.refl")
    f.put({"inductive": {
        "types": [{"all": [n], "ctors": [refl], "hasEta": False, "hasLargeElim": True, "hasProjections": False, "isImpredicative": False, "isK": True, "isRec": False,
                   "isUnsafe": False, "levelParams": [u], "name": n, "numIndices": 1, "numNested": 0, "numParams": 2, "type": pi(su, x(0), x(1), prop)}],
        "ctors": [{"cidx": 0, "induct": n, "isUnsafe": False, "levelParams": [u], "name": refl, "numFields": 0, "numParams": 2,
                   "type": pi(su, x(0), of(eq, x(1), x(0), x(0)))}],
        "recs": []}})
    related = pi(x(0), x(1), prop)
    for kind, name, type in (
        ("type", "Quot", pi(su, related, f.sort(f.level(max=[f.level(succ=0), lu])))),
        ("ctor", "Quot.mk", pi(su, related, x(1), of(quot, x(2), x(1)))),
        ("ind", "Quot.ind", pi(su, related, pi(of(quot, x(1), x(0)), prop), pi(x(2), of(x(1), of(mk, x(3), x(2), x(0)))), of(quot, x(3), x(2)), of(x(2), x(0))))):
        f.put({"quot": {"kind": kind, "levelParams": [u], "name": f.name(name), "type": type}})


@bare
@case
def good_partial_lift(f):
    # Lean's replay leaves partial definitions out, whatever they are called, and the kernel makes its own `Quot.lift`.
    without_lift(f)
    f.definition("Quot.lift", f.pi(f.prop, f.prop), f.fun(f.prop, f.var(0)), safety="partial", hints="opaque")


@bare
@case
def bad_own_lift(f):
    without_lift(f)
    f.definition("Quot.lift", f.pi(f.prop, f.prop), f.fun(f.prop, f.var(0)))


def main(out):
    for to, cases in ((out, CASES), (os.path.join(out, "left"), LEFT)):
        os.makedirs(to, exist_ok=True)
        for name in cases:
            f = Case(name in BARE)
            cases[name](f)
            with open(os.path.join(to, name + ".ndjson"), "w") as file:
                file.write("\n".join(f.lines) + "\n")
        print("%d cases in %s" % (len(cases), to))


if __name__ == "__main__":
    main(sys.argv[1])
