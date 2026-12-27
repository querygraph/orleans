# The Orleans laboratory

Start at the root of the Orleans checkout. The paths below assume Python 3.12 or newer and a POSIX shell. All the short Git IDs in this file refer to Orleans unless a project is named. Keep the historical commits when cloning.

## The offline edition

For the hosted edition, [open the six experiments](https://firstpair.org/learn/orleans/). For the offline copy, run `python3 -IB book/tools/reader.py` in the checkout and open `book/build/orleans-lab.html`. This single file includes the six interactive experiments, their data and the riverfront panorama. Once built, it works on its own in a modern browser. The Arena and Lean views read recorded observations. The arithmetic and ferry use small models. The two dates exercise compares stored digests and times. The Den exercise lets you step through a day of proofs, damage an update and choose between two dependency selections. The experiments below take you back to the actual programs.

## Ten minutes with the records

```sh
python3 -IB book/tools/check.py
python3 -IB book/tools/history.py
diff -u book/lab/a.ndjson book/lab/b.ndjson
```

The first command checks the observations used in the book. It recalculates the two orders of finish, the Mathlib census totals and the medians in chapter 6. It regenerates the two little exports and all 41 review files. It checks the verdicts in the transcripts, the identities in the tables and the three Vox outcomes. It also feeds the checks damaged records. One of them swaps two proof histories between archives with the same version number.

The second command examines just the four-program transcript. The third should exit with status 1. Read the last line in each export, then look up the expressions numbered 7, 8 and 9. What does the proof at 9 actually prove?

The records are observations. These commands make no network requests, build no programs and establish no new theorems.

## Sort the Arena by hand

Read [the saved table](../sources/arena-20261227.tsv). It joins the index to the Mathlib results of the generation at **2026-12-27 18:50:19 UTC**, Arena revision [0f1680bc](https://github.com/leanprover/lean-kernel-arena/tree/0f1680bcad10a23170495b412e58374c0470fdc4). The index gives the right, wrong and other counts. The Mathlib page gives elapsed time, instructions and peak resident memory. The checker page identifies the Orleans build. A blank worker count means the row specified no count in our table.

Of 38 checkers, 32 accepted this file. One minute is 60 seconds. One trillion instructions is a thousand billion. Sort twice. Now exclude the three Mathlib finishers with a wrong answer on a required small file. Compare the two sets of ranks. The official page uses other information about correctness in its ordering too. The chapter uses the two simple sorts with all 32 finishers.

`book/tools/extract_arena.py DIR` accepts a directory with `index.html`, `mathlib.html` and `orleans.html` from **one generation**. Its output is a new table on standard output. The pages change, so save new results separately. For the original large input, compare `python3 book/tools/count_export.py /path/to/Mathlib.ndjson` with [the census](../sources/mathlib.json). The census program expects the compact one-record-per-line spelling. It does no proof checking.

## Ask the historical programs

On x86-64 Linux with the build tools listed in `tools/arena-build.sh`, try

```sh
python3 -IB book/tools/history.py --build
```

The archived scripts use `RATTLE` and `RATTLE_LIBRARY` if supplied. Otherwise they can download the pinned tools. Each checker builds in a new temporary directory. Match the 16 answers first and the four hashes next. Try explaining why the simple pair by itself would have failed to tell the programs apart. The record is [history.txt](../sources/history.txt).

The scope experiment also works in two stages. Any host can regenerate the files. To save output, use a fresh directory outside any Rat workspace.

```sh
work=$(mktemp -d)
python3 -IB book/tools/scope.py "$work/cases"
```

On x86-64 Linux, build the old program and give it the same questions. The argument to `scope.py` must be a new directory on each run.

```sh
mkdir "$work/old"
git archive 9c51276 tools/arena-build.sh term/src export/src cli kernel/src nat/src |
  tar -x -C "$work/old"
(cd "$work/old" && sh tools/arena-build.sh "$work/old/orleans")
python3 -IB book/tools/scope.py "$work/again" --orleans "$work/old/orleans"
```

The [41-row table](../sources/closures.tsv) includes the SHA-256 of each input. The Lean column records the Orleans session's comparisons with Lean 4.38.0-rc2, using `leanchecker --from-export FILE`. The last three columns give our runs of the older program with K0, with K2 first, and of `cdbd67e` with K2 first. The command above checks the two columns belonging to `9c51276`. It does not run Lean. Expect 17 acceptances by K0 and 21 with K2 first. Find one example where a change inside the checker is invisible in those columns.

## Give the same theorem twelve names

With Lean 4.37.0 on your path, including its own `leanchecker`, run

```sh
work=$(mktemp -d)
python3 -IB book/tools/lifts.py "$work/lifts" --lean
```

Without `--lean` the script only writes the files. The [original twelve exports](lifts.tar.xz) came from Opus. Each copy marked `moved` has just the four quotient records moved to the end. The two columns in [the transcript](../sources/lifts.tsv) record which names worked in both positions. Here `unknown` means Lean rejected the file with the specific diagnostic `unknown constant 'Quot.lift'`. An unrelated failure stops the script.

## Same file, two ways to choose a kernel

The [option transcript](../sources/options.tsv) records the exact arguments, file and program digests, exit code and output for two checkers. The name exercise accounts for 96 of the rows. Look at the other four before running the following.

```sh
python3 -IB book/tools/options.py
```

To reproduce the answers, build each historical version on x86-64 Linux. This uses the same dependencies and compiler as the four-program experiment above. Run with a complete clone.

```sh
work=$(mktemp -d)
for v in 6957560 cdbd67e
do
  mkdir "$work/$v"
  git archive "$v" term/src export/src cli kernel/src nat/src tools/arena-build.sh |
    tar xf - -C "$work/$v"
  sh "$work/$v/tools/arena-build.sh" "$work/$v/orleans" &&
    python3 -IB book/tools/options.py --orleans "$work/$v/orleans"
done
```

The two numbers beside `bad_slower_power.ndjson` in the later build agree. The first refusals name different things. Where did the check by format stop?

## Give the arithmetic to a caller

The three candidates begin with `nat` from `756a4fb`. Rat packs the README. The two patches therefore include the changes to that file as well as to the code and proofs. [The record](../sources/proofs.json) has the full archive hashes, the exact questions and the times on the private shelves. Each of the two drafts of 0.1.1 had its **own** shelf. Only 0.1.0 was a public release in this experiment.

A host with Git can inspect the experiment without installing Rat.

```sh
work=$(mktemp -d)
python3 -IB book/tools/arithmetic.py "$work/inspect"
diff -u "$work/inspect/length/nat/src/lib.rt" "$work/inspect/digits/nat/src/lib.rt"
```

To pack the libraries and prepare three independent customers, give the script a Rat executable and another fresh location. Set `RAT` to its **absolute** path and make sure its Rattle toolchain is available locally. The archive experiment used Rattle `3237c1496bb7566637d2bacf51c67d8c984d4e56`.

```sh
python3 -IB book/tools/arithmetic.py "$work/packed" --rat "$RAT"
```

Check the three digests the script prints. In each directory compare `nat/rat.toml` with `extracted/rat.toml`. Look for the empty dependency table. Then inspect `customer/client/src/lib.rt`. The customer lives outside the archive. No version of the library gets to write the customer's proof.

The following commands use development features of Rat including `--fresh`, structured proof inputs and proof reports for tests. The first observations used Rat `060eeaf` and Den `3759a6a`. The later combined Rat review build was `ff19df5`. A binary's version string alone cannot tell you which of these features it has. These revisions may require access to local review branches. Use an isolated worker and allow time for real proofs.

```sh
for draft in length digits
do
  (cd "$work/packed/$draft/customer" &&
    "$RAT" prove --offline --locked --fresh -p orleans_nat_client --json)
done
```

Run in a shell that continues after the first refusal, or run the commands separately. The first draft bounds the length but gives the caller too little information about the digits. Check which package failed before drawing a conclusion. In the second draft both proofs should pass.

To try changing one thing at a time, run the following with the same Rat build. The script makes a temporary copy. First it asks the prover about the unchanged library and its tests. It then tries five individual changes and checks their diagnostics.

```sh
RAT="$RAT" python3 -IB "$work/packed/digits/experiments/limbs/check.py"
```

The direct Rattle program in `experiments/limbs/padding.rt` uses 2³² as its witness. The binary comparison takes the Arena source of `6957560` from this checkout and the arithmetic candidate from the prepared directory. Run on x86-64 Linux with `RATTLE` and `RATTLE_LIBRARY` set to absolute paths. The `GIT_DIR` assignment gives the second script access to the archived build recipe.

```sh
git_dir=$(git rev-parse --absolute-git-dir)
(
  cd "$work/packed/digits" &&
  sh experiments/limbs/padding.sh &&
  GIT_DIR="$git_dir" sh experiments/limbs/binary.sh
)
```

The first script should distinguish `Some(4294967296)` from `None`. The second should report identical executables. Compare with [the three recorded program digests](../sources/programs.sha256). The digest tells you which program ran. It says nothing about the promises made to the caller.

Try the same three builds through Rat. Use its review version `ff19df5` with the same Rattle revision as above. The script tells Rat to read the profile the shell script used and checks the executable against the recorded program. It builds from a full Orleans checkout with the historical commits.

```sh
work=$(mktemp -d)
python3 -IB book/tools/builds.py "$work/programs" --rat "$RAT"
```

Read the input and output digests in [the three reports](../sources/builds.json). Find the `orleans_nat` source in each list of units. Locate it in the project proof, then follow the packed edition into [the two customer reports](../sources/callers.json). What was the customer able to prove when the executable stayed the same?

## How far did the registry get?

Start with [the original history](../sources/history-before.json), the [three groups of results](../sources/shelf.json) and [the separate replay](../sources/replay.json). The Den comparison used development revision `75b11d1`. Use the following independent reconstruction from this checkout with Python alone.

```sh
python3 -IB book/tools/shelf.py
```

Count the distinct pairs of package and version seen after each group, including the old history. Now count the observations made during each group. When do the totals agree? As a separate exercise, use the proof record for `s3_requests` 0.1.0. Compare its source, its dependencies, its proof inputs and the observation time under the two selections. The replay happened later.

The script tries four damaged histories and a changed choice of dependencies. It checks the record supplied with the book. It neither fetches the original archives nor repeats the prover's work. The live public history can change independently of all these files.

## Compare the ferry and Rust reports

Under [languages](../sources/languages/) the files `rattle.json` and `blood.json` are Rat's answers for the ferry. Compare the last Blood count with [the actual compiler report](../sources/languages/blood-report.json). Check `tests.native` and `tests.vm`. Compare the number of clauses with the number of safety checks. Find the clause on `load` that sets the bounds. Would it rule out a ferry that lets the third party in?

For the Rust example, `rox.json` gives the two copies of `percent-encoding`. In `functions.json`, count the answers to each of the two questions in `asked`. Then search for `percent_encode_byte` and read the explanation on line 96 of the source as recorded by Rox. The Rust counts come from the second revised copy.

## Separate two claims in OCaml

Use [Vox](https://github.com/querygraph/vox) at `73ff4f38a22a547298bc6b42f51284c38e7a6b06`, its Vox 0.8.0 binary and a working AnTT backend. Let `VOX_DIR` name the Git checkout and `VOX` the binary. The tool reads the example at that exact commit and changes only temporary copies.

```sh
python3 -IB book/tools/vox.py "$VOX_DIR" --vox "$VOX"
```

The [transcript](../sources/vox.txt) has three outcomes. The original function passes both claims. A function that discards the entire list passes the claim about every remaining slot being full. Asking it to preserve the contents too exposes the failure at the first occupied slot. The expected diagnostic is `V302` in `law_compact`.

## What to keep after an experiment

Record the inputs, the command, the tools and the verdict, including the failures. Keep the time and machine alongside a timing. Say whether a previous answer was reused. For a library keep the actual archive too. No command in this laboratory submits an Arena entry, publishes a package, writes to the public Den or signs a release.
