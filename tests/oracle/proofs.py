#!/usr/bin/env python3
"""Writes cases about arguments that are proofs, each a question for Lean's own checker.

    python3 -I tests/oracle/proofs.py DIRECTORY

K2 compares two applications of one constant without a look at the arguments that the constant's
type says are proofs (`k2.rt`, `proofs_of`). Each case is a proposition about one application and
its proof used for another. `good_` ones differ only in proofs of one proposition; `bad_` ones
differ in something else that such a rule could take for a proof.
"""
import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make

make.META = ('{"meta":{"exporter":{"name":"lean4export","version":"3.2.0"},"format":{"version":"3.2.0"},'
             '"lean":{"githash":"f0762daa887268d43a6198ba4c4eed7f8e3ad59b","version":"4.38.0-rc2"}}}')


class Case(make.File):
    """Ids are given in order, and a term that is there already isn't written again."""

    def __init__(self):
        super().__init__()
        self.known = {}
        self.zero = 0
        self.one = self.level(succ=0)
        self.prop = self.sort(0)
        self.type = self.sort(self.one)
        self.axiom("A", self.type)
        self.A = self.const("A")
        for x in "ab":
            self.axiom(x, self.A)
        self.a, self.b = self.const("a"), self.const("b")
        self.axiom("P", self.pi(self.A, self.prop))
        self.axiom("T", self.pi(self.A, self.type))
        self.axiom("Q", self.pi(self.A, self.prop))
        # Two proofs that a has P, and one that b has; two things that a has, and one that b has.
        for n, x in (("h1", self.a), ("h2", self.a), ("k", self.b)):
            self.axiom(n, self.of("P", x))
        for n, x in (("t1", self.a), ("t2", self.a), ("s", self.b)):
            self.axiom(n, self.of("T", x))
        self.h1, self.h2, self.k, self.t1, self.t2, self.s = map(self.const, ("h1", "h2", "k", "t1", "t2", "s"))

    def expr(self, **what):
        key = json.dumps(what, sort_keys=True)
        if key not in self.known:
            self.known[key] = super().expr(**what)
        return self.known[key]

    def var(self, k):
        return self.expr(bvar=k)

    def pi(self, *types):
        """The function type over all but the last; each sees those before it as variables."""
        out = types[-1]
        for t in reversed(types[:-1]):
            out = self.binder("forallE", "x", t, out)
        return out

    def fun(self, *types):
        out = types[-1]
        for t in reversed(types[:-1]):
            out = self.binder("lam", "x", t, out)
        return out

    def of(self, f, *xs):
        f = self.const(f) if isinstance(f, str) else f
        for x in xs:
            f = self.app(f, x)
        return f

    def ask(self, first, second):
        """Is a proof of Q at the first one of it at the second?"""
        self.axiom("q", self.of("Q", first))
        self.theorem("asked", self.of("Q", second), self.const("q"))


CASES = {}


def case(f):
    CASES[f.__name__] = f


@case
def good_proof(f):
    f.axiom("C", f.pi(f.A, f.of("P", f.var(0)), f.A))
    f.ask(f.of("C", f.a, f.h1), f.of("C", f.a, f.h2))


@case
def bad_proof_other_value(f):
    f.axiom("C", f.pi(f.A, f.of("P", f.var(0)), f.A))
    f.ask(f.of("C", f.a, f.h1), f.of("C", f.b, f.k))


@case
def bad_data(f):
    f.axiom("C", f.pi(f.A, f.of("T", f.var(0)), f.A))
    f.ask(f.of("C", f.a, f.t1), f.of("C", f.a, f.t2))


@case
def good_predicate(f):
    f.axiom("C", f.pi(f.pi(f.A, f.prop), f.A, f.of(f.var(1), f.var(0)), f.A))
    f.ask(f.of("C", f.const("P"), f.a, f.h1), f.of("C", f.const("P"), f.a, f.h2))


