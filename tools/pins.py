#!/usr/bin/env python3
"""The prints of the names that a kernel treats by themselves, worked out without Orleans: `orleans pins FILE` has to say the same.

    python3 -I tools/pins.py FILE...            the lines of tests/arena/pins.txt for these exports
    python3 -I tools/pins.py --table PINS_TXT   the lines of `PINS` (kernel/src/pins.rt) from such lines

A print stands for all that the meaning of a name rests on: its declaration, and every declaration that is reached from it through types and
through the values of definitions. A declaration is written as 32-bit words that don't depend on how the file numbers things.

First its objects, each once and after its parts, in four words: a tag, and three parts. A part is the number of an earlier object, from 1 on, or 0
for none, or a plain number. Of a term's parts the last comes first.

    1 previous w w            eight bytes of a text, the first the lowest of the first word, and zeros after the last
    2 prefix text length      a name that ends in a text
    3 prefix low high         a name that ends in a number
    4                         the level 0
    5 a                       a successor
    6 a b, 7 a b              max and imax
    8 name                    a level parameter
    9 first rest              a list, made from its last to its first
    16 index                  a variable
    17 level                  a sort
    18 name levels            a constant
    19 function argument      an application
    20 type body              a function
    21 type body              a function type
    22 type value body        a let
    23 name index of          a projection
    24 low high               a number below 2^64
    25 text length            a larger one, its digits
    26 text length            a string
    28 text length            a byte array

Then what it says of them: `64 + kind, name, flags, parameters` and `80, type, value, hint`; `81` with three numbers and `82` with names for a part of an
inductive block. `96, name` is a name without a declaration.

Left out are the names and kinds of binders, the hints of definitions, metadata, the proof of a theorem, for which any other does as well, the value of an
opaque constant, which no kernel unfolds, and the rules of a recursor, which Orleans makes itself.

The hash of a declaration is the first 128 bits of the SHA-256 of its words. The print of a name is the same of the hashes of all that it reaches: itself first, and then
always the newest of those that were reached and not gone through yet.
"""
import array, collections, hashlib, json, mmap, re, struct, sys

NATIVE = """Nat Nat.zero Nat.succ Nat.add Nat.sub Nat.mul Nat.pow Nat.gcd Nat.mod Nat.div Nat.beq Nat.ble Nat.land Nat.lor Nat.xor Nat.shiftLeft
Nat.shiftRight Bool Bool.true Bool.false String String.ofList String.mk Char Char.ofNat List List.nil List.cons ByteArray ByteArray.size
ByteArray.getAsNat! UInt8 UInt8.ofNat Array Array.mk eagerReduce outParam semiOutParam optParam autoParam""".split()
AXIOM, DEF, THM, OPAQUE, QUOT, INDUCT, CTOR, REC = range(1, 9)
KINDS = dict(axiom=AXIOM, thm=THM, opaque=OPAQUE, quot=QUOT) | {"def": DEF}
UNSAFE, PARTIAL = 1, 2
PARTS = dict(app=("fn", "arg"), lam=("type", "body"), forallE=("type", "body"), letE=("type", "value", "body"), proj=("struct",), mdata=("expr",))


