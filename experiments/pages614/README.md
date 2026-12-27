# Eight-thread Mathlib with huge pages

The [candidate](https://github.com/querygraph/orleans/commit/6dd2fb59ed207f2891b9aa2b65ac0992a7d80d12)
took **8.7% less wall time** than the previous pin and **10.8% less**
than the Arena build of AITP in this local comparison. The peak
resident footprint of the two Orleans builds differed by 3.4 MiB.

| Build | First, s | Reverse, s | Mean, s | Peak RSS, GiB |
|---|---:|---:|---:|---:|
| Previous PR pin `2a9cb40` | 16.77 | 16.65 | 16.710 | 4.33 |
| Candidate `6dd2fb5` | 15.27 | 15.25 | 15.260 | 4.33 |
| Candidate with explicit initialization | 15.38 | 15.21 | 15.295 | 4.33 |
| [AITP 7606ef4](https://github.com/wogikaze/AITP/tree/7606ef4474c8674187c6ce222af6f9a6baa4c7a5) | 17.09 | 17.11 | 17.100 | 0.81 |

All eight runs checked the same 6,744,548,877-byte Lean 4.38.0-rc1 export
in one shared x86-64 Linux container. AITP reported 820,355 declarations.
Each executable ran twice. [Raw results](wall.log) give elapsed, user
and system seconds, then peak KiB. [Load samples](load.log) cover the
three busiest containers. The other correctness jobs started after
these times were taken. Only the Arena can measure its own ranking.

The Orleans session ran an independent comparison. The candidate took
14.91 and 14.99 s against 16.52 and 16.39 s for the same previous pin.
A build with just the shared arrays on huge pages took 15.38 and
15.40 s. Before the change to huge pages, `5ab13b1` needed fewer
instructions yet took longer on all four wall runs than `2a9cb40`.

## Allocation and initialization

The first prototype put adjacent mappings together and treated them
as one array. In Rattle each mapping has its own allocation. On review
we switched to a single 2 MiB mapping, grown before use, and a single
unmap. In an independent Linux guest in `madvise` mode, a 128 MiB test
using this method had all 128 MiB on huge pages according to
`/proc/PID/smaps`. Rattle's proof rule for remapping leaves added bytes
uninitialized. The candidate relies on Linux to zero new anonymous
memory, an assumption documented in [UPSTREAM.md](../../UPSTREAM.md).

[The alternative patch](parallel-init.patch) initializes the extension
explicitly. It splits large ranges of complete pages among threads
before publishing the array. It also uses the ordinary allocator for the
sparsely used hash table. The measured 35 ms difference was smaller
than the spread of the two alternative runs, so this experiment cannot
isolate the cost of clearing memory.

[Page tests](pages-tests.log) ran in a separate two-CPU Linux guest with
transparent huge pages set to `madvise` and `never`. A separate diagnostic
filled extension bytes with 0xAB. The explicit version passed, and disabling
the clear in that diagnostic failed at the first size over 2 MiB. The
fallback also passed when the diagnostic simulated a failed remap.

## Reproduction

Build both revisions with the pinned toolchain and `tools/arena-build.sh`.
For the third executable, apply `parallel-init.patch` to a clean checkout
of `6dd2fb5` using `git apply` and rebuild. Build AITP with its Arena
recipe including profile training on Init. After taking the VM turn
in AGENTS.md, run [compare.sh](compare.sh) in `orleans-bench` with
the four executables as arguments in table order. [Hashes](builds.sha256)
use the names from the timing log. The explicit version has prefix `c`.

## Checks on the submitted build

[The test run](checks.log) rebuilt the binary byte for byte, passed
35 unit tests, agreed with both Leans on the 114 regression files and
completed 505 small Arena tests with no wrong verdicts or timeouts and
four prior declines. The original nested case took 15 and 19 ms with
one and eight workers. The [extended cases](../replay614/) agreed too.

The [dual-kernel run](both.log) used 16 threads with `ORLEANS_K1=2`
and `ORLEANS_K2=1`. The reference kernel agreed on all 1,098,289
acceptances across Init, Lean 4.38 and Mathlib. The separate [Lean 4.37
Mathlib run](mathlib437.log) accepted under a 20 GiB guard on 16 threads.
These correctness checks shared the VM with other Orleans validation
jobs and are excluded from the timing table.
