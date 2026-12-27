#!/bin/sh
# Orleans, as the Arena runs it, against the Arena's own expected outcomes: tests/arena/expected.tsv,
# taken from the Arena's run of Orleans on pull request 602 (accept, reject, either, or unknown where
# Orleans declined). Lean's checker is no guide for bad-prelude/: it takes any prelude to be Lean's.
# The tests are those `tools/arena.sh build` made in the bench container. Take the bench turn first.
# Run with the entry's eight threads. Use each test's timeout from its Arena YAML and report a
# timeout as a failure. Without a timeout in the YAML the local bound remains 120 seconds.
#
#   tools/arena-expected.sh [BINARY-IN-CONTAINER]
set -eu
root=$(cd "$(dirname "$0")/.." && pwd -P)
bin=${1:-/work/bin/orleans}
docker exec -i orleans-bench python3 -u -c "$(cat "$root/tools/arena/expected.py")" "$bin" \
    < "$root/tests/arena/expected.tsv"
