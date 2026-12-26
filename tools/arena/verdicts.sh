#!/bin/bash
# Lean's own verdict on every test in expected.tsv -> lean438.tsv
cd /work/arena/tests
verdict() { out=$(timeout 120 /work/lean/lean-4.38.0-rc2-linux/bin/leanchecker --from-export "$1" 2>&1); rc=$?
  printf '%s\t%s\t%s\n' "$1" "$rc" "$(printf '%s' "$out" | tail -n 1 | tr '\t' ' ' | cut -c1-100)"; }
export -f verdict
cut -f1 ../expected.tsv | xargs -P 6 -I{} bash -c 'verdict {}' | sort > ../lean438.tsv
