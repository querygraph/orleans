#!/bin/bash
set -euo pipefail
if [[ $# != 3 ]]; then
    echo "usage: $0 INITIAL COMBINED AITP" >&2
    exit 2
fi
unset ORLEANS_SLOW ORLEANS_TRACE ORLEANS_K0 ORLEANS_K1 ORLEANS_K2 ORLEANS_PART ORLEANS_CHUNK
export AITP_THREADS=8
input=/work/big/mathlib.ndjson
for executable in "$1" "$2" "$3" "$3" "$2" "$1" "$2" "$1" "$3" "$3" "$1" "$2"; do
    echo RUN "$executable" "$(date -u +%T)" "$(cut -d' ' -f1-3 /proc/loadavg)"
    args=(check "$input" 8 --lean=format)
    if [[ $executable == "$3" ]]; then
        args=("$input")
    fi
    /usr/bin/time -f "TIME $executable %e %U %S %M" /work/bin/guarded.sh 20 "$executable" "${args[@]}"
done
