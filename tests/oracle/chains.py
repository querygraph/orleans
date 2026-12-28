#!/usr/bin/env python3
"""Writes cases about equalities that hold one by one, and through a third term.

    python3 -I tests/oracle/chains.py DIRECTORY [3.1]

Two proofs of one proposition are equal. Where a recursor computes at a proof that is written as a
constructor's application, and not at another, definitional equality isn't transitive: with

    A = L z,   B = L (I.mk p),   C = f p

where `L t` is a definition that is `I.rec (fun h => f h) t`, A is B by its argument, B is C by
computing, and A is found to be C by nobody. So a kernel that remembers classes of equal terms, takes the
type that a function was found to have for the function's own, or compares arguments where Lean
computes first, may accept what Lean refuses.

Lean 4.37 is like that (`indexed`, whose proposition isn't a structure). By Lean 4.38's rules no
such type eliminates into data: a proposition that does is empty, has eta (`pair`) or rule K (`like`),
and then its recursor computes at every proof, or at none. K2 rests on that. So of the files of format 3.2
Lean has to accept all but the `indexed` ones, which it refuses for the type itself.
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make
import proofs

OLD = ('{"meta":{"exporter":{"name":"lean4export","version":"3.1.0"},"format":{"version":"3.1.0"},'
       '"lean":{"githash":"8ace68f13a4e75a6379035dc8cb6366221ca8c1d","version":"4.37.0"}}}')
REGULAR = {"regular": 1}


class Case(proofs.Case):
    """What the cases are about."""

    old = False
    kind = ""

    def __init__(self):
        make.File.__init__(self, [OLD if self.old else proofs.make.META])
        self.known = {}
        self.one = self.level(succ=0)
        self.u = self.name("u")
        self.lu = self.level(param=self.u)
        self.prop, self.type = self.sort(0), self.sort(self.one)

    def inductive(self, name, ctor, type, ctor_type, fields, indices, eta, k, rec):
        n, c, r = self.name(name), self.name(ctor), self.name(name + ".rec")
        if self.old:
            its = {"isReflexive": False}
        else:
            its = {"hasEta": eta, "hasLargeElim": True, "hasProjections": eta, "isImpredicative": False, "isK": k}
        rule = {"ctor": c, "nfields": fields, "rhs": rec[1]}
        self.put({"inductive": {
            "types": [dict(its, all=[n], ctors=[c], isRec=False, isUnsafe=False, levelParams=[], name=n,
                           numIndices=indices, numNested=0, numParams=0, type=type)],
            "ctors": [{"cidx": 0, "induct": n, "isUnsafe": False, "levelParams": [], "name": c, "numFields": fields,
                       "numParams": 0, "type": ctor_type}],
            "recs": [{"all": [n], "isUnsafe": False, "k": k, "levelParams": [self.u], "name": r,
                      "numIndices": indices, "numMinors": 1, "numMotives": 1, "numParams": 0, "rules": [rule],
                      "type": rec[0]}]}})

    def setting(self, hints=REGULAR):
        """`A`, `B` and `C` of the text above, of the type `D`, and what they are about: the
        proposition `I`, or `I n` for an `n : N`, whose constructor `I.mk` takes a proof of `P` or nothing."""
        of, pi, fun, x = self.of, self.pi, self.fun, self.var
        self.axiom("P", self.prop), self.axiom("p", self.const("P"))
        self.axiom("D", self.type), self.axiom("N", self.type), self.axiom("n", self.const("N"))
        p, d, n, at = self.const("P"), self.const("D"), self.const("N"), self.const("n")
        self.axiom("f", pi(p, d))
        f = self.const("f")
        i, mk, rec = self.const("I"), self.const("I.mk"), self.const("I.rec", [self.one])
        su = self.sort(self.lu)
        if self.kind == "pair":
            # inductive I : Prop | mk (h : P) : I
            motive = pi(i, su)
            minor = pi(p, of(x(1), of(mk, x(0))))
            its = pi(motive, minor, i, of(x(2), x(0))), fun(motive, minor, p, of(x(1), x(0)))
            self.inductive("I", "I.mk", self.prop, pi(p, i), 1, 0, True, False, its)
            self.I, self.made = i, of(mk, self.const("p"))
            self.lift = of(rec, fun(i, d), fun(p, of(f, x(0))))
        elif self.kind == "like":
            # inductive I : N → Prop | mk : I n
            motive = pi(n, pi(of(i, x(0)), su))
            minor = of(x(0), at, mk)
            its = pi(motive, minor, n, of(i, x(0)), of(x(3), x(1), x(0))), fun(motive, minor, x(0))
            self.inductive("I", "I.mk", pi(n, self.prop), of(i, at), 0, 1, False, True, its)
            self.I, self.made = of(i, at), mk
            self.lift = of(rec, fun(n, of(i, x(0)), d), of(f, self.const("p")), at)
        else:
            # inductive I : N → Prop | mk (h : P) : I n
            motive = pi(n, pi(of(i, x(0)), su))
            minor = pi(p, of(x(1), at, of(mk, x(0))))
            its = pi(motive, minor, n, of(i, x(0)), of(x(3), x(1), x(0))), fun(motive, minor, p, of(x(1), x(0)))
            self.inductive("I", "I.mk", pi(n, self.prop), pi(p, of(i, at)), 1, 1, False, False, its)
            self.I, self.made = of(i, at), of(mk, self.const("p"))
            self.lift = of(rec, fun(n, of(i, x(0)), d), fun(p, of(f, x(0))), at)
        self.axiom("z", self.I)
        self.definition("L", pi(self.I, d), fun(self.I, of(self.lift, x(0))), hints=hints)
        self.z = self.const("z")
        self.A, self.B, self.C = of("L", self.z), of("L", self.made), of(f, self.const("p"))
        self.D = d
        self.axiom("Q", pi(d, self.prop))

    def ask(self, name, x, y):
        """Is a proof of `Q x` one of `Q y`?"""
        self.axiom("q" + name, self.of("Q", x))
        self.theorem("asked" + name, self.of("Q", y), self.const("q" + name))


CASES = {}


def case(f):
    CASES[f.__name__] = f


@case
def steps(f):
    f.setting()
    f.ask("1", f.A, f.B), f.ask("2", f.B, f.C)


@case
def alone(f):
    # By itself, with nothing found before.
    f.setting()
    f.ask("3", f.A, f.C)


@case
def chain(f):
    f.setting()
    f.ask("1", f.A, f.B), f.ask("2", f.B, f.C), f.ask("3", f.A, f.C)


@case
def chain_backwards(f):
    f.setting()
    f.ask("1", f.B, f.A), f.ask("2", f.C, f.B), f.ask("3", f.C, f.A)


def at_once(f, order):
    # The three questions in one declaration.
    f.setting()
    pairs = [(f.A, f.B), (f.B, f.C), (f.A, f.C)]
    f.axiom("E", f.prop)
    f.axiom("all", f.pi(*[f.of("Q", pairs[k][1]) for k in order], f.const("E")))
    for k in order:
        f.axiom("q%d" % k, f.of("Q", pairs[k][0]))
    f.theorem("asked", f.const("E"), f.of("all", *[f.const("q%d" % k) for k in order]))


@case
def steps_at_once(f):
    at_once(f, [0, 1])


@case
def at_once_all(f):
    at_once(f, [0, 1, 2])


def functions(f, order, ask=None):
    # One function, `fun (y : T A) => f p`, where one of the type `T X → D` is wanted, for each `X` in turn.
    f.setting()
    f.axiom("T", f.pi(f.D, f.type))
    f.axiom("E", f.prop)
    f.axiom("g", f.pi(f.D, f.pi(f.of("T", f.var(0)), f.D), f.const("E")))
    f.axiom("both", f.pi(f.const("E"), f.const("E"), f.const("E")))
    v = f.fun(f.of("T", f.A), f.C)
    parts = [f.of("g", {"A": f.A, "B": f.B, "C": f.C}[k], v) for k in order]
    f.theorem("asked", f.const("E"), f.of("both", *parts))


@case
def function(f):
    functions(f, "AB")


@case
def function_twice(f):
    functions(f, "BC")


@case
def function_other_first(f):
    functions(f, "CB")


@case
def function_applied(f):
    # The type that a function was found to have isn't what its argument is checked against. `v` is
    # `fun (y : T A) => f p`, first a function on `T B`, and then applied to one of `T C`.
    f.setting()
    f.axiom("T", f.pi(f.D, f.type))
    f.axiom("c", f.of("T", f.C))
    f.axiom("E", f.prop)
    f.axiom("g", f.pi(f.D, f.pi(f.of("T", f.var(0)), f.D), f.const("E")))
    f.axiom("k", f.pi(f.D, f.const("E")))
    f.axiom("both", f.pi(f.const("E"), f.const("E"), f.const("E")))
    v = f.fun(f.of("T", f.A), f.C)
    f.theorem("asked", f.const("E"), f.of("both", f.of("g", f.B, v), f.of("k", f.app(v, f.const("c")))))


def abbreviation(f, x, y):
    # Lean unfolds an abbreviation on both sides, without a look at the arguments.
    f.setting("abbrev")
    f.ask("1", getattr(f, x), getattr(f, y))


@case
def abbreviation_by_argument(f):
    abbreviation(f, "A", "B")


@case
def abbreviation_computes(f):
    abbreviation(f, "B", "C")


@case
def unfolded(f):
    f.setting()
    f.ask("1", f.of(f.lift, f.z), f.of(f.lift, f.made))


def holding(f, hints):
    # Two functions that differ in a proof that they hold, `fun (y : D) => L z` and the same with
    # `I.mk p`, at an axiom that is compared by its arguments.
    f.setting(hints)
    f.axiom("F", f.pi(f.pi(f.D, f.D), f.D))
    f.definition("K", f.pi(f.I, f.D), f.fun(f.I, f.of("F", f.fun(f.D, f.of("L", f.var(1))))), hints="abbrev")
    f.ask("1", f.of("K", f.z), f.of("K", f.made))


@case
def held(f):
    holding(f, REGULAR)


@case
def held_abbreviation(f):
    holding(f, "abbrev")


def variable(f, own, wanted, other):
    # `fun (y : pr own) => k y : (y : pr own) → H y` where a `(y : pr wanted) → H w` is wanted, with `w` a
    # proof of `pr other`. Which of the two types the variable has when `H y` meets `H w` says whether they are equal.
    f.setting()
    at = {"A": f.A, "B": f.B, "C": f.C}
    f.axiom("pr", f.pi(f.D, f.prop))
    f.axiom("w", f.of("pr", at[other]))
    f.axiom("H", f.pi(f.of("pr", f.B), f.type))
    f.axiom("E", f.prop)
    own_type, wanted_type = f.of("pr", at[own]), f.of("pr", at[wanted])
    f.axiom("k", f.pi(own_type, f.of("H", f.var(0))))
    f.axiom("g", f.pi(f.pi(wanted_type, f.of("H", f.const("w"))), f.const("E")))
    f.theorem("asked", f.const("E"), f.of("g", f.fun(own_type, f.of("k", f.var(0)))))


@case
def variable_own(f):
    variable(f, "A", "A", "B")


@case
def variable_wanted_a(f):
    variable(f, "B", "A", "C")


@case
def variable_wanted_b(f):
    variable(f, "A", "B", "C")


def one_way(f, late):
    # X = (y : pr A) → H y and Y = (y : pr B) → H w, with `w` a proof of `pr C`. The variable gets the type of the right
    # side. So X is found to be Y, for `y : pr B`, and Y isn't found to be X, for `y : pr A`. `right` asks the one, and
    # `wrong` then the other: at once, or ten definitions away.
    f.setting()
    f.axiom("pr", f.pi(f.D, f.prop))
    f.axiom("w", f.of("pr", f.C))
    f.axiom("H", f.pi(f.of("pr", f.B), f.type))
    f.axiom("T", f.pi(f.type, f.prop))
    x = f.of("T", f.pi(f.of("pr", f.A), f.of("H", f.var(0))))
    y = f.of("T", f.pi(f.of("pr", f.B), f.of("H", f.const("w"))))
    f.axiom("q1", x), f.axiom("q2", y)
    f.theorem("right", y, f.const("q1"))
    for k in range(10 if late else 0):
        f.definition("R%d" % k, f.prop, x, hints={"regular": k + 1})
        x = f.const("R%d" % k)
    f.theorem("wrong", x, f.const("q2"))


@case
def one_way_at_once(f):
    one_way(f, False)


@case
def one_way_late(f):
    one_way(f, True)


if __name__ == "__main__":
    where = sys.argv[1]
    Case.old = sys.argv[2:] == ["3.1"]
    n = 0
    for Case.kind in ("indexed", "pair", "like"):
        for name, write in CASES.items():
            f = Case()
            write(f)
            with open(os.path.join(where, "_".join(("chain", Case.kind, name)) + ".ndjson"), "w") as to:
                to.write("\n".join(f.lines) + "\n")
            n += 1
    print(n, "cases")
