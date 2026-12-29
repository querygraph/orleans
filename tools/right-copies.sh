#!/bin/bash
# Does K2 ever find a right declaration wrong? No verdict shows it, for K0 is asked then. But it means that K2 had a wrong value, and the next wrong value
# may make a false theorem true. Until 28 December 2026 K2 accepted `False` where the reader had no number left for a set of variables (DESIGN.md
# 17.3): all that asks about wrong declarations was clean then, and here K2 lost 21 of Init's right ones, and hundreds under small limits.
#
#   tools/right-copies.sh BINARY-IN-CONTAINER EXPORT-IN-CONTAINER [SEED [EVERY [THREADS]]]
#
# The export is of format 3.2. tools/changed-copies.c writes copies that are still right: two of each EVERYth definition or theorem with a change of another
# kind each, one with its binders far apart, and two changes of that. The export itself is asked about first. K2 may leave a declaration because its
# steps or its room are used up (reasons 1 and 10) or because it isn't asked (5, 7, 9, 13). For any other reason, or if a file is refused, this fails.
# Run it for a binary of tools/small-limits.sh too: that may decline what K0 alone can't decide.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd -P)
box=${ORLEANS_BENCH:-orleans-bench}
bin=${1:?a binary in the container}; export=${2:?an export in the container}; seed=${3:-1}; every=${4:-1}; threads=${5:-4}
docker exec "$box" mkdir -p /work/changed
docker cp -q "$root/tools/changed-copies.c" "$box:/work/changed/changed-copies.c"
docker exec -i "$box" nice -n 10 bash -s "$bin" "$export" "$seed" "$every" "$threads" <<'INNER'
set -eu
bin=$1; export=$2; seed=$3; every=$4; threads=$5; bad=0
cd /work/changed; gcc -O2 -o changed-copies changed-copies.c
n=$(basename "$export" .ndjson)-right-$seed
ask() {
    local c=0
    ORLEANS_SLOW=1 "$bin" check "$1" "$threads" --lean=format > "$n.said" 2> "$n.err" || c=$?
    grep -a 'gave up, reason' "$n.err" | sed 's/.*reason \([0-9]*\):.*, /\1 /' > "$n.left" || true
    echo "$(basename "$1"): exit $c, $(tail -n 1 "$n.said" | cut -c 1-200); of $(grep -a '^K2: [0-9]* of' "$n.err" | awk '{ n += $4 } END { print n + 0 }') K2 left $(cut -d' ' -f1 "$n.left" | sort -n | uniq -c | awk '{ printf "%s%d for reason %d", s, $1, $2; s = ", " }')"
    [ "$c" = 0 ] || [ "$c" = 2 ] || bad=1
    if grep -Ev '^(1|5|7|9|10|13) ' "$n.left" > "$n.wrong"; then bad=1; echo "found wrong: $(wc -l < "$n.wrong")"; head -n 5 "$n.wrong"; fi
}
ask "$export"
./changed-copies -r "$export" "$n.ndjson" "$seed" 2 "$every"; ask "$n.ndjson"
./changed-copies -p "$export" "$n-far.ndjson" "$seed" 1 "$every"; ask "$n-far.ndjson"
./changed-copies -r "$n-far.ndjson" "$n.ndjson" "$seed" 2 1; ask "$n.ndjson"
rm "$n.ndjson" "$n-far.ndjson" "$n.said" "$n.err" "$n.left" "$n.wrong"
exit $bad
INNER
