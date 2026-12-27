#!/usr/bin/env python3
"""Replay four historical builds, or check the recorded transcript on any OS."""

import argparse
import hashlib
import io
import platform
import re
import subprocess
import tarfile
import tempfile
from pathlib import Path

BOOK = Path(__file__).resolve().parents[1]
VERSIONS = [
    "c71949878a8ad1d97adb15da0106253008b373cf",
    "f19ae0f9054fa89f521249bc173a168d187a072f",
    "3875ce18518ae9913fab49974876c8b3a7bf1d7e",
    "6957560aa5e6b66da2a521fc944f6dd0d5f791cb",
]
FILES = ["a", "b", "bad_cases_keeps_ih_false", "good_cases_keeps_ih"]


def generate():
    """Run in a fresh tree per revision. RATTLE and RATTLE_LIBRARY are optional."""
    if (platform.system(), platform.machine()) != ("Linux", "x86_64"):
        raise SystemExit("Building the historical checkers requires x86-64 Linux.")
    with tempfile.TemporaryDirectory(prefix="orleans-lab-") as tmp:
        base = Path(tmp)
        cases = base / "cases"
        cases.mkdir()
        for name in FILES[:2]:
            path = f"{name}.ndjson"
            (cases / path).write_bytes((BOOK / "lab" / path).read_bytes())
        with tarfile.open(BOOK.parent / "tests/review2/cases.tar.xz") as archive:
            for name in FILES[2:]:
                path = f"{name}.ndjson"
                (cases / path).write_bytes(archive.extractfile(path).read())
        for v in VERSIONS:
            tree = base / v
            tree.mkdir()
            source = subprocess.check_output(["git", "archive", v, "term/src", "export/src", "cli",
                                              "kernel/src", "nat/src", "tools/arena-build.sh"], cwd=BOOK.parent)
            with tarfile.open(fileobj=io.BytesIO(source)) as archive:
                archive.extractall(tree, filter="data")
            exe = tree / "temp"
            subprocess.run(["sh", "tools/arena-build.sh", str(exe)], cwd=tree, check=True, stdout=None)
            yield hashlib.sha256(exe.read_bytes()).hexdigest() + "  temp"
            for name in FILES:
                path = f"cases/{name}.ndjson"
                r = subprocess.run([str(exe), "check", path, "1", "--lean=format"], cwd=base, text=True,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
                if r.returncode == 1 and "rejected:" not in r.stdout:
                    raise ValueError(f"expected a rejection diagnostic for {v[:7]} {path}")
                if r.returncode == 0 and r.stdout.strip() != "accepted":
                    raise ValueError(f"unexpected output for {v[:7]} {path}")
                yield from r.stdout.strip().splitlines()
                yield f"answer {v[:7]} {path} {r.returncode}"


def parse(lines):
    """Each digest introduces a new executable. Require every test exactly once."""
    hashes = {}
    answers = {}
    current = previous = None
    for line in lines:
        if m := re.fullmatch(r"([a-f0-9]{64})  temp", line):
            if len(hashes) == len(VERSIONS):
                raise ValueError("extra program")
            current = VERSIONS[len(hashes)][:7]
            hashes[current] = m[1]
        elif line.startswith("answer "):
            _, version, filename, code = line.split()
            key = version, filename
            if current != version or key in answers or code not in ("0", "1"):
                raise ValueError(f"unexpected result {line}")
            if not previous or not (previous == "accepted" if code == "0" else previous.startswith("rejected: ")):
                raise ValueError(f"exit status disagrees with the diagnostic for {line}")
            answers[key] = int(code)
        previous = line
    expected = {(v[:7], f"cases/{name}.ndjson"): int(c)
                for v in VERSIONS
                for name, c in zip(FILES, "0101" if v.startswith("f19ae0f") else "0110")}
    if answers != expected or len(set(hashes.values())) != len(VERSIONS):
        raise ValueError("incomplete or different results")
    return hashes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true", help="rebuild and run on x86-64 Linux")
    args = parser.parse_args()
    record = (BOOK / "sources/history.txt").read_text(encoding="utf-8")
    reference = parse(record.splitlines())
    if args.build:
        lines = list(generate())
        print("\n".join(lines))
        if parse(lines) != reference:
            raise SystemExit("Verdicts reproduced, but the program bytes differ from the recorded experiment.")
        print("Four rebuilt programs match the record, including all sixteen outcomes.")
    else:
        print("Transcript only. Four different programs, sixteen expected outcomes.")
