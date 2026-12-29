#!/bin/sh
# Build Orleans with every limit of a K2 session 128 times smaller (`SMALL` in kernel/src/heap.rt), and with room for a set of variables
# for one row in 512 of any file that has 64 (`MANY` and `SHARE` in export/src/ahead.rt), as tools/arena-build.sh does and with the same
# variables. A false theorem could pass where a session had more values, limbs or rules than there were numbers for them, or a file more
# sets, and no ordinary file came near that (DESIGN.md 17.3, 17.8).
#
#   tools/small-limits.sh OUTPUT
#
# Give it as the binary to tools/arena-expected.sh, tools/cases.sh, tools/lojok.sh and the mutators. It may decline more than the usual
# build. It may not decide otherwise, end with 4 under ORLEANS_KERNELS=both, or crash, which it does where there are more values than numbers.
set -eu
root=$(cd "$(dirname "$0")/.." && pwd -P)
out=${1:?tools/small-limits.sh OUTPUT}
work=$(mktemp -d)
trap 'rm -r "$work"' EXIT
(cd "$root" && tar cf - term/src nat/src export/src kernel/src cli/src cli/orleans.profile tools/arena-build.sh) | tar xf - -C "$work"
sed 's/^pub const SMALL: u32 = 0;/pub const SMALL: u32 = 7;/' "$root/kernel/src/heap.rt" > "$work/kernel/src/heap.rt"
grep -q '^pub const SMALL: u32 = 7;' "$work/kernel/src/heap.rt"
sed 's/^const MANY: usize = 1 << 16;/const MANY: usize = 64;/; s/^const SHARE: usize = 4;/const SHARE: usize = 512;/' "$root/export/src/ahead.rt" > "$work/export/src/ahead.rt"
grep -q '^const MANY: usize = 64;' "$work/export/src/ahead.rt" && grep -q '^const SHARE: usize = 512;' "$work/export/src/ahead.rt"
sh "$work/tools/arena-build.sh" "$out"
