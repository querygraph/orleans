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

- A rat workspace: `term/` (`orleans_term`, the frozen store; `deep.rt` for the sets of variables
  that a term's 32-bit mask has no room for, `pages.rt` for arrays on huge pages), `nat/`
  (`orleans_nat`, big numbers; proved: keep `rat prove -p orleans_nat` passing), `export/`
  (`orleans_export`, the lean4export reader; `ahead.rt` takes a file by chunks on all threads,
  with `usual.rt` for the lines that nearly all of it is, `rows.rt` for the rows while they are filled in and
  `copies.rt` for first copies, and `read.rt`, on one thread, alone refuses a file), `kernel/` (`orleans_kernel`: K0 in `check.rt`,
  K2 in `k2.rt` and `heap.rt`, the plan in `replay.rt`) and `cli/` (`orleans`, the program).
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
- rat, Rattle's package manager: `~/src/rat/target/release/rat` (0.3.0, not on
  `PATH`). Rox is `~/src/rox` and the den's checkout `~/src/den`. All three
  are ours: fix them directly when Orleans exposes a gap.
- LeanOx (`~/src/leanox`) is the OxCaml counterpart with the same aim against
  slean; its `ARCHITECTURE.md`, `BENCHMARKS.md` and `FASTER.md` record what it
  measured.

## Commands

- `rat build --release` writes `cli/.rat/orleans`, a static x86-64 Linux
  executable. `rat test` runs the tests in rat's container.
- `tools/arena-build.sh [OUTPUT]` is the build that the Arena runs: Rattle's compiler alone, and
  `cli/orleans.profile`, by which its `-O3` inlines and lays out what ran most on Mathlib. rat doesn't
  pass a profile on, so time and count this build and not rat's. `tools/profile.sh` measures again,
  in three minutes on one thread: before a release, after a large change to the reader or K2.
- `tools/arena.sh sync|build|lean|check` builds the Lean Kernel Arena's tests in the container
  with Lean 4.38.0-rc2, asks Lean about each, and compares Orleans with both.
- `tools/arena-expected.sh` runs Orleans as the Arena does against the Arena's own expected
  outcomes (`tests/arena/expected.tsv`): the check that counts for `bad-prelude/`, where Lean is no guide.
- `tools/arena-slower.sh OLD NEW` names the Arena's tests that a new build takes much longer for than an old
  one. The other checks look only at verdicts.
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
- Rattle's library has no `mmap`, `madvise` or prefetch, and can't start a process. It has what `std::os::linux` lists,
  `readahead` among it, and `read_exact_at`.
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

## Rules of soundness that aren't seen in one place of the code

- A term's `copy` says that it is known of both which variables they read. Whoever fills in rows gives a term that nobody knows this of its own id there, and never offers it to another (`copies.rt`). Whoever asks two things of a row that another thread may be filling in reads it once (DESIGN.md 22.3, claim 32); K2 takes a function's values by its first copy's variables.
- K2 keeps values from one record of a session to the next, and finds them again without asking whether the record may see what is in them. So it may look at a record only
  if everything that the record names stands before it (`Plan::is_sound`).
- What K2 accepts is noted by a declaration's number. Whoever reads that note asks whether the place belongs to that very declaration.
- Every number of the file is looked at before it is used, and everything that the kernels count has a limit where it is made. A cast that doesn't fit is undefined.
- A new decline stands after every check that refuses, or it hides a wrong file.
- The names that Lean's kernel knows without looking are in `kernel/src/pins.rt`. For a new Lean, compare them with that Lean's own list (`primitiveTargets` in `lake/Lake/CLI/Check.lean`) and with the names in its kernel's source,
  and make the prints with `orleans pins` and with `tools/pins.py`, which has to give the same.

## Before trusting a check

- See it fail once: give it a file or a build that is wrong. `echo "$(basename $f) exit $?"`
  prints the exit code of `basename`; take `c=$?` first.
