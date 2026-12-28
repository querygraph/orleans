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
# NICE=10 leaves the processors to others first.
set -eu
root=$(cd "$(dirname "$0")/.." && pwd -P)
box=${ORLEANS_BENCH:-orleans-bench}
bin=${ORLEANS_BIN:-/work/bin/orleans}
cases=$root/tests/review2
# The files stay in a folder that has the archive's checksum in its name and is made once: two runs
# side by side used to take each other's files away.
dir=/tmp/review2-$(cksum < "$cases/cases.tar.xz" | tr ' ' -)
if ! docker exec "$box" test -d "$dir"; then
    docker exec -i "$box" sh -c "mkdir $dir.$$ && tar -xJf - -C $dir.$$ && mv -T $dir.$$ $dir" < "$cases/cases.tar.xz"
fi
case ${1:-check} in
record)
    # Keep the previous reference if Docker stops or either checker fails to
    # answer. Put the temporary file beside it so the final rename is atomic.
    next=$(mktemp "$cases/.verdicts.XXXXXXXX")
    trap 'rm -f "$next"' EXIT
    docker exec "$box" sh -c '
        cd '"$dir"'
        for f in *.ndjson; do
            timeout 120 /work/lean/lean-4.37.0-linux/bin/leanchecker --from-export $f >/dev/null 2>&1 && a=0 || a=$?
            timeout 120 /work/lean/lean-4.38.0-rc2-linux/bin/leanchecker --from-export $f >/dev/null 2>&1 && b=0 || b=$?
            printf "%s\t%s\t%s\t%s\n" "$f" "$(sha256sum $f | cut -c1-16)" $a $b
        done' > "$next"
    awk -F '\t' '
        NF != 4 || !length($1) || seen[$1]++ || length($2) != 16 || $2 !~ /^[0-9a-f]+$/ ||
            $3 !~ /^[01]$/ || $4 !~ /^[01]$/ { print "Bad reference:", $0; bad++ }
        END { if (!NR || bad) exit 1 }
    ' "$next"
    chmod 644 "$next"
    mv "$next" "$cases/verdicts.tsv"
    cut -f3,4 "$cases/verdicts.tsv" | sort | uniq -c
    ;;
check)
    answers=$(mktemp)
    trap 'rm -f "$answers"' EXIT
    docker exec "$box" nice -n "${NICE:-0}" sh -c "
        cd $dir
        echo \"# \$(sha256sum $bin | cut -c1-16) $bin\"
        for f in *.ndjson; do
            timeout 120 $bin check \$f 1 --lean=4.37 >/dev/null 2>&1 && a=0 || a=\$?
            timeout 120 $bin check \$f 1 --lean=4.38 >/dev/null 2>&1 && b=0 || b=\$?
            printf '%s\t%s\t%s\t%s\n' \"\$f\" \"\$(sha256sum \$f | cut -c1-16)\" \$a \$b
        done" > "$answers"
    # A one-sided diff misses a deleted result. Account for every input by
    # name and digest, even when one of its verdicts is an allowed decline.
    awk -F '\t' '
        FILENAME == ARGV[1] {
            if (NF != 4 || $1 in expected || $3 !~ /^[01]$/ || $4 !~ /^[01]$/) {
                print "Bad reference:", $0; bad++; next
            }
            expected[$1] = $0; n++; next
        }
        FILENAME == ARGV[2] { allowed[$0] = 1; next }
        /^# / { print; next }
        {
            split(expected[$1], lean, FS)
            if (seen[$1]++ || !length(lean[1]) || NF != 4 || $2 != lean[2] ||
                ($0 != expected[$1] && (!($0 in allowed) ||
                    ($3 != 2 && $3 != lean[3]) || ($4 != 2 && $4 != lean[4])))) {
                print "DIFFERS:", $0; bad++
            }
        }
        END {
            for (f in expected) if (!(f in seen)) { print "MISSING:", f; bad++ }
            if (bad || !n) exit 1
            print "Orleans says what both Leans say on " n " cases."
        }
    ' "$cases/verdicts.tsv" "$cases/declines.tsv" "$answers"
    ;;
*)
    sed -n '2,10p' "$0"; exit 2
    ;;
esac
