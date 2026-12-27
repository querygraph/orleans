#!/bin/bash
# In orleans-bench, after taking the turn. Arguments are executable paths.
set -euo pipefail
reverse=no
if [[ ${1:-} == --reverse ]]; then
    reverse=yes
    shift
fi
if [[ $# != 3 ]]; then
    echo "usage: $0 [--reverse] BASE CANDIDATE AITP" >&2
    exit 2
fi
export AITP_THREADS=8
unset ORLEANS_SLOW ORLEANS_TRACE ORLEANS_K0 ORLEANS_K1 ORLEANS_K2 ORLEANS_PART
input=/work/big/mathlib.ndjson
run_checker() {
    local name=$1
    shift
    echo "RUN $name $(date -u +%T) $(cut -d' ' -f1-3 /proc/loadavg)"
    /usr/bin/time -f "TIME $name %e %U %S %M" /work/bin/guarded.sh 20 "$@"
}
if [[ $reverse == yes ]]; then
    run_checker aitp "$3" "$input"
    run_checker candidate "$2" check "$input" 8 --lean=format
    run_checker candidate "$2" check "$input" 8 --lean=format
    run_checker aitp "$3" "$input"
    exit 0
fi
run_checker base "$1" check "$input" 8 --lean=format
run_checker leaf "$2" check "$input" 8 --lean=format
run_checker aitp "$3" "$input"
run_checker aitp "$3" "$input"
run_checker leaf "$2" check "$input" 8 --lean=format
run_checker base "$1" check "$input" 8 --lean=format
