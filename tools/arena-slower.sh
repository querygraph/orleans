#!/bin/sh
# Which of the Arena's tests take a new build of Orleans much longer than an old one, or end otherwise.
# The other checks look at verdicts, and on 2026-12-27 a build passed them all that took 6 s for a test of
# 0.04 s. The next was much faster on two tests, for it gave up: so this looks at the verdict too.
# Both builds run each test in turn, on 4 threads. A test is named if the new one takes twice as long and
# 100 ms more, each time of two more runs too. Take the bench turn first, or give NICE=10 where others work too.
#
#   tools/arena-slower.sh OLD-BINARY-IN-CONTAINER NEW-BINARY-IN-CONTAINER
set -eu
root=$(cd "$(dirname "$0")/.." && pwd -P)
docker cp "$root/tests/arena/expected.tsv" orleans-bench:/tmp/arena-slower.tsv
docker exec -i orleans-bench nice -n "${NICE:-0}" bash -s "$1" "$2" <<'INNER'
old=$1; new=$2; n=0; slower=0; faster=0; other=0; sum_old=0; sum_new=0
took() { # BINARY FILE: milliseconds and the exit code
  local began=$(date +%s%N) code=0
  timeout 60 "$1" check "$2" 4 --lean=format >/dev/null 2>&1 || code=$?
  echo $((($(date +%s%N) - began) / 1000000)) $code
}
much() { [ "$2" -ge $((2 * $1)) ] && [ "$2" -ge $(($1 + 100)) ]; }
while IFS=$'\t' read -r name want; do
  f=/work/arena/tests/$name.ndjson
  [ -f "$f" ] || { echo "no file: $name"; continue; }
  n=$((n+1)); read -r a x <<< "$(took "$old" "$f")"; read -r b y <<< "$(took "$new" "$f")"
  [ "$x" = "$y" ] || { other=$((other+1)); echo "OTHER VERDICT: $name: exit code $x, now $y"; }
  sum_old=$((sum_old+a)); sum_new=$((sum_new+b))
  if much $a $b; then
    read -r a2 x <<< "$(took "$old" "$f")"; read -r b2 y <<< "$(took "$new" "$f")"
    read -r a3 x <<< "$(took "$old" "$f")"; read -r b3 y <<< "$(took "$new" "$f")"
    if much $a2 $b2 && much $a3 $b3; then slower=$((slower+1)); echo "SLOWER: $name: $a, $a2, $a3 ms, now $b, $b2, $b3 ms"; fi
  elif much $b $a; then
    faster=$((faster+1)); echo "faster: $name: $a ms, now $b ms"
  fi
done < /tmp/arena-slower.tsv
echo "$n tests, $((sum_old/1000)) s with the old build and $((sum_new/1000)) s with the new: $slower much slower, $faster much faster, $other end otherwise"
[ "$slower" = 0 ] && [ "$other" = 0 ]
INNER
