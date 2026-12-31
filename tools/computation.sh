#!/bin/sh
# Proofs by computation (DESIGN.md 20) where K2 asks its machine at once, in the bench container: tests/computation, made with Lean 4.38.0-rc2, whose own
# checker accepts what is called good- and refuses what is called bad-. A name that ends with -at-N is asked with LEAN_NAT_MAX_SIZE=N, as Lean was:
# without it Lean accepts all of those.
#
#   tools/computation.sh BINARY      (its path in the container)
set -u
root=$(cd "$(dirname "$0")/.." && pwd -P)
box=${ORLEANS_BENCH:-orleans-bench}
bin=${1:?tools/computation.sh BINARY}
# Two of these at once don't share a file.
tmp=/tmp/computation-$$.ndjson
wrong=0
for f in "$root"/tests/computation/*.ndjson; do
    n=$(basename "$f")
    case $n in good-*) want=0 ;; *) want=1 ;; esac
    case $n in *-at-*) limit=${n%.ndjson}; limit="LEAN_NAT_MAX_SIZE=${limit##*-at-}" ;; *) limit= ;; esac
    for soon in 0 65536; do
        docker exec -i "$box" sh -c "cat > $tmp; $limit ORLEANS_CASES=67108864 ORLEANS_SOON=$soon timeout 100 /work/bin/guard 8 $bin check $tmp 2 --lean=4.38" < "$f" > /dev/null 2>&1
        c=$?
        [ $c = $want ] || { echo "$n: exit $c with ORLEANS_SOON=$soon${limit:+ and $limit}, and Lean's is $want"; wrong=1; }
    done
done
docker exec "$box" rm -f "$tmp"
[ $wrong = 0 ] && echo "All as Lean says."
exit $wrong
