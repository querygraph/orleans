#!/bin/sh
# The cases of ASTRA-REVIEW2.md, each asked of Lean 4.37 and of Lean 4.38, and of Orleans as each.
#
#   tools/cases.sh record   write tests/review2/verdicts.tsv from what the two Leans say now
#   tools/cases.sh check    Orleans as each Lean against verdicts.tsv; fails on any difference
#
# verdicts.tsv has, for each file of tests/review2/cases.tar.xz: its SHA-256's start, and the exit
# code of `leanchecker --from-export` of Lean 4.37.0 and of 4.38.0-rc2 (0 accepts, 1 rejects).
# Neither Lean reads a file's first line, so each is asked about every file. A case that Orleans
# declines (exit code 2) fails the check too, unless tests/review2/declines.tsv lists it.
set -eu
root=$(cd "$(dirname "$0")/.." && pwd -P)
box=${ORLEANS_BENCH:-orleans-bench}
bin=${ORLEANS_BIN:-/work/bin/orleans}
cases=$root/tests/review2
docker exec "$box" sh -c 'rm -rf /tmp/review2 && mkdir -p /tmp/review2'
docker exec -i "$box" tar -xJf - -C /tmp/review2 < "$cases/cases.tar.xz"
case ${1:-check} in
record)
    docker exec "$box" sh -c '
        cd /tmp/review2
        for f in *.ndjson; do
            timeout 120 /work/lean/lean-4.37.0-linux/bin/leanchecker --from-export $f >/dev/null 2>&1 && a=0 || a=$?
            timeout 120 /work/lean/lean-4.38.0-rc2-linux/bin/leanchecker --from-export $f >/dev/null 2>&1 && b=0 || b=$?
            printf "%s\t%s\t%s\t%s\n" "$f" "$(sha256sum $f | cut -c1-16)" $a $b
        done' > "$cases/verdicts.tsv"
    cut -f3,4 "$cases/verdicts.tsv" | sort | uniq -c
    ;;
check)
    touch "$cases/declines.tsv"
    docker exec "$box" sh -c "
        cd /tmp/review2
        echo \"# \$(sha256sum $bin | cut -c1-16) $bin\"
        for f in *.ndjson; do
            timeout 120 $bin check \$f 1 --lean=4.37 >/dev/null 2>&1 && a=0 || a=\$?
            timeout 120 $bin check \$f 1 --lean=4.38 >/dev/null 2>&1 && b=0 || b=\$?
            printf '%s\t%s\t%s\t%s\n' \"\$f\" \"\$(sha256sum \$f | cut -c1-16)\" \$a \$b
        done" > /tmp/orleans-cases.$$
    head -1 /tmp/orleans-cases.$$
    grep -v '^#' /tmp/orleans-cases.$$ | diff "$cases/verdicts.tsv" - > /tmp/orleans-cases.diff.$$ && same=1 || same=0
    bad=0
    if [ $same = 0 ]; then
        # Lines of Orleans that differ, less the declines that are listed.
        grep '^>' /tmp/orleans-cases.diff.$$ | cut -c3- | while IFS= read -r line; do
            grep -qxF "$line" "$cases/declines.tsv" || echo "DIFFERS: $line"
        done > /tmp/orleans-cases.bad.$$
        bad=$(wc -l < /tmp/orleans-cases.bad.$$ | tr -d ' ')
        cat /tmp/orleans-cases.bad.$$
    fi
    n=$(wc -l < "$cases/verdicts.tsv" | tr -d ' ')
    rm -f /tmp/orleans-cases.$$ /tmp/orleans-cases.diff.$$ /tmp/orleans-cases.bad.$$
    if [ "$bad" != 0 ]; then
        echo "$bad of $n cases differ from Lean."
        exit 1
    fi
    echo "Orleans says what both Leans say on $n cases."
    ;;
*)
    sed -n '2,10p' "$0"; exit 2
    ;;
esac