@case
def bad_family(f):
    f.axiom("C", f.pi(f.pi(f.A, f.type), f.A, f.of(f.var(1), f.var(0)), f.A))
    f.ask(f.of("C", f.const("T"), f.a, f.t1), f.of("C", f.const("T"), f.a, f.t2))


@case
def good_proposition_variable(f):
    f.axiom("C", f.pi(f.prop, f.var(0), f.A))
    f.ask(f.of("C", f.of("P", f.a), f.h1), f.of("C", f.of("P", f.a), f.h2))


@case
def bad_type_variable(f):
    f.axiom("C", f.pi(f.type, f.var(0), f.A))
    f.ask(f.of("C", f.of("T", f.a), f.t1), f.of("C", f.of("T", f.a), f.t2))


@case
def good_all(f):
    p = f.pi(f.A, f.of("P", f.var(0)))
    f.axiom("C", f.pi(p, f.A))
    f.axiom("u", p), f.axiom("v", p)
    f.ask(f.of("C", f.const("u")), f.of("C", f.const("v")))


@case
def bad_function(f):
    p = f.pi(f.A, f.of("T", f.var(0)))
    f.axiom("C", f.pi(p, f.A))
    f.axiom("u", p), f.axiom("v", p)
    f.ask(f.of("C", f.const("u")), f.of("C", f.const("v")))


@case
def bad_partial_predicate(f):
    # `R a` is a predicate, and no proposition: an argument is one, and not a proof.
    f.axiom("C", f.pi(f.pi(f.A, f.pi(f.A, f.prop)), f.A))
    f.axiom("u", f.pi(f.A, f.pi(f.A, f.prop))), f.axiom("v", f.pi(f.A, f.pi(f.A, f.prop)))
    f.ask(f.of("C", f.const("u")), f.of("C", f.const("v")))


@case
def good_chain(f):
    # The second proof is of a proposition about the first.
    f.axiom("R", f.pi(f.A, f.of("P", f.var(0)), f.prop))
    f.axiom("C", f.pi(f.A, f.of("P", f.var(0)), f.of("R", f.var(1), f.var(0)), f.A))
    f.axiom("r1", f.of("R", f.a, f.h1)), f.axiom("r2", f.of("R", f.a, f.h2))
    f.ask(f.of("C", f.a, f.h1, f.const("r1")), f.of("C", f.a, f.h2, f.const("r2")))


@case
def bad_data_on_proof(f):
    # The last argument is data whose type names a proof.
    f.axiom("R", f.pi(f.A, f.of("P", f.var(0)), f.type))
    f.axiom("C", f.pi(f.A, f.of("P", f.var(0)), f.of("R", f.var(1), f.var(0)), f.A))
    f.axiom("r1", f.of("R", f.a, f.h1)), f.axiom("r2", f.of("R", f.a, f.h2))
    f.ask(f.of("C", f.a, f.h1, f.const("r1")), f.of("C", f.a, f.h2, f.const("r2")))


def out(f, order):
    """`O.{u, v} : Sort u → Sort v → Sort v`, which gives its second argument back."""
    u, v = f.name("u"), f.name("v")
    lu, lv = f.level(param=u), f.level(param=v)
    su, sv = f.sort(lu), f.sort(lv)
    n = f.name("O")
    f.put({"def": {"all": [n], "hints": "abbrev", "levelParams": [u, v] if order else [v, u], "name": n,
                   "safety": "safe", "type": f.pi(su, f.pi(sv, sv)), "value": f.fun(su, f.fun(sv, f.var(0)))}})


def wrapped(f, order, data):
    out(f, order)
    # The first argument of O is of the other kind than the second.
    first, second = ("P", "T") if data else ("T", "P")
    us = [0, f.one] if data else [f.one, 0]
    if not order:
        us.reverse()
    o = f.of(f.const("O", us), f.of(first, f.var(0)), f.of(second, f.var(0)))
    f.axiom("C", f.pi(f.A, o, f.A))
    x, y = (f.t1, f.t2) if data else (f.h1, f.h2)
    f.ask(f.of("C", f.a, x), f.of("C", f.a, y))


