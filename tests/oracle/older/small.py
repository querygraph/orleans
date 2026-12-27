#!/usr/bin/env python3
"""Writes the files of format 3.1 for which the export of Lean's own `String` would be too long (make.sh).

    python3 -I small.py LISTS.ndjson QUOTIENT.ndjson DIRECTORY

They go on from exports of `Older.lists`, one of them with the quotient. In Lean 4.37 a text's literal is `String.ofList` of a list
of `Char.ofNat`, whatever these names stand for, so a file may have small ones of its own.
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import chains
import make


class Case(chains.Case):
    old = True

    def __init__(self, base):
        with open(base) as file:
            make.File.__init__(self, file.read().splitlines())
        self.known = {}
        self.one = self.level(succ=0)
        self.u = self.name("u")
        self.lu = self.level(param=self.u)
        self.prop, self.type = self.sort(0), self.sort(self.one)
        nat, x = self.const("Nat"), self.var
        # What a kernel brings in by itself has to be among what `String.ofList` and `Char.ofNat` need, or there is no
        # short plan (`replay::plan`): so a character is a `Bool`.
        self.definition("Char", self.type, self.const("Bool"))
        self.char = self.const("Char")
        self.axiom("Char.ofNat", self.pi(nat, self.char))
        self.chars = self.of(self.const("List", [0]), self.char)
        # Only here: with a term for a type that comes later, a file isn't in its own order.
        string = self.const("String")
        motive = self.pi(string, self.sort(self.lu))
        minor = self.pi(self.chars, self.of(x(1), self.of("String.ofList", x(0))))
        its = (self.pi(motive, minor, string, self.of(x(2), x(0))),
               self.fun(motive, minor, self.chars, self.of(x(1), x(0))))
        self.inductive("String", "String.ofList", self.type, self.pi(self.chars, string), 1, 0, True, False, its)
        self.axiom("L", self.pi(self.chars, self.prop))
        self.axiom("S", self.pi(string, self.prop))

    def list(self, codes):
        out = self.of(self.const("List.nil", [0]), self.char)
        for code in reversed(codes):
            out = self.of(self.const("List.cons", [0]), self.char, self.of("Char.ofNat", self.expr(natVal=str(code))), out)
        return out

    def same(self, name, about, given, asked):
        """Is a proof about the one term a proof about the other?"""
        self.axiom("given_" + name, self.of(about, given))
        self.theorem(name, self.of(about, asked), self.const("given_" + name))

    def data(self, text):
        return self.expr(proj={"typeName": self.name("String"), "idx": 0, "struct": self.expr(strVal=text)})

    def lifted(self):
        """`Quot.lift g h (Quot.mk r a) = g a`, which names `Quot.lift` and not `Quot`. Lean 4.37 replays it before the
        quotient or after it, by the hash of its name; this one before it."""
        x, bool = self.var, self.const("Bool")
        same = lambda a, b: self.of(self.const("Eq", [self.one]), bool, a, b)
        r, g = self.pi(bool, bool, self.prop), self.pi(bool, bool)
        # Under `r` and `g`, then two values that `r` relates.
        h = self.pi(bool, bool, self.of(x(3), x(1), x(0)), same(self.of(x(3), x(2)), self.of(x(3), x(1))))
        made = self.of(self.const("Quot.mk", [self.one]), bool, x(3), x(0))
        lift = self.of(self.const("Quot.lift", [self.one, self.one]), bool, x(3), bool, x(2), x(1), made)
        value = self.of(x(2), x(0))
        self.theorem("lifted", self.pi(r, g, h, bool, same(lift, value)),
                     self.fun(r, g, h, bool, self.of(self.const("Eq.refl", [self.one]), bool, value)))

    def slow(self):
        """True, and found by 16 computations of 40,000 steps each: more than K2 has for a declaration."""
        nat, says = self.const("Nat"), []
        self.axiom("N", self.pi(nat, self.prop)), self.axiom("E", self.prop)
        self.axiom("every", self.pi(nat, self.of("N", self.var(0))))
        rec = self.const("Nat.rec", [self.one])
        number = lambda n: self.expr(natVal=str(n))
        for n in range(16):
            says.append(self.of("N", self.of(rec, self.fun(nat, nat), number(n), self.fun(nat, nat, self.var(0)), number(40000))))
        self.axiom("all", self.pi(*says, self.const("E")))
        self.theorem("slow", self.const("E"), self.of("all", *[self.of("every", number(n)) for n in range(16)]))


def main(lists, quotient, out):
    wide = "\u00e9\u20ac\U0001f600"
    f = Case(lists)
    f.same("field", "L", f.list([97, 98]), f.data("ab"))
    f.same("field_of_none", "L", f.list([]), f.data(""))
    f.same("wide", "L", f.list([233, 8364, 128512]), f.data(wide))
    f.same("whole", "S", f.of("String.ofList", f.list([97, 98])), f.expr(strVal="ab"))
    read = f.of(f.const("String.rec", [f.one]), f.fun(f.const("String"), f.chars), f.fun(f.chars, f.var(0)))
    f.same("read", "L", f.list([97, 98]), f.of(read, f.expr(strVal="ab")))
    cases = {"good_text": f}
    f = cases["bad_text"] = Case(lists)
    f.same("field", "L", f.list([97, 99]), f.data("ab"))
    f = cases["bad_text_longer"] = Case(lists)
    f.same("field", "L", f.list([97, 98, 0]), f.data("ab"))
    f = cases["bad_text_wide"] = Case(lists)
    f.same("wide", "L", f.list([0xf0, 0x9f, 0x98, 0x80]), f.data("\U0001f600"))
    f = cases["bad_text_whole"] = Case(lists)
    f.same("whole", "S", f.of("String.ofList", f.list([98, 97])), f.expr(strVal="ab"))
    f = cases["lifted"] = Case(quotient)
    f.lifted()
    f = cases["lifted_beside_slow"] = Case(quotient)
    f.lifted(), f.slow()
    for name, f in cases.items():
        with open(os.path.join(out, name + ".ndjson"), "w") as file:
            file.write("\n".join(f.lines) + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
