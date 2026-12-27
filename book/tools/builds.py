#!/usr/bin/env python3
"""Build the fourth entry with each set of arithmetic contracts using experimental Rat."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from arithmetic import BOOK, prepare
from history import VERSIONS

RELEASE = VERSIONS[-1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(answer, profile_hash, entry, expected_program):
    if answer["format"] != "rat-build-1":
        raise ValueError("expected a rat-build-1 answer")
    record, = answer["packages"]
    units = record["units"]
    if (record["name"] != "orleans" or record["kind"] != "program" or record["result"] != "built"
            or record["target"] != "x86_64-linux" or not record["release"]
            or sorted(u["name"] for u in units) !=
            ["orleans", "orleans_export", "orleans_kernel", "orleans_nat", "orleans_term"]):
        raise ValueError("expected a complete release build of Orleans")
    nat, = (u for u in units if u["name"] == "orleans_nat")
    proof = entry["workspace"]["library"]
    if (nat["source_sha256"] != proof["source_sha256"] or nat["version"] != entry["version"]
            or record["prover_sha256"] != proof["prover_sha256"]):
        raise ValueError("different library or toolchain from the proof experiment")
    if record["profile_sha256"] != profile_hash:
        raise ValueError("different optimization profile")
    if record["executable_sha256"] != expected_program:
        raise ValueError(f"different executable for {entry['label']}")
    return record["inputs_sha256"]


def build(folder, rat):
    trials = json.loads((BOOK / "sources/proofs.json").read_bytes())
    inputs = set()
    workspace = subprocess.check_output(["git", "-C", BOOK.parent, "archive", RELEASE,
                                         "term", "kernel", "export", "cli", "rat.toml"])
    prepare(folder)
    for trial in trials["experiments"]:
        label = trial["label"]
        root = folder / label
        with tarfile.open(fileobj=io.BytesIO(workspace)) as archive:
            archive.extractall(root, filter="data")
        # The original shell recipe supplied a profile directly. Tell Rat to
        # use that same committed file in all three release builds.
        manifest = root / "cli/rat.toml"
        text = manifest.read_text()
        anchor = 'name = "orleans"\n'
        if text.count(anchor) != 1 or "profile =" in text:
            raise ValueError("unexpected historical manifest")
        manifest.write_text(text.replace(anchor, anchor + 'profile = "orleans.profile"\n'))
        subprocess.run([rat, "lock", "--offline"], cwd=root, check=True)
        command = [rat, "build", "--release", "--offline", "--locked", "-p", "orleans", "--json"]
        raw = subprocess.check_output(command, cwd=root)
        (root / "build.json").write_bytes(raw)
        answer = json.loads(raw)
        if answer["rattle"] != trials["rattle"]:
            raise ValueError("changed Rattle revision")
        program = root / "cli/.rat/orleans"
        reference = (BOOK / "sources/programs.sha256").read_text().split()[0]
        key = check(answer, sha(root / "cli/orleans.profile"), trial, sha(program))
        if sha(program) != reference:
            raise ValueError("the new program differs from the historic program")
        print(label, "inputs", key, "program", sha(program), flush=True)
        inputs.add(key)
    if len(inputs) != 3:
        raise ValueError("expected three different build inputs")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("directory", type=Path, help="New directory outside other workspaces.")
    ap.add_argument("--rat", default="rat", help="Rat review build with 'build --json' and profile support.")
    args = ap.parse_args()
    binary = shutil.which(args.rat)
    if not binary:
        ap.error(f"cannot find {args.rat}")
    build(args.directory.resolve(), str(Path(binary).resolve()))
