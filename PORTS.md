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
| `term/src/*.rt` | `engines/slean-term/src/{node,store,decl,ids}.rs` | `src/` term tables, `docs/architecture.md` | slean 9e2e6eb1e955, gruszka 8600997709f9 | Five words a term as in LeanOx's `Store` (slean has 16 bytes and cold fields beside); small `Nat` literals inline; no hash index |
| `orleans_kernel` (not started) | `engines/slean-kernel/src/{level,nbe/*,tc}.rs`, `specs/014-kernel` | `src/`, `docs/architecture.md` | | |
| `kernel/src/level.rt` | `engines/slean-kernel/src/level.rs` | `src/kernel/level.rs` | Lean v4.37.0 `src/kernel/level.cpp` | Follows Lean's file itself, function by function; order of `max` arguments by name as slean (FR106), where Gruszka goes by id and compares completely |

Lean itself: the kernel is `src/kernel` of `~/src/lean/lean4` (a sparse clone), followed at
v4.37.0 for files of format 3.1 and at v4.38.0-rc2 for files of format 3.2; the replay is
`src/Lean/Replay.lean` of each, and the reader's strictness for 3.2 is that of
`src/LeanExport/Parse.lean` and `Scan/Scanner.lean` of v4.38.0-rc2. In the code a rule of 4.38
stands under `v438`. The export format is `~/src/lean/lean4export`, 3.1.0 and 3.2.0.

Reviews of the references are in `reviews/`, one file a review, named by its date. The Arena's
checkers read for ideas (aitp, hyperlean, nano-lean, kefir) are cloned under
`~/src/lean/arena` and are not followed commit by commit.

`kernel/src/value.rt` (K1, experimental) follows no file line by line. Its shape is Gruszka's
`docs/architecture.md`, "Values" (closures, delayed arguments, neutrals, all made once), and
LeanOx's evaluator (`~/src/leanox/FASTER.md`); its checks will follow Lean's
`type_checker.cpp` as K0 does.

