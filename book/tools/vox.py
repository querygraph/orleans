#!/usr/bin/env python3
"""Ask Vox about two different claims concerning a list of optional readings."""
import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile

PIN = "73ff4f38a22a547298bc6b42f51284c38e7a6b06"
FOLDER = "examples/data/"
TRIALS = ("original", "empty", "preserve")


def source(repo, filename):
    return subprocess.check_output(
        ["git", "-C", repo, "show", PIN + ":" + FOLDER + filename], text=True
    )


def prepare(repo, directory, trial):
    directory.mkdir()
    code = source(repo, "pack.ml")
    spec = source(repo, "pack.mli")
    proof = source(repo, "pack.antt")
    if trial != "original":
        prefix = "let compact (_xs : 'a option list) : 'a option list = []\n\n"
        code = prefix + code[code.index("let rec ready"):]
        short = proof[:proof.index("proof_full A []")] + "proof_full A xs = refl\n"
        if trial == "empty":
            spec = spec.replace(" [@@vox.law]", "")
            proof = short
        else:
            proof = short + "\n" + proof[proof.index("mod _ "):]
    for name, text in [("pack.ml", code), ("pack.mli", spec), ("pack.antt", proof)]:
        (directory / name).write_text(text, encoding="utf-8")


def validate(trial, code, output):
    if trial == "preserve":
        return (code != 0 and "V302" in output and "TypeMismatch: in `law_compact`" in output
                and "contents (compact (some x" in output)
    n = "2 claims" if trial == "original" else "1 claim"
    return (code == 0 and f"checked {n} without axioms" in output and "proof_full " in output
            and (("law_compact " in output) == (trial == "original")))


def run(repo, exe):
    version = subprocess.check_output([exe, "--version"], text=True).strip()
    if version != "vox 0.8.0":
        raise ValueError(f"Expected Vox 0.8.0 at {PIN}, found {version}")
    print(version)
    with tempfile.TemporaryDirectory(prefix="orleans-vox-") as tmp:
        for trial in TRIALS:
            work = Path(tmp) / trial
            prepare(repo, work, trial)
            r = subprocess.run([exe, "prove", "pack.ml", "--cases", "0", "-j", "1"],
                               text=True, cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            print(trial, "exit", r.returncode)
            print("\n".join(line for line in r.stdout.splitlines() if not line.startswith("Proof directory ")))
            if not validate(trial, r.returncode, r.stdout):
                raise ValueError(f"Unexpected Vox outcome for {trial}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, help="Git checkout containing the Vox revision in the book.")
    parser.add_argument("--vox", default="vox", help="The Vox 0.8.0 executable built at that revision.")
    args = parser.parse_args()
    binary = shutil.which(args.vox)
    if not binary:
        parser.error(f"cannot find {args.vox}")
    run(args.checkout.resolve(), str(Path(binary).resolve()))
