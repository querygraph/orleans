#!/bin/sh
# Proofs by computation (DESIGN.md 20) where K2 asks its machine at once, in the bench container: tests/computation, made with Lean 4.38.0-rc2, whose own
# checker accepts what is called good- and refuses what is called bad-.
#
#   tools/computation.sh BINARY      (its path in the container)
set -u
root=$(cd "$(dirname "$0")/.." && pwd -P)
box=${ORLEANS_BENCH:-orleans-bench}
bin=${1:?tools/computation.sh BINARY}
wrong=0
for f in "$root"/tests/computation/*.ndjson; do
    n=$(basename "$f")
    case $n in good-*) want=0 ;; *) want=1 ;; esac
    for soon in 0 65536; do
        docker exec -i "$box" sh -c "cat > /tmp/computation.ndjson; ORLEANS_CASES=67108864 ORLEANS_SOON=$soon timeout 100 /work/bin/guard 8 $bin check /tmp/computation.ndjson 2 --lean=4.38" < "$f" > /dev/null 2>&1
        c=$?
        [ $c = $want ] || { echo "$n: exit $c with ORLEANS_SOON=$soon, and Lean's is $want"; wrong=1; }
    done
done
[ $wrong = 0 ] && echo "All as Lean says."
exit $wrong
