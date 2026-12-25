#!/usr/bin/env python3
"""Write damaged copies of the start of an export, for `tools/bench.sh fuzz`.

usage: tools/mutate.py EXPORT.ndjson OUT_DIR [COUNT]

A reader must end each of them by reading it or by declining it, never by a crash: plain Rattle
has no bounds checks, so a crash here is a missing check there.
"""
import os
import random
import sys

source, out = sys.argv[1], sys.argv[2]
count = int(sys.argv[3]) if len(sys.argv) > 3 else 400
random.seed(7)
os.makedirs(out, exist_ok=True)
with open(source, "rb") as file:
    head = file.read(400_000)
    head = head[: head.rindex(b"\n") + 1]
    file.seek(os.path.getsize(source) // 3)
    file.readline()
    middle = file.read(300_000)
lines = head.split(b"\n")
declarations = [line for line in middle.split(b"\n")[:-1] if line[:6] in (b'{"def"', b'{"thm"', b'{"indu', b'{"opaq')][:40]


def write(name, data):
    with open(os.path.join(out, name + ".ndjson"), "wb") as file:
        file.write(data)


write("ok", head)
write("no-final-newline", head[:-1])
write("empty", b"")
write("only-newlines", b"\n\n\n")
write("brace", b"{")
write("quote", b'{"')
write("open-escape", lines[0] + b'\n{"in":1,"str":{"pre":0,"str":"a\\')
write("huge-id", lines[0] + b'\n{"in":99999999999999999999999,"str":{"pre":0,"str":"a"}}\n')
alphabet = b'{}[]",:0123456789\\\n abcdefnrtu'
for k in range(count):
    data = bytearray(head)
    mode = k % 4
    if mode == 3 and len(declarations) >= 5:
        # Declarations from elsewhere, whose ids name the wrong things here.
        at = data.rindex(b"\n", 0, random.randrange(1000, len(data))) + 1
        data[at:at] = b"\n".join(random.sample(declarations, 5)) + b"\n"
    for _ in range(random.choice([1, 1, 2, 5, 30])):
        i = random.randrange(min(len(data), 20000) if mode == 0 else len(data))
        edit = random.randrange(4)
        if edit == 0:
            data[i] = random.choice(alphabet)
        elif edit == 1:
            del data[i : i + random.randrange(1, 40)]
        elif edit == 2:
            data[i:i] = bytes(random.choice(alphabet) for _ in range(random.randrange(1, 8)))
        else:
            j = random.randrange(len(data))
            data[i : i + random.randrange(1, 60)] = data[j : j + random.randrange(1, 60)]
    if k % 7 == 0:
        data = data[: random.randrange(len(data))]
    write(f"m{k:03d}", data)
