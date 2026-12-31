# What follows what

For each Orleans module: the slean file it follows, Gruszka's counterpart, and the revision of
each that it was last brought up to (GOALS.md, G4). `tools/references.sh status` lists what has
changed in those paths since.

"Follows" means that the behaviour is meant to agree, not that the code was translated. Where
Orleans differs on purpose, the difference is in the last column.

| Orleans | slean (`~/src/lean/slean`) | Gruszka (`~/src/lean/gruszka`) | Brought up to | Differences |
| --- | --- | --- | --- | --- |
| `export/src/scan.rt` | `engines/slean-olean/src/ndjson/json.rs`, `fast.rs` | Susz (`susz pack`, a separate crate) | slean 9e2e6eb1e955 | Reads in place and never leaves a line; no general JSON value |
| `export/src/record.rt` | `engines/slean-olean/src/ndjson/parse.rs` | Susz | slean 9e2e6eb1e955 | Decoding touches no store, so batches decode on any thread |
| `export/src/read.rt` | `engines/slean-olean/src/ndjson/read.rs`, `ports/slean-leanexport/src/parse.rs` | Susz | slean 9e2e6eb1e955 | Resolves in file order on one thread (slean places terms from its parsers); declines ids that are not places (slean maps them on a slow path); a repeated name is declined |
| `export/src/usual.rt`, `ahead.rt` | | | | The usual lines to the byte, and whole chunks on all threads, each thread taking a chunk through all its steps. Anything unexpected starts `read.rt` again, which alone refuses a file |
| `export/src/rows.rt`, `copies.rt` | | | | The rows while the threads fill them in, and first copies of terms. A term's form without the numbers of its variables is an idea of lojok's shapes and Diesis, and to compare the rows themselves is PluPlu's; all three read about and not copied |
| `term/src/deep.rt` | | | | The sets of variables that a mask of 32 bits has no room for, up to 128 variables. lojok and Diesis have wider masks; the table is ours |
| `term/src/*.rt` | `engines/slean-term/src/{node,store,decl,ids}.rs` | `src/` term tables, `docs/architecture.md` | slean 9e2e6eb1e955, gruszka 8600997709f9 | Five words a term as in LeanOx's `Store` (slean has 16 bytes and cold fields beside); small `Nat` literals inline; no hash index |
| `kernel/src/check.rt` (K0) | `engines/slean-kernel/src/tc.rs`, `specs/014-kernel` | `src/`, `docs/architecture.md` | Lean v4.37.0 and v4.38.0-rc2 `src/kernel/type_checker.cpp` | Follows Lean's file function by function, substitution and all; the numeral size policy is `nat_bytes` and `check_nat_size` |
| `kernel/src/inductive.rt` | `engines/slean-kernel/src/inductive*.rs` | `src/kernel/` | Lean `src/kernel/inductive.cpp`, `quot.cpp` | The quotient's comparison with the kernel's four is here for both Leans |
| `kernel/src/replay.rt`, `share.rt` | `ports/slean-kernel-lean` | | Lean `src/Lean/Replay.lean`, and `src/LeanChecker.lean` of v4.37.0 for the quotient's three names and the check after the replay | Plans the whole replay first, then checks on many threads; one without work takes half of another's |
| `nat/src/lib.rt` (`orleans_nat`) | `num-bigint` | | | Written by hand: `num-bigint` doesn't compile with Rox yet (UPSTREAM.md). A package of its own, proved free of overflow and of indexes out of bounds (`rat prove -p orleans_nat`) |
| `kernel/src/level.rt` | `engines/slean-kernel/src/level.rs` | `src/kernel/level.rs` | Lean v4.37.0 `src/kernel/level.cpp` | Follows Lean's file itself, function by function; order of `max` arguments by name as slean (FR106), where Gruszka goes by id and compares completely |

Lean itself: the kernel is `src/kernel` of `~/src/lean/lean4` (a sparse clone), followed at
v4.37.0 for files of format 3.1 and at v4.38.0-rc2 for files of format 3.2; the replay is
`src/Lean/Replay.lean` of each with `src/LeanChecker.lean`, and the reader's keys for each kind of
record are those of `src/LeanExport/Parse.lean` of v4.37.0 and of `Parse.lean` and
`Scan/Scanner.lean` of v4.38.0-rc2. In the code a rule of 4.38
stands under `v438`. The export format is `~/src/lean/lean4export`, 3.1.0 and 3.2.0.

Reviews of the references are in `reviews/`, one file a review, named by its date. The Arena's
checkers read for ideas (aitp, hyperlean, nano-lean, kefir) are cloned under
`~/src/lean/arena` and are not followed commit by commit.

`kernel/src/k2.rt` and `kernel/src/heap.rt` (K2, which is asked first) follow no
file line by line. What each idea is from: checking values and not terms, and a function
down the type it has to have, AITP; whether something can be a proof read off its head's declared
type, lojok, slean and AITP; two functions compared down their binders in two frames, slean; a
session of 2^18 values kept across declarations, LeanOx and slean's 4.38 branch; an instance's one field evaluated without the others,
lojok and Diesis; declarations in
the file's order and in runs, slean and AITP; evaluations kept under a term's first copy, lojok
and Diesis. Its rules are those of Lean 4.38's
`type_checker.cpp` and `inductive.h`, or it gives up; for a file of format 3.1 they are 4.37's where
the two differ in what a reduction gives (DESIGN.md 19).

`kernel/src/k2/cases.rt` (a trial, DESIGN.md 20) follows no file either. From sieve (Apache 2.0, `crates/flk-kernel/src/compute/stdlib_probe.rs`) is the idea to
prove a rule for a library's function by running the function's own definition with symbols. To do that for each place where a program looks at something, and to
make a table of it, is partial evaluation as in the textbooks.

