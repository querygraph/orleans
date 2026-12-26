#!/bin/bash
# Orleans on every test in expected.tsv, four at a time -> orleans.tsv (file, exit code, seconds,
# what it said), then all.tsv: file, expected, Lean's exit code, Orleans's exit code, seconds.
cd /work/arena/tests
BIN=${1:-/work/bin/orleans}
one() { f=$1; t=$(mktemp); s=$(date +%s%N); timeout 120 "$BIN" check "$f" 4 --lean=format >"$t" 2>&1; c=$?; e=$(date +%s%N)
  out=$(head -1 "$t" | tr '\t' ' ' | cut -c1-120); rm -f "$t"
  ms=$(( (e - s) / 1000000 )); printf '%s\t%s\t%d.%03d\t%s\n' "$f" "$c" $((ms / 1000)) $((ms % 1000)) "$out"; }
export -f one; export BIN
cut -f1 ../expected.tsv | xargs -P 4 -I{} bash -c 'one {}' | sort > ../orleans.tsv
join -t $'\t' <(sort ../expected.tsv) <(cut -f1,2 ../lean438.tsv | sort) | join -t $'\t' - <(cut -f1,2,3 ../orleans.tsv) > ../all.tsv
echo "count expected lean orleans (exit codes: 0 accepts, 1 rejects, 2 can't say, 124 no answer in 120 s)"
cut -f2,3,4 ../all.tsv | sort | uniq -c | sort -rn
echo "against Lean: wrong accepts"; awk -F'\t' '$3==1 && $4==0 {print "  " $1}' ../all.tsv
echo "against Lean: wrong rejects"; awk -F'\t' '$3==0 && $4==1 {print "  " $1}' ../all.tsv
echo "no verdict"; awk -F'\t' '$4>1 {print "  " $1 "\t" $2 "\tLean " $3}' ../all.tsv
# Every test has a row from the Arena, from Lean and from Orleans, or the comparison is void.
want=$(cut -f1 ../expected.tsv | sort -u | wc -l); have=$(wc -l < ../all.tsv)
if [ "$want" != "$have" ]; then echo "FAILED: $want tests, $have compared: a row is missing"; exit 1; fi
# In bad-prelude/ Lean is no guide: it takes any prelude to be Lean's, and the Arena expects a
# rejection there. Those are compared with the Arena's expected outcome, the rest with Lean.
echo "against the Arena, in bad-prelude/: wrong"; awk -F'\t' '$1 ~ /^bad-prelude\// && (($2=="reject" && $4==0) || ($2=="accept" && $4==1)) {print "  " $1}' ../all.tsv
if awk -F'\t' '$4>2 && $4!=124 {found=1}
    $1 ~ /^bad-prelude\// { if (($2=="reject" && $4==0) || ($2=="accept" && $4==1)) found=1; next }
    ($3==1 && $4==0) || ($3==0 && $4==1) {found=1} END {exit !found}' ../all.tsv; then
    echo "FAILED: a verdict that isn't Lean's (or, in bad-prelude/, the Arena's), or a crash"; exit 1
fi
echo "No verdict differs from Lean's on $have tests (in bad-prelude/, from the Arena's)."
