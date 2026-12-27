#!/usr/bin/env python3
"""Recreate all three arithmetic packages from one historical tree and two diffs."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile

BOOK = Path(__file__).resolve().parents[1]
BASE = "756a4fba3516451dfee1f1c2ee6a23b08a65a7e9"
PATCHES = BOOK / "lab/proofs"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def tree(path):
    return {str(p.relative_to(path)): digest(p.read_bytes()) for p in path.rglob("*")
            if p.is_file() and ".rat" not in p.parts}


def patch(work, name):
    change = PATCHES / f"{name}.patch"
    subprocess.run(["git", "apply", "--check", change], cwd=work, check=True)
    subprocess.run(["git", "apply", change], cwd=work, check=True)


def prepare(dest, rat=None):
    dest.mkdir(parents=True, exist_ok=False)
    src = subprocess.check_output(["git", "-C", BOOK.parent, "archive", BASE, "nat"])
    profiles = json.loads((BOOK / "sources/proofs.json").read_text())["experiments"]
    with tempfile.TemporaryDirectory(prefix="natural-") as scratch:
        tmp = Path(scratch)
        subprocess.run(["git", "init", "--quiet", tmp], check=True)
        with tarfile.open(fileobj=io.BytesIO(src), mode="r:") as tar:
            tar.extractall(tmp, filter="data")
        for data in profiles:
            name = data["label"]
            if name != "original":
                patch(tmp, name)
            output = dest / name
            library = output / "nat"
            shutil.copytree(tmp / "nat", library)
            if rat:
                subprocess.run([rat, "pack", "--offline"], cwd=library, check=True,
                               stdout=subprocess.DEVNULL)
                version = data["version"]
                archive = library / ".rat" / f"orleans_nat-{version}.tar.gz"
                raw = archive.read_bytes()
                if digest(raw) != data["archive_sha256"]:
                    raise ValueError(f"{name} packed as {digest(raw)} instead of {data['archive_sha256']}")
                unpacked = output / "extracted"
                with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tar:
                    tar.extractall(unpacked, filter="data")
                a, b = tree(library), tree(unpacked)
                if {k for k in set(a) | set(b) if a.get(k) != b.get(k)} != {"rat.toml"}:
                    raise ValueError(f"unexpected difference after packing {name}")
                print(name, "matched", digest(raw))
        patch(tmp, "caller")
        for data in profiles:
            output = dest / data["label"]
            shutil.copytree(tmp / "tools/nat-client", output / "client")
            if rat:
                workspace = output / "customer"
                workspace.mkdir()
                shutil.copytree(output / "extracted", workspace / "nat")
                shutil.copytree(output / "client", workspace / "client")
                (workspace / "rat.toml").write_text('[workspace]\nmembers = ["nat", "client"]\n')
                subprocess.run([rat, "lock", "--offline"], cwd=workspace, check=True,
                               stdout=subprocess.DEVNULL)
        shutil.copytree(tmp / "experiments/limbs", dest / "digits" / "experiments/limbs")
    print("Prepared", dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory to create outside other Rat workspaces.")
    parser.add_argument("--rat", help="If given, also pack, verify, extract, and lock the isolated callers.")
    options = parser.parse_args()
    exe = shutil.which(options.rat) if options.rat else None
    if options.rat and not exe:
        parser.error(f"cannot find {options.rat}")
    prepare(options.output.resolve(), str(Path(exe).resolve()) if exe else None)
