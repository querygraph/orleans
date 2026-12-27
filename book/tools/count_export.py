#!/usr/bin/env python3
"""Count records and declarations in an unmodified lean4export 3.2 file.

This shortcut is for the compact one-record-per-line spelling used in the
Arena file. The program neither validates a file nor checks a proof.
"""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path


def census(path):
    counts = Counter()
    tags = (b'{"def":', b'{"opaque":', b'{"thm":', b'{"axiom":', b'{"quot":')
    digest = hashlib.sha256()
    with path.open("rb") as source:
        header = source.readline()
        digest.update(header)
        metadata = json.loads(header)["meta"]
        if metadata["format"]["version"] != "3.2.0":
            raise ValueError("expected lean4export 3.2.0")
        while block := source.read(8 << 20):
            if block[-1:] != b"\n":
                block += source.readline()
            digest.update(block)
            counts["lines"] += block.count(b"\n")
            for tag in tags:
                counts[tag[2:-2].decode()] += block.count(tag)
            at = 0
            while (at := block.find(b'{"inductive":', at)) != -1:
                if at and block[at - 1] != 10:
                    raise ValueError("unexpected nested tag")
                end = block.find(b"\n", at)
                if end < 0:
                    raise ValueError("unterminated inductive line")
                unit = json.loads(block[at:end])["inductive"]
                counts["inductive"] += 1
                for k in ["types", "ctors", "recs"]:
                    counts[k] += len(unit[k])
                at = end + 1
    counts["lines"] += 1
    singles = sum(counts[t[2:-2].decode()] for t in tags)
    counts["blocks"] = singles + counts["inductive"]
    counts["declarations"] = singles + counts["types"] + counts["ctors"] + counts["recs"]
    return dict(meta=metadata, bytes=path.stat().st_size, sha256=digest.hexdigest(), counts=counts)


if __name__ == "__main__":
    print(json.dumps(census(Path(sys.argv[1])), sort_keys=True, indent=2))