class File:
    """An export. Of its terms only the places are kept, since a print needs few of them."""

    def __init__(self, path):
        self.names, self.levels, self.terms, self.decls, self.lean = [None], [None], array.array("Q"), {}, ""
        self.known = {}
        with open(path, "rb") as f:
            self.bytes = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
            at = 0
            for line in f:
                if b'"ie":' in line:
                    self.terms.append(at)
                elif line.strip():
                    self.record(json.loads(line), at)
                at += len(line)

    def record(self, r, at):
        if "in" in r:
            assert r["in"] == len(self.names)
            self.names.append((r["str"]["pre"], r["str"]["str"].encode()) if "str" in r else (r["num"]["pre"], r["num"]["i"]))
        elif "il" in r:
            assert r["il"] == len(self.levels)
            self.levels.append(r)
        elif "ie" in r:
            self.terms.append(at)
        elif "meta" in r:
            self.lean = r["meta"]["lean"]["version"]
        elif "inductive" in r:
            block = r["inductive"]
            for d in block["types"]:
                self.declare(INDUCT, d, [d["numParams"], d["numIndices"], d["numNested"]], [d["all"], d["ctors"]])
            for d in block["ctors"]:
                self.declare(CTOR, d, [d["cidx"], d["numParams"], d["numFields"]])
            for d in block["recs"]:
                self.declare(REC, d, [d["numParams"], d["numIndices"], d["numMotives"], d["numMinors"]])
        else:
            [(what, d)] = r.items()
            self.declare(KINDS[what], d)

    def declare(self, kind, d, numbers=(), lists=()):
        safety = d["safety"] if kind == DEF else "unsafe" if d.get("isUnsafe") else "safe"
        flags = dict(safe=0, unsafe=UNSAFE, partial=PARTIAL)[safety]
        self.decls[d["name"]] = (kind, flags, d, list(numbers), lists)

    def term(self, k):
        """What the term `k` is, and its record."""
        if k not in self.known:
            at = self.terms[k]
            end = self.bytes.find(b"\n", at)
            r = json.loads(self.bytes[at:end if end >= 0 else len(self.bytes)])
            assert r.pop("ie") == k
            [self.known[k]] = r.items()
        return self.known[k]

    def full_names(self):
        full = [""]
        for before, part in self.names[1:]:
            part = part.decode() if isinstance(part, bytes) else str(part)
            full.append(full[before] + "." + part if before else part)
        return full


class Text:
    """The words of one declaration."""

    def __init__(self, file):
        self.file, self.words, self.objects = file, [], {}
        self.names, self.levels, self.terms, self.reached = {0: 0}, {}, {}, {}

    def object(self, tag, a=0, b=0, c=0):
        words = (tag, a, b, c)
        if words not in self.objects:
            self.objects[words] = len(self.objects) + 1
            self.words += words
        return self.objects[words]

    def text(self, bytes):
        last = 0
        for k in range(0, len(bytes), 8):
            last = self.object(1, last, *struct.unpack("<II", bytes[k:k + 8].ljust(8, b"\0")))
        return last

    def name(self, n):
        if n not in self.names:
            def make(n):
                before, part = self.file.names[n]
                if isinstance(part, int):
                    return self.object(3, self.names[before], part & 0xffffffff, part >> 32)
                return self.object(2, self.names[before], self.text(part), len(part))
            self.number(n, self.names, lambda n: [self.file.names[n][0]], make)
        return self.names[n]

    def list(self, items, number):
        rest = 0
        for x in reversed(items):
            rest = self.object(9, number(x), rest)
        return rest

    def number(self, k, done, parts, make):
        """Gives `k` its number after all that it is made of, the last part first."""
        stack = [k]
        while stack:
            k = stack[-1]
            waits = [] if k in done else [p for p in parts(k) if p not in done]
            stack += waits
            if not waits:
                stack.pop()
                if k not in done:
                    done[k] = make(k)
        return done[k]

    def level(self, k):
        def what(k):
            r = self.file.levels[k]
            return "zero" if k == 0 else [x for x in r if x != "il"][0]

        def parts(k):
            r = self.file.levels[k]
            return dict(succ=lambda: [r["succ"]], max=lambda: r["max"], imax=lambda: r["imax"]).get(what(k), lambda: [])()

        def make(k):
            if what(k) == "param":
                return self.object(8, self.name(self.file.levels[k]["param"]))
            return self.object(dict(zero=4, succ=5, max=6, imax=7)[what(k)], *(self.levels[p] for p in parts(k)))
        return self.number(k, self.levels, parts, make)

    def term(self, k):
        def parts(k):
            what, r = self.file.term(k)
            return [r[p] for p in PARTS.get(what, ())]

        def make(k):
            what, r = self.file.term(k)
            of = [self.terms[p] for p in parts(k)]
            if what == "bvar":
                return self.object(16, r)
            if what == "sort":
                return self.object(17, self.level(r))
            if what == "const":
                self.reached[r["name"]] = True
                return self.object(18, self.name(r["name"]), self.list(r["us"], self.level))
            if what == "proj":
                self.reached[r["typeName"]] = True
                return self.object(23, self.name(r["typeName"]), r["idx"], *of)
            if what == "mdata":
                return of[0]
            if what in PARTS:
                return self.object(dict(app=19, lam=20, forallE=21, letE=22)[what], *of)
            if what == "natVal":
                n = int(r)
                if n < 1 << 64:
                    return self.object(24, n & 0xffffffff, n >> 32)
                r = str(n)
            bytes_of = r.encode() if isinstance(r, str) else bytes(r)
            return self.object(dict(natVal=25, strVal=26).get(what, 28), self.text(bytes_of), len(bytes_of))
        return self.number(k, self.terms, parts, make)

    def declaration(self, name):
        own = self.name(name)
        if name not in self.file.decls:
            return self.words + [96, own, 0, 0]
        kind, flags, d, numbers, lists = self.file.decls[name]
        end = [64 + kind, own, flags, self.list(d["levelParams"], self.name)]
        end += [80, self.term(d["type"]), self.term(d["value"]) if kind == DEF else 0]
        end += [["type", "ctor", "lift", "ind"].index(d["kind"]) if kind == QUOT else 0]
        if kind == INDUCT:
            end += [81] + numbers + [82] + [self.list(names, self.name) for names in lists] + [0]
            self.reached.update((n, True) for names in lists for n in names)
        elif kind == CTOR:
            end += [81] + numbers + [82, self.name(d["induct"]), 0, 0]
            self.reached[d["induct"]] = True
        elif kind == REC:
            end += [81] + numbers[:3] + [82, numbers[3], 0, 0]
        return self.words + end


