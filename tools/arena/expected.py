"""Check each generated export against the Arena verdict and time limit."""

import functools
from pathlib import Path
import subprocess
import sys
import time

import yaml


@functools.lru_cache(maxsize=None)
def timeout(metadata):
    # The local safety limit applies only to tests without an Arena limit.
    seconds = yaml.safe_load(metadata.read_text()).get("timeout") or 120
    if not isinstance(seconds, (int, float)) or seconds <= 0:
        raise ValueError(f"Invalid timeout in {metadata}")
    return seconds


def check(binary, cases, root=Path("/work/arena")):
    bad = count = none = slow = 0
    for line in cases:
        name, want = line.rstrip("\n").split("\t")
        count += 1
        source = root / "tests" / f"{name}.ndjson"
        # The generated renovation and tutorial cases share a suite YAML.
        suite = name.split("/", 1)[0]
        key = suite if suite in ("renovation", "tutorial") else name
        metadata = root / "src" / "tests" / f"{key}.yaml"
        if not source.is_file() or not metadata.is_file():
            print("no file:", source if not source.is_file() else metadata)
            bad += 1
            continue
        limit = timeout(metadata)
        start = time.monotonic()
        try:
            result = subprocess.run([binary, "check", source, "8", "--lean=format"],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                    timeout=limit)
        except subprocess.TimeoutExpired:
            print(f"TIMEOUT: {name} exceeded {limit} s")
            bad += 1
            none += 1
            continue
        elapsed = int(1000 * (time.monotonic() - start))
        if elapsed >= 5000:
            print(f"SLOW: {name} took {elapsed} ms")
            slow += 1
        got = {0: "accept", 1: "reject", 2: "decline"}.get(result.returncode)
        if got is None:
            print(f"CRASH: {name} exit {result.returncode}")
            bad += 1
        elif got == "decline":
            print(f"no verdict: {name} (decline, the Arena expects {want})")
            none += 1
        elif want not in ("either", "unknown", got):
            print(f"WRONG: {name}: {got}, the Arena expects {want}")
            bad += 1
    print(f"{count} tests: {bad} wrong, {none} without a verdict, {slow} of 5 s or more")
    return count > 0 and bad == 0


if __name__ == "__main__":
    sys.exit(0 if check(sys.argv[1], sys.stdin) else 1)
