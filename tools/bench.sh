#!/bin/sh
# Measure Orleans beside slean and Gruszka, all three built for release in one x86-64 Linux
# container on the same file (GOALS.md, Measuring).
#
#   tools/bench.sh sync                    copy the references' sources in, build them, note their revisions
#   tools/bench.sh input FILE.ndjson       copy an export into the container (Colima shares no folder)
#   tools/bench.sh read [NAME] [ROUNDS]    time reading /work/exports/NAME.ndjson: interleaved, minimum and median
#   tools/bench.sh check [NAME] [ROUNDS]   time each kernel's whole check on one thread and on all: the best round
#   tools/bench.sh fuzz FILE.ndjson        run the reader over damaged copies of the file's start: none may crash
#
# NAME defaults to Lean and ROUNDS to 7. `read` builds Orleans first, with `rat build --release`.
set -eu
root=$(cd "$(dirname "$0")/.." && pwd -P)
home=${ORLEANS_REFERENCES:-$HOME/src/lean}
rat=${RAT:-$HOME/src/rat/target/release/rat}
box=${ORLEANS_BENCH:-orleans-bench}

up() {
    if ! docker exec "$box" true 2>/dev/null; then
        docker rm -f "$box" >/dev/null 2>&1 || true
        docker run -d --name "$box" -v orleans-bench-work:/work rust:1-trixie sleep infinity >/dev/null
    fi
    docker exec "$box" mkdir -p /work/exports /work/src /work/bin
}

case ${1:-} in
sync)
    up
    for name in slean gruszka; do
        docker exec "$box" rm -rf "/work/src/$name"
        tar cf - -C "$home" --exclude target --exclude .git "$name" | docker exec -i "$box" tar xf - -C /work/src
        git -C "$home/$name" rev-parse --short=12 HEAD | docker exec -i "$box" sh -c "cat > /work/src/$name.revision"
    done
    docker exec "$box" sh -ec '
        cd /work/src/slean && CARGO_TARGET_DIR=/work/target/slean cargo build --quiet --release -p slean-kernel --bin slean-kcheck
        cp /work/target/slean/release/slean-kcheck /work/bin/
        cd /work/src/gruszka && CARGO_TARGET_DIR=/work/target/gruszka cargo build --quiet --release
        cp /work/target/gruszka/release/gruszka /work/bin/
        [ -x /work/bin/susz ] || cargo install --quiet susz --root /work
        echo "slean $(cat /work/src/slean.revision), gruszka $(cat /work/src/gruszka.revision), $(/work/bin/susz --version 2>/dev/null || echo susz)"'
    ;;
input)
    up
    docker cp "$2" "$box:/work/exports/$(basename "$2")"
    ;;
read)
    up
    name=${2:-Lean}
    rounds=${3:-7}
    (cd "$root" && "$rat" build --release >/dev/null)
    docker cp "$root/cli/.rat/orleans" "$box:/work/bin/orleans"
    docker exec "$box" sh -ec '
        cd /work; file=exports/'"$name"'.ndjson; rounds='"$rounds"'
        echo "$file, $(nproc) processors, slean $(cat src/slean.revision), gruszka $(cat src/gruszka.revision)"
        run() { # label, command: appends the milliseconds to /tmp/bench.label
            label=$1; shift
            start=$(date +%s%N); "$@" >/dev/null 2>&1; code=$?; end=$(date +%s%N)
            echo "$(( (end - start) / 1000000 )) $code" >> /tmp/bench.$label
        }
        rm -f /tmp/bench.*
        round=0
        while [ $round -le $rounds ]; do
            run orleans bin/orleans stat $file
            run orleans1 bin/orleans stat $file 1
            run slean bin/slean-kcheck $file --read-only
            run susz bin/susz pack $file /tmp/packed.susz
            # The first round only warms the file and the programs.
            [ $round -gt 0 ] || rm -f /tmp/bench.*
            round=$((round + 1))
        done
        for label in orleans orleans1 slean susz; do
            sort -n /tmp/bench.$label | awk -v label=$label "{ t[NR] = \$1; if (\$2 != 0) bad = 1 } END { printf \"%-9s min %5d ms  median %5d ms%s\n\", label, t[1], t[int((NR + 1) / 2)], bad ? \"  (a run failed)\" : \"\" }"
        done'
    ;;
check)
    # Each kernel's whole check, on one thread and on all: wall seconds, the best of the rounds.
    up
    name=${2:-Lean}
    rounds=${3:-2}
    (cd "$root" && "$rat" build --release >/dev/null)
    docker cp "$root/cli/.rat/orleans" "$box:/work/bin/orleans"
    docker exec "$box" sh -ec '
        cd /work; file=exports/'"$name"'.ndjson; rounds='"$rounds"'; all=$(nproc)
        echo "$file, $all processors, slean $(cat src/slean.revision), gruszka $(cat src/gruszka.revision), load $(cut -d" " -f1 /proc/loadavg)"
        run() { # label, command: prints the best wall time and what the program said
            label=$1; shift; best=
            round=0
            while [ $round -lt $rounds ]; do
                start=$(date +%s%N); said=$("$@" 2>&1 | tail -1 | cut -c1-60); end=$(date +%s%N)
                ms=$(( (end - start) / 1000000 ))
                if [ -z "$best" ] || [ $ms -lt $best ]; then best=$ms; fi
                round=$((round + 1))
            done
            printf "%-12s %7d ms   %s\n" "$label" "$best" "$said"
        }
        run "orleans 1" bin/orleans check $file 1
        run "orleans $all" bin/orleans check $file $all
        run "slean 1" bin/slean-kcheck $file -j 1
        run "slean $all" bin/slean-kcheck $file -j $all
        run "gruszka 1" bin/gruszka $file 1
        run "gruszka $all" bin/gruszka $file $all'
    ;;
fuzz)
    up
    (cd "$root" && "$rat" build --release >/dev/null)
    docker cp "$root/cli/.rat/orleans" "$box:/work/bin/orleans"
    made=$(mktemp -d)
    "$root/tools/mutate.py" "$2" "$made/fuzz"
    docker exec "$box" rm -rf /tmp/fuzz
    tar cf - -C "$made" fuzz | docker exec -i "$box" tar xf - -C /tmp
    rm -rf "$made"
    docker exec "$box" sh -c '
        cd /tmp/fuzz; crashes=0; read=0; declined=0
        for file in *.ndjson; do for threads in 1 3; do
            /work/bin/orleans stat $file $threads >/dev/null 2>&1; code=$?
            case $code in 0) read=$((read + 1)) ;; 2) declined=$((declined + 1)) ;; *) crashes=$((crashes + 1)); echo "crash: $file on $threads threads, exit $code" ;; esac
        done; done
        echo "$read read, $declined declined, $crashes crashed"; [ $crashes -eq 0 ]'
    ;;
*)
    sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'
    exit 2
    ;;
esac
