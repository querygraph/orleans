# Ordeal experiments

See [review 4](../../ASTRA-REVIEW4.md) for interpretation. The scripts assume the
repository's existing `orleans-bench` container, inputs and shared turn protocol.
Keep builds outside timed intervals. Split a long series across turns.

## Builds

`build.sh` extracts `90b1ec3` into a temporary directory. Each patch is
independent against that revision. The branch itself carries the packed change
with a boundary test and an updated comment. The archived `packed` patch
reproduces the measured build without these two additions.

| Name | Change |
|---|---|
| fresh | unmodified K2 |
| packed | head ID and length in unused frozen application word |
| tree | namespace order for ordinary jobs |
| both | tree and packed |
| one | memo for open applications with one captured variable |
| prefix | reuse checked argument prefixes |

From the repository root, while holding the VM turn, choose a subset.

```bash
box=orleans-bench
dir=/work/ordeal-repeat
docker exec "$box" mkdir -p "$dir"
tmp=$(mktemp -d)
for name in fresh packed; do
  experiments/ordeal/build.sh "$name" "$tmp/$name" || exit 1
  docker cp "$tmp/$name" "$box:$dir/$name" || exit 1
done
```

For slean use the Arena branch with the release build from `tools/bench.sh`.
The usual sync target tracks a different branch. Build in a private directory.

```bash
git -C ../lean/slean-arena archive b452fd4096c1ed0b39fcc9377f88fa08dc11f2d3 |
  docker exec -i "$box" bash -ec "mkdir -p '$dir/src' && cd '$dir/src' && tar xf -"
docker exec -w "$dir/src" "$box" bash -ec '
  CARGO_TARGET_DIR="$PWD/../target" cargo build --offline -j 6 --release -p slean-kernel --bin slean-kcheck
  cp ../target/release/slean-kcheck ../release'
```

## Compare and check

```bash
docker exec -w "$dir" "$box" bash -ec '
  for n in 8 16; do
    for b in fresh packed release release packed fresh; do
      date -u
      cat /proc/loadavg
      if [ "$b" = release ]; then
        set -- -j "$n"
      else
        set -- "$n" --lean=format
      fi
      /usr/bin/time -f "$b $n %e %U %S %M" /work/bin/guarded.sh 20 "$PWD/$b" check /work/big/mathlib.ndjson "$@"
    done
  done'
tar -cf - -C tests/review2 cases.tar.xz verdicts.tsv \
  -C "$PWD/tests/arena" expected.tsv -C "$PWD/experiments/ordeal" check.sh |
  docker exec -i -w "$dir" "$box" bash -ec '
    mkdir -p cases && cd cases && tar xf -
    bash check.sh "$PWD/../fresh" "$PWD/../packed"'
```

`check.sh` checks both Lean versions for every review case and the required
outcomes of the Arena's bugs, other and bad-prelude groups. A timeout, crash,
decline or different exit code fails the comparison. The full Arena corpus
and differential runs with K0 remain separate release checks.

## Recorded sample

[mathlib.tsv](mathlib.tsv) lists the sequential series on 26 December 2026
in run order. Times include startup, decoding, preparation and checking.
The load fields are Linux load averages sampled immediately before starting
each command. They include the history of earlier runs. The overlap column
flags a concurrent build of our Rust comparator, including possible brief
overlap at the start of the next run. Exclude both from speed comparisons.

The first six rows use `base` for Orleans `3952600`, `tree` for that same
revision with namespace scheduling, and `rust` for the existing slean
`b452fd4` dist binary with native CPU tuning. The remaining rows use the
build names above plus `release` for the fresh Cargo release binary.
Neither Rust binary uses the Arena's profile-guided build. The checkout
contains no generated binaries or copies of the exports.