def half(words):
    return list(struct.unpack(">4I", hashlib.sha256(struct.pack(f">{len(words)}I", *words)).digest()[:16]))


def prints(file):
    """The place, the print and the name of each native name that the file declares."""
    ids = {name: n for n, name in enumerate(file.full_names()) if n in file.decls}
    said = {}
    for place, native in enumerate(NATIVE):
        if native not in ids:
            continue
        work, seen, words = [ids[native]], {ids[native]}, []
        while work:
            n = work.pop()
            if n not in said:
                text = Text(file)
                said[n] = half(text.declaration(n)), list(text.reached)
            words += said[n][0]
            for m in said[n][1]:
                if m not in seen:
                    seen.add(m)
                    work.append(m)
        a, b, c, d = half(words)
        yield place, a << 32 | b, c << 32 | d, native


def table(path):
    """One line for each print, with the Leans that have it."""
    leans, names = collections.defaultdict(set), {}
    for line in open(path):
        place, a, b, name, lean = re.fullmatch(r"\s*(\d+), (\d+), (\d+), // (\S+), Lean (\S+)\n", line).groups()
        leans[int(place), int(a), int(b)].add(lean)
        names[int(place)] = name
    print(f"const PINS: [u64; {3 * len(leans)}] = [")
    for place, a, b in sorted(leans):
        print(f"    {place}, {a}, {b}, // {names[place]}: Lean {', '.join(sorted(leans[place, a, b]))}")
    print("];")


def main():
    sys.set_int_max_str_digits(0)
    if sys.argv[1] == "--table":
        return table(sys.argv[2])
    for path in sys.argv[1:]:
        file = File(path)
        for place, a, b, name in prints(file):
            print(f"    {place}, {a}, {b}, // {name}, Lean {file.lean}")


if __name__ == "__main__":
    main()
