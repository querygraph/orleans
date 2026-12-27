"""Exercise parallel replay of the Arena's nested-in-nonuniform example."""

import argparse
import json
import subprocess
import tempfile
import time
from pathlib import Path


def variants(source):
    rows = [json.loads(line) for line in source.read_text().splitlines()]
    decls = [row for row in rows if "inductive" in row]
    names = {row["in"]: row["str"]["str"] for row in rows if "str" in row and "in" in row}
    if [names[row["inductive"]["types"][0]["name"]] for row in decls] != ["Box", "Rose"]:
        raise ValueError("expected the two declarations Box and Rose")
    atoms = [row for row in rows if "inductive" not in row]
    # Expression 0 in the example is Sort 1. The padding uses only that type.
    core = [row for row in atoms if "meta" in row or row.get("il") == 1 or row.get("ie") == 0]
    if core[1:] != [{"il": 1, "succ": 0}, {"ie": 0, "sort": 1}]:
        raise ValueError("expected Sort 1 as the first expression")
    first = max(row.get("in", 0) for row in rows) + 1
    # At 256 units per worker, 2,048 extra declarations allow all eight
    # workers to run. Define the names before any fresh declarations.
    extra = range(first, first + 2048)
    padding = [{"in": i, "str": {"pre": 0, "str": f"Padding{i}"}} for i in extra]
    axioms = [{"axiom": {"name": i, "levelParams": [], "type": 0, "isUnsafe": False}}
              for i in extra]
    for pos, tag in enumerate(("before", "between", "after")):
        yield tag, atoms + padding + decls[:pos] + axioms + decls[pos:], 1
    # Positive control with the same axioms and consecutive name indices.
    filler = [{"in": i, "str": {"pre": 0, "str": f"Padding{i}"}} for i in range(1, first)]
    yield "control", core + filler + padding + axioms, 0


def check(command, expected):
    start = time.monotonic()
    result = subprocess.run(command, capture_output=True, timeout=30)
    elapsed = (time.monotonic() - start) * 1000
    if result.returncode != expected:
        raise SystemExit(f"{command} expected {expected}, got {result.returncode}\n"
                         f"{result.stdout!r}\n{result.stderr!r}")
    return round(elapsed), result.stdout.decode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("orleans", type=Path)
    parser.add_argument("--lean", default="/work/lean/lean-4.38.0-rc2-linux/bin/leanchecker")
    parser.add_argument("--source", type=Path,
                        default=Path("/work/arena/tests/bugs/nested-in-nonuniform.ndjson"))
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        for tag, rows, expected in variants(args.source):
            file = Path(directory) / f"{tag}.ndjson"
            file.write_text("".join(json.dumps(row, separators=(",", ":")) + "\n" for row in rows))
            check([args.lean, "--from-export", file], expected)
            for threads in ("1", "8"):
                ms, message = check([args.orleans.resolve(), "check", file, threads, "--lean=format"],
                                    expected)
                if expected and not message.startswith("rejected: Box "):
                    raise SystemExit(f"unexpected rejection for {tag}: {message}")
                print(f"{tag} {threads} threads {ms} ms {message.strip()}", flush=True)


if __name__ == "__main__":
    main()
