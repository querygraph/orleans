# Lean Kernel Arena’s Rust leaders and the BLean kernel

25 December 2026 · [BLean design](docs/kernel-design.md) ·
[Companion design review](ASTRA-REVIEW1.md)

**Keep BLean’s per-declaration substitution checker as the reference.** Borrow Kefir’s rules
for what each job may see and AITP’s approach to large inputs. Compare Gruszka-style lazy
closures against the reference on the same parsed input before committing to a new evaluator.
First measure how often generated terms hit the global index, remove repeated walks over
applications and bound the work spent comparing arguments before unfolding a definition.

- **Instruction count and elapsed time favor different designs.** Single-threaded bee-lean does
  the least work by the Arena’s measure. AITP has the shortest recorded Mathlib wall time and
  lowest reported peak RSS among the Rust entries. AITP and the two Kefir builds are the only
  entries here to get every scored case right.
- **Conversion order can dominate the entire run.** On `unfold-before-literal` bee-lean
  executes 16.7 billion instructions where AITP executes 4.9 million. On
  `args-before-unfold-tree` bee-lean takes about a quarter of AITP’s instructions. BLean needs
  a way to abandon an expensive guess and resume the general comparison.
- **The local input changes the storage decision.** On Mathlib, the proposed closure design’s
  syntax and two metadata arrays would occupy 2.95 GiB at one node per expression row. The
  substitution draft’s nodes, flags and full interning index would take 3.11 GiB. Expressions
  needing at least 64 binder positions are only 1.49% of the graph, yet account for 19.34% of
  its potential captured variable slots. Keep the common representation small and measure the
  wide cases separately.

## What the Arena measured

