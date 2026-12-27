#!/usr/bin/env python3
"""The two questions in chapter 2. Uses the checker's own fixture writer."""
import sys
from pathlib import Path

BOOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BOOK.parent / "tests" / "oracle"))
from whole import Case  # noqa: E402


def render(right):
    f = Case()
    f.theorem("ask", f.Pa if right else f.Pb, f.p)
    return "\n".join(f.lines) + "\n"


if __name__ == "__main__":
    for filename, right in [("a.ndjson", True), ("b.ndjson", False)]:
        (BOOK / "lab" / filename).write_text(render(right), encoding="utf-8")
