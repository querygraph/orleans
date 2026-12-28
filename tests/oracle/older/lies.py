#!/usr/bin/env python3
"""Writes bad_recursive_eta_unsaid, bad_field_of_some_said_large and good_older_elsewhere_unsaid from the files without the lie (make.sh)."""
import json, os, sys

FOLDER = sys.argv[1]


def lie(name, new, change):
    with open(os.path.join(FOLDER, name + ".ndjson")) as file:
        records = [json.loads(line) for line in file]
    ids = {}
    for record in records:
        if "str" in record and "in" in record:
            ids[(record["str"]["pre"], record["str"]["str"])] = record["in"]
    older = ids[(0, "Older")]
    changed = [change(record, ids, older) for record in records if "inductive" in record]
    assert changed.count(True) == 1, (name, changed)
    with open(os.path.join(FOLDER, new + ".ndjson"), "w") as file:
        for record in records:
            file.write(json.dumps(record, separators=(",", ":"), ensure_ascii=False) + "\n")


def not_recursive(record, ids, older):
    for type in record["inductive"]["types"]:
        if type["name"] == ids[(older, "R")]:
            type["isRec"] = False
            return True


def into_every_universe(record, ids, older):
    for type in record["inductive"]["types"]:
        if type["name"] == ids[(older, "Some")]:
            record["inductive"]["recs"][0]["levelParams"] = [ids[(0, "u")]]
            return True


def elsewhere(record, ids, older, moved=[]):
    # The recursor of `And` in the record of the type that comes next. Lean goes by its name.
    if moved:
        record["inductive"]["recs"] += [moved.pop()]
        return True
    if record["inductive"]["types"][0]["name"] == ids[(0, "And")]:
        moved.append(record["inductive"]["recs"].pop())


lie("bad_recursive_eta", "bad_recursive_eta_unsaid", not_recursive)
lie("bad_field_of_some", "bad_field_of_some_said_large", into_every_universe)
lie("good_older", "good_older_elsewhere_unsaid", elsewhere)
