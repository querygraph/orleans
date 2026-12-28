#!/bin/sh
# Orleans, as the Arena runs it, against the Arena's own expected outcomes: tests/arena/expected.tsv,
# taken from the Arena's run of Orleans on pull request 602 (accept, reject, either, or unknown where
# Orleans declined). Lean's checker is no guide for bad-prelude/: it takes any prelude to be Lean's.
# The tests are those `tools/arena.sh build` made in the bench container. Take the bench turn first.
# Only a case already marked unknown may be declined. A timeout always fails.
# A test that takes 5 s or more is named, whatever its answer: the Arena kills some after 30.
# NICE=10 leaves the processors to others first.
#
#   [THREADS=4] [NICE=0] tools/arena-expected.sh [BINARY-IN-CONTAINER]
set -eu
root=$(cd "$(dirname "$0")/.." && pwd -P)
bin=${1:-/work/bin/orleans}
table=$root/tests/arena/expected.tsv
awk -F '\t' '
  NF != 2 || !length($1) || seen[$1]++ || $2 !~ /^(accept|reject|either|unknown)$/ {
    print "Bad Arena expectation:", $0; bad++
  }
  END { if (!NR || bad) exit 1 }
' "$table"
docker cp "$table" orleans-bench:/tmp/arena-expected.tsv
docker exec -i orleans-bench nice -n "${NICE:-0}" bash -s "$bin" "${THREADS:-4}" <<'INNER'
bin=$1; threads=$2; bad=0; n=0; none=0; slow=0
while IFS=$'\t' read -r name want || [ -n "$name" ]; do
  f=/work/arena/tests/$name.ndjson
  [ -f "$f" ] || { echo "no file: $name"; bad=$((bad+1)); continue; }
  began=$(date +%s%N)
  timeout 120 "$bin" check "$f" "$threads" --lean=format >/dev/null 2>&1 && c=0 || c=$?
  took=$((($(date +%s%N) - began) / 1000000))
  [ $took -lt 5000 ] || { slow=$((slow+1)); echo "SLOW: $name took $took ms"; }
  case $c in 0) got=accept;; 1) got=reject;; 2) got=decline;; 124) got=timeout;; *) got="crash($c)";; esac
  n=$((n+1))
  case $got in
    decline|timeout)
      none=$((none+1))
      echo "no verdict: $name ($got, the Arena expects $want)"
      if [ "$got" != decline ] || [ "$want" != unknown ]; then bad=$((bad+1)); fi;;
    crash*) bad=$((bad+1)); echo "CRASH: $name $got";;
    *) if [ "$want" != either ] && [ "$want" != unknown ] && [ "$got" != "$want" ]; then bad=$((bad+1)); echo "WRONG: $name: $got, the Arena expects $want"; fi;;
  esac
done < /tmp/arena-expected.tsv
echo "$n tests: $bad wrong, $none without a verdict, $slow of 5 s or more"
[ "$n" -gt 0 ] && [ "$bad" = 0 ]
INNER
