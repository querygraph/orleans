# Eight-thread Mathlib after PR 614

The question was how close Orleans is to AITP when both read and check the
same file. The tests use the whole 6,744,548,877-byte Mathlib export from
Lean 4.38.0-rc1, 820,355 declaration blocks, in one x86-64 Linux container.
[PR 614](https://github.com/leanprover/lean-kernel-arena/pull/614) pins
`97d5430`. The new reader is separate from that submission.

## Comparison

| Build | First order, s | Reverse order, s | Mean, s | Peak RSS, GiB |
|---|---:|---:|---:|---:|
| `base`, PR 614 | 18.08, 18.15 | — | 18.115 | 3.86 |
| `leaf`, this reader | 17.99, 18.03 | 18.57, 17.86 | 18.113 | 4.33 |
| [AITP at 7606ef4](https://github.com/wogikaze/AITP/tree/7606ef4474c8674187c6ce222af6f9a6baa4c7a5) | 18.36, 18.34 | 18.40, 18.12 | 18.305 | 0.81 |

The new reader averaged 0.19 s less than AITP across four checks each.
The local lead of about 1% is smaller than the variation between runs.
The two PR controls averaged essentially the same time as the new reader.
Most of the gain over the previous submission is already in PR 614.

Vox used about seven cores during part of the [first comparison](shared.log).
The [quieter sequence](quiet.log) starts at the last run of that comparison,
counted once. Once the other job stopped, I repeated the inside pairs and
the final control. In a [second sequence](reverse.log), AITP ran first
and last. Its two middle runs are the candidate rebuilt from the tested
tree, byte-identical to `leaf`. The [first](loads.log) and [second](reverse-load.log)
sets of samples show the two busiest containers at intervals during the
repeats. The VM and its host are shared.

The larger table cost about 486 MiB in peak memory over the PR. In separate
[eight-thread DynamoRIO runs](counters.log) the new reader reduced whole
checker instructions from 272.33 to 266.55 billion. The local counter
and the Arena counter differ. Only the Arena can settle its own ranking.

To repeat, take the VM turn in AGENTS.md. Build both Orleans revisions
with `tools/arena-build.sh` and the same pinned toolchain. AITP was built
with its Arena script and the Arena Init input for profile training.
Run `bash compare.sh BASE CANDIDATE AITP` inside orleans-bench with the
three executable paths. Add `--reverse` before those three paths for the
second sequence. The [checksums](builds.sha256) identify the
binaries. Times include reading and checking. After the build name the
TIME fields are wall, user and system seconds, then maximum RSS in KiB.

## Design

A term's two parts read some of its loose variables. For each byte of
both masks together, one lookup returns both sets of positions with gaps
removed. The table is generated from smaller pairs. The next byte starts
at the population count of the union of earlier bytes. All 17 positions
of each part fit in the existing key, with the binder bit kept separate.
The new code builds on the Orleans session's variable-sized table and
mask lookup experiment. The hash selects a starting place. Both words
must still agree before terms share a representative.

An application run now fills its ready prefix in a loop without calls
to grow the deferred list. A missing operand ends the prefix. The outer
loop checks both indices, defers that row and resumes with its successor.
The worker writes the known fields before looking for a copy, then
publishes the head only after the representative has been written.

## Other designs

The [diagnostic runs](verify.log) used a separate build with a slow
per-bit check of every representative and its operands. The same check
reported 20,423 bad copies on the Init prelude when I deliberately
returned zero for every successful lookup. The candidate had zero bad
copies among 43,302,023 reused terms in Mathlib.

| Table | Read, s | Reused terms | Full check, s |
|---|---:|---:|---:|
| Shared across the file | 4.33 | 43,302,023 | 18.01 |
| Cleared each window | 3.33 | 21,323,229 | 18.05 |
| One per worker | 2.59 | 13,902,727 | 18.66 |

The [alternative full runs](other.log) are single trials. The smaller
tables saved time reading and left more work for the evaluator. Reversing
the publication order of the two key words (`swap`) took 18.03 s. None
gave a convincing end-to-end speedup.

Two more prototypes sent terms with a child from the same group of 8 or
256 rows to a worker-local cache. They found only 21.4 or 19.6 million
copies, respectively. Those trials overlapped the regression checks, so
I excluded their wall times from the comparison.

## Regression checks

All [26 unit tests, 505 Arena cases and 114 regression cases](tests.log)
ran on this change. Both Lean versions matched on the regression files.
There were zero wrong Arena answers and the usual four declines. Running
the same Arena harness with an executable that always accepts returned
233 wrong answers. A fresh release build from the tested tree matched
the timed candidate byte for byte.

One invalid input, `bugs/nested-in-nonuniform`, spent over a minute in
the checker before the expected rejection. At 6.7 KiB it takes the serial
reader in both builds. The unchanged PR also exceeded a six-second spot
check. In a separate diagnostic build, bypassing the short replay plan
for small inputs let K2 and K0 reject `Box` immediately. That diagnostic
only ran on this case. The branch leaves replay unchanged.
