#!/usr/bin/env python3
"""Assemble the chapters, in order, for the print and electronic editions."""
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]

FIGURES = {
    1: ("order", "The first five in the table",
        "Orleans moves from sixth by instructions to second by elapsed time. PluPlu moves from eighth to first and lean-meat from first to eighteenth."),
    5: ("kernels", "Only 703",
        "K2 decided 812,102 of the 812,805 declarations it could try. The other 703 went to K0, which also checks axioms, inductive blocks and the quotient."),
    6: ("word", "The trade bought us",
        "The word 0x1800000d puts the argument count 3 in the high five bits and the head row 13 in the low 27."),
    8: ("reading", "without a gap.",
        "Only pages through 80 are visible. When 81 finishes, 82 and 83 can come into view with it. The next gap is at 84."),
    12: ("obligation", "The AnTT proof uses the promise",
        "Encoding 4,294,967,296 gives limbs 0 and 1. After appending a zero, the last digit would be both zero and nonzero if a third limb remained after trimming."),
    13: ("receipts", "There is a result for a refusal",
        "The second candidate has separate identifiers for the packed library proof inputs, the inputs with tests, and the executable built with its arithmetic code."),
    16: ("cycle", "where the shop still has to be built.",
        "Continuous proving follows a change through integration, delivery and a later dependency update. Check the caller, prove the unpacked archive, then try both the original and the new dependencies."),
}

def figures():
    where = ROOT / "build/figures"
    where.mkdir(exist_ok=True, parents=True)
    for name, _, _ in FIGURES.values():
        subprocess.run(["typst", "compile", "--root", ROOT.parent, "--ppi", "230",
                        ROOT / "figures" / f"{name}.typ", where / f"{name}.png"], check=True)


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
        key = int(path.name[:2])
        if key in FIGURES:
            name, anchor, alt = FIGURES[key]
            blocks = text.split("\n\n")
            positions = [i for i, block in enumerate(blocks) if anchor in block]
            if len(positions) != 1:
                raise ValueError(f"Ambiguous figure placement in {path.name}")
            blocks.insert(positions[0] + 1, f"![{alt}](figures/{name}.png)")
            text = "\n\n".join(blocks)
        pieces.append(text)
    return "\n\n".join(pieces) + "\n"


if __name__ == "__main__":
    figures()
    out = ROOT / "build/orleans.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(assemble(), encoding="utf-8")
    print(out)
