#!/usr/bin/env python3
"""Writes cases about terms that read variables far out, each a question for Lean's own checker.

    python3 -I tests/oracle/deep.py DIRECTORY

A term that reads a variable past the 32 of a mask has a set of its own, and one past the 128 of
that has none (`term/src/deep.rt`). Each case takes a proof of a proposition about terms under so
many binders to under some more, where every variable has another number, and a kernel that finds
values again by the variables that were read has to find the right ones. `good_` files ask for the
same proposition, all shapes of terms in one file; in a `bad_` one a variable is another.
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from proofs import Case

BINDERS = (31, 32, 33, 40, 63, 64, 65, 100, 127, 128, 129, 160)


def setup(f):
    f.axiom("C", f.pi(f.A, f.A, f.A, f.A))
    f.axiom("F", f.pi(f.pi(f.A, f.A), f.A))
    f.definition("E", f.pi(f.A, f.A, f.A), f.fun(f.A, f.A, f.of("C", f.var(1), f.var(0), f.var(1))))
    for n in (12, 13, 17, 18):
        f.axiom("D%d" % n, f.pi(*[f.A] * (n + 1), f.A))


# Each gives a term over the variables that `x` names: `x(i)` is the `i`th of the file's choice, and
# `x(i, k)` is that one under `k` binders more.
def function(f, x):
    return f.of("F", f.fun(f.A, f.of("C", x(0, 1), x(1, 1), f.var(0))))


def nested(f, x):
    inner = f.of("F", f.fun(f.A, f.of("C", x(0, 2), f.var(1), f.var(0))))
    return f.of("F", f.fun(f.A, f.of("C", inner, x(1, 1), f.var(0))))


def unfolded(f, x):
    return f.of("C", f.of("E", x(0), x(1)), f.of("E", x(1), x(2)), x(3))


def reduced(f, x):
    return f.app(f.fun(f.A, f.of("C", x(0, 1), f.var(0), x(2, 1))), x(1))


def returned(f, x):
    # The function that this gives holds a variable and an argument.
    given = f.app(f.fun(f.A, f.A, f.of("C", f.var(1), x(0, 2), f.var(0))), x(1))
    return f.of("F", given)


def many(n):
    def shape(f, x):
        return f.of("F", f.fun(f.A, f.of("D%d" % n, *[x(i, 1) for i in range(n)], f.var(0))))
    shape.__name__ = "many%d" % n
    return shape


SHAPES = [function, nested, unfolded, reduced, returned, many(12), many(13), many(17), many(18)]


def places(n, how):
    """Which variables a shape reads, the outermost binder's being 0."""
    if how == "ends":
        # The outermost and the innermost in turn.
        return [i // 2 if i % 2 == 0 else n - 1 - i // 2 for i in range(18)]
    if how == "outer":
        return list(range(18))
    return [i * (n - 1) // 17 for i in range(18)]


def ask(f, name, n, more, shape, here, there):
    def term(depth, which):
        return shape(f, lambda i, k=0: f.var(depth - 1 - which[i] + k))
    f.axiom("q" + name, f.pi(*[f.A] * n, f.of("Q", term(n, here))))
    proof = f.of("q" + name, *[f.var(n + more - 1 - i) for i in range(n)])
    f.theorem("asked" + name, f.pi(*[f.A] * (n + more), f.of("Q", term(n + more, there))), f.fun(*[f.A] * (n + more), proof))


if __name__ == "__main__":
    where = sys.argv[1]
    count = 0

    def write(f, name):
        global count
        with open(os.path.join(where, name + ".ndjson"), "w") as to:
            to.write("\n".join(f.lines) + "\n")
        count += 1

    for n in BINDERS:
        f = Case()
        setup(f)
        for shape in SHAPES:
            for how in ("ends", "outer", "even"):
                for more in (1, 7, 40):
                    which = places(n, how)
                    ask(f, "_%s_%s_%d" % (shape.__name__, how, more), n, more, shape, which, which)
        write(f, "good_deep_%d" % n)
        for k, shape in enumerate(SHAPES):
            # One variable is its neighbour, or two of them have changed places.
            how = ("ends", "outer", "even")[(k + n) % 3]
            here = places(n, how)
            other, swapped = list(here), list(here)
            other[0] = here[0] + 1 if here[0] + 1 != here[1] else here[0] + 2
            swapped[0], swapped[1] = here[1], here[0]
            for kind, there in (("other", other), ("swapped", swapped)):
                f = Case()
                setup(f)
                ask(f, "", n, (1, 7, 40)[(k + n) // 3 % 3], shape, here, there)
                write(f, "bad_deep_%d_%s_%s" % (n, shape.__name__, kind))
    print(count, "cases")
