#!/bin/bash
# Run inside orleans-bench, from a copy of tests/review2 with expected.tsv
# from tests/arena beside it. Arguments are absolute paths to Linux binaries.
set -euo pipefail
test "$#" -gt 0
tar -xJf cases.tar.xz
while read -r file digest lean37 lean38; do
  test "$(sha256sum "$file" | cut -c1-16)" = "$digest"
done <verdicts.tsv
for bin in "$@"; do
  n=0
  check() {
    local file=$1 version=$2 expected=$3 rc=0
    timeout 20 "$bin" check "$file" 8 "--lean=$version" >last.log 2>&1 || rc=$?
    if [ "$rc" != "$expected" ]; then
      echo "$bin $file $version expected $expected, saw $rc" >&2
      cat last.log >&2
      exit 1
    fi
    n=$((n+1))
  }
  while read -r file digest lean37 lean38; do
    check "$file" 4.37 "$lean37"
    check "$file" 4.38 "$lean38"
  done <verdicts.tsv
  while read -r name expected; do
    case "$name" in bugs/*|other/*|bad-prelude/*) ;; *) continue ;; esac
    case "$expected" in accept) rc=0 ;; reject) rc=1 ;; *) continue ;; esac
    check "/work/arena/tests/$name.ndjson" format "$rc"
  done <expected.tsv
  echo "$bin passed $n verdict comparisons"
done
