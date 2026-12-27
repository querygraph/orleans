#!/bin/sh
# Remake cli/orleans.profile: which calls and which blocks run most when Orleans checks Mathlib. It
# guides Rattle's -O3, which then inlines those calls, keeps what they use in registers and lays the
# usual way out straight. No answer depends on it: a stale profile costs only speed. So remake it for
# a release after a large change, and don't bother otherwise.
#
#   tools/profile.sh [FILE...]    files in the bench container (default: /work/big/mathlib.ndjson)
#
# Rattle has no tool that profiles a program of one's own, only a patch that makes its compiler count its
# own blocks (tools/profile in Rattle). This builds that compiler's `build` step, and with it a copy of
# Orleans that adds its counts to a file as it ends. The calls are counted first, since inlining them
# changes the blocks, which a second build then counts. All on one thread, since the counters aren't
# atomic: about four minutes for Mathlib.
set -eu
root=$(cd "$(dirname "$0")/.." && pwd -P)
rattle=${RATTLE_SOURCE:-$HOME/src/rattle/rattle}
box=${ORLEANS_BENCH:-orleans-bench}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

python3 "$root/tools/profile/compiler.py" "$rattle" "$work/compiler"
mkdir "$work/orleans"
(cd "$root" && COPYFILE_DISABLE=1 tar cf - term/src nat/src export/src kernel/src cli/src tools/arena-build.sh) |
    tar xf - -C "$work/orleans"
python3 "$root/tools/profile/orleans.py" "$work/compiler/counts.rt" "$work/orleans"

docker exec "$box" sh -c 'rm -rf /work/profile && mkdir /work/profile'
COPYFILE_DISABLE=1 tar cf - -C "$work" compiler orleans | docker exec -i "$box" tar xf - -C /work/profile 2>/dev/null
docker exec "$box" nice -n 10 bash -ec '
    export RATTLE=/work/tc/rattle RATTLE_LIBRARY=/work/tc/source/rattle/library
    cd /work/profile/compiler
    mapfile -t crates < crates.args
    $RATTLE build --unproved --crate-name counting --output ../counting --threads 1 \
        --library-crates core,os,access,heap,global,alloc,std "${crates[@]}"
    chmod +x ../counting
    cd ..
    round() { # WHAT: builds Orleans with the profile so far, runs it on the files and writes those lines
        RATTLE=/work/profile/counting sh orleans/tools/arena-build.sh /work/profile/$1.orleans
        rm -f $1.counts
        for file in "${files[@]}"; do
            ORLEANS_COUNTS=/work/profile/$1.counts ./$1.orleans check "$file" 1 --lean=format || true
        done
        ./$1.orleans $1 $1.counts $1.lines
    }
    files=("$@")
    round calls
    cp calls.lines orleans/cli/orleans.profile
    round functions
    cat functions.lines >> orleans/cli/orleans.profile
' bash "${@:-/work/big/mathlib.ndjson}"
docker cp "$box:/work/profile/orleans/cli/orleans.profile" "$root/cli/orleans.profile"
docker exec "$box" rm -rf /work/profile
wc -lc "$root/cli/orleans.profile"