I reviewed all 12 entries marked `rust` among the 32 checkers in the
[Arena](https://arena.lean-lang.org/). They represent 11 source trees. Kefir has native and
WebAssembly builds of the same commit. The tables use the
[results JSON](https://arena.lean-lang.org/results.json) from **2026-12-25 21:32:01 UTC**,
[Arena revision dd49b66](https://github.com/leanprover/lean-kernel-arena/tree/dd49b66306ea18da831673974ae7132a4054e834),
[CI run 51847854839](https://github.com/leanprover/lean-kernel-arena/actions/runs/51847854839).
This was a live round. The checker links below pin the revisions recorded in that snapshot.

### Mathlib replay

All 12 accepted
[Mathlib 4.38.0-rc1, export 3.2.0](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/tests/mathlib.yaml).
The
[ranking code](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/lka.py#L2776-L2798)
orders entries by false accepts, then false rejects, then Mathlib instructions, then declines.
Ranks here are within Rust. Ginst means billions of instructions summed over threads. Dividing
Ginst by six gives the Arena’s virtual seconds.

| Rust rank | Source revision | Jobs | Ginst | Virtual s | Wall s | CPU s | CPU/wall | RSS GiB |
| ---: | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | [bee-lean `f3e7ba6`](https://github.com/ma4ypic4y/bee-lean/tree/f3e7ba68015e963e8763ff8588c1ba03f7034f42) | 1 | 73.983 | 12.331 | 65.27 | 64.61 | 0.99 | 10.901 |
| 2 | [aitp `7606ef4`](https://github.com/wogikaze/AITP/tree/7606ef4474c8674187c6ce222af6f9a6baa4c7a5) | 8 | 237.620 | 39.603 | 8.50 | 50.14 | 5.90 | 0.797 |
| 3 | [nano-lean `a9c8b00`](https://github.com/sdiehl/nano-lean/tree/a9c8b009e1b8d67d33787ec212b6fae6ec881f55) | 4 | 332.658 | 55.443 | 33.29 | 110.90 | 3.33 | 5.687 |
| 4 | [gruszka `8600997`](https://github.com/jasisz/gruszka/tree/8600997709f983b16d38eb9b500aa1c8b13eba6d) | 4 | 410.110 | 68.352 | 19.06 | 63.86 | 3.35 | 1.880 |
| 5 | [sokonanoda `273cf2a`](https://github.com/intgrah/sokonanoda/tree/273cf2a279ca21e1800efc2bfa458030eae07bf5) | 4 | 449.340 | 74.890 | 34.91 | 108.32 | 3.10 | 4.212 |
| 6 | [kefir `a35ff6f`](https://github.com/dmitrykorolev/kefir/tree/a35ff6f53b5b9a052221f703499db6f8d59e7ab1) | 8 | 640.650 | 106.775 | 30.96 | 105.48 | 3.41 | 2.380 |
| 7 | [kefir-wasm `a35ff6f`](https://github.com/dmitrykorolev/kefir/tree/a35ff6f53b5b9a052221f703499db6f8d59e7ab1) | 1 | 1,392.520 | 232.087 | 146.92 | 147.69 | 1.01 | 2.253 |
| 8 | [con-ron `12d181e`](https://github.com/leanprover/con-ron/tree/12d181e6125fc2fdd794f52151a4e35f85aea0b8) | 4 | 3,495.165 | 582.528 | 107.05 | 317.60 | 2.97 | 4.360 |
| 9 | [lean-meat `ef1b14c`](https://github.com/adelardw/lean-meat/tree/ef1b14c314fe4db9efc0878de953994a5a585620) | 1 | 75.666 | 12.611 | 86.17 | 85.25 | 0.99 | 9.074 |
| 10 | [hyperlean `37fb7cd`](https://github.com/seanyang0813/hyperlean/tree/37fb7cd66fe97d47d354fab3dee9dfce0fb0537c) | 1 | 259.095 | 43.182 | 63.20 | 62.91 | 1.00 | 3.539 |
| 11 | [leap-kernel `aa3a287`](https://github.com/zksecurity/leap/tree/aa3a287b6b9dd0e77cd680b43b14c6390247e66d) | 4 | 474.357 | 79.060 | 28.19 | 89.00 | 3.16 | 3.267 |
| 12 | [slean `0dbc9df`](https://github.com/vjeux/slean/tree/0dbc9df085e9720912bf13d7b1f61269b497c51a) | 8 | 325.850 | 54.308 | 10.80 | 80.98 | 7.50 | 3.520 |

**Read wall times as observations.** The CI runs span December 19–25 and differ in job counts,
build flags, profiling, input paths and runtime. CPU/wall estimates average CPU use over the
whole invocation. Speedup requires a one-worker baseline of the same build on the same host.
Peak RSS is the reported `max_rss` divided by 2³⁰. File-backed pages, eviction and temporary
storage can separate this figure from the full working data size.

For a local target, [BENCHMARKS.md](BENCHMARKS.md#full-export-replay) reports 11.614 s for
Gruszka and 12.227 s through BLean’s `check` driver on this same NDJSON at eight workers. Both
runs use the external kernel. The native Blood [reader entry point](main.blood#L105-L112)
currently caps its input at 128 MiB. The 6,744,548,877-byte Mathlib export needs a different
read path before it can serve as a native speed comparison.

### Correctness and coverage

There are 268 required accepts and 234 required rejects. I excluded all 12 cases where either
verdict is allowed. Links here lead to each entry’s build and run configuration. The Arena
[groups errors and timeouts with declines](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/lka.py#L2119-L2127).
I separate them so that each row sums to 502.

| Entry | Right / 502 | False accepts | False rejects | Declines | Errors |
| :--- | ---: | ---: | ---: | ---: | ---: |
| [bee-lean](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/checkers/bee-lean.yaml) | 501 | 0 | 0 | 1 | 0 |
| [aitp](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/checkers/aitp.yaml) | 502 | 0 | 0 | 0 | 0 |
| [nano-lean](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/checkers/nano-lean.yaml) | 501 | 0 | 0 | 1 | 0 |
| [gruszka](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/checkers/gruszka.yaml) | 497 | 0 | 0 | 5 | 0 |
| [sokonanoda](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/checkers/sokonanoda.yaml) | 471 | 0 | 0 | 30 | 1 |
| [kefir](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/checkers/kefir.yaml) | 502 | 0 | 0 | 0 | 0 |
| [kefir-wasm](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/checkers/kefir-wasm.yaml) | 502 | 0 | 0 | 0 | 0 |
| [con-ron](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/checkers/con-ron.yaml) | 489 | 0 | 0 | 12 | 1 |
| [lean-meat](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/checkers/lean-meat.yaml) | 501 | 0 | 1 | 0 | 0 |
| [hyperlean](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/checkers/hyperlean.yaml) | 500 | 0 | 1 | 0 | 1 |
| [leap-kernel](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/checkers/leap-kernel.yaml) | 492 | 0 | 1 | 7 | 2 |
| [slean](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/checkers/slean.yaml) | 495 | 1 | 1 | 4 | 1 |

**The key regression for BLean is
[binder-local-reuse-value](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/tests/bugs/binder-local-reuse-value.yaml).**
slean accepted this proof of `False`. During reduction of a type, an earlier local can still
occur in a pending comparison. Reusing its identity can make an equality established for that
comparison apply to a different binder. Keep the
[fresh local allocation](kernel/term.blood#L255-L260) of the substitution draft in any new
evaluator. Reclaim a local ID only after every value, continuation and memo that might mention
it is dead. Passing the corpus cannot establish that invariant.

## Why the conversion strategy needs a fallback

Across all 51 `perf/` cases marked `compare-perf` in the
[results](https://arena.lean-lang.org/results.json), six Rust entries have at least one lowest
instruction count for a correct verdict. AITP leads on 17, bee-lean on 15, hyperlean on 13,
nano-lean on 3, Kefir on 2 and lean-meat on 1. Each case counts once, so small tests where
startup matters carry as much weight as large ones. This tally helps identify implementations
to study for particular workloads.

The table shows **millions of instructions per complete invocation**, rounded to one decimal.
All five implementations gave the required verdict in every cell. Bold marks the minimum among
the five. I chose opposing cases to test the order of work proposed in
[section 5 of the design](docs/kernel-design.md#5-inference-and-conversion).

| Test under `perf/` | bee-lean | aitp | nano-lean | gruszka | kefir |
| :--- | ---: | ---: | ---: | ---: | ---: |
| [args-before-unfold-tree](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/tests/perf/args-before-unfold-tree.yaml) | **24.5** | 96.0 | 12,792.9 | 231.6 | 500.4 |
| [discarded-argument-chain](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/tests/perf/discarded-argument-chain.yaml) | 140.3 | **6.0** | 2,220.9 | 22.9 | 27.4 |
| [unfold-before-literal](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/tests/perf/unfold-before-literal.yaml) | 16,725.0 | **4.9** | 6.4 | 20.6 | 11.9 |
| [unfold-before-literal-fallback](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/tests/perf/unfold-before-literal-fallback.yaml) | 13.4 | **4.9** | 15,166.0 | 35.6 | 12.4 |
| [proj-applied-struct-arg-bad](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/tests/perf/proj-applied-struct-arg-bad.yaml) | 1,228.6 | **6.5** | 15,165.3 | 11,018.7 | 26.5 |
| [magma-list-pair-n21](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/tests/perf/magma-list-pair-n21.yaml) | 3,767.0 | **1,880.8** | 12,789.6 | 17,338.0 | 10,767.2 |
| [gf3-matrix-product](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/tests/perf/gf3-matrix-product.yaml) | 2,446.0 | 4,661.0 | 4,727.2 | 5,603.5 | **2,377.0** |

1. **Try equal heads with a work limit.** In the tree test, a short argument comparison can
   avoid expanding a binary tree. In the chain test the definition eventually discards the
   argument. Comparing it anew at each step repeats expensive work. Charge recursive probes
   against a shared allowance, with less for cheap projections. On exhaustion or disagreement,
   resume lazy unfolding of the original pair. Cache a successful equality only after checking
   every required argument, level and projection.
2. **Delay closed arithmetic.** A few unfolds can expose identical terms before a huge natural
   number is forced. The positive fallback case still needs further conversion when the exposed
   arguments differ. The negative projection case must reject even when the heads line up.
   Exercise all three whenever changing the order. A failed heuristic gives no evidence of
   inequality.
3. **Separate reflection workloads.** The magma certificate stresses repeated list lookups in a
   finite search. The matrix test stresses very large integer operations. Measure time in the
   evaluator and in integer primitives separately before adding a second evaluator. Keep the
   ordinary kernel available for every unsupported operation.

## What each implementation contributes

### 1. bee-lean

One thread consumes declarations as their lines arrive. A
[32-byte node array](https://github.com/ma4ypic4y/bee-lean/blob/f3e7ba68015e963e8763ff8588c1ba03f7034f42/src/heap.rs#L1)
supplies stable IDs. Types can stay as source nodes paired with environments. On repeated
encounters between a function’s domain and an argument’s type, the
[pair compiler](https://github.com/ma4ypic4y/bee-lean/blob/f3e7ba68015e963e8763ff8588c1ba03f7034f42/src/pair_compile.rs#L1)
emits checks on cells, tags, constants and levels under the two application spines. A closure
walk and full conversion handle the remaining cases. Only a positive match can short-circuit
the slower comparison.
[Reuse under renaming](https://github.com/ma4ypic4y/bee-lean/blob/f3e7ba68015e963e8763ff8588c1ba03f7034f42/src/alike.rs#L1)
also compares the types and available let values of the variables.

**Borrow the audit method first.** Count repeated domain/type pairs in Blood. If they dominate,
compile a bounded list of sufficient equality checks and cross-check every hit with the slow
path in a test build. The
[authors document](https://github.com/ma4ypic4y/bee-lean/blob/f3e7ba68015e963e8763ff8588c1ba03f7034f42/README.md#L85-L139)
hand-written x86-64 code, an audit build and replay differences including convertible
recursors. Generate BLean’s expected rules independently and compare their syntax, as
recommended in the [design review](ASTRA-REVIEW1.md). The one decline was
`bugs/bvar-index-overflow`.

### 2. AITP

The
[large-file loader](https://github.com/wogikaze/AITP/blob/7606ef4474c8674187c6ce222af6f9a6baa4c7a5/src/reader/parallel_ndjson.rs#L1)
probes newline boundaries and ID ranges. Workers fill disjoint ranges of
[16-byte nodes](https://github.com/wogikaze/AITP/blob/7606ef4474c8674187c6ce222af6f9a6baa4c7a5/src/arena/expr.rs#L40),
intern names in shards and patch references before file-order registration. Irregular input can
fall back to sequential loading. The
[scheduler](https://github.com/wogikaze/AITP/blob/7606ef4474c8674187c6ce222af6f9a6baa4c7a5/src/scheduler.rs#L608-L777)
can start small jobs serially, distribute larger batches and evict pages outside active
windows. Each worker
[interns values and environments](https://github.com/wogikaze/AITP/blob/7606ef4474c8674187c6ce222af6f9a6baa4c7a5/src/kernel/hc/mod.rs#L1)
and caches types, weak-head forms and one-step unfolds.

The
[specialized evaluator](https://github.com/wogikaze/AITP/blob/7606ef4474c8674187c6ce222af6f9a6baa4c7a5/src/kernel/fast_eval.rs#L1)
compiles closed Boolean and natural computations to flat instructions, with immediate small
values and a copying nursery. Stuck computations can fall back. **Adopt the loader design
before this evaluator.** A separate concern is
[native operation admission](https://github.com/wogikaze/AITP/blob/7606ef4474c8674187c6ce222af6f9a6baa4c7a5/src/kernel/hc/mod.rs#L1718-L1772).
For example, the `Or` branch checks only three concrete pairs. Those cannot establish the
operation for every input. This revision passed
[the sampled-OR test](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/tests/bad-prelude/nat-lor-sampled.yaml),
which targets a different sample set. Require independently validated definitions in Blood.

### 3. nano-lean

A
[parallel scanner and ordered builder](https://github.com/sdiehl/nano-lean/blob/a9c8b009e1b8d67d33787ec212b6fae6ec881f55/src/import/mod.rs#L164)
separate decoding from registration.
[Arena-backed values](https://github.com/sdiehl/nano-lean/blob/a9c8b009e1b8d67d33787ec212b6fae6ec881f55/src/value_checker/value.rs#L7)
have an open flag and optional generation-stamped memo.
[Conversion](https://github.com/sdiehl/nano-lean/blob/a9c8b009e1b8d67d33787ec212b6fae6ec881f55/src/value_checker/conv.rs#L14)
gives cheap heads 1,024 probe steps, regular heads 16,384, and remembers up to four earlier
heads during unfolding.

[Workers](https://github.com/sdiehl/nano-lean/blob/a9c8b009e1b8d67d33787ec212b6fae6ec881f55/src/fast.rs#L242-L345)
claim roughly `max(1, remaining / (4 × workers))` declarations, reducing batch size toward the
tail. A fresh arena can retry work after a large session. Try this scheduling policy against
BLean’s fixed chunks. Tune probe limits on both sides of the tree/chain trade-off. The only
decline was `other/nat-pow-base-zero-one`.

### 4. Gruszka

The
[Arena wrapper](https://github.com/jasisz/gruszka/blob/8600997709f983b16d38eb9b500aa1c8b13eba6d/scripts/arena-run#L1)
includes conversion from NDJSON to Susz.
[Normalization by evaluation](https://github.com/jasisz/gruszka/blob/8600997709f983b16d38eb9b500aa1c8b13eba6d/src/kernel/tc.rs#L1-L59)
uses shared terms and worker-local proof blocks, delayed arguments, closures carrying universe
substitutions and a lazy function type for an inferred lambda. A neutral term stores its head
and a
[contiguous sequence of arguments and projections](https://github.com/jasisz/gruszka/blob/8600997709f983b16d38eb9b500aa1c8b13eba6d/src/kernel/tc/spines.rs#L1).
This is the closest match to the proposal’s delayed arguments and lazy type inference.

[Binder domains and namespaces](https://github.com/jasisz/gruszka/blob/8600997709f983b16d38eb9b500aa1c8b13eba6d/src/kernel/mod.rs#L217)
guide work placement. Shared checked facts record their producer and scope.
[Region rollback](https://github.com/jasisz/gruszka/blob/8600997709f983b16d38eb9b500aa1c8b13eba6d/src/kernel/tc/region.rs#L1)
saves live results and undoes writes to older caches before reclaiming temporary IDs. Start in
Blood with whole-declaration resets. Add rollback only if individual reductions dominate peak
memory. For
[arithmetic validation](https://github.com/jasisz/gruszka/blob/8600997709f983b16d38eb9b500aa1c8b13eba6d/src/kernel/tc/nat_ops.rs#L1),
copy the isolation principle. Disable the candidate while checking its equations on fresh
variables using only previously justified rules. Four anonymous-name cases and binder-index
overflow account for the five declines.

### 5. sokonanoda

A
[reader thread](https://github.com/intgrah/sokonanoda/blob/273cf2a279ca21e1800efc2bfa458030eae07bf5/src/frontend/parser.rs#L44-L74)
supplies roughly 4 MiB blocks extended to newlines through a one-slot channel.
[Workers](https://github.com/intgrah/sokonanoda/blob/273cf2a279ca21e1800efc2bfa458030eae07bf5/src/checker/tc.rs#L66-L110)
process chunks of 64 declarations with a session memory budget.
[Stored syntax](https://github.com/intgrah/sokonanoda/blob/273cf2a279ca21e1800efc2bfa458030eae07bf5/src/term/expr.rs#L185-L213)
takes 24 bytes including a mask. The common loose-variable bound follows from the mask, with a
side table for wide cases.
[Environment keys](https://github.com/intgrah/sokonanoda/blob/273cf2a279ca21e1800efc2bfa458030eae07bf5/src/checker/eval/environment.rs#L70-L95)
special-case empty and singleton masks while retaining level substitution.

This is a relatively simple path to smaller Blood tables. Measure the cost of decoding an
uncommon bound and preserve the separate level flag. Of 30 declines, 27 were in `bad-prelude/`.
`perf/shared-type-nested` timed out.

### 6. Kefir, native

[Constant lookup](https://github.com/dmitrykorolev/kefir/blob/a35ff6f53b5b9a052221f703499db6f8d59e7ab1/src/check/environment/constant_use.rs#L12-L25)
takes an explicit declaration limit, expression and level bounds, safety mode, universe scope
and a special token for forming a block.
[Proof jobs](https://github.com/dmitrykorolev/kefir/blob/a35ff6f53b5b9a052221f703499db6f8d59e7ab1/src/check/environment/frozen.rs#L1-L60)
capture immutable prefixes and the reduction rules available there. Provisional work must
succeed in that context or go through ordinary replay.
[Native arithmetic](https://github.com/dmitrykorolev/kefir/blob/a35ff6f53b5b9a052221f703499db6f8d59e7ab1/src/check/environment/native_natural.rs#L1-L83)
tracks dependencies for each supported export version and pin set.

The
[spine store](https://github.com/dmitrykorolev/kefir/blob/a35ff6f53b5b9a052221f703499db6f8d59e7ab1/src/check/environment/kernel/spines.rs#L1-L45)
fits the common argument into eight bytes with a 26-bit predecessor and six-bit length.
Projections and larger fields escape to full cells.
[Conversion](https://github.com/dmitrykorolev/kefir/blob/a35ff6f53b5b9a052221f703499db6f8d59e7ab1/src/check/environment/kernel.rs#L278-L298)
bounds speculative work and compares up to eight arguments in stack arrays. Adopt the explicit
scope boundary now. Try the short scratch buffer before packing IDs.

### 7. Kefir, WebAssembly

The
[WASI entry](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/checkers/kefir-wasm.yaml)
runs the same kernel in file order on one thread under Node/V8, with a 4 GiB address limit and
a
[SIMD-enabled build](https://github.com/dmitrykorolev/kefir/blob/a35ff6f53b5b9a052221f703499db6f8d59e7ab1/scripts/wasm/build.sh#L1).
It finishes all 502 cases, including an input larger than its address space. Native uses eight
proof threads and a different build. Their wall-time ratio mixes runtime, compilation and
scheduling effects. Use this pair as a case for keeping a memory-bounded serial path that
exercises the same kernel rules as parallel replay.

### 8. con-ron

The
[core](https://github.com/leanprover/con-ron/blob/12d181e6125fc2fdd794f52151a4e35f85aea0b8/crates/con-ron-core/src/arena/core.rs#L1)
follows con-leche with explicit fuel, separate checking and infer-only paths, weak-head
reduction and definitional equality.
[Constructor-specific arrays](https://github.com/leanprover/con-ron/blob/12d181e6125fc2fdd794f52151a4e35f85aea0b8/crates/con-ron-core/src/arena/store.rs#L1)
use compact handles into persistent and scratch storage. The
[four-job driver](https://github.com/leanprover/con-ron/blob/12d181e6125fc2fdd794f52151a4e35f85aea0b8/crates/con-ron-core/src/driver/check_main.rs#L316-L350)
builds an index, freezes shared storage and gives workers private scratch space.

The
[authors’ refinement argument](https://github.com/leanprover/con-ron/blob/12d181e6125fc2fdd794f52151a4e35f85aea0b8/README.md#L12-L29)
relates the Rust model to a Lean version of these operations and then to con-leche under stated
assumptions. For BLean, specify what each handle denotes and test that decoding an interned
value recovers the full key, including after resets. `perf/discarded-argument-chain` errored.

### 9. lean-meat

This
[single-threaded fork of bee-lean 1.1.0](https://github.com/adelardw/lean-meat/blob/ef1b14c314fe4db9efc0878de953994a5a585620/README.md#L1-L5)
reclaims temporary nodes sooner and reads Pi bodies directly. It
[recovers exact ranges](https://github.com/adelardw/lean-meat/blob/ef1b14c314fe4db9efc0878de953994a5a585620/src/heap.rs#L1224)
when compact binder metadata saturates. A
[budgeted context comparison](https://github.com/adelardw/lean-meat/blob/ef1b14c314fe4db9efc0878de953994a5a585620/src/walk.rs#L630-L654)
can forgo reuse and recheck the term. Those are good policies for BLean’s rare deep terms. The
Arena’s bee-lean comes from a later upstream revision, which complicates attribution of the
memory difference. lean-meat wrongly rejected
[partial application with rule K and eta](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/tests/other/rec-k-partial-eta.yaml).

### 10. hyperlean

The
[16-byte node](https://github.com/seanyang0813/hyperlean/blob/37fb7cd66fe97d47d354fab3dee9dfce0fb0537c/src/ast.rs#L25-L46)
packs short application length, repeated function-position use and a saturated support bound.
[Open application inference](https://github.com/seanyang0813/hyperlean/blob/37fb7cd66fe97d47d354fab3dee9dfce0fb0537c/src/infer.rs#L187-L216)
looks up a previous environment by syntax, universe substitution and checking mode. It checks
agreement at the variables actually read before reusing a type. Try this small cache if
constructing an environment just to discover an existing result is costly. The Arena uses a
single-threaded batch run. The
[incremental layer](https://github.com/seanyang0813/hyperlean/blob/37fb7cd66fe97d47d354fab3dee9dfce0fb0537c/src/inc/mod.rs#L1)
is a separate idea for later source editing. The checker wrongly rejected
[an anonymous definition](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/tests/other/anonymous-name-def.yaml)
and errored on `perf/gf3-matrix-product`.

### 11. leap-kernel

[Lazy evaluation](https://github.com/zksecurity/leap/blob/aa3a287b6b9dd0e77cd680b43b14c6390247e66d/kernel/src/nbe.rs#L1-L17)
uses typed de Bruijn levels and checks additional premises for lambda comparison, eta and
certain reductions.
[Packed nodes](https://github.com/zksecurity/leap/blob/aa3a287b6b9dd0e77cd680b43b14c6390247e66d/kernel/src/scope_backend.rs#L1)
move exceptional data to side arrays and validate interning hits against decoded terms.
[Workers](https://github.com/zksecurity/leap/blob/aa3a287b6b9dd0e77cd680b43b14c6390247e66d/kernel/src/parse.rs#L3463)
take local chunks before stealing a bounded portion of the fullest queue.
[Long reductions](https://github.com/zksecurity/leap/blob/aa3a287b6b9dd0e77cd680b43b14c6390247e66d/kernel/src/nbe/region.rs#L1)
can copy their live roots out of scratch storage.

The
[documented proof boundary](https://github.com/zksecurity/leap/blob/aa3a287b6b9dd0e77cd680b43b14c6390247e66d/kernel/verification/README.md#L1-L14)
covers the typed engine under assumptions and excludes the Arena export path. BLean should
likewise state exactly what a test or proof covers. This entry rejected the anonymous
definition and timed out on `perf/level-max-imax` and `perf/shared-type-nested`.

### 12. slean

[Worker sessions](https://github.com/vjeux/slean/blob/0dbc9df085e9720912bf13d7b1f61269b497c51a/engines/slean-kernel/src/nbe/mod.rs#L1-L15)
intern values, environments and universe substitutions across declarations.
[Scheduling](https://github.com/vjeux/slean/blob/0dbc9df085e9720912bf13d7b1f61269b497c51a/engines/slean-kernel/src/nbe/decl.rs#L991)
groups work by namespace, partitions ranges and allows stealing.
[Inductive checking](https://github.com/vjeux/slean/blob/0dbc9df085e9720912bf13d7b1f61269b497c51a/engines/slean-kernel/src/nbe/block.rs#L1-L40)
uses a private overlay and reads values back to terms when generating declarations. The overlay
is useful for keeping provisional names out of the permanent environment.

The Arena recorded 7.50 CPU seconds per elapsed second with eight workers. Keep the binder
regression above as a mandatory test of every cache change. Other gaps included the anonymous
definition, four declined large exports and an error on `other/nat-lit-offset`.

## What fits Blood on actual exports

Local code references describe the working tree as of 14:40 PST on December 25. The
[written proposal](docs/kernel-design.md#2-values-and-exact-flat-environments) describes
closures. The working [term checker](kernel/term.blood#L428-L483) instead substitutes closed
terms in batches, skips subtrees by their loose-variable bound and memoizes by term and depth
within a substitution. Its [local interner](kernel/term.blood#L194-L248) probes the frozen
store for eligible terms before inserting in private storage. The two designs have different
costs. An Arena ranking cannot choose between them for Blood.

### A census of Init and Mathlib

I verified both local files against the Arena SHA-256 values for
[Init](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/tests/init.yaml)
and
[Mathlib](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/tests/mathlib.yaml).
I scanned their expression rows in wire order with a temporary C++ counter, checking sequential
IDs and backward expression references. Each row counts once, regardless of how often a checker
visits it.

| Static quantity | Init | Mathlib |
| :--- | ---: | ---: |
| Expression rows | 6,958,570 | 113,031,998 |
| Application rows | 5,888,799 | 96,148,416 |
| Application rows never used as another application’s function | 2,335,456 | 31,414,343 |
| Of those, at most 4 arguments | 65.21% | 57.32% |
| Of those, at most 8 arguments | 97.89% | 93.55% |
| Maximum arguments | 109 | 321 |
| No loose term variables | 363,684 | 4,887,023 |
| Loose-variable bound ≥ 64 | 10,790 | 1,679,204 |
| Maximum loose-variable bound | 162 | 456 |
| Exact variable slots summed over all rows | 26,576,176 | 621,012,962 |
| Slots with the proposal’s conservative mask | 26,730,539 | 712,455,825 |
| Extra slots relative to exact | 0.58% | 14.72% |

To reproduce the count, assign a variable its singleton index set, union children’s sets and
shift a binder body down one, dropping index zero. A let also includes its type and value
unchanged. The loose bound is one past the greatest index, or zero. For the compact version
merge indices ≥ 63 into bit 63, keep that bit through shifts and clamp to the loose bound.
Count the low 63 set bits plus `max(0, bound − 63)`. Separately set
`arity(app f a) = 1 + arity(f)` and mark `f` as a prefix. The reported lengths exclude all
marked prefixes, even ones also used independently.

**The mask overcounts on 1,569,333 Mathlib rows**, including 81,733 whose bound is back below
64 after crossing binders. Capturing extra variables can lose sharing. It need not change a
verdict if the environment retains all required bindings and equality is checked correctly.
These totals model one capture per row, excluding universe contexts. Runtime may skip a row,
reuse an environment or capture it many times. Count actual cells copied and hashed before
paying for exact wide sets.

### Storage budget and the first two experiments

I compiled isolated copies of the type declarations with `blood 0.0.23` on arm64 and queried
`std.mem.size_of`. Both versions of `Node` are 16 bytes. In the earlier closure draft, `Val`
and `Memo` measured 16 and 24 bytes. A `Vec<u32>` descriptor is 24 bytes. One extra `u32` on
every Mathlib row costs **431.2 MiB**.

| Layout at 113,031,998 nodes | Estimated storage |
| :--- | ---: |
| Proposal, 16-byte node + 8-byte mask + 4-byte bound and flags | 2.95 GiB |
| Substitution draft, 16-byte node + 4-byte bound and flags | 2.11 GiB |
| [Shared interning slots](kernel/store.blood#L288-L335) at the draft’s growth threshold | 1.00 GiB |
| Substitution draft including those slots | 3.11 GiB |

These are array sizes. They exclude vector slack, rehash peaks, wire mappings, level and name
tables, declarations, workers and input buffers. At the draft’s half-full limit and
power-of-two growth, Mathlib needs 268,435,456 four-byte slots if it retains one node per row.
The full index lets generated terms recover source IDs. A closure implementation that retains
the same index must also pay for it.

#### 1. Measure the global index hit rate

A second scan interned applications, binders, lets and projections by constructor and children,
ignoring binder names and annotations. It used wire references for names and levels. A separate
pass checked decoded name components, level records, constants and literals for duplicates.
Neither export produced a duplicate under those rules. The remaining question is how often
terms generated during checking match the input.

Instrument [`Checker.node`](kernel/term.blood#L194-L248) separately for shared hits, misses,
probes and private inserts. Compare the full table against an index restricted to frequently
rebuilt shapes. Preserve full structural comparison on misses wherever distinct IDs could
denote equal terms. In particular, [`quick`](kernel/convert.blood#L23-L34) relies on canonical
literal IDs. The [recursor checker](kernel/induct.blood#L716-L746) also uses ID equality for
generated types and right-hand sides. Keep the full index as the baseline until an alternative
preserves both invariants.

#### 2. Unpack both applications once

[`applications`](kernel/convert.blood#L249-L257) iterates over argument indices. Each
[`argument`](kernel/term.blood#L619-L656) recomputes arity and walks back to that argument. A
full pairwise pass therefore does quadratic link traversal before counting recursive
comparisons. Collect each side in one pass, try eight inline IDs per side and spill longer
spines to a reusable vector. Compare heads, then arguments in the existing order. Save stack
offsets around recursive calls and truncate on all exits. This reduces traversal to linear
work. Benchmark against the existing two-pass `unpack` too. The separate
[`same_spine`](kernel/convert.blood#L195-L209) already walks both sides together.

## Implementation order and acceptance tests

1. **Establish a serial reference.** Keep [`begin` and `reveal`](kernel/term.blood#L123-L175)
   as the invalidation boundaries. Preserve separate infer-only and fully checked results. Give
   each task its declaration prefix, safety mode, level scope, export version and available
   reduction rules. Check inductive blocks in a private overlay. Derive recursors before
   installing them. No task may use its own provisional reduction rules to justify them. Keep
   declines distinct from rejection.
2. **Make large inputs routine.** Stream newline-aligned chunks with a bounded queue into a
   single ordered builder. Borrow byte slices and reuse `Vec` capacity. Both local files had
   dense expression IDs. Use a direct index when validated and retain
   [sparse resolution](reader.blood#L3-L38) for legal irregular IDs. Check duplicates, forward
   references, component boundaries and overflow on both paths. If decoding dominates, have
   Blood tasks fill disjoint chunks, then resolve references and register in file order. Count
   temporary bytes and include all packing time.
3. **Test evaluation choices independently.** First try the two experiments above. Then compare
   batched substitution with lazy closures on the same declarations. Record nodes traversed and
   rebuilt, environment cells copied, thunks created and forced, cache hits by mode and
   high-water bytes per worker. In [conversion](kernel/convert.blood#L91-L101), measure a
   bounded unfold before `native_step`, preserving eager and version-specific behavior. Keep
   [`apart`](kernel/convert.blood#L175-L182) local to the unsuccessful argument probe. Never
   let it answer the whole equality question. When adding a local probe limit, restore scratch
   lengths, depth and mode on interruption and charge spent work to the declaration. Resume
   conversion after a probe timeout. Decline on exhaustion of the declaration’s budget.
4. **Check universes independently.** Compare [guarded atoms](kernel/level.blood) against a
   small oracle following
   [Kefir’s guard enumeration](https://github.com/dmitrykorolev/kefir/blob/a35ff6f53b5b9a052221f703499db6f8d59e7ab1/src/syntax/levels/helpers/universe/exact.rs#L92-L124).
   For small parameter sets, split on zero versus positive for `imax` guards and compare maxima
   under each assignment. Use
   [Gruszka’s normalization memo](https://github.com/jasisz/gruszka/blob/8600997709f983b16d38eb9b500aa1c8b13eba6d/src/kernel/level.rs#L1-L24)
   as a model for sharing within a stable scope. Track atom counts and run
   [the nested universe case](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/tests/perf/level-max-imax.yaml)
   before widening the parameter limit.
5. **Parallelize checked work.** Compare the
   [existing 256-declaration chunks](nbe.blood#L351-L366) with 64 and shrinking ranges. Start
   with `std.tasks.for_n_bounded`, a frozen store and private reusable scratch per active job.
   Keep whole mutual blocks together. Record the earliest failure by file index and retry a
   memory-starved declaration once in clean scratch. [Schedule.lean](proofs/Schedule.lean)
   covers the fixed range arithmetic. Test visibility and deterministic verdicts separately at
   1, 2, 4 and 8 workers, including shuffled dispatch. Share only closed, fully checked
   positive facts whose dependencies and scope are valid for the consumer.
6. **Tune the Blood build last.** Use `blood profile` (see `blood guide perf`) with `--lines`,
   `--alloc` and `--static` in separate runs. Inspect per-thread `std.perf.heap_allocs()` and
   `buffer_copies()` after warmup. Prefer indexing or `get_view` for borrowed elements and
   `clear` or `truncate` to reuse scratch. Test `blood build --release --opt 3`, then add
   `--lto thin` and profile-guided optimization one at a time. Reserve held-out files for
   evaluation. For scale, bee-lean’s
   [own controlled comparison](https://github.com/ma4ypic4y/bee-lean/blob/f3e7ba68015e963e8763ff8588c1ba03f7034f42/README.md#L60-L68)
   reports 74.693 billion Mathlib instructions without its profile and 73.963 with it, about 1%
   saved. That result is specific to its compiler and workload.

### Reproduction and release criteria

The published Rust measurements above come from CI. I inspected the recorded sources and
recomputed the tables from the results file, with SHA-256
`5fb5a2eb2000743a094af018f6691d0b767ade4b974635da27b29b59a77c53fc`. The local experiments
measured representation sizes and export structure. I did not rerun the 12 Rust binaries,
verify the authors’ proofs or benchmark an integrated new Blood kernel.

The [recorded native baseline](docs/kernel-design.md#goal-and-starting-point) records 183
correct and 317 declines on 500 available cases. The missing exports are `cslib` and
`navier-stokes-euler`. Use [the native harness](tools/measure.py) with a built `./blean` and
the same corpus snapshot.

```sh
python3 tools/measure.py --mode native --jobs 1 --large .tools/large
python3 tools/measure.py --mode native --jobs 8 --large .tools/large
# Once all large inputs are present
python3 tools/measure.py --mode native --jobs 1 --full
python3 tools/measure.py --mode native --jobs 8 --full
```

For each change, compare **per-case verdicts** against the reference and the expected results.
Require zero wrong verdicts and zero errors, report every decline and require 502 correct for
full coverage of this snapshot. Run the
[original](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/tests/bugs/binder-local-reuse.yaml),
[deferred](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/tests/bugs/binder-local-reuse-deferred.yaml)
and
[value](https://github.com/leanprover/lean-kernel-arena/blob/dd49b66306ea18da831673974ae7132a4054e834/tests/bugs/binder-local-reuse-value.yaml)
binder regressions, malformed preludes and both successful and failing conversion cases with
shortcuts disabled and enabled.

For speed, interleave repeated release runs on an idle host with fixed inputs and thread
limits. Report median and range for wall time, CPU time, peak RSS, read/build/check times and
the slowest worker’s finish time. Keep prepacked input, external `check` and native NDJSON
results in separate series.
