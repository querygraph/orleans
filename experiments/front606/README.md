# Eight-thread Mathlib after PR 606

The baseline is Orleans `9c418c8`. The candidate stores consecutive
applications as operand pairs in the parallel reader and sorts dependency
sets by precomputed Lean rank. A run still checks the syntax and id of
every line. Each operand must precede the row that uses it. The in-order
reader keeps one record per line and supplies diagnostics on a failed
parallel read.

The rank in the high word is the unique index in Lean's total order,
including its tie-break for equal name hashes. The low word is the original
declaration index. Sorting the keys and removing equal neighbours gives the
same order and membership as comparing declaration indices through the rank
table. Neither change alters reduction.

## Method

All four checkers ran in the same x86-64 Linux container on
`/work/big/mathlib.ndjson` (6,744,548,877 bytes). Both Orleans builds used
`tools/arena-build.sh` with the same pinned compiler and library. The other
builds were

- [AITP at 7606ef4](https://github.com/wogikaze/AITP/tree/7606ef4474c8674187c6ce222af6f9a6baa4c7a5)
  with its Arena build script, Rust 1.98.1 and LLVM 22.1.8, trained on
  `/work/arena/tests/init.ndjson` with zero profile mismatches.
- [slean at b452fd409](https://github.com/vjeux/slean/tree/b452fd4096c1ed0b39fcc9377f88fa08dc11f2d3)
  built with `cargo build --release -p slean-kernel --bin slean-kcheck`.
  The kernel tree matches the Arena pin `0dbc9df08`. The Arena uses an
  additional profile-guided build for slean.

To repeat, take the shared VM turn as specified in AGENTS.md. Inside the
bench container run `bash compare.sh BASELINE CANDIDATE AITP SLEAN` with
the four binary paths. Each run includes reading and checking, with the
20 GiB guard. The [log](wall.log) gives UTC start, load averages and then
elapsed, user and system seconds and peak RSS in KiB. The VM was shared.
Two observations per build in mirrored order cannot establish a leaderboard
result or distinguish a small change from host load.

## What changed in the timings

| Build | First pass, seconds | Reverse pass, seconds |
|---|---:|---:|
| Orleans at 9c418c8 | 34.46 | 24.68 |
| Orleans with runs and rank keys | 31.49 | 23.23 |
| AITP | 30.19 | 24.98 |
| slean release | 35.79 | 35.89 |

The first comparison showed an 8.6% improvement, but another session
later reported a six-core workload around the start of this window.
Use the first pass only as a record of that run. The reverse comparison
showed a 5.9% improvement. The order relative to AITP also reversed.
AITP used much less memory, about 0.8 GiB peak against 3.7 GiB for Orleans.

## Correctness and alternatives

- Both builds accepted Mathlib. On the candidate all 19 unit tests,
  331 regression verdicts and 505 Arena cases matched expectations,
  with the same four Arena declines. The new reader test compares valid
  runs and runs with repeated ids or forward references against the
  in-order reader.
- The reader returned 118,667,316 records and the same store digest
  `15488830298469049911` on all four Mathlib reads.
- In a separate diagnostic build I also tried replacing decimal
  conversion with independently weighted digit pairs. With that change,
  checksums still matched for all five words of 113,031,998 terms after
  preparation, the replay units, work order, visibility positions,
  dependency offsets, all 22,171,618 dependency entries and weights.
  This diagnostic did no proof checking.
- An extra window to overlap placement, decoding and declaration
  processing gave nearly the same preparation times. Partitioning
  parent counts by worker made preparation much slower until the
  auxiliary arrays were touched by writing first. Even then the
  whole front end changed little. Both variants were dropped.

## Additional comparison

Once the machine had less competing work, I ran the candidate, AITP,
AITP and the candidate again. To repeat that order in the same container,
use `bash compare.sh CANDIDATE AITP`. The [second log](match.log) gives 23.70,
18.91, 17.97 and 21.73 seconds respectively. Orleans took 22.72 seconds
on average, AITP 18.44. Closing this gap requires cutting 18.8% of the
candidate's elapsed time. A win against all Rust entries remains open.
The [binary checksums](builds.sha256) cover both experiments.

The same Orleans candidate also accepted Init, Std, Lean 4.38 and
Reachability with eight workers.

## Separate eight-thread check

During maintenance on the shared VM, I used an x86-64 Linux guest with
eight virtual CPUs and 14 GiB RAM, running on the same Mac with QEMU and
HVF. I copied the 6,744,548,877-byte input into tmpfs before starting the
checker. Each run still opens, reads and checks the whole file. The
baseline and candidate binaries match the checksums above. Elapsed times
come from the guest's `/proc/uptime`.

In the first guest run `9c418c8` took 28.58 s and `c0a64cb` took 26.37 s,
a 7.7% reduction. Both accepted Mathlib. The same AITP binary exited on
an illegal instruction in this guest. The Rust comparisons above all
come from the original container.

The [guest log](guest.log) records both boots. `base` is the submission
and `ranks` is this branch. I used the second boot to screen two ideas
on top of the branch, keeping the experiments separate.

- `vector` identifies both application operand lengths with a 32-byte
  digit mask. It falls back to the usual reader for longer operands.
  A native prototype matched the ordinary parser on 2,941,364 sampled
  applications. With 2 KiB reader chunks, the Rattle version matched the
  branch's exit codes, digests and diagnostics on a generated file and
  17 mutations.
- `combo18` and `combo20` use the experimental evaluator with a session
  limit of 262,144 and 1,048,576 values, respectively. They took 26.66 s
  and 34.66 s. Each ran just once. Repeat with the current 65,536 limit
  in the same session before choosing a new default.

All seven checks in the second boot accepted Mathlib. The vector version
won the first pair (29.08 s against 30.77 s) and lost the reverse pair
(30.61 s against 27.58 s). The submission took 32.61 s between pairs.
The branch retains the ordinary digit parser and the existing evaluator.
