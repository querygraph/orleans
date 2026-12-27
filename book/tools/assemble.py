#!/usr/bin/env python3
"""Assemble the chapters, in order, for the print and electronic editions."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def assemble():
    chapters = sorted((ROOT / "chapters").glob("*.md"))
    if [f.name[:3] for f in chapters] != [f"{i:02}-" for i in range(1, 18)]:
        raise ValueError("Expected chapters 01 through 17 once each")
    pieces = []
    for path in chapters:
        text = path.read_text(encoding="utf-8").strip()
        if not text.startswith("# ") or len(re.findall("^# ", text, re.M)) != 1:
            raise ValueError(f"{path.name} needs one chapter heading")
        if text.count("```") % 2 or "§" in text:
            raise ValueError(f"unbalanced markup in {path.name}")
        pieces.append(text)
    return "\n\n".join(pieces) + "\n"


if __name__ == "__main__":
    out = ROOT / "build/orleans.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(assemble(), encoding="utf-8")
    print(out)
