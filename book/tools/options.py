#!/usr/bin/env python3
"""Check the verdicts in chapters 3 and 9, optionally rerunning a historical checker."""
import argparse
import csv
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lifts import BOOK, cases, ACCEPTED

CHECKERS = {
    "6957560": "fe19c6a72524d98d60384cc771f4802ec01e5d44e0a3cc98728b56062cc4e268",
    "cdbd67e": "7501eb668bf915885f8109ac40caf0f2fda629e69345a3df7fa6e9a5d708dfc7",
}
POWER = "bad_slower_power.ndjson"
NATIVE = "rejected: Nat.add isn't Lean's own, and the kernel computes with it natively"


def fixtures():
    for name, first, last in cases():
        for prefix, data in [("as", first), ("moved", last)]:
            yield f"{prefix}_{name}.ndjson", data
    yield POWER, (BOOK.parent / "cli/src/cases" / POWER).read_bytes()


def answers():
    accept = "0", "accepted"
    for build in CHECKERS:
        for name, _, _ in cases():
            for order, pos in (("as", 11), ("moved", 7)):
                for option in ("4.37", "format"):
                    refusal = "1", f"rejected: {name} (declaration {pos} of the file), reason 2"
                    yield (build, option, f"{order}_{name}.ndjson"), accept if name in ACCEPTED else refusal
        yield (build, "format", POWER), ("1", NATIVE)
        fail = "1", "rejected: asked (declaration 18 of the file), reason 18"
        yield (build, "4.38", POWER), accept if build == "6957560" else fail


def check(rows):
    expected = dict(answers())
    files = {name: hashlib.sha256(data).hexdigest() for name, data in fixtures()}
    for row in rows:
        build, opt, name = key = row["revision"], row["lean"], row["input"]
        if (expected.pop(key, None) != (row["exit"], row["answer"])
                or row["program_sha256"] != CHECKERS[build] or row["input_sha256"] != files[name]):
            raise ValueError(f"unexpected record at {key}")
    if expected:
        raise ValueError(f"missing verdict for {next(iter(expected))}")


def run(executable):
    sha = hashlib.sha256(executable.read_bytes()).hexdigest()
    revision = next((name for name, digest in CHECKERS.items() if digest == sha), None)
    if not revision:
        raise ValueError("expected the recorded release binary of 6957560 or cdbd67e")
    env = {k: v for k, v in os.environ.items() if not k.startswith("ORLEANS_")}
    count = 0
    with tempfile.TemporaryDirectory() as tmp:
        for name, data in fixtures():
            (Path(tmp) / name).write_bytes(data)
        for (rev, mode, name), expected in answers():
            if rev != revision:
                continue
            answer = subprocess.run([executable, "check", name, "1", "--lean=" + mode],
                                    text=True, env=env, cwd=tmp, capture_output=True, timeout=90)
            if (str(answer.returncode), answer.stdout.strip()) != expected:
                raise ValueError(f"{rev} {mode} {name} returned {answer.returncode} "
                                 f"{answer.stdout.strip()} {answer.stderr.strip()}")
            count += 1
    print(f"Ran {revision} on 25 files in two modes. All {count} answers match.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--orleans", type=Path, help="One of the two historical x86-64 Linux binaries")
    args = ap.parse_args()
    with (BOOK / "sources/options.tsv").open(newline="") as stream:
        check(csv.DictReader(stream, delimiter="\t"))
    print("Matched all 100 records, including the reasons for rejection.")
    if args.orleans:
        run(args.orleans.resolve())
