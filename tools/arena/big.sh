#!/bin/bash
# Build the Arena's large tests in the bench container, as its lka.py does: each project at its
# pinned revision, with its own Lean, exported by that Lean's leanexport (or, before 4.35, by
# lean4export built with it). Run inside the container: big.sh NAME...
# Leans are release tarballs under /work/lean; there is no elan. Output: /work/big/NAME.ndjson.
# A project's build folder is removed after its export: the disk is shared.
set -u
big=/work/big
lean_of() {   # the folder of a Lean release, fetched if absent
  local v=$1 d=/work/lean/lean-$1-linux
  if [ ! -x $d/bin/lean ]; then
    (cd /work/lean && curl -fsSL -o l.$v.tar.zst https://github.com/leanprover/lean4/releases/download/v$v/lean-$v-linux.tar.zst && tar --zstd -xf l.$v.tar.zst && rm l.$v.tar.zst) || return 1
  fi
  echo $d
}
exporter_of() {   # the exporter for a Lean
  local v=$1 d=$2
  if [ -x $d/bin/leanexport ]; then echo $d/bin/leanexport; return; fi
  local x=/work/lean/lean4export-$v
  if [ ! -x $x/.lake/build/bin/lean4export ]; then
    rm -rf $x && git clone -q https://github.com/leanprover/lean4export $x && rm -f $x/lean-toolchain &&
      (cd $x && PATH=$d/bin:$PATH lake build > build.log 2>&1) || return 1
  fi
  echo $x/.lake/build/bin/lean4export
}
build() {   # NAME URL REV SUBDIR MODULE DECLS; the pre-build step is the function pre_NAME
  local name=$1 url=$2 rev=$3 sub=$4 module=$5 decls=$6
  local w=$big/$name log=$big/$name.log
  rm -f $big/$name.done; : > $log
  if [ ! -d $w/.git ]; then rm -rf $w; git clone -q $url $w >> $log 2>&1 || { echo "$name: clone failed"; return 1; }; fi
  (cd $w && git checkout -q -f $rev) >> $log 2>&1 || { echo "$name: no such revision"; return 1; }
  local v; v=$(sed 's/.*:v//' $w/$sub/lean-toolchain | tr -d '[:space:]')
  local d; d=$(lean_of $v) || { echo "$name: no Lean $v"; return 1; }
  local x; x=$(exporter_of $v $d) || { echo "$name: no exporter for Lean $v"; return 1; }
  export PATH=$d/bin:$(echo $PATH | tr ':' '\n' | grep -v '^/work/lean/' | paste -sd:)
  cd $w/$sub && rm -f lean-toolchain
  if declare -F pre_${name//-/_} > /dev/null; then pre_${name//-/_} >> $log 2>&1 || { echo "$name: pre-build failed"; return 1; }; fi
  lake build $module >> $log 2>&1 || { echo "$name: build failed"; return 1; }
  if [ -n "$decls" ]; then
    LEAN_ABORT_ON_PANIC=1 lake env $x $module -- $decls > $big/$name.ndjson 2>> $log || { echo "$name: export failed"; return 1; }
  else
    LEAN_ABORT_ON_PANIC=1 lake env $x $module > $big/$name.ndjson 2>> $log || { echo "$name: export failed"; return 1; }
  fi
  cd $big && rm -rf $w
  echo "$name: Lean $v, $(wc -c < $big/$name.ndjson) bytes, $(head -c 120 $big/$name.ndjson | head -1)"
  echo ok > $big/$name.done
}
# Mathlib's `cache` reads `lean-toolchain`, which `build` took away: it is put back for it.
pre_mathlib() { git checkout -q lean-toolchain; lake exe cache get; }
pre_cslib() { git checkout -q lean-toolchain; lake exe cache get; }
pre_navier_stokes_euler() {
  lake exe cache get
  printf 'import NavierStokes.ComparatorSolution\nimport Euler.Solution\n' > NavierStokes/Arena.lean
}
pre_reachability() {
  cat > bench/Bench/Arena.lean <<'LEAN'
import Bench.Graphs

namespace Bench.Arena

open Relation

set_option Elab.async false

theorem path_reachable : TransGen (path 100).Adj 0 99 := by decide +kernel

-- Starting at 1 explores the rest of the path before reporting failure.
theorem path_unreachable : ¬TransGen (path 100).Adj 1 0 := by decide +kernel

theorem grid_reachable : TransGen (grid 10).Adj 0 99 := by decide +kernel

theorem random_reachable : TransGen (random 100 3 0).Adj 0 99 := by decide +kernel

theorem dag_reachable : TransGen (dag 300).Adj 0 299 := by decide +kernel

theorem grid_shortest :
    (grid 5).shortest 0 24 = some [1, 2, 3, 4, 9, 14, 19] := by decide +kernel

end Bench.Arena
LEAN
}
for name in "$@"; do
  case $name in
    reachability) build reachability https://github.com/Arrow7000/reachability d822b1c70b4a6ec858b54ee51f12b0cb30628982 . Bench.Arena "Bench.Arena.path_reachable Bench.Arena.path_unreachable Bench.Arena.grid_reachable Bench.Arena.random_reachable Bench.Arena.dag_reachable Bench.Arena.grid_shortest";;
    con-leche) build con-leche https://github.com/leanprover/con-leche 2605918cd2ebcb897eb357b29d3a3b7f8298a31e . ConLeche.MainTheorem "ConLeche.main_json_model ConLeche.main_no_False ConLeche.main_compare_json_model ConLeche.main_oleans ConLeche.main_compare_model ConLeche.main_modular ConLeche.main_modular_one";;
    navier-stokes-euler) build navier-stokes-euler https://github.com/openai/NavierStokesAndEuler/ f9e8bc5b38b6e212696e8a30e3e91517af887bbd . NavierStokes.Arena "NavierStokes.Comparator.navier_stokes_breakdown_R3 NavierStokes.Comparator.navier_stokes_breakdown_periodic Euler.euler_breakdown_R3 Euler.exists_compact_smooth_euler_singularity";;
    cslib) build cslib https://github.com/leanprover/cslib 8279282593a9c0903f6632ff173309b06808747f . Cslib "";;
    mathlib) build mathlib https://github.com/leanprover-community/mathlib4 59eeb892afd065d2c2235b764388c2ea2f47e00b . Mathlib "";;
    *) echo "no such test: $name";;
  esac
done
echo finished > $big/ALL.done
