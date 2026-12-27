#!/usr/bin/env python3
"""Bundle the offline reader's laboratory with the exact records it uses."""
import base64
import json
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check


def build():
    root = check.BOOK
    lab = root / "lab"
    art = root.parent / "docs/blog/orleans/assets/orleans-headboard-waterfront.png"
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    check.main()
    pairs = {s: (lab / f"{s}.ndjson").read_text() for s in "ab"}
    decisions = {}
    for line in check.read("history.txt").splitlines():
        if line.startswith("answer "):
            _, who, file, code = line.split()
            decisions.setdefault(who, {})[Path(file).stem] = "reject" if int(code) else "accept"
    data = dict(rows=check.tsv("arena-20261227.tsv"), decisions=decisions, pairs=pairs,
                trials=json.loads(check.read("proofs.json"))["experiments"],
                clients={r["candidate"]: r for r in json.loads(check.read("callers.json"))["trials"]},
                builds=json.loads(check.read("builds.json"))["answers"],
                earlier=json.loads(check.read("history-before.json")),
                rechecks=json.loads(check.read("shelf.json")),
                replay=json.loads(check.read("replay.json")),
                program=check.read("programs.sha256").split()[0])
    sources = {
        "ART": base64.b64encode(art.read_bytes()).decode("ascii"),
        "DATA": json.dumps(data, separators=(",", ":")).replace("<", "\\u003c"),
        "STAMP": (root / "VERSION").read_text().strip() + "-" + head[:8],
    }
    document = (lab / "reader.html").read_text(encoding="utf-8")
    for key, text in sources.items():
        target = "@@" + key + "@@"
        if document.count(target) != 1:
            raise ValueError(f"expected one {target}")
        document = document.replace(target, text)
    if re.search(r"@@[A-Z]+@@", document):
        raise ValueError("unresolved placeholder")
    output = root / "build/orleans-lab.html"
    output.parent.mkdir(exist_ok=True)
    output.write_text(document, encoding="utf-8")
    print(output)


if __name__ == "__main__":
    build()