- Read the whole output, not its end.
- `tools/cases.sh check` has the 114 cases with both Leans' verdicts;
  `tools/mutate-kernel.py` breaks a record of a file, `tools/mutate-order.py` moves declarations
  and makes them circular. Both ask Lean about what Orleans accepts.
- `ORLEANS_KERNELS=both` runs both kernels on everything. The verdict is K0's,
  and the exit code is 4 if K2 accepted a declaration that K0 doesn't; standard error names it. It says nothing about
  the order in which Lean replays a file: for that, compare `--lean=4.37`, which is K0 alone, with Lean.
- `tools/changed-copies.sh BINARY EXPORT [SEED]` writes a changed copy of each definition and theorem of an export of format 3.2, and asks K2, K0 and Lean's own kernel
  about each by itself: a whole library is some 200,000 questions in a few minutes, where the mutators ask one a file. K0 is compared with Lean both ways. Take another seed each time.
- `tools/slow-numbers.sh BINARY [SEED [COUNT [LEAN]]]` makes random equations between numbers that take many steps, with powers too large for Lean where a function drops them, and compares
  K0 and K2 with Lean. K0 goes a way of its own there, and until 28 December 2026 it refused one true equation in eleven of these, while no other check had one.
- `tools/small-limits.sh OUTPUT` builds Orleans with all limits of a K2 session 128 times smaller, and with hardly any numbers for sets of variables, for the tools that take a binary. It may decline more, and not decide
  otherwise or crash. Until 28 December 2026 a session could have more values than numbers for them, and a file more sets than numbers, which proved `False`. No other check came near either. A new table or limit
  belongs into this build on the day it is made.
- `tools/right-copies.sh BINARY EXPORT [SEED [EVERY]]` asks whether K2 ever finds a right declaration wrong, in the export and in copies whose binders stand far apart or that say the same in another way. No
  verdict shows that, for K0 is asked then; but it says that K2 had a wrong value. On Lean's library and on Mathlib K2 finds none wrong. This is the check that would have found the sets without numbers: run it
  for each change to K2 or to what the reader says of a term, and for the build with small limits too.
- `tools/computation.sh BINARY` has the proofs by computation (DESIGN.md 20), right and wrong ones, asked at once and after K2's own steps. `ORLEANS_CASES=0` turns the machine for them off,
  `ORLEANS_SOON=0` asks it at once, `ORLEANS_CASES_ALL=1` compares both ways and `ORLEANS_TOLD=1` prints what it did. Few files get as far as the machine by themselves: check a change to it with `ORLEANS_SOON=0`.
  A file named `-at-N` is asked with `LEAN_NAT_MAX_SIZE=N`, as Lean was. Until 30 December 2026 no check had another limit than Lean's own, and with a small one the machine accepted a successor and a shift that Lean
  refuses: what computes a number is asked with a small limit too, and Lean with the same.
- `ORLEANS_PATIENCE=300` lets K0 leave a record after so many steps, not 2^18, so that small files too go through what happens then. No verdict
  may change.
- `check` takes a file by the rules of one Lean. The Arena's own way is `--lean=format`; without it
  a file from another Lean than the default's is declined in 5 ms, which says nothing.
- `tools/lojok.sh check BINARY` runs lojok's 3,336 test files (odd JSON, numbers at Lean's limits, blocks without
  recursors) and asks Lean about each new difference; `tests/lojok/known.tsv` has the known ones.
- What K2 accepts while the file is read (`kernel/src/early.rt`) concerns only large files that come from a disk. `tools/early-all.sh` runs
  Orleans so on any file: give it as the binary to `tools/arena-expected.sh`, `tools/cases.sh`, `tools/lojok.sh` and the mutators.
- A file in memory says nothing about the time in the Arena, where it comes from a disk (DESIGN.md 18).
- Don't edit a shell script while it runs: bash reads on from where it was.
- On a file of format 3.1 K2 comes first only with `--lean=format` (DESIGN.md 19); `--lean=4.37` is K0 alone. `ORLEANS_KERNELS=first`
  with `--lean=4.37` puts K2 first without the look at whether `Nat.add` and `String` are Lean's own, which refuses most small test files. Lean 4.37's own
  checker for such a file is `leanchecker --from-export`, and runs on the Mac too.
