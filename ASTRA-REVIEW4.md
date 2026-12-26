# Orleans review 4 · Can Rattle catch the Rust kernels?

26 December 2026 · Ordeal branch · Orleans `3952600` and `90b1ec3` · Lean 4.38 Mathlib

**Eight-worker Mathlib medians** were 23.00 s for current Orleans, 24.23 s for a local release build of slean, 22.54 s for the packed change in this checkout and 22.10 s when combined with namespace scheduling. The combined change saved 3.9%. The big improvement came from K2 and the parallel reader.

## What changed since review 3

**Orleans has reached the range of the local Rust reference. The published entry still measures K0.** The [Arena snapshot](https://github.com/leanprover/lean-kernel-arena/tree/79274f20013d4611520b05a0b74d1cdb156090a9) at 21:54 UTC pins Orleans `c719498`. Its [results](https://arena.lean-lang.org/results.json) give the following elapsed times on Mathlib. The eight-worker comparisons matter here.

| Entry | Workers | Seconds |
|---|---:|---:|
| AITP | 8 | 8.50 |
| slean | 8 | 10.80 |
| BLean | 8 | 14.18 |
| LeanOx | 8 | 21.63 |
| Orleans, before K2 | 8 | 60.67 |
| lojok, Mojo | 1 | 45.47 |

The Arena ranks by correctness and instruction cost. [lojok](https://github.com/pmatos/lojok/tree/87f448c1617508e0eac171552d14ba63a90e42ac) has a fast evaluator and a substitution fallback. Its one-worker run tells us little about the race at eight. The historical [entrant survey](LEAN-KERNEL-ARENA-RUST-LEADERS.md) also describes an earlier Blood reader. Use its algorithm analysis and export census. Use the actual Arena revisions for timings.

## The port, in order of impact

1. **K0 established the reference.** It reconstructs Lean's replay environment, inductive blocks and recursors, then checks by substitution. Sharing and fast paths helped, but a beta step still creates the terms that a later comparison may discard. On the same VM in [review 3](ASTRA-REVIEW3.md), the merged build took 171 s and `5525c26` took 163 s at eight workers. Those were separate historical runs. Most of the subsequent gain predates Ordeal.
2. **K1 identified the wrong unit of reuse.** Thunks reached through different syntax or environments could mean the same argument. Increasing the budget helped extreme proofs while the middle of Mathlib got slower. [Design §16](DESIGN.md#16-k1-as-the-first-kernel-2026-12-26-a-proposal-not-built) is useful history. Its proposed K1 rollout is obsolete.
3. **K2 changes what is shared.** It evaluates to interned values without immediately reducing them. A flat application holds a head and arguments. A closure carries levels and the variables it reads. A worker reuses types and conversions across declarations. This combines AITP's value checking, Gruszka's binder techniques, slean's simultaneous traversal, LeanOx's sessions and lojok's proof classification. [PORTS.md](PORTS.md) records the lineage. The [project measurements](GOALS.md) show K2 taking 812,102 of 812,805 definitions and theorems. K0 still handles the remaining 703 and other declaration kinds. Lean 4.37 still uses K0.
4. **The front end matters now.** The parallel reader and replay preparation removed much of the serial startup. The earlier measurements of 3.8 s for reading and 2.2 s for setup were taken separately. Remeasure both before forecasting another factor of two. A 16-byte frozen row could save about 431 MiB over 113 million 20-byte rows, but a side array read on every closure could cost that gain.
5. **The trust boundary moved.** K2 acceptance is final on 4.38. K0 fallback protects against giving up, never against a mistaken acceptance. I corrected the stale warning in the Ordeal copy of `heap.rt`. The earlier `casesOn` false acceptance and the [review 2 regressions](ASTRA-REVIEW2.md) show why negative tests must reach the intended kernel. Keep the copy budget added in `90b1ec3`. Only the arithmetic package has completed its Rattle proofs.

## What I tried

Each [experiment](experiments/ordeal/) changes one part of the path unless marked combined. No reduction or conversion rule changes in the selected build.

- **Namespace scheduling** reserves contiguous worker jobs by walking prefix IDs in two linear passes. It leaves the heavy prefix and Lean's visibility positions alone. The idea comes from slean. The first comparison at `3952600` gave 24.73 against 25.03 seconds at eight and 15.17 against 15.19 at sixteen. File order already preserves much locality.
- **Single-capture evaluation** reuses an open application across frames only if its exact mask has one bit and term ID, universe substitution and captured value all match. This tests the support-based reuse in hyperlean without retaining a whole environment. The added lookup and session clearing have to pay for themselves.
- **Checked prefixes** remember the last successful argument run for an interned function type. Equal leading argument IDs imply the same successive dependent domains. Stop at the first mismatch, bind every skipped argument, clear on session reset and exclude eager comparisons. This is the most sensitive prototype because it skips checks. It remains separate.
- **Packed application heads** address the 96 million application rows in the census. During decoding, write a 27-bit head ID and a five-bit length in the unused application word. Inherit the summary in constant time. At evaluation read it once, then follow the original links for the arguments. This removes the first dependent pointer walk. K2 already compares flat value spines, so changing comparison alone would miss this work. A zero summary sends long spines and large IDs through the original loop. The parallel reader acquires the published head before reading the summary. The input never supplies the summary. Store size, argument evaluation order and copy charges stay unchanged.
## Local results

All runs used the same `/work/big/mathlib.ndjson` in the same x86-64 Linux container, including parsing and validation. Times are **minimum / median seconds**. A single observation is shown once. The [run log](experiments/ordeal/mathlib.tsv) records order, start time, load, peak RSS and overlaps. I excluded the two samples during or immediately after the Rust build. The host was shared. The different configurations have different sample sizes, so small differences are tentative.

| Build | 8 workers | Runs | 16 workers | Runs |
|---|---:|---:|---:|---:|
| slean `b452fd4` release | 24.17 / 24.23 | 2 | 17.63 | 1 |
| Orleans `90b1ec3` | 22.97 / 23.00 | 3 | 14.69 / 14.725 | 2 |
| Single capture | 23.36 | 1 | — | 0 |
| Checked prefixes | 22.67 | 1 | 14.52 | 1 |
| Packed heads | 22.42 / 22.54 | 2 | 14.63 | 1 |
| Packed heads + namespaces | 22.08 / 22.10 | 3 | 14.36 | 1 |

The release comparator used the Cargo command in [tools/bench.sh](tools/bench.sh) on the 4.38 branch instead of the older default branch. The pre-existing native-CPU dist build was also tested separately. Neither used the Arena's profile-guided optimization. The official slean revision is `0dbc9df`. There is no defensible conversion from these local seconds to an Arena placement.

I also ran the same end-to-end command once per build at eight workers on two other inputs. All six runs accepted.

| Input | Control | Packed | Packed + namespaces |
|---|---:|---:|---:|
| `/work/exports/Lean438.ndjson` | 3.26 s | 3.26 s | 3.35 s |
| `/work/big/reachability.ndjson` | 3.44 s | 3.56 s | 3.40 s |

**Recommendation.** Keep the packed representation in Ordeal for further trials. It preserves every check and adds no per-node storage. Namespace scheduling is available as a separate patch because it changes which declarations share a session. The extra gain on Mathlib did not carry over to Lean438. Repeat these shorter tests before drawing conclusions about tenths of a second. The two additional caches introduce invalidation and correctness obligations for little measured return.

**Validation.** All timed Mathlib runs accepted. All 18 workspace tests passed on the packed checkout, including the new boundaries at lengths 31 and 32 and head IDs around 2²⁷. The control and four builds based on `90b1ec3` each matched 331 verdicts, covering 99 review files under both Lean versions plus 133 required Arena outcomes in bugs, other and bad-prelude. These are end-to-end checks. They do not establish which kernel decided each input. I did not run a complete Arena sweep or reprove the kernel.

## What could move the result substantially

**First choice — compile a reusable recipe for each hot declaration type.**
K2's `check_args` already walks a telescope in one frame. It repeatedly interprets the same domain syntax under different instantiations. On the second use of a declaration in a worker, record the consecutive Pi binders, their domain terms, direct argument references, closed subexpressions and the residual codomain. Specialize the common short application to a head followed by a slice of argument IDs. The census found 93.55% of terminal application rows have eight or fewer arguments. That is a static observation. Measure dynamic coverage before committing memory.

The recipe must refer to syntax, never capture the first caller's value IDs. Execute it with the current levels and frame. Retain every type check, every eager comparison and the current budget. Stop at the first computed function type and resume ordinary K2 there. In an audit build execute both paths and compare domains, result and handovers. This tests the payoff of bee-lean's source-level comparisons while retaining K2's canonical values. Start with a worker-local bounded cache so a cold file pays no whole-store preprocessing.

**Second choice — retain a small immutable base across worker sessions.**
Larger K2 sessions already lost despite improving reuse. Instead, profile what each worker reconstructs just after a reset. For the most repeated closed, parameter-free types, retain only an immutable prefix of value IDs with their level lists and arguments. Leave mutable type, conversion, proof and unfolding results in the short-lived session. No edge from the prefix may reach a transient ID. Validate visibility on every entry, reject forward references, and invalidate the entire prefix between files. AITP's split between shared input and worker state and Gruszka's reclaimable allocations suggest this separation. First run a shadow lookup that measures *time spent rebuilding* per reset. Abandon the design if that time is small.

**Third choice — overlap independent setup work.**
The two reader paths should still produce the same frozen store. Try producing name hashes and a per-chunk list of parent references and big literals as rows become final. Let a separate pass combine these lists while later chunks finish. Keep a barrier before replay, discard speculative metadata on a reader fallback and compare complete replay plans. This targets serial time without trusting declarations before Lean's visibility order exists. Reject the approach if extra writes saturate memory bandwidth at sixteen workers.

## What must survive a faster design

- Keep a distinct Lean 4.37 path. Universe identity and conversion history caused real verdict changes in [review 1](ASTRA-REVIEW1.md) and [review 2](ASTRA-REVIEW2.md).
- Audit a sample of K2 cache hits by recomputation. Vary session boundaries, force a reset near a mutual block, reverse dispatch within a worker and check earlier declarations after later ones. Record which kernel actually inspected each bad input. A reader rejection cannot validate a conversion rule.
- Preserve the three binder-local-reuse regressions. A local referenced in a pending comparison is still live. A test where an argument changes early and the same later argument becomes ill-typed is particularly important before pursuing the prefix experiment.
- Keep the 20 GiB guard and compare end-to-end time on Mathlib, Init, Std, Lean438 and reachability before an Arena update. Include accepted and rejected computational examples. A good Mathlib run alone cannot establish either complete coverage or an Arena ranking.
