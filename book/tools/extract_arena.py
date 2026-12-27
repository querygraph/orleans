#!/usr/bin/env python3
"""Extract a dated table from three saved pages of the Lean Kernel Arena."""

import argparse
import csv
import html
import re
import sys
from pathlib import Path


def plain(cell):
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", cell)).split())


def rows(page):
    for row in re.findall(r"<tr\b.*?</tr>", page, re.S):
        yield row, list(map(plain, re.findall(r"<td\b[^>]*>(.*?)</td>", row, re.S)))


def content(path):
    return path.read_text(encoding="utf-8")


def required(pattern, source):
    match = re.search(pattern, source)
    if not match:
        raise ValueError(f"expected {pattern}")
    return match.group(1)


def extract(root):
    index, mathlib, orleans = (content(root / name) for name in ("index.html", "mathlib.html", "orleans.html"))
    revs = {required(r"lean-kernel-arena/blob/([0-9a-f]{40})/", page) for page in [mathlib, orleans]}
    generated = {required(r"Generated on (20[0-9-]+ [0-9:]+ UTC)", plain(page)) for page in [index, mathlib, orleans]}
    if len(revs) != 1 or len(generated) != 1:
        raise ValueError("mixed page revisions")
    print(generated.pop(), revs.pop(), file=sys.stderr)
    results = {}
    for row, fields in rows(index.split('class="rotated-header"', 1)[0]):
        if not fields or not re.search(r'href="checker/[^/]+/"', row):
            continue
        if len(fields) != 19 or fields[0] in results:
            raise ValueError(f"unexpected score row {fields}")
        lang = required(r'alt="([^"]+)"', row)
        workers = re.search(r'Checker runs (\d+) threads', row)
        counts = [int(fields[i] or 0) for i in (6, 7, 8, 10, 11, 12, 14, 15)]
        if not all(x >= 0 for x in counts):
            raise ValueError("negative count")
        results[fields[0]] = [lang, workers.group(1) if workers else "", fields[4], *counts]
    declines = []
    total = 0
    for row, fields in rows(orleans):
        if "run/orleans/" not in row:
            continue
        if "🤷" in fields[2]:
            continue
        total += 1
        if "bg-warning" in row:
            declines.append(required(r'<tr id="test-([^"]+)"', row))
    print(total, "required, declined", *declines, file=sys.stderr)
    out = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    out.writerow(["checker", "language", "threads", "version", "bad_right", "bad_wrong", "bad_other",
                  "good_right", "good_wrong", "good_other", "either_decided", "either_other",
                  "mathlib", "wall", "instructions", "rss"])
    for row, fields in rows(mathlib):
        if not re.search(r'run/[^/]+/mathlib/', row):
            continue
        name = fields[0]
        ok = "👍" in fields[2]
        if ok and not "bg-success" in row:
            raise ValueError(f"uncertain outcome for {name}")
        instructions = wall = rss = "—"
        if ok:
            instructions = required(r'instructions: ([^\n"]+)', row).strip().replace("\u202f", " ")
            wall = required(r'wall time: ([^\n"]+)', row).strip().replace("\u202f", " ")
            rss = fields[5]
        out.writerow([name, *results.pop(name), "accepted" if ok else "other", wall, instructions, rss])
    if results:
        raise ValueError(f"missing rows {list(results)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pages", type=Path, help="contains index.html, mathlib.html and orleans.html")
    extract(parser.parse_args().pages)
