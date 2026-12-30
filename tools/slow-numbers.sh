#!/bin/bash
# Do Orleans' two kernels and Lean say the same of equations between numbers that take many steps to find, with powers too large for Lean where a function
# drops them? A library has hardly any, and K0 goes a way of its own there (DESIGN.md 17.8). tools/slow-numbers.lean makes equations at random, right and
# wrong, asks Lean's kernel about each and puts them all into one file, and `orleans compare` asks K0 and K2 about each by itself.
#
#   tools/slow-numbers.sh BINARY-IN-CONTAINER [SEED [COUNT [LEAN]]]
#
# 4,000 equations by default, which take a minute and a half on one thread. Another SEED makes others. LEAN is 4.38.0-rc2, or 4.37.0 for format 3.1.
# It names each equation of which K0 and Lean don't say the same, or which K2 takes and Lean refuses, and fails then.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd -P)
box=${ORLEANS_BENCH:-orleans-bench}
bin=${1:?a binary in the container}; seed=${2:-1}; count=${3:-4000}; version=${4:-4.38.0-rc2}
docker exec "$box" mkdir -p /work/slow
docker cp -q "$root/tools/slow-numbers.lean" "$box:/work/slow/Slow.lean"
docker exec -i "$box" nice -n 10 bash -s "$bin" "$seed" "$count" "$version" <<'INNER'
set -eu
bin=$1; seed=$2; count=$3; version=$4
cd /work/slow; lean=/work/lean/lean-$version-linux; n=$version-$seed; mkdir -p "$n"
SEED=$seed COUNT=$count NAMES=/work/slow/$n.lean "$lean/bin/lean" -j1 -o "$n/Slow.olean" Slow.lean > "$n.log" 2>&1 || { tail -n 20 "$n.log"; exit 1; }
PATH=$lean/bin:$PATH LEAN_PATH=$lean/lib/lean:$n leanexport Slow -- $(cut -d' ' -f2 "$n.lean") > "$n.ndjson"
run() { local to=$1 c=0; shift; "$@" > "$to" 2> "$to.err" || c=$?; [ "$c" = 0 ] || [ "$c" = 4 ] || { echo "$to: ended with $c: $(tail -c 300 "$to.err")"; exit 1; }; }
rules=--lean=$(echo "$version" | cut -d. -f1,2)
run "$n.k2" env ORLEANS_KERNELS=first "$bin" compare orleansCopy "$n.ndjson" 1 "$rules"
run "$n.k0" env ORLEANS_KERNELS=k0 "$bin" compare orleansCopy "$n.ndjson" 1 "$rules"
rm "$n.ndjson"
awk '
    $NF !~ /orleansCopy[0-9]+k[01]$/ { next }
    { said[FILENAME, $NF] = $1 }
    FILENAME == ARGV[1] { names[++all] = $NF }
    END {
        for (i = 1; i <= all; i++) {
            name = names[i]; l = said[ARGV[1], name]; k0 = said[ARGV[2], name]; k2 = said[ARGV[3], name]
            if (l == "undecided" || k0 == "undecided") { open++; continue }
            if (name ~ /k0$/ && (l == "accepted" || k0 == "accepted" || k2 != "")) { print "FALSE", name, "Lean:", l, "K0:", k0, "K2:", k2; bad++ }
            else if (l == "accepted" && k0 != "accepted") { print "LEAN-NOT-K0", name; bad++ }
            else if (l != "accepted" && k0 == "accepted") { print "K0-NOT-LEAN", name; bad++ }
            else if (l != "accepted" && k2 != "") { print "K2-NOT-LEAN", name; bad++ }
            if (l == "accepted") { right++; if (k2 != "") fast++ } else if (name ~ /k1$/) large++
        }
        printf "%d equations: Lean accepts %d, of which K2 takes %d alone, and refuses %d true ones for a number; %d undecided, %d otherwise than Lean\n", all, right, fast, large, open, bad
        exit bad > 0 || all == 0
    }' "$n.lean" "$n.k0" "$n.k2"
INNER