- When Lean refuses a file that was made to be refused, read its reason: it may be another mistake.
- A refusal counts only if the right file beside it is accepted. Eleven files about string literals were all refused, the right one too, because their types stated no recursors.
- Files with a `Nat`, `String` or `outParam` of their own need `--lean=4.38` or `--lean=4.37`: `--lean=format` refuses them for these names, before any declaration is checked.
- A comparison that finds nothing may have asked nothing. Read how many it asked, and see it fail on a build that is wrong on purpose. A small file gets the short plan only if it has a `String`
  that reaches `Nat`, `Bool` and `List`.
- Run made-up files under a limit of memory that kills only its own child: some take all of the VM's in seconds. `/work/bin/guard GB COMMAND` in the bench container does that.
- A script of several steps looks at `~/.bench-turn` before each of them, and says which files it left out.
- Let a reader who didn't write it attack each change to K2, the plan or the reader before it lands. Of the seven ways to a false statement that were closed on 28 December 2026 two such readers found six, and the checks above none.

## Measuring

A claim that Orleans beats slean needs both run on the same input in the same
x86-64 Linux container, with slean built `--release` there: `tools/bench.sh`.
Compare a native macOS slean with a containerised Orleans only as a rough
guide, and say so.

The Arena ranks by the instructions on `mathlib`. The VM has no hardware counters; the counter in
`/work/dr` (DynamoRIO, `libicount.so`, by `/work/bin/icount.sh BINARY FILE THREADS`) agrees with the
Arena's within 0.1% (234.1 and 234.3 G for `6dd2fb5`). The Arena's CPU is
1.7 times as fast as the VM's. Fewer instructions don't mean less time: `6dd2fb5` took 41% of the
instructions of `9c418c8` there, and as long.

It has 8 processors on 4 cores and 16 GB. When `mathlib` begins, 12 GB of those are full of other tests' files and 2.6 GB are free, so Linux has to make room while Orleans reads, and half of the huge pages are refused. Our VM shows
none of that. Orleans tells on standard error what Linux did, and the Arena publishes it. Count the whole of Mathlib and not a part: twice a part has misled us. The threads matter too: with eight, K2 finds less again than with two.
Look into GOALS.md before a trial: it has what was tried and dropped, with figures.

GitHub's runners, where trial builds are timed (branch `trials`), aren't the Arena either: their four processors have the file read two seconds after the disk has given it, and the Arena's eight wait for its disk
(DESIGN.md 18.6). What a trial says of anything that a thread does while it waits holds for the like case only: the jobs `slow` and `mid` there have a disk that is behind. Hold a trial's case against the Arena's own report,
which says when the last chunk came, what the threads spent their time on and what they waited for, before taking its result for the Arena's.

The clock of Docker's machine jumps back by 0.11 s every 20 seconds (PluPlu, 28 December 2026), so whatever goes by the time of day may say too little: `date`, GNU `time`, and `time` in bash. Take `CLOCK_MONOTONIC`, or what Orleans itself says of a file of 256 MB or more ("checked at").

To choose among several small changes, build them in the combinations of a fractional factorial design and
give the times to `tools/factorial.py`: one build against another needs four times the runs.
Look at `/proc/buddyinfo` before a timed run: a run wants 4.9 GB of huge pages, and where cached files fill the
memory each has to be made free first, which has doubled a run's time.

The VM is shared with other sessions' containers (BLean's `blean-arena` among
them). Agreed with BLean on 2026-12-26: a timed run, or anything over a minute
or two threads in `orleans-bench`, `orleans-perf` or rat's container, takes
the turn first: `mkdir ~/.bench-turn && echo "Orleans, TIME, MINUTES" >
~/.bench-turn/who` (it fails if another has the turn: wait, and run nothing
in the containers meanwhile), 15 minutes at most, then `rm -r ~/.bench-turn`.
Remove only a turn that is yours.
