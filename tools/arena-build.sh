#!/bin/sh
# Build Orleans with the Rattle compiler alone: no rat, no container. For the Lean Kernel Arena,
# whose `build` command runs in a checkout on x86-64 Linux, and for anyone without rat.
#
#   RATTLE=/path/to/rattle RATTLE_LIBRARY=/path/to/library tools/arena-build.sh [OUTPUT]
#
# RATTLE is the compiler (one static executable); RATTLE_LIBRARY has Rattle's library crates
# (core, os, access, heap, global, alloc, std, each with src/lib.rt). Writes ./orleans, or OUTPUT.
# The command line is the one `rat build --release` gives the compiler (rat's src/prover.rs).
# If a package or a dependency between packages changes, change it here too: rat.toml is the source.
set -eu
root=$(cd "$(dirname "$0")/.." && pwd -P)
out=${1:-$root/orleans}
: "${RATTLE:?the Rattle compiler}" "${RATTLE_LIBRARY:?the folder of Rattle\'s library crates}"
lib=$RATTLE_LIBRARY
cd "$root"
"$RATTLE" build --unproved --crate-name orleans --output "$out" \
    --library-crates core,os,access,heap,global,alloc,std -O3 --whole-program \
    "core=$lib/core/src/lib.rt" \
    "os=$lib/os/src/lib.rt,core" \
    "access=$lib/access/src/lib.rt,core,os" \
    "heap=$lib/heap/src/lib.rt,core,access,os" \
    "global=$lib/global/src/lib.rt,core" \
    "alloc=$lib/alloc/src/lib.rt,core,global" \
    "std=$lib/std/src/lib.rt,core,access,alloc,global,heap,os" \
    "orleans_term=term/src/lib.rt,core,std" \
    "orleans_nat=nat/src/lib.rt,core,std" \
    "orleans_export=export/src/lib.rt,core,std,orleans_term" \
    "orleans_kernel=kernel/src/lib.rt,core,std,orleans_term,orleans_nat" \
    "orleans=cli/src/main.rt,core,std,orleans_export,orleans_kernel,orleans_term"
chmod +x "$out"
echo "Built $out"