@case
def good_level_zero(f):
    wrapped(f, True, False)


@case
def bad_level_one(f):
    wrapped(f, True, True)


@case
def good_level_zero_first(f):
    wrapped(f, False, False)


@case
def bad_level_one_first(f):
    wrapped(f, False, True)


def many(f, proof_at, data_at, n):
    """A constant of `n` arguments that are of A, but for a proof and a datum about the first."""
    types = []
    for i in range(n):
        first = f.var(i - 1) if i else None
        types.append(f.of("P", first) if i == proof_at else f.of("T", first) if i == data_at else f.A)
    f.axiom("C", f.pi(*types, f.A))
    def args(h, t):
        return [h if i == proof_at else t if i == data_at else f.a for i in range(n)]
    return args


@case
def good_proof_after_31(f):
    args = many(f, 33, 34, 36)
    f.ask(f.of("C", *args(f.h1, f.t1)), f.of("C", *args(f.h2, f.t1)))


@case
def bad_data_after_31(f):
    args = many(f, 1, 33, 36)
    f.ask(f.of("C", *args(f.h1, f.t1)), f.of("C", *args(f.h2, f.t2)))


@case
def bad_data_at_31(f):
    args = many(f, 30, 31, 32)
    f.ask(f.of("C", *args(f.h1, f.t1)), f.of("C", *args(f.h2, f.t2)))


@case
def bad_data_at_32(f):
    # The proof is at 1, and a bit is not to come round again.
    args = many(f, 1, 32, 34)
    f.ask(f.of("C", *args(f.h1, f.t1)), f.of("C", *args(f.h2, f.t2)))


@case
def good_result_is_function(f):
    # An argument past the type's own binders is the function's that the application gives.
    f.axiom("C", f.pi(f.A, f.of("P", f.var(0)), f.pi(f.A, f.A)))
    f.ask(f.of("C", f.a, f.h1, f.b), f.of("C", f.a, f.h2, f.b))


@case
def bad_past_the_type(f):
    # The type is a definition: its binders aren't there to be seen.
    p = f.pi(f.A, f.of("T", f.var(0)), f.A)
    f.definition("D", f.type, p)
    f.axiom("C", f.const("D"))
    f.ask(f.of("C", f.a, f.t1), f.of("C", f.a, f.t2))


@case
def good_past_the_type(f):
    p = f.pi(f.A, f.of("P", f.var(0)), f.A)
    f.definition("D", f.type, p)
    f.axiom("C", f.const("D"))
    f.ask(f.of("C", f.a, f.h1), f.of("C", f.a, f.h2))


@case
def good_unfolds(f):
    # The definition's arguments differ in a proof and in one that its value doesn't read.
    t = f.pi(f.A, f.of("P", f.var(0)), f.pi(f.A, f.A))
    f.definition("C", t, f.fun(f.A, f.of("P", f.var(0)), f.fun(f.A, f.var(2))))
    f.ask(f.of("C", f.a, f.h1, f.a), f.of("C", f.a, f.h2, f.b))


@case
def bad_unfolds(f):
    t = f.pi(f.A, f.of("P", f.var(0)), f.pi(f.A, f.A))
    f.definition("C", t, f.fun(f.A, f.of("P", f.var(0)), f.fun(f.A, f.var(0))))
    f.ask(f.of("C", f.a, f.h1, f.a), f.of("C", f.a, f.h2, f.b))


if __name__ == "__main__":
    where = sys.argv[1]
    for name, write in CASES.items():
        f = Case()
        write(f)
        bad = name.startswith("bad_")
        name = ("bad_" if bad else "good_") + "irrelevant_" + name.split("_", 1)[1]
        with open(os.path.join(where, name + ".ndjson"), "w") as to:
            to.write("\n".join(f.lines) + "\n")
    print(len(CASES), "cases")
