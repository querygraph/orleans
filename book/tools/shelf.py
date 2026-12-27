#!/usr/bin/env python3
"""Account for every observation of the private recheck in chapter 14."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "sources"


def digest(record):
    # Compare the complete objects independently of key order or indentation.
    data = json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(data.encode()).hexdigest()


def releases(history):
    return {(name, r["version"]) for name, rows in history["packages"].items() for r in rows}


def restore(before, run):
    """The older rows lack identities. Every newly identified question gets a new row."""
    expected = {tuple(pair) for pair in run["selected"]}
    if len(expected) != len(run["selected"]) or len(expected) != 30:
        raise ValueError("selection changed")
    answer = deepcopy(before)
    for group in run["groups"]:
        for item in group["observations"]:
            row = item["check"]
            key = item["name"], row["version"]
            if key not in expected:
                raise ValueError(f"extra or repeated {key}")
            expected.remove(key)
            if not (group["started"] <= row["first"] == row["last"] <= group["ended"] and row["runs"] == 1):
                raise ValueError(f"check outside its interval for {key}")
            if row["prover"]["name"] != "Rattle" or row.get("inputs", {}).get("scope") != "library":
                raise ValueError(f"unexpected proof scope for {key}")
            answer["packages"].setdefault(key[0], []).append(row)
    if expected:
        raise ValueError(f"missing {sorted(expected)}")
    if digest(answer) != run["after_canonical_sha256"]:
        raise ValueError("the complete resulting history differs")
    return answer


def replay(rows, doc):
    def check_match(old, new):
        old_in, new_in = old["inputs"], new["inputs"]
        if {k: v for k, v in old_in.items() if k != "inputs_sha256"} != {
                k: v for k, v in new_in.items() if k != "inputs_sha256"}:
            raise ValueError("changed source, tool, recipe, scope or target")
        if old_in["inputs_sha256"] == new_in["inputs_sha256"]:
            raise ValueError("dependency change went unnoticed")

    if (doc["format"] != "rat-replay-1" or (doc["name"], doc["version"]) != ("s3_requests", "0.1.0")
            or doc["started"] > doc["ended"] or len(doc["packages"]) != 3):
        raise ValueError("unexpected replay")
    packages = {p["name"]: p for p in doc["packages"]}
    root = packages.pop(doc["name"])
    if root["version"] != doc["version"] or any(
            p["cached"] or not p["proved"] or p["result"] != "proved" for p in doc["packages"]):
        raise ValueError("unexpected result of admission replay")
    chosen = {k: p["version"] for k, p in packages.items()}
    if chosen != doc["admission"]["with"] or chosen != {"aws_sigv4": "0.1.0", "curl_config": "0.1.0"}:
        raise ValueError("different dependency selection at admission")
    new, = (r["check"] for r in rows if (r["name"], r["check"]["version"]) == ("s3_requests", "0.1.0"))
    if not (new["result"] == "proved" and new["last"] < doc["started"]
            and doc["rattle"] == doc["admission"]["rattle"] == new["prover"]["version"]
            and new["with"] == dict(chosen, aws_sigv4="0.1.1")):
        raise ValueError("different results or order for the two experiments")
    check_match(root, new)
    return root["inputs"]["inputs_sha256"], new["inputs"]["inputs_sha256"]


def check():
    raw = (DATA / "history-before.json").read_bytes()
    before = json.loads(raw)
    run = json.loads((DATA / "shelf.json").read_bytes())
    proof = json.loads((DATA / "proofs.json").read_bytes())
    start = proof["snapshot"]
    if hashlib.sha256(raw).hexdigest() != start["history_sha256"] or run["serial"] != start["serial"]:
        raise ValueError("the wrong history")
    tests = []
    for action in ("omit", "repeat", "move the time", "lose the Blood observation"):
        old, attempt = deepcopy(before), deepcopy(run)
        part = attempt["groups"][0]
        rows = part["observations"]
        if action == "omit":
            rows.pop()
        elif action == "repeat":
            rows.append(rows[0])
        elif action == "move the time":
            rows[0]["check"]["last"] = part["ended"] + 1
        else:
            old["counts"].pop("brattle_ferry")
        try:
            restore(old, attempt)
        except ValueError:
            tests.append(action)
        else:
            raise ValueError(f"should have noticed {action}")
    if (len(run["groups"]) != 3 or any(len(g["observations"]) != 10 for g in run["groups"])
            or any(a["ended"] > b["started"] for a, b in zip(run["groups"], run["groups"][1:]))):
        raise ValueError("expected three consecutive groups of ten")
    result = restore(before, run)
    seen = releases(before)
    if any("inputs" in row for seq in before["packages"].values() for row in seq):
        raise ValueError("older record has inputs")
    for group, want in zip(run["groups"], [28, 30, 30], strict=True):
        seen.update((r["name"], r["check"]["version"]) for r in group["observations"])
        if len(seen) != want:
            raise ValueError("unexpected number of distinct releases")
    if seen != set(map(tuple, run["selected"])):
        raise ValueError("selected different releases")
    observations = [r for g in run["groups"] for r in g["observations"]]
    earlier = sum(map(len, before["packages"].values()))
    later = sum(map(len, result["packages"].values()))
    if (earlier, len(releases(before)), later, len(releases(result))) != (27, 27, 57, 30):
        raise ValueError("different history")
    nat, = [r["check"] for r in observations if r["name"] == "orleans_nat"]
    expected = proof["experiments"][0]["extracted"]["library"]
    if nat["version"] != "0.1.0" or nat["inputs"]["inputs_sha256"] != expected["inputs_sha256"]:
        raise ValueError("the Nat library question changed")
    print(f"Shelf    •  {later} rows for {len(releases(result))} releases. {len(tests)} damaged records detected.")
    record = json.loads((DATA / "replay.json").read_bytes())
    changed = deepcopy(record)
    changed["admission"]["with"]["aws_sigv4"] = "0.1.1"
    try:
        replay(observations, changed)
    except ValueError:
        pass
    else:
        raise ValueError("missed a switch at admission")
    older, newer = replay(observations, record)
    print(f"Replay   •  {older[:12]} and {newer[:12]} for one release under two selections")
    return observations


if __name__ == "__main__":
    from collections import Counter
    rows = check()
    print("Recorded outcomes", dict(Counter(r["check"]["result"] for r in rows)))
    print("No service was contacted. No proof was rerun.")
