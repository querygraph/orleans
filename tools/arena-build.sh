#!/bin/sh
# Build Orleans with the Rattle compiler alone: no rat, no container. For the Lean Kernel Arena,
# whose `build` command runs in a checkout on x86-64 Linux, and for anyone without rat.
#
#   tools/arena-build.sh [OUTPUT]
#   RATTLE=/path/to/rattle RATTLE_LIBRARY=/path/to/library tools/arena-build.sh [OUTPUT]
#
# RATTLE is the compiler (one static executable); RATTLE_LIBRARY has Rattle's library crates
# (core, os, access, heap, global, alloc, std, each with src/lib.rt). Writes ./orleans, or OUTPUT.
# The command line is the one `rat build --release` gives the compiler (rat's src/prover.rs), and the
# profile, which rat doesn't pass on yet.
# If a package or a dependency between packages changes, change it here too: rat.toml is the source.
set -eu
root=$(cd "$(dirname "$0")/.." && pwd -P)
out=${1:-$root/orleans}

# Without RATTLE and RATTLE_LIBRARY, get both. Building Rattle from source takes hours, so the
# compiler is the one in the prover archive that Rox publishes and rat uses (its recipe is
# prover/prover.json in github.com/querygraph/grotto), checked against its SHA-256; the library
# is Rattle's own, at the commit that compiler was built from.
ARCHIVE=https://querygraph.github.io/rox/rox-rattle-b7665f92a83a8442.tar.zst
ARCHIVE_SHA256=61271a2f4dd96f98f664ed7c5f99656b859fc3d1ad75fe636ee6a3796291854f
COMPILER=rattle/bazel-out/k8-fastbuild/bin/external/rattle+/rattle
RATTLE_SOURCE=https://github.com/anthropics/rattle
RATTLE_COMMIT=3237c1496bb7566637d2bacf51c67d8c984d4e56
if [ -z "${RATTLE:-}" ] || [ -z "${RATTLE_LIBRARY:-}" ]; then
    tc=$root/.toolchain
    mkdir -p "$tc"
    if [ ! -x "$tc/rattle" ]; then
        curl -sSfL -o "$tc/archive.1" "$ARCHIVE.1"
        curl -sSfL -o "$tc/archive.2" "$ARCHIVE.2"
        cat "$tc/archive.1" "$tc/archive.2" > "$tc/archive.tar.zst"
        rm -f "$tc/archive.1" "$tc/archive.2"
        echo "$ARCHIVE_SHA256  $tc/archive.tar.zst" | sha256sum -c - > /dev/null
        rm -rf "$tc/x"
        mkdir "$tc/x"
        if command -v zstd > /dev/null; then
            zstd -dc "$tc/archive.tar.zst" | tar -xf - -C "$tc/x" "$COMPILER"
        else
            # No zstd program: Python's, from 3.14, or the `zstandard` package.
            python3 - "$tc/archive.tar.zst" "$tc/x" "$COMPILER" <<'PY'
import sys, tarfile
try:
    from compression import zstd
    stream = zstd.open(sys.argv[1], "rb")
except ImportError:
    import zstandard
    stream = zstandard.ZstdDecompressor().stream_reader(open(sys.argv[1], "rb"))
with tarfile.open(fileobj=stream, mode="r|") as tar:
    for member in tar:
        if member.name == sys.argv[3]:
            tar.extract(member, sys.argv[2])
            break
    else:
        sys.exit("the archive has no compiler")
PY
        fi
        mv "$tc/x/$COMPILER" "$tc/rattle"
        rm -rf "$tc/archive.tar.zst" "$tc/x"
        chmod +x "$tc/rattle"
    fi
    if [ ! -f "$tc/source/rattle/library/core/src/lib.rt" ]; then
        rm -rf "$tc/source"
        git clone -q --filter=blob:none --no-checkout "$RATTLE_SOURCE" "$tc/source"
        git -C "$tc/source" sparse-checkout set rattle/library
        git -C "$tc/source" checkout -q "$RATTLE_COMMIT"
    fi
    RATTLE=$tc/rattle
    RATTLE_LIBRARY=$tc/source/rattle/library
fi
lib=$RATTLE_LIBRARY
cd "$root"
# What ran when Orleans was last measured, for -O3 to go by (tools/profile.sh). It changes only the speed.
profile=cli/orleans.profile
[ -f "$profile" ] || profile=/dev/null
"$RATTLE" build --unproved --crate-name orleans --output "$out" \
    --library-crates core,os,access,heap,global,alloc,std -O3 --whole-program --profile "$profile" \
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
