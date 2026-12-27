# Orleans

Lean in Rattle: a rewrite of slean, the Rust implementation of Lean 4, that has
to beat slean in performance. Shared rules for every repository under `~/src`
are in `~/src/firstpair/AGENTS.md`; this file adds local facts only.

The goals, the design and the current status are in `GOALS.md`; keep its status
current at every checkpoint. `DESIGN.md` is the kernel's design, proposed and under review: don't build what
it proposes before the review is done. `PORTS.md` says which slean and Gruszka files each
module follows, and `UPSTREAM.md` what Orleans found in Rox, rat, the den and
Rattle.

## Where things are

- A rat workspace: `term/` (`orleans_term`, the frozen store), `nat/` (`orleans_nat`, big
  numbers; proved: keep `rat prove -p orleans_nat` passing), `export/`
  (`orleans_export`, the lean4export reader; `usual.rt` for the lines that nearly all of a file
  is, `copies.rt` for first copies), `kernel/` (`orleans_kernel`: K0 in `check.rt`, K2 in `k2.rt`
  and `heap.rt`, the plan in `replay.rt`) and `cli/` (`orleans`, the program).
- References, all under `~/src/lean`: `slean` (upstream `vjeux/slean`, its
  kernel in `engines/slean-kernel`), `slean-arena` (the same repository's branch
  `wip/lean-4.38.0-rc2`, which is what the Arena runs: another kernel, by evaluation), `gruszka` (`jasisz/gruszka`), `lean4`
  (a sparse, blobless clone with `src/kernel` only) and `lean4export`.
  `tools/references.sh pull|status|pin` follows them against
  `references.lock`, and Rattle, rat, Rox and the den with them. Run `pull`
  at the start of work and at every checkpoint: Rattle moves, and a clone
  with someone's uncommitted work is skipped and has to be looked at by hand. LeanOx's `tools/pull-references.sh` updates the same
  `slean` and `gruszka` clones.
- Kernel inputs: `~/src/lean/exports/Lean.ndjson` (0.8 GB) and
  `Mathlib.ndjson` (6.5 GB), lean4export 3.1.0 from Lean 4.37.0. In the bench container only:
  `/work/exports/Lean438.ndjson`, format 3.2.0 from Lean 4.38.0-rc2, which is the pair the
  Arena runs.
- Rattle: `~/src/rattle` (`rattle/` the language, `antt/` the prover). Read
  `~/src/rattle/skills/rattle/SKILL.md` and `rattle/docs/GUIDE.md` before
  writing `.rt` or `.antt`.
- rat, Rattle's package manager: `~/src/rat/target/release/rat` (0.2.0, not on
  `PATH`). Rox is `~/src/rox` and the den's checkout `~/src/den`. All three
  are ours: fix them directly when Orleans exposes a gap.
- LeanOx (`~/src/leanox`) is the OxCaml counterpart with the same aim against
  slean; its `ARCHITECTURE.md`, `BENCHMARKS.md` and `FASTER.md` record what it
  measured.

## Commands

- `rat build --release` writes `cli/.rat/orleans`, a static x86-64 Linux
  executable. `rat test` runs the tests in rat's container.
- `tools/arena.sh sync|build|lean|check` builds the Lean Kernel Arena's tests in the container
  with Lean 4.38.0-rc2, asks Lean about each, and compares Orleans with both.
- `tools/arena-expected.sh` runs Orleans as the Arena does against the Arena's own expected
  outcomes (`tests/arena/expected.tsv`): the check that counts for `bad-prelude/`, where Lean is no guide.
- `tools/bench.sh sync` builds slean and Gruszka in the container
  `orleans-bench`; `tools/bench.sh read` builds Orleans, copies it there and
  times all three on `/work/exports/Lean.ndjson`.
- Profile in a privileged sidecar on the same volume:
  `docker run -d --privileged --name orleans-perf -v orleans-bench-work:/work debian:13-slim sleep infinity`,
  then `apt-get install linux-perf` and `perf record`. Whole-program builds
  inline everything into one function; mark functions `#[inline(never)]` for a
  profile and take the marks out again.

## Facts checked on 2026-12-25

- This is an Intel Mac (x86-64, 36 CPUs, 128 GB). Rattle compiles for x86-64
  Linux only. Docker is Colima: a 16-CPU, 59 GB VM that shares no host folder,
  so inputs are copied into a container, never mounted.
- rat's own container has no mounts and no network, runs programs in `/tmp`
  as nobody, and is limited to 8 CPUs. Use it to build, test and prove, not to
  time.
- Plain Rattle has no run-time checks for overflow or bounds: each is a proof
  goal. `rat build` and `rat run` compile without proofs; `rat prove` checks
  them, and today reports open goals for every package but `orleans_nat`. Until a package is
  proved, an index is safe only because the code checked it: keep the
  invariant written beside the type.
- A struct or enum can't go out of scope without `#[derive(Drop)]`.
  `Vec::zeroed` takes only primitive element types; above 4 MiB its pages cost
  nothing until touched.
- Rattle's library has no `mmap`, `madvise`, `pread` or prefetch, and can't
  start a process.
- The VM's transparent huge pages are in `madvise` mode: a program gets only those it asks for,
  which `Vec` never does and `orleans_term::Pages` does. Make large arrays with it.
- A page of 4 KiB that is read before it is written costs the threads together about 0.2 ms at the
  first write, because that interrupts all of them: write one word of each first (`own_u32`).
  `perf record -e exceptions:page_fault_user` in the sidecar shows such faults as error code 7.

## Before pushing a change to a reduction rule

Run it on `/work/exports/Mathlib.ndjson` (16 threads, about two minutes, 12 GB) as well as the
tests: on 2026-12-26 a wrong `casesOn` step passed every test and rejected Mathlib. Run it as
`/work/bin/guarded.sh 20 /work/bin/orleans check …`: a rule tried the same day took Mathlib to 59 GB
and the VM killed it.

## Before trusting a check

- See it fail once: give it a file or a build that is wrong. `echo "$(basename $f) exit $?"`
  prints the exit code of `basename`; take `c=$?` first.
- Read the whole output, not its end.
- `tools/cases.sh check` has the 114 cases with both Leans' verdicts;
  `tools/mutate-kernel.py` breaks a record of a file, `tools/mutate-order.py` moves declarations
  and makes them circular. Both ask Lean about what Orleans accepts.
- K2 doesn't run on files of format 3.1, and under `--lean=4.38` the reader refuses them for the
  keys that 3.2 adds. To have both kernels on one, write it as 3.2 first.

## Measuring

A claim that Orleans beats slean needs both run on the same input in the same
x86-64 Linux container, with slean built `--release` there: `tools/bench.sh`.
Compare a native macOS slean with a containerised Orleans only as a rough
guide, and say so.

The VM is shared with other sessions' containers (BLean's `blean-arena` among
them). Agreed with BLean on 2026-12-26: a timed run, or anything over a minute
or two threads in `orleans-bench`, `orleans-perf` or rat's container, takes
the turn first: `mkdir ~/.bench-turn && echo "Orleans, TIME, MINUTES" >
~/.bench-turn/who` (it fails if another has the turn: wait, and run nothing
in the containers meanwhile), 15 minutes at most, then `rm -r ~/.bench-turn`.
Remove only a turn that is yours.
