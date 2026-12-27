#!/bin/bash
# Run inside orleans-bench after acquiring the shared turn. Supply the
# baseline, candidate, AITP and release slean binaries in that order.
set -euo pipefail
if [[ $# != 4 && $# != 2 ]]; then
    echo "usage: $0 BASELINE CANDIDATE AITP SLEAN" >&2
    echo "       $0 CANDIDATE AITP" >&2
    exit 2
fi
input=/work/big/mathlib.ndjson
export AITP_THREADS=8
unset ORLEANS_SLOW ORLEANS_TRACE ORLEANS_KERNELS ORLEANS_BUDGET
run_checker() {
    local label=$1
    shift
    echo "RUN $label $(date -u +%T) $(cut -d' ' -f1-3 /proc/loadavg)"
    /usr/bin/time -f "TIME $label %e %U %S %M" /work/bin/guarded.sh 20 "$@"
}
if [[ $# == 2 ]]; then
    run_checker ranks "$1" check "$input" 8 --lean=format
    run_checker aitp "$2" "$input"
    run_checker aitp "$2" "$input"
    run_checker ranks "$1" check "$input" 8 --lean=format
    exit 0
fi
run_checker base "$1" check "$input" 8 --lean=format
run_checker ranks "$2" check "$input" 8 --lean=format
run_checker aitp "$3" "$input"
run_checker release "$4" check "$input" -j 8
run_checker release "$4" check "$input" -j 8
run_checker aitp "$3" "$input"
run_checker ranks "$2" check "$input" 8 --lean=format
run_checker base "$1" check "$input" 8 --lean=format
