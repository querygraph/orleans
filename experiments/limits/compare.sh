#!/bin/bash
# Run in the generated input directory, with six absolute binary paths.
set -euo pipefail
test "$#" = 6
lean=${LEAN_CHECKER:-/work/lean/lean-4.38.0-rc2-linux/bin/leanchecker}
run() {
    local code=0
    timeout 10 "$@" >last-result.log 2>&1 || code=$?
    if [ "$code" -gt 1 ]; then
        cat last-result.log >&2
        exit 1
    fi
    if [ "$code" = 1 ] && ! grep -q 'expBudgetTest' last-result.log; then
        echo "Failure before target declaration in $f" >&2
        cat last-result.log >&2
        exit 1
    fi
    printf '\t%s' "$code"
}
printf 'case\tlean\tk0\tdefault\tpacked\tstrict\tstrict2\tnative\tcounts\n'
for f in *.ndjson; do
    printf '%s' "${f%.ndjson}"
    run "$lean" --from-export "$f"
    run env ORLEANS_K0=1 "$1" check "$f" 8 --lean=format
    for exe in "$@"; do
        run "$exe" check "$f" 8 --lean=format
    done
    printf '\n'
done
