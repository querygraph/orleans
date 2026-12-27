# Eight-thread Mathlib, 26 December 2026

The [combined build](https://github.com/querygraph/orleans/commit/2a9cb40522a1c78df54bf0736ea600c5a5d7822b)
adds the reader from `d373a44`, the nested replay fix, in-place level
simplification and the evaluator that packs up to eight values at a time.
Compared with the initial pin on [PR 614](https://github.com/leanprover/lean-kernel-arena/pull/614),
it took **3.7% less wall time** after excluding one busy control.
Including every run gives a 4.9% reduction. Peak memory grew by 0.47 GiB.

| Eight-thread build | [Round 1](round1.log), seconds | [Round 2](round2.log), seconds | All-run mean, s | Peak RSS, GiB |
|---|---:|---:|---:|---:|
| [Initial pin 97d5430](https://github.com/querygraph/orleans/commit/97d54304cf6a6a51c6e929908743138518d930a9) | 19.72, 18.38 | 19.02, 18.77 | 18.97 | 3.86 |
| Combined 2a9cb40 | 18.22, 17.77 | 18.05, 18.11 | 18.04 | 4.33 |
| [AITP 7606ef4](https://github.com/wogikaze/AITP/tree/7606ef4474c8674187c6ce222af6f9a6baa4c7a5) | 18.55, 18.44 | 19.13, 18.85 | 18.74 | 0.80 |

All 12 runs checked the whole 6,744,548,877-byte Mathlib export from
Lean 4.38.0-rc1 in one x86-64 Linux container. AITP reported 820,355
declarations. The first and last positions went to the initial pin
in round one and the combined checker in round two. [Load samples](load1.log)
show another container using 2.35 cores during the first 19.72 s run.
The three other controls averaged 18.72 s. In [round two](load2.log),
the combined build averaged 18.08 s against 18.90 s for the initial pin.
The improvement held in both orders. This small local comparison cannot
predict the official leaderboard.

## Reproduction

Take the bench turn in AGENTS.md. Use the respective Arena build scripts
with the same pinned Rattle toolchain for both Orleans builds. AITP used
its Arena profile training on Init. [Executable hashes](build.log) identify
the builds. Run [compare.sh](compare.sh) in `orleans-bench` with those
three paths. Each TIME row gives wall seconds, user seconds, system seconds
and peak resident memory in KiB.

## Correctness

- [The tests](tests.log) include a byte-identical rebuild, 29 unit tests,
  114 regression files checked against Lean 4.37 and 4.38, and 505 small
  Arena cases with eight workers and the per-test deadlines. Zero wrong
  verdicts, no timeouts and the four prior declines.
- [The nested case](../README.md) took 16 and 19 ms at one and eight
  threads. All six padded rejections identified `Box`, and both positive
  controls passed.
- [Both kernels](both.log) ran on Init, Lean 4.38 and Mathlib with
  `ORLEANS_K2=1 ORLEANS_K1=2` and 16 workers. For all 1,098,289 values
  accepted by K2, K0 also accepted. These are sums over files with shared
  declarations. The comparison mode reports diagnostics and exits 3.
- The [separate 4.37 Mathlib run](mathlib437.log) accepted the entire
  export under the 20 GiB guard with 16 workers.
