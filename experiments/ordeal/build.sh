#!/bin/bash
# Build one prototype from a clean snapshot without changing the checkout.
# Take the shared VM turn as specified in AGENTS.md before invoking rat.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd -P)
root=$(git -C "$here" rev-parse --show-toplevel)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
case ${1:-} in
  fresh) changes=(fresh) ;;
  tree|packed|one|prefix) changes=("$1") ;;
  both) changes=(tree packed) ;;
  *) echo "usage: $0 fresh|tree|packed|one|prefix|both OUTPUT" >&2; exit 2 ;;
esac
test "$#" = 2
git -C "$root" archive 90b1ec33402665f4ce903556880bab1ef7b9e7ba | tar -xf - -C "$work"
(
  cd "$work"
  for p in "${changes[@]}"; do
    if [ "$p" = fresh ]; then continue; fi
    git apply "$here/$p.patch"
  done
  "${RAT:-$HOME/src/rat/target/release/rat}" build --release
)
cp "$work/cli/.rat/orleans" "$2"
