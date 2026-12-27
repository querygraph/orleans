#!/usr/bin/env python3
"""Recompute the book's tables on any host. No compiler, network or registry."""
import csv
import json
import re
import statistics
import sys
from copy import deepcopy
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assemble
import count_export
import history
import lifts
import make_pair
import scope
import vox

BOOK = assemble.ROOT
DATA = BOOK / "sources"


def require(test, message):
    if not test:
        raise ValueError(message)


def tsv(name):
    with (DATA / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def read(name):
    return (DATA / name).read_text(encoding="utf-8")


def chapter(i):
    path, = (BOOK / "chapters").glob(f"{i:02}-*.md")
    return path.read_text(encoding="utf-8")


def expect_failure(test, *args):
    try:
        test(*args)
    except ValueError:
        return
    raise AssertionError(f"negative control for {test.__name__} passed")


def quantity(text, units):
    value, unit = text.split()
    require(unit in units and Decimal(value) > 0, f"unknown quantity {text}")
    return Decimal(value) * units[unit]


def board(rows):
    require(len(rows) == len({r["checker"] for r in rows}) == 38, "Arena roster")
    for r in rows:
        for group, n in [("bad", 234), ("good", 268), ("either", 12)]:
            fields = [int(value) for key, value in r.items() if key.startswith(group + "_")]
            require(min(fields) >= 0 and sum(fields) == n, f"{r['checker']} {group}")
        require(r["mathlib"] in {"accepted", "other"}, "Mathlib verdict")
        if r["mathlib"] == "other":
            require(r["wall"] == r["instructions"] == "—", "unearned place")
    finish = [r for r in rows if r["mathlib"] == "accepted"]
    require(len(finish) == 32 and sum(r["language"] == "Rust" for r in finish) == 13, "finishers")
    errors = {r["checker"] for r in finish if int(r["bad_wrong"]) or int(r["good_wrong"])}
    require(errors == {"slean", "rpylean", "hyperlean"}, "wrong-answer column")
    wall = sorted(finish, key=lambda r: quantity(r["wall"], {"s": 1, "min": 60}))
    work = sorted(finish, key=lambda r: quantity(r["instructions"], {"G": 1, "T": 1000}))
    require([(r["checker"], r["wall"]) for r in wall[:5]] == [
        ("pluplu", "8.30 s"), ("orleans", "8.35 s"), ("aitp", "8.50 s"),
        ("lojok", "10.6 s"), ("slean", "10.8 s")], "first five wall times")
    require(wall[17] == work[0] and work[0]["checker"] == "lean-meat" and
            work[7] == wall[0] and work[5] == wall[1], "rank changes in the figure")
    ours = wall[1]
    require([ours[k] for k in ("instructions", "threads", "good_right", "bad_right",
                               "good_other", "bad_other", "either_decided")] ==
            ["165.1 G", "8", "267", "233", "1", "1", "10"], "Orleans row")
    for i, name in enumerate(["PluPlu", "Orleans", "AITP", "lojok", "slean"]):
        r = wall[i]
        row = f"| {name} | {r['language']} | {r['wall']} | {r['instructions'].split()[0]} |"
        require(row in chapter(1), row)


def census(meta):
    c = meta["counts"]
    eligible = c["thm"] + c["def"] + c["opaque"]
    singles = eligible + c["quot"] + c["axiom"]
    require(c["blocks"] == singles + c["inductive"] == 820355, "blocks")
    require(c["declarations"] == singles + c["types"] + c["ctors"] + c["recs"] == 838926, "declarations")
    require(eligible == 812102 + 703 and f"{eligible:,}" in chapter(5), "K2 denominator")
    require(meta["meta"]["lean"]["version"] == "4.38.0-rc1" and meta["bytes"] == 6744548877,
            "Mathlib identity")


def medians(data):
    require(len(data) == 26 and all(r["verdict"] == "accept" for r in data), "Ordeal runs")
    excluded = [r["build"] for r in data if r["overlap_with_build"] != "no"]
    require(excluded == ["fresh", "one"], "overlap")
    for key, label, n in [("fresh", "Control", 3), ("packed", "Spare word", 2),
                          ("both", "Spare word and scheduling", 3)]:
        values = [r["elapsed_s"] for r in data if r["workers"] == "8"
                  and r["overlap_with_build"] == "no" and r["build"] == key]
        require(len(values) == n, key)
        mid = statistics.median(map(Decimal, values))
        row = f"| {label} | {', '.join(values)} | {mid:.2f} |"
        require(row in chapter(6), row)


def pair():
    a, b = [(BOOK / "lab" / f"{p}.ndjson").read_bytes() for p in ("a", "b")]
    require(a == make_pair.render(True).encode() and b == make_pair.render(False).encode(), "pair")
    require(len(a) == len(b) and [(chr(x), chr(y)) for x, y in zip(a, b) if x != y] == [("7", "8")],
            "single change")
    for data, target in [(a, 7), (b, 8)]:
        lines = [json.loads(line) for line in data.splitlines()]
        require(len(lines) == 25 and lines[-1]["thm"]["type"] == target and
                lines[-1]["thm"]["value"] == 9, "one theorem")
    require(count_export.census(BOOK / "lab/a.ndjson")["counts"]["declarations"] == 6, "small input")


def programs(transcript):
    hashes = history.parse(transcript)
    trials = [line.split() for line in read("programs.sha256").splitlines()]
    require([path for _, path in trials] == ["bin/basepg", "bin/nattrimpg", "bin/natwordpg"],
            "program list")
    require({h for h, _ in trials} == {hashes["6957560"]}, "three equal programs")


def proofs(doc):
    s = doc["snapshot"]
    require(s["serial"] == 34 and s["eligible"] == 30 and
            s["eligible"] - s["rows_in_history"] == s["awaiting_first_recheck"] == 3, "snapshot")
    stamp = datetime.fromisoformat
    require(stamp(s["admitted"]) - stamp(s["most_recent_recheck_on_shelf"]) == timedelta(minutes=33),
            "admission gap")
    trials = doc["experiments"]
    require([(t["label"], t["version"]) for t in trials] == [
        ("original", "0.1.0"), ("length", "0.1.1"), ("digits", "0.1.1")], "candidates")
    archives, questions, tools = set(), set(), set()
    for trial, label in zip(trials, ["0.1.0", "First", "Second"]):
        name = trial["label"]
        archive = trial["archive_sha256"]
        require(archive[:12] in chapter(13) and re.fullmatch("[0-9a-f]{64}", archive), "archive")
        archives.add(archive)
        for loc, edition in [("workspace", "project"), ("extracted", "archive")]:
            results = trial[loc]
            row = f"| {label} {edition} |"
            for key, scope in [("library", "library"), ("including_tests", "with-tests")]:
                if key == "including_tests" and name == "original" and loc == "extracted":
                    require(key not in results and "runtime" not in results, "absent observation")
                    row += " — |"
                    continue
                q = results[key]
                h = q["inputs_sha256"]
                tools.add((q["recipe_sha256"], q["prover_sha256"], q["target"]))
                require(re.fullmatch("[0-9a-f]{64}", h) and q["scope"] == scope and q["cached"] is False,
                        "proof identity")
                questions.add(h)
                fail = name == "original" and key == "including_tests"
                require(q["result"] == ("failed" if fail else "proved"), "proof result")
                if fail:
                    require(q["open"] == "divmod_slow-q2-requires", "open obligation")
                row += f" `{h[:12]}`" + (" open |" if fail else " |")
            require(row in chapter(17), row)
            if "runtime" in results:
                require(results["runtime"] == ["passed"] * (3 if name == "digits" else 2), "tests")
        expected = trial["extracted"]["library"]["inputs_sha256"]
        runs = trial["private_rechecks"]
        times = [stamp(run["at"]) for run in runs]
        require(len(times) == (1 if name == "original" else 2) and times == sorted(set(times)), "runs")
        require(all(run["result"] == "proved" and run["inputs_sha256"] == expected for run in runs),
                "archive recheck")
        row_times = [t.strftime("%H:%M:%S") for t in times]
        if len(times) == 1:
            row_times.append("—")
        title = {"original": "Published 0.1.0", "length": "First draft, length", "digits": "Second draft, digits"}
        row = f"| {title[name]} | {' | '.join(row_times)} |"
        require(row in chapter(14), row)
    require(len(archives) == 3 and len(questions) == 11 and len(tools) == 1, "distinct proof inputs")


def ocaml(text):
    version, *split = re.split(r"^(original|empty|preserve) exit (\d+)\n", text, flags=re.M)
    require(version.strip() == "vox 0.8.0" and tuple(split[::3]) == vox.TRIALS, "Vox trials")
    for trial, status, output in zip(split[::3], split[1::3], split[2::3]):
        require(vox.validate(trial, int(status), output), f"Vox {trial}")


def main():
    assemble.assemble()
    rows = tsv("arena-20261227.tsv")
    expect_failure(board, rows[:-1] + [rows[0]])
    board(rows)
    counts = json.loads(read("mathlib.json"))
    changed = deepcopy(counts)
    changed["counts"]["types"] -= 1
    expect_failure(census, changed)
    census(counts)
    print("Mathlib  •  38 entries, 32 finishers, second by elapsed time, sixth by instructions")
    checks = tsv("lifts.tsv")
    require(len(checks) == 12, "names")
    for (name, _, _), row in zip(lifts.cases(), checks, strict=True):
        expect = "accept" if name in lifts.ACCEPTED else "unknown"
        require(row["name"] == name and row["as_exported"] == row["quotient_last"] == expect, "quotients")
    print("Quotient •  12 names in 2 orders, the same 3 accepted each time")
    medians(tsv("ordeal.tsv"))
    pair()
    require(sum(row[0] == "accept" for _, _, row in scope.exhibits()) == 17, "scope cases")
    print("Scope    •  41 exact inputs, 17 accepted by Lean, 4 additional acceptances by K2")
    transcript = read("history.txt")
    expect_failure(programs, transcript.splitlines()[:-1])
    expect_failure(programs, transcript.splitlines() + transcript.splitlines()[-2:])
    expect_failure(programs, transcript.replace("accepted\nanswer", "rejected: ask\nanswer", 1).splitlines())
    programs(transcript.splitlines())
    print("Ordeal   •  26 observations, 3 medians, 4 historical builds and 16 answers")
    doc = json.loads(read("proofs.json"))
    changed = deepcopy(doc)
    a, b = changed["experiments"][1:]
    a["private_rechecks"], b["private_rechecks"] = b["private_rechecks"], a["private_rechecks"]
    expect_failure(proofs, changed)
    proofs(doc)
    expect_failure(ocaml, read("vox.txt").replace("V302", "V000"))
    ocaml(read("vox.txt"))
    print("Proofs   •  3 archives, 11 distinct questions, 5 private rechecks, 3 Vox trials")
    print("Checked the records and their negative controls. No new builds or proofs.")


if __name__ == "__main__":
    main()
