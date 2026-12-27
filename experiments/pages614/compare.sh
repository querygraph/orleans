#!/bin/bash
# Run under the shared VM turn in orleans-bench.
set -euo pipefail
if [[ $# != 4 ]]; then
    echo "usage: $0 PIN CANDIDATE PARALLEL_INIT AITP" >&2
    exit 2
fi
export AITP_THREADS=8
unset ORLEANS_CHUNK ORLEANS_SLOW ORLEANS_K1 ORLEANS_K0 ORLEANS_TRACE ORLEANS_K2 ORLEANS_PART
input=/work/big/mathlib.ndjson
for binary in "$1" "$2" "$3" "$4" "$4" "$3" "$2" "$1"; do
    echo RUN "$binary" "$(date -u +%T)" "$(cut -d' ' -f1-3 /proc/loadavg)"
    args=(check "$input" 8 --lean=format)
    if [[ "$binary" == "$4" ]]; then
        args=("$input")
    fi
    /usr/bin/time -f "TIME $binary %e %U %S %M" /work/bin/guarded.sh 20 "$binary" "${args[@]}"
done
