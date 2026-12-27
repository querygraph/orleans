# Notes and experiments

This is an account of December 25–27, 2026. In the story the two desks keep California time. The Arena and the Den use UTC in the tables of observations. One of our days overlaps two of theirs.

The book comes with a small laboratory. Paths in these notes start in the [Orleans book branch](https://github.com/querygraph/orleans/tree/astra/orleans-book) at the book revision on the title page. The short names of other revisions below refer to Orleans unless a different repository is named. A full history is useful here. One of the programs we most want you to be able to run has long since been repaired.

Start with `book/lab/README.md`. The command `python3 -IB book/tools/check.py` recalculates the tables and tries some deliberately spoiled records. It works without contacting any of the services in this book. For a shorter visit open [the laboratory at First Pair](https://firstpair.org/learn/orleans/). To take it away, build the offline copy with `book/tools/reader.py`. You can use it to change the order of finish, break a proof, try the arithmetic, ask about the age of a proof, put people on a ferry and take charge of a day's proofs on the Den.

## Sort the leaderboard

The [Lean Kernel Arena](https://arena.lean-lang.org/) changes as new results come in. We saved the numbers for this book in `book/sources/arena-20261227.tsv`. The date of generation was December 27 at 18:50:19 UTC, the [Arena revision was 0f1680bc](https://github.com/leanprover/lean-kernel-arena/tree/0f1680bcad10a23170495b412e58374c0470fdc4). See the [definition of the Mathlib input](https://github.com/leanprover/lean-kernel-arena/blob/0f1680bcad10a23170495b412e58374c0470fdc4/tests/mathlib.yaml) and [our fourth entry](https://github.com/leanprover/lean-kernel-arena/pull/616).

Select the rows that accepted Mathlib. Change minutes to seconds before sorting by time. Sort a second time by instructions. Check whether the rows at the top have given a wrong answer elsewhere on the board. A rank for this file says nothing about that last column.

The script `book/tools/extract_arena.py` reads three saved pages, the index, the test page and the checker page. It refuses a mixture of generations. If you repeat this with today's pages, give your table a new name.

The census of our input is in `book/sources/mathlib.json`. To compare a local copy, run

```sh
python3 book/tools/count_export.py Mathlib.ndjson
```

Compare the digest before comparing any times. Both the file in this book and a different, older file that was particularly good at finding mistakes in the checker have been called `Mathlib.ndjson`. The header of the file counted here names Lean 4.38.0-rc1. Much of the independent checking of small files used the executable for 4.38.0-rc2. We also kept the answers of 4.37.0.

## Break a proof in one place

```sh
python3 book/tools/make_pair.py
diff -u book/lab/a.ndjson book/lab/b.ndjson
```

Expect `diff` to report a difference. Find the row for the conclusion, follow its references and see which assumption could justify it. The worked reading is in *One digit*.

The two harder examples about the induction hypothesis are in `tests/review2/cases.tar.xz`. The transcript in `book/sources/history.txt` came from building four revisions on x86-64 Linux and asking each all four questions. You can check the transcript on a laptop. To repeat the builds use the second command on x86-64 Linux with Python 3.12 or later and the tools required by `tools/arena-build.sh`.

```sh
python3 book/tools/history.py
python3 book/tools/history.py --build
```

The second command needs the historical commits, and the build scripts may fetch their pinned toolchain. Revisions `c719498`, `3875ce1` and `6957560` should agree. The one to watch is `f19ae0f`. If it never accepts the bad proof, check which program you ran. A test meant to catch a mistake should be tried on a program that has it.

## Follow a change across the desks

To try the twelve names in *A no that expires*, use `python3 -IB book/tools/lifts.py` with a new directory. Add `--lean` with Lean 4.37.0 on the path to check all 24 exports. The example came from Opus. We reproduced the three acceptances and nine refusals in both orders. Look at the list of quotient names in [LeanChecker](https://github.com/leanprover/lean4/blob/v4.37.0/src/LeanChecker.lean) and the sets of names in [Replay](https://github.com/leanprover/lean4/blob/v4.37.0/src/Lean/Replay.lean).

The hundred answers in `book/sources/options.tsv` come from the two programs in *What a value remembers*. The first ninety-six comparisons to make are the twelve names in two orders, two builds and two modes. For the remaining four use `cli/src/cases/bad_slower_power.ndjson`. Look at the reason for rejection. A check of the exit code alone loses the distinction in chapter 9.

The running notebook is `GOALS.md`. The [design after the first four entries](https://github.com/querygraph/orleans/blob/2bdc534/DESIGN.md) has the two evaluators, the numbered claims and the plan for lending out part of the store. For the scope repair look for `cdbd67e`. The limitations on arithmetic are in section 17.8. Read `UPSTREAM.md` for what we first thought was a compiler error.

To recover the 41 files from the review, run `python3 -IB book/tools/scope.py` with the name of a new directory. The script checks the bytes of each file against the digest beside its answers in `book/sources/closures.tsv`. Look for the four rows where the last two columns differ from Lean. Try to explain why `bad_eta` is missing from those four.

The three `ASTRA-REVIEW` files catch the design as it changed. We have kept the measurements of the experiment with the application word in `book/sources/ordeal.tsv`, including the column indicating a concurrent build. The times belong to the shared Linux guest. Please leave them there.

For the alternative designs start with [Lean's own kernel](https://github.com/leanprover/lean4/tree/v4.38.0-rc2/src/kernel), [slean](https://github.com/vjeux/slean), [Gruszka](https://github.com/jasisz/gruszka), [lojok](https://github.com/pmatos/lojok) and [AITP](https://github.com/wogikaze/AITP). The program that finished a twentieth of a second before us was [PluPlu](https://github.com/firstpair/pluplu). The source at the head of any of these projects may differ considerably from an Arena entry. The Arena's checker definition at the dated revision is the place to look for the particular program.

## Give the arithmetic a customer

Under `book/lab/proofs`, `length.patch` is the first change to the code and proofs, `digits.patch` is the additional work in the second draft and `caller.patch` contains the independent customer and the experiments. Try them on disposable copies. The laboratory instructions include a way to prepare the copies without disturbing your checkout.

The three program digests are in `book/sources/programs.sha256`. The build recipe uses release `6957560` of Orleans. The Rattle revision used for the proof experiments was [3237c1496](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56). The position of a failed test in the original workspace is given at `756a4fb`. The two 0.1.1 archives are experimental. We made no release of either in doing this work.

## Eleven questions

Here are the records from *What was proved last night?* Each entry identifies the inputs to one proof. In this table `First` is the draft about length and `Second` is the draft about digits. The first twelve characters stand for a full digest in `book/sources/proofs.json`.

| Source | Library | With tests |
| --- | --- | --- |
| 0.1.0 project | `e901369943af` | `2e0f56bee223` open |
| 0.1.0 archive | `4fe36ce4a516` | — |
| First project | `b0773eef3a0c` | `84cce2a3e556` |
| First archive | `8023f64d879f` | `a63552c7fee8` |
| Second project | `6d1c18823869` | `c5dd00d45d58` |
| Second archive | `d618633e8d6f` | `49065f3397f4` |

The only open question here was the requirement at the call to `divmod_slow`. The dash is a question we didn't ask. For each experiment the library question on our copy of the Den matched the archive row. Swap the two drafts and the version still matches. The archive and proof digests both change.

We repeated the build and the customer experiment with the combined Rat changes at `ff19df5`. Compare `book/sources/builds.json` with `book/sources/callers.json`. Trace the input to the library proof for the customer back to one of the two columns above. The customer has its own separate proof.

## Continuous proving in four languages

The starting point for the registry experiment was [Continuous Proving](https://firstpair.org/books/continuous-proving/), edition `1.1.1-a09b15d9`, especially *The registry remembers* and *The design ahead*. Read [The Rat Guide](https://firstpair.org/books/rat/) and the sources of [Rat](https://github.com/querygraph/rat) and [the Den](https://github.com/querygraph/den) alongside it. The [package index](https://den.rattle.fast/index/orleans_nat.json) and [history](https://den.rattle.fast/assets/proofs.json) are live. The account here begins with signed list 34. The examples of a new-style proof record, replay and reconciliation are development experiments.

For the day's work on the private copy, `book/tools/shelf.py` reconstructs the history from `history-before.json` and `shelf.json` in `book/sources`. Look up `s3_requests` in the results and compare the choice of packages with `replay.json`. We kept the answers to the ferry and Rust questions under `book/sources/languages`. Only the Blood report appears in the old history as a count. Start with the report's digest and follow it back.

For the ferry compare [the two implementations](https://github.com/firstpair/brattle/tree/356f2ab2db1cccfebadd8855115e85b9bbce4c04/examples). For the Rust report see [Rox](https://github.com/querygraph/rox). The OCaml statements and both companion proofs belong to [the Vox example](https://github.com/querygraph/vox/tree/73ff4f3/examples/data). The small experiment in `book/tools/vox.py` uses this version and separate copies to show the two claims coming apart.

## Who did what

I set the direction of this work, kept asking for the time on eight workers and brought the languages and the people working on them to the same machine. The first person in the narrative is mine. We kept the contributions of the two conversations distinguishable wherever we could recover them from the work.

Claude Fable 5.2 began the Orleans session. Claude Opus 5.6 continued it. The credits in the commits run from `b4c1dac` through `97df144` for Fable and from `f4815cd` for Opus. The Orleans side built the checker, measured the successive designs, kept the kernel notebook and prepared submissions. One credit is missing from the log. Astra wrote `9c418c8`, the second Arena entry, with the stored application heads and work grouped by name. Astra also reviewed the designs, made experiments and patches at Ordeal, developed the arithmetic and registry experiments described here and drafted this book from the two records. The Rat and Den work includes changes made and integrated in their own projects. The designers of the competing checkers contributed an extraordinary public collection of ideas, tests and counterexamples.

After the first manuscript was complete, Opus read it from beginning to end, checked it against the Orleans notebook and corrected our account of the experiments and their authors. Opus read the changes in context and checked four of the diagrams. In checking the date of the Arena build for that second reading we repeated the little power experiment with both switches. The measurements at Ordeal and the registry experiments were checked separately.

One last instruction for the laboratory. When you improve one of our numbers, keep the old program.
