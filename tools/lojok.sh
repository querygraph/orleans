#!/bin/bash
# lojok's test files (github.com/pmatos/lojok, MIT): 3,336 small exports, each with the verdict that it should get.
# They are odder than the Arena's: malformed JSON, numbers at Lean's limits, blocks without recursors. On
# 2026-12-27 they showed a crash that nothing else of ours had.
#
#   tools/lojok.sh check BINARY-IN-CONTAINER [SECONDS]    what differs from lojok's verdicts and isn't in tests/lojok/known.tsv
#   tools/lojok.sh record BINARY-IN-CONTAINER [SECONDS]   write known.tsv: file, Orleans's answer, that of the format's Lean
#
# Where Orleans and lojok differ, Lean is asked (4.37.0 for format 3.1, 4.38.0-rc2 for 3.2), and only its word counts. Then
# the files of format 3.2 go through both kernels: K2 may take nothing that K0 refuses. One process, four minutes. It fails if a
# verdict is new and wrong, or an answer isn't one.
set -euo pipefail
COMMIT=ddfda79
root=$(cd "$(dirname "$0")/.." && pwd -P)
box=${ORLEANS_BENCH:-orleans-bench}
mode=${1:?check or record}; bin=${2:?a binary in the container}; seconds=${3:-20}
from=${LOJOK:-$HOME/src/lean/lojok-tests}
known=$root/tests/lojok/known.tsv
work=$(mktemp -d); trap 'rm -r "$work"' EXIT
if [ ! -d "$from" ]; then
    git clone -q --filter=blob:none --no-checkout https://github.com/pmatos/lojok.git "$from"
    git -C "$from" sparse-checkout set tests
fi
git -C "$from" checkout -q "$COMMIT"
# FILE <tab> accept or reject <tab> 3.1 or 3.2, of each file that has a verdict.
(cd "$from" && find tests -name '*.ndjson' | sort | while read -r f; do
    [ -f "${f%.ndjson}.yaml" ] || continue
    want=$(sed -n 's/^outcome: *\([a-z]*\).*/\1/p' "${f%.ndjson}.yaml" | head -1)
    case $(head -c 600 "$f" | LC_ALL=C tr -d ' \n') in *'"format":{"version":"3.1.0"'*) v=3.1 ;; *) v=3.2 ;; esac
    printf '%s\t%s\t%s\n' "$f" "$want" "$v"
done) > "$work/list.tsv"
docker exec "$box" mkdir -p /tmp/lojok
(cd "$from" && COPYFILE_DISABLE=1 tar czf - tests) | docker exec -i "$box" tar -xzf - -C /tmp/lojok
docker cp -q "$work/list.tsv" "$box:/tmp/lojok/list.tsv"
docker exec -i "$box" nice -n 10 bash -s "$bin" "$seconds" > "$work/ours.tsv" <<'INNER'
cd /tmp/lojok
answer() { case $1 in 0) echo accept ;; 1) echo reject ;; 2) echo decline ;; 124) echo timeout ;; *) echo "exit-$1" ;; esac; }
while IFS=$'\t' read -r f want v; do
    c=0; timeout "$2" "$1" check "$f" 1 --lean=format > /dev/null 2>&1 || c=$?
    b=-
    if [ "$v" = 3.2 ]; then
        k=0; ORLEANS_KERNELS=both timeout "$2" "$1" check "$f" 1 --lean=format > /dev/null 2>&1 || k=$?
        case $k in 0|1|2) ;; 4) b=k2-alone ;; 124) b=both-timeout ;; *) b="both-exit-$k" ;; esac
    fi
    printf '%s\t%s\t%s\t%s\t%s\n' "$f" "$(answer $c)" "$want" "$v" "$b"
done < list.tsv
INNER
[ "$(wc -l < "$work/ours.tsv")" = "$(wc -l < "$work/list.tsv")" ] || { echo "not every file was run"; exit 1; }
awk -F'\t' '$2 != $3' "$work/ours.tsv" > "$work/differ.tsv"
if [ "$mode" = check ]; then
    awk -F'\t' 'NR == FNR { old[$1] = $2; next } old[$1] != $2' "$known" "$work/differ.tsv" > "$work/ask.tsv"
else
    cp "$work/differ.tsv" "$work/ask.tsv"
fi
docker cp -q "$work/ask.tsv" "$box:/tmp/lojok/ask.tsv"
docker exec -i "$box" nice -n 10 bash -s > "$work/asked.tsv" <<'INNER'
cd /tmp/lojok
while IFS=$'\t' read -r f got want v both; do
    case $v in 3.1) l=lean-4.37.0 ;; *) l=lean-4.38.0-rc2 ;; esac
    c=0; timeout 60 /work/lean/$l-linux/bin/leanchecker --from-export "$f" > /dev/null 2>&1 || c=$?
    case $c in 0) lean=accept ;; 1) lean=reject ;; 124) lean=timeout ;; *) lean="exit-$c" ;; esac
    [ "$got" = "$lean" ] || printf '%s\t%s\t%s\n' "$f" "$got" "$lean"
done < ask.tsv
INNER
awk -F'\t' '$5 != "-" && $5 != "both-timeout" { print $1 "\t" $5 }' "$work/ours.tsv" > "$work/both.tsv"
echo "$(wc -l < "$work/list.tsv" | tr -d ' ') files, $(awk -F'\t' '$2 == $3' "$work/ours.tsv" | wc -l | tr -d ' ') as lojok says"
echo "$(awk -F'\t' '$5 == "both-timeout"' "$work/ours.tsv" | wc -l | tr -d ' ') where both kernels together take over $seconds s: nothing is known of K2 there"
if [ "$mode" = record ]; then
    mkdir -p "$(dirname "$known")"
    LC_ALL=C sort "$work/asked.tsv" > "$known"
    echo "$(wc -l < "$known" | tr -d ' ') not as Lean says, written to $known:"
    cut -f2,3 "$known" | sort | uniq -c
    cat "$work/both.tsv"
    exit 0
fi
sed 's/^/NEW, not as Lean says: /' "$work/asked.tsv"
sed 's/^/BOTH KERNELS: /' "$work/both.tsv"
awk -F'\t' 'NR == FNR { if ($2 != $3) now[$1] = $2; next } !($1 in now) { print "now as lojok says: " $1 }' "$work/ours.tsv" "$known"
[ ! -s "$work/asked.tsv" ] && [ ! -s "$work/both.tsv" ]
