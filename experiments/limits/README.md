# Lean 4.38 numeral-limit comparisons

[Review 5](../../ASTRA-REVIEW5.md) explains the cases and measurements. All patches are independent diagnostics against Ordeal `5491e5d`. None is enabled by the checkout. Each disables K0's `NAT_WAITS`. The names `counts`, `native`, `strict` and `strict2` distinguish the corresponding K2 changes.

## Inputs and executable names

From the repository root run `python3 experiments/limits/generate.py OUTPUT` using an empty output directory. This uses the existing 4.38 power fixture, keeps its real prelude and changes the tail of the export. The generator checks the fixture hash prefix because its expression references are specific to those rows.

Build `fresh` and `packed` as described in [the Ordeal notes](../ordeal/README.md). For each diagnostic, extract a new snapshot, apply one patch and use the Arena build command with the same compiler. The following example is for Linux with the pinned compiler and library already provided through RATTLE and RATTLE_LIBRARY. On Morrobay respect the shared turn protocol. The recorded diagnostics used the pinned standalone compiler and the library from Rattle `3237c1496`. The control binaries came from rat release builds.

```bash
set -euo pipefail
root=$PWD
work=$(mktemp -d)
for b in counts native strict strict2; do
  mkdir "$work/$b-src"
  git archive 5491e5d | tar -xf - -C "$work/$b-src"
  (
    cd "$work/$b-src"
    git apply "$root/experiments/limits/$b.patch"
    sh tools/arena-build.sh "$work/$b"
  )
done
```

## Verdict matrix

In the Linux container, from the directory containing only the generated NDJSON files, run the following with absolute paths. Set `bin` to the binary directory, `scripts` to this experiment directory and optionally `LEAN_CHECKER` to a 4.38.0-rc2 leanchecker executable. The script writes `last-result.log` in the working directory.

```bash
set -eo pipefail
bash "$scripts/compare.sh" "$bin"/{fresh,packed,strict,strict2,native,counts} >observed.tsv
diff -u "$scripts/verdicts.tsv" observed.tsv
```

The first checker is also run with `ORLEANS_K0=1`. All Orleans commands use eight workers and `--lean=format`. The comparison fails on a timeout, a decline or a rejection without the target declaration name. A clean diff means the recorded outcomes were reproduced, including known disagreements. Run without any other ORLEANS_* overrides or LEAN_NAT_MAX_SIZE overrides.

For handovers use `ORLEANS_SLOW=1 /work/bin/guarded.sh 20 BINARY check /work/big/mathlib.ndjson 8 --lean=format` and capture both output streams. Check exit status and the final verdict. On this revision the K2 diagnostics still have a `k1:` prefix. Sum the second and fourth fields over the eight lines matching `^k1: [0-9]+ of `. Their difference gives the number left to K0 among definitions, theorems and opaque constants.
