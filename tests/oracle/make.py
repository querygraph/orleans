#!/usr/bin/env python3
"""Writes the small exports of tests/oracle, each a question for Lean's own checker.

    python3 -I tests/oracle/make.py LEAN.ndjson

LEAN.ndjson is the export of Lean 4.37.0's `Lean`, whose first lines give the real `List` and
`Nat` blocks. The cases are those of ASTRA-REVIEW1.md; tools/oracle.sh asks Lean about them.
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
META = ('{"meta":{"exporter":{"name":"lean4export","version":"3.1.0"},"format":{"version":"3.1.0"},'
        '"lean":{"githash":"8ace68f13a4e75a6379035dc8cb6366221ca8c1d","version":"4.37.0"}}}')


class File:
    """Lines of an export, with the next id of each kind. `after` continues a prefix."""

    def __init__(self, after=None):
        self.lines = [META] if after is None else list(after)
        self.names = {}
        self.n = self.l = self.e = 0
        for line in self.lines[1:]:
            record = json.loads(line)
            if "in" in record:
                self.n = record["in"]
                if "str" in record:
                    self.names[(record["str"]["pre"], record["str"]["str"])] = record["in"]
            elif "il" in record:
                self.l = record["il"]
            elif "ie" in record:
                self.e = record["ie"] + 1

    def put(self, record):
        self.lines.append(json.dumps(record, separators=(",", ":"), sort_keys=True))

    def name(self, text):
        pre = 0
        for part in text.split("."):
            if (pre, part) not in self.names:
                self.n += 1
                self.put({"in": self.n, "str": {"pre": pre, "str": part}})
                self.names[(pre, part)] = self.n
            pre = self.names[(pre, part)]
        return pre

    def level(self, **what):
        self.l += 1
        self.put(dict(il=self.l, **what))
        return self.l

    def expr(self, **what):
        self.put(dict(ie=self.e, **what))
        self.e += 1
        return self.e - 1

    def sort(self, level):
        return self.expr(sort=level)

    def const(self, name, us=()):
        return self.expr(const={"name": self.name(name), "us": list(us)})

    def app(self, fn, arg):
        return self.expr(app={"fn": fn, "arg": arg})

    def binder(self, kind, name, type, body):
        return self.expr(**{kind: {"binderInfo": "default", "name": self.name(name), "type": type, "body": body}})

    def axiom(self, name, type, params=()):
        self.put({"axiom": {"isUnsafe": False, "levelParams": list(params), "name": self.name(name), "type": type}})

    def definition(self, name, type, value, safety="safe", hints="abbrev"):
        n = self.name(name)
        self.put({"def": {"all": [n], "hints": hints, "levelParams": [], "name": n, "safety": safety,
                          "type": type, "value": value}})

    def theorem(self, name, type, value):
        n = self.name(name)
        self.put({"thm": {"all": [n], "levelParams": [], "name": n, "type": type, "value": value}})

    def write(self, case):
        with open(os.path.join(HERE, case + ".ndjson"), "w") as out:
            out.write("\n".join(self.lines) + "\n")


def level_identity():
    # X.{a,b} : Sort (imax b (a+1)). Levels 2 and 6 are two objects for b.
    for us in (2, 6):
        for type in (0, 1):
            f = File()
            a, b = f.name("a"), f.name("b")
            f.name("X"), f.name("T")
            la, lb = f.level(param=a), f.level(param=b)
            la1 = f.level(succ=la)
            f.level(imax=[lb, la1]), f.level(max=[lb, la1]), f.level(param=b)
            f.sort(4), f.sort(5)
            x = f.const("X", [1, us])
            f.axiom("X", 0, [a, b])
            n = f.name("T")
            f.put({"def": {"all": [n], "hints": "abbrev", "levelParams": [a, b], "name": n, "safety": "safe",
                           "type": type, "value": x}})
            f.write(f"level-identity-us{us}-type{type}")


def level_sharing():
    # The same question inside a definition and inside a theorem, whose type and value Lean
    # shares before it checks them (environment.cpp, add_theorem): does sharing change which
    # object a level is? q : (α : Sort (max b (a+1))) → Q α, applied to X.{a, b or its twin}.
    for kind in ("def", "thm"):
        for us in (2, 6):
            f = File()
            a, b = f.name("a"), f.name("b")
            la, lb = f.level(param=a), f.level(param=b)
            la1 = f.level(succ=la)
            f.level(imax=[lb, la1]), f.level(max=[lb, la1]), f.level(param=b)
            x_type, domain, prop = f.sort(4), f.sort(5), f.sort(0)
            f.axiom("X", x_type, [a, b])
            f.axiom("Q", f.binder("forallE", "α", domain, prop), [a, b])
            q_of = f.app(f.const("Q", [1, 2]), f.expr(bvar=0))
            f.axiom("q", f.binder("forallE", "α", domain, q_of), [a, b])
            x = f.const("X", [1, us])
            type = f.app(f.const("Q", [1, 2]), x)
            value = f.app(f.const("q", [1, 2]), x)
            n = f.name("T")
            if kind == "def":
                f.put({"def": {"all": [n], "hints": "opaque", "levelParams": [a, b], "name": n, "safety": "safe",
                               "type": type, "value": value}})
            else:
                f.put({"thm": {"all": [n], "levelParams": [a, b], "name": n, "type": type, "value": value}})
            f.write(f"level-sharing-{kind}-us{us}")


def order():
    # axiom x : A, written before axiom A : Prop; without A; with A : A.
    for case, last in (("order-later", "prop"), ("order-missing", None), ("order-self", "self")):
        f = File()
        prop = f.sort(0)
        a = f.const("A")
        f.axiom("x", a)
        if last:
            f.axiom("A", prop if last == "prop" else a)
        f.write(case)


def safety():
    # def x : Prop := Prop is ill-typed; replay skips it when it is partial.
    for safety in ("partial", "safe"):
        f = File()
        prop = f.sort(0)
        f.definition("x", prop, prop, safety=safety, hints="opaque")
        f.write("safety-" + safety)


def unused_name():
    # def z : Type := let v : Type := Prop; Prop, and the same with a name that doesn't exist.
    for case, name in (("let-name-good", None), ("let-name-99", 99)):
        f = File()
        one = f.level(succ=0)
        prop, type = f.sort(0), f.sort(one)
        v = f.name("v")
        body = f.expr(letE={"name": name or v, "type": type, "value": prop, "body": prop, "nondep": False})
        f.definition("z", type, body)
        f.write(case)


def num_indices(lean):
    # The first inductive block of Lean's export, with only List.numIndices changed from 0 to 12.
    lines = []
    with open(lean) as source:
        for line in source:
            lines.append(line.rstrip("\n"))
            if line.startswith('{"inductive"'):
                break
    f = File(lines)
    f.write("list-block")
    block = json.loads(lines[-1])
    assert block["inductive"]["types"][0]["numIndices"] == 0
    block["inductive"]["types"][0]["numIndices"] = 12
    f.lines[-1] = json.dumps(block, separators=(",", ":"), sort_keys=True)
    f.write("list-block-indices-12")


def nat_add(lean):
    # After the real Nat block: def Nat.add x y := x; axiom P : Nat -> Prop; axiom p : P k;
    # theorem test : P (Nat.add 1 2) := p. Lean computes Nat.add natively whatever it is.
    # The first 142 lines end with the real Nat block.
    lines = []
    with open(lean) as source:
        for line in source:
            lines.append(line.rstrip("\n"))
            if len(lines) == 142:
                break
    assert lines[-1].startswith('{"inductive"') and '"name":20,' in lines[-1]
    for case, k in (("nat-add-redefined-p1", "1"), ("nat-add-redefined-p3", "3")):
        f = File(lines)
        nat = f.const("Nat")
        prop = f.sort(0)
        inner = f.binder("forallE", "y", nat, nat)
        add_type = f.binder("forallE", "x", nat, inner)
        var = f.expr(bvar=1)
        add_value = f.binder("lam", "x", nat, f.binder("lam", "y", nat, var))
        f.definition("Nat.add", add_type, add_value)
        f.axiom("P", f.binder("forallE", "n", nat, prop))
        p = f.const("P")
        f.axiom("p", f.app(p, f.expr(natVal=k)))
        add = f.const("Nat.add")
        sum = f.app(f.app(add, f.expr(natVal="1")), f.expr(natVal="2"))
        f.theorem("test", f.app(p, sum), f.const("p"))
        f.write(case)


if __name__ == "__main__":
    level_identity()
    level_sharing()
    order()
    safety()
    unused_name()
    if len(sys.argv) > 1:
        num_indices(sys.argv[1])
        nat_add(sys.argv[1])
