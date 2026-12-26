# Orleans review 3 · Multithreaded checking

26 December 2026 · Astra · Orleans `5525c26` · [Design §16](DESIGN.md#16-k1-as-the-first-kernel-2026-12-26-a-proposal-not-built)

**Keep K0 responsible for verdicts. Try lazy universe substitution in K1 first.**
The first target is LeanOx. Orleans needs a 2.8× speedup to catch it on Mathlib
and 4.3× to catch BLean. All three entries already use eight workers.

## Who is fastest on Mathlib?

[Published Arena results](https://arena.lean-lang.org/results.json) at
[21cb01d0](https://github.com/leanprover/lean-kernel-arena/tree/21cb01d0fce887689717df71fb34b79d7700ed76),
26 December at 13:40 UTC. Each entry below accepted Mathlib correctly.

| Eight-worker entry | Elapsed seconds |
|---|---:|
| AITP | 8.50 |
| slean | 10.80 |
| BLean (Blood) | 14.18 |
| LeanOx (OxCaml) | 21.63 |
| Orleans (Rattle, `c719498`) | 60.67 |

[lojok](https://github.com/pmatos/lojok/tree/87f448c1617508e0eac171552d14ba63a90e42ac)
is a Lean kernel written in Mojo. Its [Arena entry](https://github.com/leanprover/lean-kernel-arena/blob/21cb01d0fce887689717df71fb34b79d7700ed76/checkers/lojok.yaml)
ran **one worker** and finished in 45.47 s. The [leaderboard](https://arena.lean-lang.org/)
ranks by correctness and instruction cost, so its lead says little about eight-worker
elapsed time. The useful idea to borrow is how [its evaluator](https://github.com/pmatos/lojok/blob/87f448c1617508e0eac171552d14ba63a90e42ac/docs/how-lojok-works.html) delays substitution
and reuses work within a worker. Its [profiling notes](https://github.com/pmatos/lojok/blob/87f448c1617508e0eac171552d14ba63a90e42ac/docs/m7-instructions.md)
also describe checking cache hits by recomputing them.

## How much has changed since the merge?

In `orleans-bench` I ran both release builds on `/work/big/mathlib.ndjson`
with eight workers and `--lean=format`. Both accepted. The merged entry took
171.04 s and `5525c26` took 163.15 s. This was one pair and a build overlapped
part of the measurement, so the apparent 4.6% gain is tentative. Updating
the entry alone looks unlikely to close the gap. Compare these times only
with each other. The Arena runs on different hardware.

## Where to spend the next experiment

The [local 16-worker Mathlib runs](GOALS.md) make the decision fairly clear.
K0 took 88.5 s. Switching to K1 on exceptionally expensive declarations took
86.5 s. Starting with K1 took 116 s at the small budget and 238 s at the large
one. K1 handles several spectacularly slow proofs well, but a larger budget
makes the whole run worse. Even eliminating all 11 s of input processing
would leave about 77 s.

1. **Measure one change on ordinary declarations.** In §16.3 point 2, let a
   closure carry the frozen body and its universe substitution. Include that
   substitution in its identity. Unfolding can then read only the levels it
   needs. End the session after each declaration for this experiment. This
   isolates the benefit from any reuse between declarations.
2. **Keep the lambda annotation check.** Before checking a lambda against an
   expected function type, establish that its written domain is a type. Test
   a malformed annotation that reduces to the expected domain after an
   ill-typed argument is discarded. A successful conversion alone misses
   that error. Keep K0 checking every experimental acceptance.
3. **Delay sharing verdicts across declarations.** Start with immutable bodies
   and levels. A worker can check a later declaration first, then steal an
   earlier one where a cached constant is out of scope. Exercise that order
   deliberately, and repeat with a missing universe parameter. Keep failed
   conversions local and use fresh binder identities until the proposed
   depth-and-type equivalence is justified.

Judge each change by paired, alternating runs on the same quiet VM. Use full
Arena Mathlib at eight workers as the primary test, then sixteen to check
scaling. Use `reachability` to catch a scheduling regression when neighboring
long proofs land on one worker. Record the last worker's finish time alongside
the median finish time before changing the scheduler. Require agreement on
the review cases and the Arena corpus before promoting any faster path.
