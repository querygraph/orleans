#!/bin/bash
# Do Orleans' two kernels and Lean say the same of wrong declarations? A library has only right ones, and a file ends at its first
# wrong one. So tools/changed-copies.c writes changed copies of the definitions and theorems of an export, by the hundred thousand, and each is
# a question by itself: `orleans compare` asks K2, and K0 about what that accepts, then K0 alone, and tools/each.lean asks Lean 4.38.0-rc2.
#
#   tools/changed-copies.sh BINARY-IN-CONTAINER EXPORT-IN-CONTAINER [SEED [COPIES [EVERY [THREADS]]]]
#
# The export is of format 3.2. COPIES are those of each EVERYth definition or theorem, 1 and 1 by default. Another SEED makes other copies.
# It names each copy of which Orleans and Lean don't say the same, and fails if K2 accepts one that K0 or Lean refuses, or K0 one that Lean refuses.
# What a kernel can't decide with the steps that it has here is counted and says nothing. Lean needs some 12 GB for its own library with copies.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd -P)
box=${ORLEANS_BENCH:-orleans-bench}
bin=${1:?a binary in the container}; export=${2:?an export in the container}; seed=${3:-1}; copies=${4:-1}; every=${5:-1}; threads=${6:-4}
docker exec "$box" mkdir -p /work/changed
docker cp -q "$root/tools/changed-copies.c" "$box:/work/changed/changed-copies.c"
docker cp -q "$root/tools/each.lean" "$box:/work/changed/each.lean"
docker exec -i "$box" nice -n 10 bash -s "$bin" "$export" "$seed" "$copies" "$every" "$threads" <<'INNER'
set -eu
bin=$1; export=$2; seed=$3; copies=$4; every=$5; threads=$6
# A part of each copy's name, and of no other: `changed` is one in Lean's own library.
mark=orleansCopy
cd /work/changed; lean=/work/lean/lean-4.38.0-rc2-linux
gcc -O2 -o changed-copies changed-copies.c
if ! cmp -s each.lean each.built; then
    "$lean/bin/lean" -c each.c each.lean; "$lean/bin/leanc" -O2 -o each each.c -L"$lean/lib/lean" -lLeanExport; cp each.lean each.built
fi
n=$(basename "$export" .ndjson)-$seed
./changed-copies "$export" "$n.ndjson" "$seed" "$copies" "$every"
run() { local to=$1 c=0; shift; "$@" > "$to" 2> "$to.err" || c=$?; echo "$(tail -n 1 "$to")"; [ "$c" = 0 ] || [ "$c" = 4 ] || { echo "$1 ended with $c: $(tail -c 300 "$to.err")"; exit 1; }; }
run "$n.k2" env ORLEANS_KERNELS=first "$bin" compare $mark "$n.ndjson" "$threads"
run "$n.k0" env ORLEANS_KERNELS=k0 "$bin" compare $mark "$n.ndjson" "$threads"
run "$n.lean" ./each $mark "$n.ndjson" "$threads"
rm "$n.ndjson"
# By the number of the copy: what each says, r for a refusal.
awk -v mark=$mark '
    { kind = $0; sub(/.*k/, "", kind); id = $0; sub(".*" mark, "", id); word = $1 == "accepted" ? "a" : $1 == "undecided" ? "u" : $1 == "K2" ? "k" : "" }
    word == "" || $0 !~ (mark "[0-9]+k[0-9]+$") { next }
    { seen[id] = 1; name[id] = $NF; said[FILENAME, id] = word }
    END {
        for (id in seen) {
            b = said[ARGV[1], id]; k0 = said[ARGV[2], id]; l = said[ARGV[3], id]
            kind = id; sub(/.*k/, "", kind)
            k2 = b == "" ? "no" : "yes"
            if (b == "k") { print "K2-NOT-K0", name[id]; bad++ }
            if (k2 == "yes" && l == "") { print "K2-NOT-LEAN", name[id]; bad++ }
            if (k0 == "a" && l == "") { print "K0-NOT-LEAN", name[id]; bad++ }
            if (k0 == "" && l == "a") { print "LEAN-NOT-K0", name[id]; missed++ }
            if (k0 == "a" && l == "a") { both++; of[kind]++ }
            if (k0 == "u" || l == "u") open++
        }
        printf "K0 and Lean both accept %d, one of them can'\''t decide %d, only Lean accepts %d, and %d are wrong\n", both, open, missed, bad
        for (k in of) printf "%d of kind %s; ", of[k], k
        printf "\n"
        exit bad > 0
    }' "$n.k2" "$n.k0" "$n.lean"
INNER
