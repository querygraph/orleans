#!/usr/bin/env python3
"""Copies a file without some of its recursors, which the kernel then has to make by itself.

    python3 -I tests/oracle/recursors.py DIRECTORY FILE...

Lean 4.38's replay compares a recursor that the file has with the kernel's, and doesn't miss one that
the file lacks. For each FILE of format 3.2 this writes up to three copies: `all`, no inductive record has
a recursor; `nested`, those for nested types are gone (`T.rec_1` and so on); `own`, the types' own are gone.
A recursor that anything else in the file names stays. Lean has to say of a copy what it says of the file, and
Orleans what Lean says.
"""
import json, os, re, sys


def names_in(record, terms, seen, out):
    """The constants named in a record's terms, but for its recursors' own."""
    stack = []
    for key, value in record.items():
        if key in ("type", "value"):
            stack.append(value)
    while stack:
        at = stack.pop()
        if at in seen:
            continue
        seen.add(at)
        for kind, t in terms[at].items():
            if kind == "const":
                out.add(t["name"])
            elif kind in ("app",):
                stack += [t["fn"], t["arg"]]
            elif kind in ("lam", "forallE"):
                stack += [t["type"], t["body"]]
            elif kind == "letE":
                stack += [t["type"], t["value"], t["body"]]
            elif kind == "proj":
                stack.append(t["struct"])
            elif kind == "mdata":
                stack.append(t["expr"])


def main(directory, files):
    os.makedirs(directory, exist_ok=True)
    count = 0
    for path in files:
        lines = open(path, encoding="utf-8", errors="surrogateescape").read().split("\n")
        names, terms, records = {0: ""}, {}, []
        for i, line in enumerate(lines):
            if not line.strip():
                continue
            r = json.loads(line)
            if "in" in r:
                k = "str" if "str" in r else "num"
                names[r["in"]] = (names[r[k]["pre"]] + "." if r[k]["pre"] else "") + str(r[k].get("str", r[k].get("i")))
            elif "ie" in r:
                terms[r["ie"]] = {k: v for k, v in r.items() if k != "ie"}
            elif "il" not in r and "meta" not in r:
                records.append((i, r))
        used, seen = set(), set()
        for _, r in records:
            for kind, body in r.items():
                if kind == "inductive":
                    for t in body["types"] + body["ctors"]:
                        names_in(t, terms, seen, used)
                elif isinstance(body, dict):
                    names_in(body, terms, seen, used)
                elif isinstance(body, list):
                    for t in body:
                        names_in(t, terms, seen, used)
        stem = os.path.splitext(os.path.basename(path))[0]
        for which in ("all", "nested", "own"):
            out, dropped = list(lines), 0
            for i, r in records:
                if "inductive" not in r:
                    continue
                keep = []
                for rec in r["inductive"]["recs"]:
                    last = names[rec["name"]].rsplit(".", 1)[-1]
                    of_nested = re.fullmatch(r"rec_[0-9]+", last) is not None
                    if rec["name"] in used or which == "nested" and not of_nested or which == "own" and of_nested:
                        keep.append(rec)
                    else:
                        dropped += 1
                if len(keep) != len(r["inductive"]["recs"]):
                    r = {"inductive": dict(r["inductive"], recs=keep)}
                    out[i] = json.dumps(r, separators=(",", ":"), ensure_ascii=False)
            if dropped and (which != "own" or any("rec_1" in n for n in names.values())):
                with open(os.path.join(directory, "%s_%s.ndjson" % (stem, which)), "w", encoding="utf-8",
                          errors="surrogateescape") as f:
                    f.write("\n".join(out))
                count += 1
    print(count, "files")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2:])
