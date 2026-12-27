#!/usr/bin/env python3
"""The twelve names in chapter 3. Ask Lean 4.37 about both orders."""
import argparse
import json
from pathlib import Path
import subprocess
import tarfile

BOOK = Path(__file__).resolve().parents[1]
NAMES = "a b c d A.a A.b Z.z Quot.a Quot.z lift aa Nat.x".split()
ACCEPTED = {"A.a", "aa", "d"}


def cases():
    with tarfile.open(BOOK / "lab/lifts.tar.xz") as archive:
        if sorted(archive.getnames()) != sorted(f"as_{s}.ndjson" for s in NAMES):
            raise ValueError("unexpected examples")
        for name in NAMES:
            lines = archive.extractfile(f"as_{name}.ndjson").readlines()
            if json.loads(lines[0])["meta"]["lean"]["version"] != "4.37.0":
                raise ValueError("wrong Lean")
            quot = [line for line in lines if line.startswith(b'{"quot":')]
            if [json.loads(q)["quot"]["kind"] for q in quot] != ["type", "ctor", "lift", "ind"]:
                raise ValueError(f"wrong quotient declarations for {name}")
            yield name, b"".join(lines), b"".join([line for line in lines if line not in quot] + quot)


def run(path):
    answer = subprocess.run(["leanchecker", "--from-export", path], text=True, timeout=60,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if answer.returncode == 0 and "kernel accepts the solution" in answer.stdout:
        return "accept"
    if answer.returncode == 1 and "unknown constant 'Quot.lift'" in answer.stdout:
        return "unknown"
    raise ValueError(f"unexpected diagnostic for {path}\n{answer.stdout}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path, help="A new directory for the 24 exports.")
    p.add_argument("--lean", action="store_true", help="Use lean and leanchecker from Lean 4.37.0 on PATH.")
    args = p.parse_args()
    if args.lean:
        version = subprocess.check_output(["lean", "--version"], text=True)
        if "version 4.37.0," not in version or "8ace68f13a4e75a6379035dc8cb6366221ca8c1d" not in version:
            p.error(f"expected the 4.37.0 release, got {version.strip()}")
    args.directory.mkdir(parents=True)
    if args.lean:
        print("name\tas_exported\tquotient_last")
    for name, first, last in cases():
        pair = []
        for prefix, data in [("as", first), ("moved", last)]:
            path = args.directory / f"{prefix}_{name}.ndjson"
            path.write_bytes(data)
            if args.lean:
                pair.append(run(path))
        if args.lean:
            print(name, *pair, sep="\t", flush=True)
            if pair != ["accept" if name in ACCEPTED else "unknown"] * 2:
                raise ValueError(f"different answer for {name}")
    if not args.lean:
        print("Wrote 24 files. No Lean executable ran.")


if __name__ == "__main__":
    main()
