# Orleans · Goals

**Orleans is all of Lean 4 in Rattle, and the fastest Lean there is.**

It starts as a rewrite of [slean](https://github.com/vjeux/slean), the Rust
Lean, and has to beat it. It is judged against slean, against
[Gruszka](https://github.com/jasisz/gruszka), against Lean's own kernel and
against [LeanOx](../leanox), its OxCaml sibling.

This file is the source of truth for what Orleans is for. `AGENTS.md` holds
local facts and paths. Keep the status at the end current at every checkpoint.

## The goals

### G1 · The fastest Lean

- Orleans checks every input faster than every other checker, on one thread
  and on many. Many threads are what count most: parallelism is designed in,
  not added.
- A claim needs evidence (see [Measuring](#measuring)). "Faster" means wall
  time, with retired instructions and peak memory reported beside it.
- The first target is the kernel on `Lean.ndjson`, then `Mathlib.ndjson`, then
  `.olean` input, then everything else slean does.

### G2 · Abstraction that is the performance

- The speed comes from the shape of the design, not from tricks on top of it:
  a frozen store that every thread reads without locks, a scheduler that keeps
  every core busy, an evaluator whose layout makes the common case one read.
- One implementation of each idea. An experiment lives beside the real thing
  only while the two are being compared; then one of them goes.
- Each package has one job and a narrow interface, and stays small enough to
  review in one sitting and to prove in one build (about a thousand lines).
- No thousand small cuts. A change worth 1% that makes the code harder to read
  is not kept. Prefer one structural change worth 5%.
- Every refactor is measured before and after.

### G3 · Sound, and in the end proved

- **The contract is Lean's verdict.** Orleans accepts what Lean's kernel
  accepts and rejects what it rejects, following `type_checker.cpp` rule for
  rule. A shortcut that could change a verdict lands only with a proof that
  it doesn't. slean learnt this the hard way in December 2026: a reused
  variable number proved `False`, and it deleted its unproved shortcuts
  (`reviews/2026-12-25-slean.md`).
- Sound first. An optimization that adds a failure mode, an overflow, a fixed
  limit or an unstated invariant is not an optimization.
- Rattle's edge over Rust is that an index or an addition is a proof goal and
  costs nothing at run time. Orleans earns that: every package ends up passing
  `rat prove`, with no `unproved` grant.
- Until a package is proved, it is honest about it. Input is untrusted, so the
  reader checks every id before storing it, and later stages index the store
  on the strength of that check. Each such invariant is written down beside
  the type that carries it, as the contract the proof will state.
- Never weaken a contract to get a pass.

### G4 · Easy to follow slean and Gruszka

- `tools/references.sh pull` fast-forwards the clones in `~/src/lean`
  (`slean`, `gruszka`, and Lean's own sources when present).
- `references.lock` records, for each reference, the revision Orleans last
  reviewed. `tools/references.sh status` lists the commits since then that
  touch the paths Orleans ports, so a review starts from a short list, never
  from a diff of everything. `tools/references.sh pin` records a finished
  review.
- [PORTS.md](PORTS.md) maps each Orleans module to the slean file it follows
  and to Gruszka's counterpart, with the revision it was last brought up to.
  A ported file names its source in its first comment.
- An idea taken from either is recorded with its measurement, and so is an
  idea tried and dropped, so that nothing is tried twice.
- Counters match slean's `nbe-stats` names, so the two can be compared count
  for count on the same input.

### G5 · Easy to follow Lean

- Everything that depends on Lean's version lives in one place: the export
  format's keys and version range, the names and types of the built-ins, the
  table of primitive operations, and limits such as the size of a `Nat`
  literal. No other module names a Lean version.
- The reader takes the Lean version and the format version from the export's
  first line, and declines one it doesn't know, saying so.
- A new Lean release is a checklist, not a project:
  1. make exports of `Lean` and `Mathlib` with the new toolchain;
  2. `tools/references.sh status lean4` lists what changed under `src/kernel`
     and in lean4export between the two tags;
  3. update the version module, run every export, compare verdicts and counts
     with slean, Gruszka and Lean itself;
  4. pin the new tag in `references.lock`.
- The inputs on this machine are already Lean 4.37.0 (lean4export 3.1.0),
  while slean still names v4.36.0 as its target.

### G6 · Use what LeanOx learnt

LeanOx has measured most of this design space against slean already. Take its
conclusions, and its negative results too (`~/src/leanox/ARCHITECTURE.md`,
`FASTER.md`, `BENCHMARKS.md`):

| From LeanOx | In Orleans |
| --- | --- |
| A frozen term store, five 32-bit words a term (head, three operands, support mask), read by every thread with no lock | `orleans_term` (done) |
| Records parsed in place; workers decode batches while one coordinator resolves the previous batch in file order | `orleans_export` (decoding is parallel; resolving is in order on one thread, and not yet beside the next decode) |
| Evaluation instead of substitution; values, environments and levels hash-consed per worker; what is known of a value stored beside it | taken in K2 (DESIGN.md, 17) |
| Closures keep only the slots their term reads, so equal closures are one value | taken in K2, with the exact set of variables (slean FR10: a "maybe" decides nothing) |
| Environments as runs in a slot pool; a push at the top copies nothing | to take; compare with slean's runs of six over frames |
| Small direct-mapped caches for `eval` and `infer`; exact tables for conversion | taken in K2: the small tables save work and decide nothing |
| The 512 largest bodies first, then chunks of 64 neighbours, with stealing | taken: the 512 largest, then runs of up to 1,024; the first wrong declaration is then found in Lean's order |
| `latest`: the last declaration a term names, so visibility is one comparison | open: slean deleted its table (428 MB on Mathlib) and checks in file order |
| Workers reuse facts across declarations; sessions of 2^16 to 2^17 values | K0: **not to take**, each declaration starts from an empty checker (slean FR85). K2: taken, sessions of 2^18, for declarations that name only what is before them (`Plan::is_sound`; DESIGN.md, 17.2) |
| Free variables reused under a binder of the same type | K0: **not to take**, this is the family that proved `False` in slean. K2: taken, with a number that no variable of that type in scope has (DESIGN.md, 17.2, the first claim to review) |
| An argument that the codomain doesn't mention is never evaluated; a spine checked in one pass over the Pi chain | the first **not to take without a proof**: slean deleted its argument masks as verdict-changing. K2 goes over the chain once, and evaluates and checks every argument |
| Congruence probe within a step budget before unfolding; reductions that meet stop early | K0: **not to take**, Lean compares arguments first only for two regular definitions of one height. K2: taken, for by 4.38's rules what it finds equal Lean finds equal, but for limits (DESIGN.md, 17.4 and 17.8) |
| Interleaved runs, minimum and median; bound an idea before building it | `tools/bench.sh` (no instruction counts: the VM has no counters) |
| Tried and dropped: derived rules (2–4% for 675 lines), frames of 32, larger lossy caches | not to be repeated without a new reason |

### G7 · Rust crates go to the den

- When Orleans needs a Rust crate that slean uses, it is not rewritten inside
  Orleans. It is roxified with [Rox](../rox) and uploaded to the den
  (`rat den rox`), and Orleans depends on it as `rox:NAME`.
- First check `rat info rox:NAME`. slean's kernel uses `hashbrown`,
  `rustc-hash`, `smallvec`, `num-bigint`, `num-traits`, `num-integer`,
  `blake3`, `rayon` and `serde_json`. The den has copies of the first six;
  `num-bigint` 0.5.1 and `num-traits` 0.2.19 are "for Cargo only" there.
- A hand-written replacement is justified only by a measurement, and then it
  goes to the den as a package of its own too.

### G8 · Advance Rox, rat and the den

- Orleans is the large customer that these three need. Whatever it trips over
  in them is fixed in their repositories directly (they are ours), not worked
  around here.
- Each gap is recorded in [UPSTREAM.md](UPSTREAM.md) when found, with a
  reproduction, and struck when fixed.
- Orleans's own packages are published to the den as they are proved.

### G9 · All of slean

The kernel is the first slice, not the last. In order:

1. **Export reader and frozen store** — read `Lean.ndjson`, validate, freeze.
2. **Kernel** — levels, evaluation, conversion, inference, inductive types,
   recursors, quotients, literals. Accept `Lean.ndjson` and `Mathlib.ndjson`;
   reject slean's and Gruszka's soundness vectors and the Arena's.
3. **Parallel checking** — the scheduler; win on many cores.
4. **Binary input** — `.olean` files and a pack format, so no text is parsed.
5. **Proofs** — `rat prove` for the store, the reader and the kernel.
6. **The rest of slean** — runtime, interpreter, frontend and elaborator,
   Lake. Each is planned when the one before it wins.

## Design

A rat workspace. Dependencies point downwards only.

| Package | Job |
| --- | --- |
| `orleans` | The command line: `orleans stat FILE`, later `orleans check FILE -j N` |
| `orleans_kernel` | The checker (planned) |
| `orleans_export` | lean4export NDJSON into a store: an in-place scanner, the record grammar, validation |
| `orleans_term` | The frozen store: names, levels, expressions, declarations. Knows no input format |

- **Ids are indices.** Names, levels and expressions are `u32` indices into
  flat arrays. The export's own ids are dense and in order, and the reader
  requires that, so no table translates them.
- **A term is five words**: kind and flags with the loose-variable bound, three
  operands, and a mask of the loose variables below 32 that it reads. The
  reader computes the bound and the mask from the children as it stores a
  term, which is also how it validates them.
- **Metadata stays a term.** Lean's kernel looks through it in some places
  only, so an `mdata` record is a term of its own around what it wraps.
- **Frozen means frozen.** After reading, the store never changes, and every
  worker reads it without synchronization.

## Measuring

- Orleans, slean and Gruszka run in one x86-64 Linux container
  (`orleans-bench`), each built for release there, on the same file.
  `tools/bench.sh` builds, copies the binary in, and interleaves the runs.
- Colima shares no host folder, so inputs are copied into the container's
  volume (`/work/exports`). rat's own container has no mounts and eight CPUs;
  it is for building and proving, not for timing.
- Report minimum and median of interleaved rounds. One run on a busy machine
  varies by several percent. Report the revisions of all three.
- Compare like with like. Gruszka's time includes packing unless a prepacked
  Susz file is measured, which is reported apart. A native macOS run against a
  containerised one is a rough guide only, and is labelled so.
- A wall-time difference that instruction counts don't confirm is rechecked on
  a quiet machine before anyone acts on it.

## Working rules

- Act, don't ask, where the choice is ours to make. Report what was chosen.
- Each checkpoint is a commit; this file's status moves with it.
- Distinguish what was measured from what is expected, in every sentence.

## Status

Checkpoint of 2026-12-31. Measured facts first, then what is next.

The 31 December submission uses the code and profile of `8e16597`. Forced early checking
rejected the changed million-digit ByteArray file after about 804 s, beyond
the 300 s limit (PODIUM.md 5.8). See 5.6 for the
final profile's timings and 5.7 for the comparison with K0 and two untested
cases where proofs by computation may disagree with Lean's number limits.

### Done

- **Workspace**: `term/` (`orleans_term`), `export/` (`orleans_export`), `cli/`
  (`orleans`); 2,600 lines of Rattle with its tests. `rat build --release` and `rat test`
  pass (four tests of the reader). `rat prove` is not passing: it reports
  open goals in every package, as expected before the proof slice (G9.5).
- **Slice 1, the reader and the store, works.** `orleans stat Lean.ndjson`
  reads all 14,234,452 records: 1,039,708 names, 4,810 levels, 13,014,199
  expressions and 184,136 declarations in 175,734 blocks. Susz reports the
  same names, levels and expressions, and slean the same 175,734.
- **Bad input is declined, not trusted.** `tools/bench.sh fuzz` runs the
  reader over 408 damaged or truncated exports on one and three threads:
  every run ended in "declined" or a clean read, none in a crash.
- **Tracking** (G4, G5): `tools/references.sh`, `references.lock`, `PORTS.md`.
  Gruszka, lean4export and a sparse lean4 are cloned beside slean in
  `~/src/lean`. On its first run `pull` moved slean forward by 498 commits on
  the followed paths, since reviewed (below).
  Lean's kernel has 34 commits after v4.37.0, among them a soundness fix
  (#17366, large elimination nested under small).
- **Measuring** (G1): `tools/bench.sh` and the container `orleans-bench`, with
  slean 9e2e6eb1e955, Gruszka 8600997709f9 and susz 0.8.1 built for release.

### Measured, on Lean.ndjson in `orleans-bench` (16 CPUs)

The machine carried other work all day (load average 20 to 30 in the VM), and
the VM has no hardware counters, so these are wall and CPU times under load.
Take the ratios as rough.

| | Wall | CPU time |
| --- | --: | --: |
| `orleans stat`, 16 threads | 1.05–1.10 s in a quiet spell, 1.6–2.0 s under load | 3.3 s |
| `orleans stat`, 1 thread | 1.8–1.9 s quiet, 2.6–2.9 s under load | 2.7 s |
| `slean-kcheck --read-only` | 0.55–0.90 s | 2.9 s |
| `susz pack` (Gruszka's reader, and it writes a file) | 0.70–1.05 s | 2.9 s |

- **Orleans does not beat slean at reading yet.** It spends the same CPU time
  and about twice the wall time, because resolving is on one thread: of a
  1.07 s read, decoding on 16 threads is 0.18 s, resolving 0.66 s and the
  file's `read` calls the rest.
- For the kernel, the times to beat, single runs earlier the same day:
  slean (9290cba) checks Lean.ndjson in 28.9 s on one thread and 5.4 s on
  eight; Gruszka checks the packed file in 2.9 s on its default workers, after
  0.9 s of packing. **Gruszka, not slean, is the one to beat.**

### Learnt

- The canonical shapes matter: decoding the four commonest lines without the
  general key tables took one thread from 3.0 s to 1.9 s.
- First touch of memory is dear in this VM (13 million pushes: 180 ms cold,
  55 ms warm), and huge pages have to be asked for (`orleans_term::Pages`, since 2026-12-26).
- Reading a term's children while resolving costs about 0.2 s of the 0.66 s.
- Not kept: resolving one window while the next is decoded. It measured
  slower (resolve 1.0 s against 0.66 s), but under load, so it is unproved
  either way. Measure again on a quiet machine before deciding.

### Reviewed on 2026-12-25

Four reviews, in `reviews/`:

- **slean to 9e2e6eb1e955** (pinned). It gave up its unproved shortcuts for
  Lean's verdict and now checks Lean.ndjson in about 10 s on eight threads
  where the revision of a week before took 5.4 s (single runs under load).
- **Gruszka 0.4.2.** 1.9 to 2.9 s on the same file, by the shortcuts slean
  deleted: variables reused (it accepted proofs of `False` in 0.3.8 and
  0.4.0), sessions across declarations, every failed comparison remembered.
  Its layout is worth having; its shortcuts need proofs.
- **Lean 4.38's export format, 3.2**: five flags on inductive types,
  `isReflexive` gone, byte array literals; Lean's own reader is strict now.
- **The Lean Kernel Arena's Rust checkers** (aitp, hyperlean, nano-lean,
  kefir). The Arena ranks by wrong verdicts, then by instructions on Mathlib;
  Gruszka is in the middle of it. Best ideas: proofs kept apart and dropped
  when done (Mathlib in 0.8 GB), 8-byte terms, fast paths that may only say
  "equal", a serial replay in file order that decides every failure.

What they change: G3's contract and G6's table above; metadata stays a term;
the reader refuses blank lines, unknown keys and format 3.2. Run over both
projects' 710 crafted files, the reader wrongly declines a repeated name
record and a name number above 32 bits.

### Kernel, begun 2026-12-25

- **`DESIGN.md`, revision 2**, answers `ASTRA-REVIEW1.md`. The review found
  that Lean 4.37's verdict depends on which object a level is, and that the
  kernel's environment is what Lean's replay gives it, not a file prefix.
  The `Levels` below interns by content and is to be rebuilt.
- **An oracle**: `tools/oracle.sh` runs Lean 4.37.0's `leanchecker
  --from-export` in the bench container over `tests/oracle` (19 cases, from
  the review and one experiment of ours) and keeps its verdicts in
  `expected.tsv`. On Lean.ndjson that checker takes 234 s of CPU on one
  thread and 1.5 GB.
- **Levels with identity** (`kernel/src/level.rt`): objects over classes of
  content; the review's case holds in both directions in a unit test.
- **K0** (`kernel/src/term.rt`, `check.rt`, `inductive.rt`, `nat.rt`,
  `replay.rt`; `orleans check FILE [THREADS]`; `ORLEANS_TRACE=1` says why a
  declaration is rejected, `ORLEANS_SLOW=1` which ones take long): terms as
  objects, Lean 4.37's type checker function by function with its five tables
  and two sets, projections, recursor and quotient reduction, eta for
  structures, literals with numbers of any size, inductive blocks with nested
  types, the quotient, and replay by dependencies on many threads.
  - **`Lean.ndjson`: accepted, Lean's verdict.** `tools/bench.sh check`, the
    three kernels one after another in the bench container, best of two:

    | | 1 thread | 16 threads |
    |---|---|---|
    | Orleans K0 | 54.5 s | 8.2 s |
    | slean `9e2e6eb` | 42.8 s | 6.1 s |
    | Gruszka `8600997` | 10.5 s | 1.7 s |

    Lean's own checker takes 234 s there. K0 is the literal port, and is not
    yet as fast as slean: G1 isn't met. (Timed at `1dd9512`. Since then the
    16-thread run went from 8.9 s to 7.9 s, timed alternately against that
    build while other work loaded the VM; the table awaits a quiet run.)
  - **710 crafted files** (650 of Gruszka's, 60 of slean's; in the bench
    container under `/tmp/vec`, with Lean 4.37's verdicts in `lean.txt`):
    Lean's verdict on 466 (236 accepted, 230 rejected), 242 declined (158 for
    format 3.2, the rest files that the reader refuses), 2 where Lean and
    Orleans both pass a minute. **None wrongly accepted, none wrongly
    rejected.** The files' `good_` and `bad_` are Gruszka's labels, not
    Lean's verdicts. What the files found:
    - Lean replays in the order of `Name.hash` (`Name.quickCmp`), and the
      order decides the verdict: a literal needs `Nat` or `String` in the
      environment without naming it, so `bad : False := 0` is "unknown
      constant" only if `bad` comes first. `replay.rt` has Lean's hash
      (MurmurHash64A, `mixHash`), checked against Lean on eight names, and
      walks as `Replay.lean` does; in 4.37 a projection's structure counts as
      a used constant.
    - After a nested block is restored, Lean checks the nested occurrences
      and the restored constructors, recursors and rules once more; an
      ill-typed argument of a nested type is caught only there.
    - Lean's recursion is deeper than 8 MB of Orleans's frames: each checking
      thread has a 1 GB stack. Past that Orleans crashes; a limit that
      declines is still to do.
  - Oracle cases: Lean's verdict on 17 of the 19. The other two are declined:
    `let-name-99` (the reader), and `list-block-indices-12`, where the file
    gives `List` twelve indices. Lean never reads that number and accepts;
    Orleans checks the block with its own count, but later declarations read
    the file's, so it declines.
  - Inductive blocks (`inductive.rt`, after `inductive.cpp`): the kernel's own
    declarations of a block (its types, constructors and recursors, and for a
    nested block the auxiliary types, under names no file has) stand in the
    environment while the block is added (`check::Extra`). At the end the
    file's constructors and recursors are compared with them by `==`, after
    `restore_nested`, as the replay does. Declined, never guessed: a record
    that lacks a recursor Lean would make, one whose `numIndices`, `isRec` or
    `numNested` differ from Lean's, a quotient whose four constants aren't
    Lean's, and anything unsafe in a block.
  - Threads: a record is checked in the environment of its place in the
    replay (`Plan`), so jobs are independent; the 512 largest records go
    first. The store carries the terms' hashes and which terms have two
    parents, filled once (`prepare`).
  - A page of a large `Vec::zeroed` that is read before it is written is the
    kernel's shared page of zeros; the write then copies it and interrupts
    every CPU of the process. Hash tables probe before they insert, so each
    growth paid it: 7 s of system time on 16 threads, a third of the samples
    under `perf`. `term::own_u32` and its kin write to each page first.
  - Measured on the way: the tables' hash spread badly (65% of the time in
    one insert; fixed, 84 s to 60 s). Then `look` 19%, `walk` 15%, the
    traversal memo 13%, the tables' lookups 11%.
  - Lean's master has changed since 4.37.0: `Quot` is in `Sort (max 1 u)`
    there. `add_quot` follows 4.37.0 and says where.
  - Not built: unsafe and partial definitions (`add_mutual`), which Lean's
    replay skips too.
- **LeanOx compared** (`reviews/2026-12-25-leanox.md`): its build here differs
  from Lean 4.37 on 8 of the 19 oracle cases.
- Reader, after the review: a `let`'s name is resolved, `decl_of` covers every
  name, a mask that can't be exact says so (`INEXACT`), and `Info::has_oracle`
  says whether a file is of the pair Orleans is held against.
- `kernel/` (`orleans_kernel`): **universe levels** after `level.cpp` of Lean
  4.37.0, function by function: `mk_max`, `mk_imax`, `normalize`,
  `is_equivalent`, `is_geq`, `instantiate`. Hash-consed, so Lean's `==` is
  `==` of ids; a worker's additions go with `reset`. `max` arguments are
  ordered by Lean's order of names (`Store::name_order`), never by id; a test
  holds the two apart. Limit: nesting of `max` and `imax` past 4,096 declines.
- Measured for the reader: placing terms on 16 threads in 4 MiB chunks, 45%
  of Lean.ndjson's terms have a child, or a child's child, in another
  thread's chunk of the same window (6.7% directly). Derived data can't be
  built chunk by chunk without a second pass over those.
- Stated limits of the reader, where Lean's own reader takes a file that Lean
  never writes: a name written twice under two ids, and a number in a name of
  2^63 or more, are declined.

### Format 3.2 and Lean 4.38, 2026-12-25

The pair the Arena runs: lean4export 3.2 files, held against `leanchecker` of
Lean 4.38.0-rc2 (the Arena pins rc1; the kernel is the same). A file's format
picks the rules (`Checker::rules`): 3.1 keeps Lean 4.37's, 3.2 gets 4.38's.

- **Reader**: the five flags of an inductive type (`hasEta`, `hasLargeElim`,
  `hasProjections`, `isImpredicative`, `isK`; no `isReflexive`), byte array
  literals, and a string checked as Lean's scanner checks it (UTF-8, no control
  byte, no lone surrogate). What Lean's reader is sure to refuse is a
  rejection (`Failure::Malformed`): an id out of order or not defined, a name
  declared twice, a byte array not in lowercase hex, such a string; and a
  loose variable in a declaration the replay gives the kernel. Other refusals
  stay declines, since this reader may be the narrower one.
- **Levels**: `is_equivalent` and `is_geq` fall back to the complete normal
  form of 4.38 (`Levels::complete`).
- **Checker**: projections by the flag; `String` and `ByteArray` literals
  through their first field; `whnf_core_cached`; `ByteArray.size` and
  `getAsNat!`; theorems never unfold; eta for a recursor short of its major
  premise; unit-like types by `is_unit_like`; rules instantiated at once.
- **Inductive types**: the flags are claims and are checked; constructors are
  checked with the types as axioms; no rules without large elimination; the
  nested occurrences are checked before the constructors are restored; a
  block is the types of an `all`, wherever the file has them, and the kernel
  makes a recursor that the file lacks.
- **Replay**: `String`, `ByteArray`, `UInt8.ofNat` first; `all` has to hold
  the type and stored types with stored constructors; a type, a constructor
  and the quotient's four are compared with the kernel's.
- **Depth**: 200,000 calls of the checker and 500,000 of a traversal, on the
  1 GB stacks, where 2,500 and 20,000 declined eight of the Arena's `perf`
  tests.

Measured against Lean 4.38.0-rc2 in `orleans-bench`:

| Input | Agree | Wrong | Declined |
| --- | --- | --- | --- |
| `Lean438.ndjson` (export of `Lean`) | accepted | | |
| The Arena's 505 tests (`tools/arena.sh`) | 501 | 0 | 4 |
| The 157 crafted files of format 3.2 | 48 | 0 | 109 |

- The four: two files that say format 3.1 with ids out of order (`either` in
  the Arena), a byte array written as a number, and
  `perf/discarded-argument-chain`, which Lean doesn't finish in 15 minutes
  either.
- Of the 109, 96 are from a pre-release exporter and have `isReflexive`
  beside the flags: Lean rejects them as unknown keys and this reader
  declines them. Nine turn on the name of a `let` inside the parameters of a
  nested occurrence, which a term here doesn't keep, and four give one name
  two ids.
- **The Arena expects more than Lean on 21 tests** (`bad-prelude`): files
  that redefine `Nat`, its operations or `String` wrongly and then use
  literals. Lean's kernel accepts them and the Arena's entry for it declines
  the group. Orleans follows Lean and accepts; to score there it has to
  check the prelude's definitions before it trusts a literal. Open.
- Against Lean's own time there, one after the other on a loaded machine,
  Orleans is ahead on most of the `perf` tests (`proj-applied-struct` 5.4 s
  to Lean's 39 s, `unfold-before-literal` 5.6 s to 25 s) and was far behind
  on four, each for one cause:
  - `is_def_eq` added a pair to the set of equal pairs each time it held,
    the pair (Nat, Nat) 65,535 times in a chain of `let`s, and the set looks
    past every copy: `bugs/bvar-index-overflow` 26.6 s to 0.19 s (Lean
    0.53 s), `perf/unit-like-eta-fail` 48 s to 0.63 s (Lean 1.5 s).
  - Numbers: products a limb at a time and division a bit at a time. Now
    Karatsuba above 40 limbs, 64 bits a step below (`carrying_mul_add`),
    Knuth's division, results of the right size at once, operands read where
    they are, and numbers below 2^64 without limbs: `bugs/nat-pow-size`
    18.8 s to 0.06 s (Lean 0.11 s), `perf/gf3-matrix-product` 15.4 s to
    6.8 s (Lean 4.3 s; a third of what is left is hashing and copying
    megabyte literals).
- The Arena's library tests (`tools/arena.sh libs` builds `init-prelude`,
  `init` 397 MB and `std` 699 MB with Lean 4.38.0-rc2), all accepted. On 16
  threads, alternately with Gruszka: `init` 3.9 s to Gruszka's 1.2 s, `std`
  6.5 s to 2.1 s; Lean's checker takes 75 s on `init`; slean refuses the
  4.38 flags. On `init`: 33.1 s on 1 thread, 16.9 on 2, 5.5 on 8, 3.9 on 16
  (40 s of processor time), so the threads scale and the kernel itself is
  the gap: `walk` 28%, `look` 12%, `map_find` 8%, `equal_at` 7%, `make` 7%.
- **Mathlib** (`Mathlib.ndjson`, 6.5 GB, format 3.1, 759,038 declarations),
  first run: read in 11.5 s and 3.0 GB; **accepted**. On 16 threads of a VM
  that other containers were using at the same time (about 6.5 cores left):
  5:19 and 2,027 s of processor time, 20.3 GB. Gruszka on the same file then:
  1:11, 251 s, 3.1 GB. 439 declarations took over 0.5 s, 1,007 s together.
  - `susz slice --root NAME` and `susz unpack` cut one declaration with what
    it needs out of Mathlib, a file every kernel reads (`/work/slices`):
    `IntermediateField.algHomAdjoinIntegralEquiv_symm_apply_gen` (105 MB,
    18,862 declarations): Lean 4.37 64 s, Orleans 41 s, slean 25 s, Gruszka
    2.0 s on one thread.
  - **Failed comparisons are remembered** (`Checker::failed`): Lean keeps a
    failure only for two applications of one definition and asks the rest
    again. By the very two terms, with `m_eager_reduce`, emptied by `renew`;
    a pair that stopped the check isn't kept. **DESIGN.md section 7 listed
    this under "never"**: the argument, its guard for 4.37's levels
    (`Levels::parted`) and what would refute it are written there for the
    next review. That slice: 31.6 s to 1.9 s on
    16 threads. Mathlib: 1,492 s of processor time and 12.1 GB, 4:09 on the
    loaded VM. Two of the 710 files that neither Lean nor Orleans finished
    in a minute are now rejected in 0.3 s (`bad_m48_pad_env`,
    `bad_m48_pad_env_reads`). Remembering them by content as well gained
    nothing more.
  - `CategoryTheory.instIsIsoIndCoimageImageComparison` (79 MB): Orleans
    17.9 s, slean 19.0 s, Gruszka 0.34 s; 86 M terms made, `walk` 24%,
    `map_find` 16%, `equal_at` 11%. Gruszka never substitutes: it evaluates
    closures whose values are made once each, so equal is the same.
  - Tried and taken out: **made terms kept once by content** in K0. That
    declaration made 35 M terms instead of 86 M and took 47 s instead of
    19 s: every `make` reads a slot of a large table, and what follows is no
    shorter. Sharing pays where nothing is substituted, which is K1.
  - Tried, no gain measured: a small table for a traversal's results beside
    the large one (24 M of Init's 24 M traversals start with one of 16k to
    256k slots); the hash of a store's term read only when asked for.
  - Tried and taken out: **a machine inside K0's `whnf_core`**. After a
    function meets its arguments, the body is read in an environment of
    unsubstituted arguments through every further application, `let` and
    recursor step, and the term substitution would have reached is built
    once at the end. With both ways run and compared on every call, Init
    gives terms of one content throughout. It is slower: Init on one thread
    51 s to 40 s of processor time, and the heavy theorem makes 93 M terms
    where substitution makes 86 M. Counted first: 156 M of Init's 292 M
    visited terms are that substitution, so it looked like the place; but
    nearly all of what is substituted is still there at the end, and one
    traversal that shares beats one per argument. Reading values back into
    terms gives the gain away: it is only there when comparison and
    inference work on the values themselves.
  - **Parallelism is not the gap.** On Mathlib Orleans used 8.4 of the 16
    threads' time (2,000 s in 239 s) and Gruszka 7.4 (222 s in 30 s) on the
    same shared VM; Init scales 33.1 s, 16.9, 5.5, 3.9 on 1, 2, 8, 16
    threads. On Std, 1.9 s of a 6.5 s run is reading and planning (Gruszka's
    whole run is 2.1 s), which will matter once the kernel is fast.
  - **LeanOx** (`~/src/leanox/FASTER.md`) is the same story from our own
    side: it is an evaluator over closures with interned values, checks
    Init in 4.8 s on one thread and 0.6 s on eight (a native arm64 Mac, not
    comparable to the VM), within 1.4 times of slean's evaluator, and found
    what is left to be the cost of each read, not the work. Its lessons for
    K1: lazy arguments and few environments first; one cache entry holding
    a term's inference with the environment it was made in; counting
    cache misses by instruction before building anything more.
  - Init on one thread: 290 M terms visited by `walk` (202 M by
    `instantiate` in 16.8 M calls), 239 M terms made, 150 M looked for in the
    traversal's table and 29 M found.
- The 4.37 pair is as it was: `Lean.ndjson` accepted, 17 of 19 oracle cases,
  no wrong verdict on the 553 crafted files of format 3.1.

### Review 2, 2026-12-25

[ASTRA-REVIEW2.md](ASTRA-REVIEW2.md) found K0 accepting what Lean rejects and
rejecting what Lean accepts. Every finding reproduced; each is fixed, and its
cases are kept in `tests/review2` (97 files, each asked of Lean 4.37 and of
4.38: `tools/cases.sh record|check`, which fails on any difference).

- **Numerals**: Lean's size policy in bytes (`nat_bytes`, `check_nat_size`):
  a scalar is a machine word, a product is measured after it is made, a power
  is bounded by division, a shift by its estimate, a literal when it is
  inferred. `LEAN_NAT_MAX_SIZE` is read as Lean reads it; what isn't digits
  is declined.
- **Records by kind**: each kind has its keys, as `LeanExport/Parse.lean` of
  4.37 and `Scan/Scanner.lean` of 4.38 ask for them. A key the kind lacks is
  Lean's rejection in both; another kind's key is never read (`isUnsafe` on a
  definition says nothing) and is 4.38's rejection. Metadata needs its data,
  an object.
- **The quotient under 4.37**: `leanchecker` takes `Quot.mk`, `Quot.lift` and
  `Quot.ind` out of the replay by name; the kernel's are there from the one
  point where `Quot` is added, and the file's four are compared after.
- **No failure memo** (`Checker::failed` is out): 22 exports that Lean accepts
  were rejected with it. DESIGN.md, section 7.
- **Which Lean**: neither Lean reads the first line, so the Lean decides the
  reader's rules and the kernel's. `check` answers for the pair the first
  line names (3.1 from 4.37, 3.2 from 4.38) and declines another pair unless
  `--lean=4.37|4.38` says whose kernel to answer for.
- **Partial runs**: `orleans only NAME FILE` is a diagnosis, exits 3 and never
  prints a verdict; `ORLEANS_ONLY` is gone. A thread count of zero or of no
  digits is a usage error; the least failing place is kept by an atomic
  minimum.
- **Equal terms found once** (`Terms::canon`): a made term found structurally
  equal to an older one stands for it from then on. Not a closure of
  definitional equality. Init on one thread 28.5 to 27.4 s, a Mathlib theorem
  19.0 to 16.9 s. The vector is dense; a sparse table is to be compared.

Checked on this build: `rat test` 15 passed; the 97 review cases as both
Leans, 0 of 194 differ; the Arena as Lean 4.38, 503 of 505 agree, none wrong,
2 without a verdict (`perf/discarded-argument-chain`, where Lean times out
too, and `renovation/169_byteArrayNotString`); the 710 crafted files as each
Lean, 1,420 runs, none wrong, 49 and 26 declined; 17 of 19 oracle cases, 2
declined as before; `Lean.ndjson`, `Lean438.ndjson`, Init and Std accepted;
Mathlib accepted in 1:34 on 16 threads, 1,209 s of processor time, 21.5 GB.
The memo had held Mathlib at 12 GB: memory is the first cost to win back, by
dropping a proof's terms when its theorem is checked.

**K1 as a rescue inside `is_def_eq`, tried and taken out.** K0 compared with a
budget of steps, K1 (values: unfolding, projections and recursors on
constructors, literals) was asked when the budget ran out, then K0 again. A
Mathlib theorem went from 16 s to 5.6 s; Init gained nothing (K0 needs 0.5 s
for the pairs K1 took 6.4 s on); all of Mathlib 1,441 s against 1,454 s,
because the slow theorems are a fifth of the work and the rest is spread
thin. Review 2 then showed it accepting a theorem Lean rejects. The profile
of Mathlib is the lesson kept: `walk` 27.5%, structural equality 12.4%, the
tables' lookups 11.8%, then `look`, `make` and the hash: 70% is the cost of
terms that are substituted and not shared. The code is kept, unbuilt, in
`experiments/k1-rescue`.

**Scutes**: `orleans_nat` (`nat/`) is the first package of Orleans that
`rat prove` accepts: every index is in bounds and no sum, product, shift or
cast overflows, for all eighteen functions, with a loop invariant each and no
goal answered by hand. What is proved is safety, not that a product is the
product: the tests hold `mul` against `mul_limbs` and `divmod` against
`divmod_slow`, and a specification over the number a list of limbs stands
for is the next step. What the proof asked of the code:

- `bits` and `divmod_slow` require fewer than 2^58 limbs, or the bit count
  doesn't fit 64 bits. The kernel's callers owe that once the kernel is
  proved; Lean's limit of 128 MiB a numeral gives it.
- `divmod` strips the divisor's zero limbs itself and has three branches that
  are never taken (a zero top limb twice, an estimate of the quotient's digit
  at the base or above), because the bounds don't follow from Knuth's
  arithmetic without proving it. `add_at` stops at the end of its vector.
- `from_decimal` takes a byte below `0` as zero.

Speed is as before (`Lean.ndjson`, 16 threads, 71 s of processor time with
either build). Sent to the den on 2026-12-25 as pull request 5 of
`querygraph/den` (`rat publish --to ~/src/den`, which asked for a `LICENSE`
file); it is in the den when the keeper has proved and signed it. Rox's `adc`
for `num-bigint` is still owed.

**Mathlib's memory, 21.5 GB to 12.3 GB.** A worker kept the room of the
largest declaration it had ever checked: 28 bytes for each term made, and
the tables beside. `Checker::begin` now gives it all back after a
declaration that made more than 2^21 terms (`RELEASE_ABOVE`). Mathlib on 16
threads: accepted, 12,250,656 KB at the peak against 21,516,924. The time of
that run (141 s, 1,547 s of processor time) was taken while other containers
loaded the VM, when `Lean.ndjson` took 90 s of processor time with either
build against 71 s on a quiet VM: time it again before quoting it.

**Lean's own checker against K0, one thread, the Arena's `init`:** Lean
4.38.0-rc2's `leanchecker` 71.2 s and 468 MB, Orleans 36.1 s and 292 MB. K0
is Lean's algorithm at twice Lean's speed; what Gruszka has beyond that is
another algorithm, not a tighter loop.

**Where K0 substitutes, counted by caller on one thread** (terms visited by
`walk`, in millions; a temporary build):

| | Init | Mathlib theorem `ct` | Mathlib theorem `ih` |
|---|---|---|---|
| beta in `whnf_core` | 156 | 78 | 105 |
| the type of an application | 45 | 37 | 21 |
| a lambda's or a Pi's body opened for inference | 26 | 7 | 8 |
| level parameters of a constant | 25 | 20 | 18 |
| a recursor's rule | 21 | 1 | 1 |
| free variables abstracted | 12 | 11 | 4 |
| projections | 2 | 21 | 4 |
| terms made in all | 239 | 140 | 155 |

Beta is 55 to 65% everywhere, 8 to 13 terms a call, and the machine tried
inside `whnf_core` showed that it can't be had back while terms are what
is compared. Nothing else is large enough to matter alone: this is the
count that sends the work to K1.

**Can the Arena build Orleans? Tried on 2026-12-25.** An entry is a public
repository, a revision and a `build` command that the Arena runs in a
checkout, with a network (other entries fetch rustup there). `rat build`
needs Docker; the compiler doesn't. `tools/arena-build.sh` gives the Rattle
compiler the command line that `rat build --release` gives it. In a plain
Debian container, with the compiler (one static executable of 112 MB) and
Rattle's library sources (9 MB) copied out of rat's container, it built
Orleans in 2 s, and that program gives Lean's verdicts on the 97 review
cases and checks `Lean438.ndjson` at the speed of rat's build. What is
missing is a place to fetch the compiler from: a release of the Rattle
toolchain at a public address. Then the entry is

    build: curl the toolchain, then tools/arena-build.sh
    run: ./orleans check "$IN" 8 --lean=format

and what else is owed before sending it: the commits pushed, and the large
tests run (`mathlib` exported by Lean 4.38, `cslib`, `cedar`, `con-leche`,
`navier-stokes-euler`, `reachability`).

**The Arena's `cedar`, built here on 2026-12-25** (Cedar at the pinned
revision, its own Lean 4.36.0 and that Lean's `leanexport`: 905 MB, format
3.1 with a first line that names Lean 4.36). Orleans by 4.37's rules, 8
threads: accepted, 9.3 s, 63 s of processor time, 0.9 GB. Gruszka: 2.7 s,
21 s, 1.3 GB. Two things it showed: with `--lean=4.38` forced, as the Arena
script had it, Orleans rejected the file at line 35 for a key that format
3.1 doesn't have; and by the header alone it declined, since 4.36 is no
Lean it answers for. So `--lean=format` (4.37's kernel for any file of
format 3.1, 4.38's for any of 3.2) is what an Arena entry runs, and what
`tools/arena/orleans.sh` now runs. Still to build: `mathlib` by 4.38,
`cslib`, `con-leche`, `navier-stokes-euler`, `reachability`.

**K1 as a checker of whole values, built 2026-12-25** (`kernel/src/k1.rt`,
experimental, off unless `ORLEANS_K1` is 1 or 2; the program then exits 3
and says its answer is an experiment's). For a definition or theorem under
4.38's rules, after K0 has checked the type, K1 infers the value's type over
`value.rt`'s values and compares it with the declared one; what it doesn't
accept K0 checks from nothing. Inference has the three things read from
Gruszka: a mode without checks, results kept by term and environment, and a
function's type as the function itself. A recursor whose major premise is a
proof is left alone, as is one without large elimination.

Mode 2 runs both on every declaration, one thread:

| | values tried | K1 accepts | K0 disagrees | K1 on those | K0 on those | K1 on the rest |
|---|---|---|---|---|---|---|
| Arena `init` | 67,867 | 58,144 (86%) | 0 | 29.4 s | 16.3 s | 27.4 s |
| `Lean438.ndjson` | 220,080 | 178,818 (81%) | 0 | 50.2 s | 31.6 s | 40.7 s |

and on the Arena's 505 tests, 2 threads: no declaration that K1 accepts and
K0 doesn't. So the first K1 that is right on everything it accepts is 1.6 to
1.8 times slower than K0 on it. Counted: on `init`, 88 M values in 130 M
steps of evaluation against 97 M terms made by K0; on Lean, 150 M against
191 M. K1 makes about as many things as K0 and each costs more (four
lookups by content for an application's argument). Its budget is 20,000
steps a declaration: with 4 M, the ones it can't do took 29 s of the
prelude's 35.

What this says for the next step: the gain isn't in ordinary declarations by
this design, it has to come from making fewer values. Candidates, each to be
counted before it is kept: variables reused for a binder opened again, so
that inference under a binder is found in the table (Gruszka's, and it needs
an argument for why it is sound); an argument made only when a body reads
it; no lookup by content for a value that is only passed on; and the heavy
theorems of Mathlib, where K0 makes 86 M terms for one, measured apart: they
need an export of Mathlib by 4.38.

**A memo table that grew starts small again when cleared** (`SMALL_AGAIN`):
K1's time on `init` went from 43.8 s to 24.7 s with it, since every lookup
of a small declaration in a table grown by a large one missed the caches.
K0 alone: no difference outside the noise (40.2 s and 39.4 s, two runs each).

**K1 second round, 2026-12-26: more accepted, still not faster where it
matters.** Arena `init`, one thread, both kernels on every value
(`ORLEANS_K1=2`), a shared and noisy machine, so read K1 against K0 within a
row only:

| change, budget of K1 steps a declaration | K1 accepts of 67,867 | K1 on those | K0 on those | K1 on the rest |
|---|---|---|---|---|
| before, 20,000 | 58,144 | 29.4 s | 16.3 s | 27.4 s |
| one variable for each depth and type; one value for a stuck application | 58,183 | 16.4 s | 11.9 s | 15.2 s |
| and the sort of a function's type, string literals | 64,506 | 26.8 s | 17.0 s | 24.0 s |
| and `Nat.succ` and `Nat.zero` in number reduction | 65,171 | 34.2 s | 23.7 s | 17.8 s |
| and Lean's hints to choose the side to unfold | 65,168 | 27.7 s | 20.0 s | 14.5 s |
| the same, 5,000 | 62,496 | 6.3 s | 7.5 s | 6.8 s |
| the same, 100,000 | 65,989 | 74.7 s | 33.7 s | 26.4 s |

- Values made on the first row's set went from 88.5 M to 57.0 M (K0: 98 M
  terms) with variables by depth and whole stuck applications: K1's time
  there fell from 1.8 to 1.4 of K0's.
- 96% of `init`'s values are now accepted, 96% of `Lean438.ndjson`'s
  (211,407 of 220,080) and 94% of Std's (112,486 of 119,798), with no
  declaration that K1 accepts and K0 doesn't, there and on the Arena's 505
  tests. What is left: the budget (1,025), an argument's type that K1
  doesn't find equal (1,169), `eagerReduce` (162), a value whose type isn't
  the declared one by K1 (250), a function's type that isn't one (92).
- **The answer to "is K1 faster": on the light declarations, yes, a little
  (6.3 s to K0's 7.5 s on the 62,496 that fit 5,000 steps); on the heavy
  ones, no, and by more the heavier they are** (the 3,500 more that 100,000
  steps buy cost K1 68 s and K0 26 s). The heavy ones are where the time is:
  K0 spends 21 s of its 36 s on the 4,340 values that don't fit 5,000 steps.
  So K1 in front of K0 loses at every budget: at 5,000 it saves 1.2 s and
  wastes 6.8 s.
- Why the heavy ones are slow, counted at 100,000: K1 takes 18.6 M
  unfoldings and 22.4 M comparisons to K0's 10.2 M and 14.7 M on the same
  file (K0's numbers include the declarations K1 gave up). K1 unfolds more
  than Lean because it has none of Lean's shortcuts in `lazy_delta_reduction`
  (same head: compare arguments first and remember a failure) beyond the one
  it has, and no cache of `whnf` by term; `eval` is 27% of its time, `val`
  11%, `Memo::put` 10%. Tried and taken out: remembering what an application
  in an environment evaluated to (4% fewer steps, 10% slower); jumps of 8 in
  a long environment (no difference).
- The steps of each kind and the reason for each give-up are printed with
  the experiment's summary; `ORLEANS_K1_FUEL` sets the budget in thousands;
  `ORLEANS_TRACE` lists the declarations K1 gave up after 20 ms.

**The checker's tables start small again too** (`TABLE_SMALL_AGAIN`, 2026-12-26):
on cedar 48 M of the type cache's lookups were in a table of 65,536 slots or
more, left large by an earlier declaration. A table with more than 8,192
slots is replaced by a new one when cleared. Cedar, 8 threads, alternately on
a loaded machine: 135 s and 115 s of processor time before, 124 s and 95 s
after; `init`: 55.2 s and 56.0 s, no difference.

**Arena entry, 2026-12-26.** `tools/arena-build.sh` with no variables set
gets the compiler from the prover archive that Rox publishes
(`querygraph.github.io/rox`, checked by SHA-256) and Rattle's library from
`anthropics/rattle` at the commit it was built from, then builds: 19 s from
a clean copy in the bench container. The entry runs
`./orleans check "$IN" 8 --lean=format`. Timings on the shared machine are
taken in turns with BLean (`~/.bench-turn`, see AGENTS.md).
Submitted on 2026-12-26: the repository is public, and
[leanprover/lean-kernel-arena#602](https://github.com/leanprover/lean-kernel-arena/pull/602)
adds `checkers/orleans.yaml` at commit `e6590d4`, the language `rattle` and
a logo. The binary built from a clean clone of that commit accepts
`Lean438.ndjson` (13.2 s, 1.0 GB, 8 threads, loaded machine) and cedar
(11.5 s), and passes the 97 cases and the Arena's 505 tests. Not run before
submitting: `lka.py` itself, and `mathlib` by 4.38, `cslib`, `con-leche`,
`navier-stokes-euler`, `reachability`. To bump the entry: change `rev` and
`version` in the yaml on the branch `orleans` of the fork.

**The Arena's first run of Orleans, and the prelude gate, 2026-12-26.** The
Arena's CI built Orleans from the public repository and ran the 505 small
tests: 470 right, 21 wrong, 10 either, 4 declined. All 21 were in
`bad-prelude/`: files that define `Nat.mul` as zero, `Nat` as an axiom, a
`String` that isn't Lean's, and prove `False` from the kernel's native
arithmetic. Lean accepts them (its checker takes the prelude to be Lean's,
and the Arena's official checker skips the folder), so Orleans did, and
every check here compared with Lean and could not see it. The lesson: the
Arena's expected outcome is the test, not Lean's verdict, for that folder.

`kernel/src/pins.rt` is the check Lean leaves out, on only with
`--lean=format` (`--lean=4.37` and `--lean=4.38` stay Lean's verdict). For
each of 40 native names that a file declares, a print of its
declaration and of all that its meaning rests on (types, and values of
definitions; not proofs, opaque values, binder names or hints) has to be
one of 85 taken from Lean's own library of 4.34 to 4.38 (seven releases; `tests/arena/pins.txt`)
(`orleans pins FILE` prints them). Otherwise the file is rejected if it
says Lean 4.34 to 4.38, and for another Lean it is declined unless the
kernel rejects it anyway. Until 28 December the print was two 64-bit sums, and
somebody who tried could have given another `Nat.add` the print of Lean's. Now it is
128 bits of a SHA-256. `tools/pins.py` works the prints out from a file
without Orleans, and says the same of the libraries of all seven releases and of the
3,310 test files (the Arena's, the proposed ones and lojok's) that both can read; old
and new prints tell the same releases apart. For a new Lean: `orleans pins FILE --lean=format >> tests/arena/pins.txt`
with an export of its `Init`, and `tools/pins.py --table tests/arena/pins.txt` writes the
table for `pins.rt`. Compare the names too: `primitiveTargets` in Lean's `Lake/CLI/Check.lean` has to be among `native_names`. With it: `tools/arena-expected.sh` (the Arena's own
expected outcomes, in `tests/arena/expected.tsv`) says 505 tests, 0 wrong,
4 without a verdict; Lean's library of both versions, cedar, `init` and
`std` are accepted as before. `tools/arena.sh check` still compares with
Lean and now differs on `bad-prelude/`, as it should.

**The Arena's second run, and the large tests' Leans, 2026-12-26.** With the
gate, the Arena's CI says 491 correct, 0 incorrect, 10 either, 4 declined
(`corner-cases/level-index-out-of-order`, `corner-cases/sparse-name-index`,
`perf/discarded-argument-chain`, `renovation/169_byteArrayNotString`). CI
skips the large tests. Their Leans, from each project's `lean-toolchain`:
`mathlib` and `cslib` 4.38.0-rc1, `cedar` 4.36.0, `con-leche` 4.37.0,
`navier-stokes-euler` 4.34.0-rc2, `reachability` 4.34.1. So `Init` was
exported by 4.38.0-rc1, 4.35.0, 4.34.1 and 4.34.0-rc2 too (`/work/pins` in
the bench container; 4.34 has no `leanexport` in its release, so lean4export
`v4.34.0-rc2` was built with it): rc1's fingerprints are rc2's, 4.35's are
known ones, and 4.34 differs in 12 names (`Nat.gcd`, `Nat.mod`, `Nat.div`,
the bit operations, `String`, `Char.ofNat`, `UInt8.ofNat`), now added: 78
fingerprints of seven releases. Orleans accepts each of those `Init`s in
about 4 s. Still not run here: the five large tests themselves, but for
cedar.

**Where Orleans stands in the Arena, and two things tried, 2026-12-26.**
The Arena's published wall times, 8 or fewer workers: `mathlib` slean
10.8 s, AITP 8.5 s, Gruszka 19.1 s, LeanOx 21.6 s, Lean itself 649 s;
`init` slean 0.8 s, Gruszka 0.9 s, Lean 20 s; `reachability` 0.2 to 1.6 s.
Orleans: `init` 3.5 to 4.6 s, Mathlib by 4.37 about 100 s on 16 workers,
`reachability` 21.5 s of processor time (accepted, 1.6 GB). K0 is Lean's
kernel made parallel and about twice as fast a worker: several times
faster than Lean, several times slower than the kernels over closures, and
twenty and more times slower where a proof is a long computation
(`decide +kernel`). The way to their times is K1, not K0.

- *One term for equal operands in K0* (a table by kind and operands in
  `Terms::make`): of the cache hits in `init`, 2.4 M of 2.5 M in the
  `whnf_core` cache and a third elsewhere are by a term that is equal and
  not the same, so `==` walks both. Sharing them made `init` 38% slower
  (55.4 s to 40.3 s of processor time) and `reachability` three times
  slower (80 s to 27 s), with a quarter less memory: the lookup for each of
  240 M terms costs more than the walks it saves. Taken out.
- *K1 on one declaration*: `orleans only NAME FILE` with `ORLEANS_K1` set
  runs K1 beside K0 on it, and `ORLEANS_TRACE` prints each definition K1
  unfolds and each pair it unfolds side by side. On
  `Char.utf8Size_eq_three_iff._proof_1_5` (K1 190 ms, K0 1 ms; an `omega`
  certificate) K1 unfolds `Nat.sub` 2,052 times on both sides of
  `2047 - (x+1)` against `2048 - (x+1)`, a comparison that K0 never makes or
  ends at once; which rule of Lean ends it is not found yet. Proofs are now
  compared by proof irrelevance before their arguments, as Lean orders it.

**K1's long loop on `omega` certificates, and sharing, 2026-12-26.** K1
compared the arguments of two applications of one definition before
unfolding them, whatever the definition; for two `Int.casesOn` that is the
branches not taken, compared under their binders (`2047 - (x+1)` against
`2048 - (x+1)`, 2,052 unfoldings of `Nat.sub`). Lean does it only for a
definition with a regular hint. `Char.utf8Size_eq_three_iff._proof_1_5`:
260k values and 190 ms before, 4.8k values and 3 ms with Lean's rule (K0:
11.8k terms, 2 ms). On all of `init`, one thread, runs side by side on a
loaded machine:

| K1 | accepted of 67,867 | unfoldings | K1, s | K0 on the same, s |
|---|---|---|---|---|
| arguments first, always | 65,071 | 11.7 M | 73.8 | 41.9 |
| Lean's rule for every abbreviation | 64,715 | 18.3 M | 91.0 | 45.9 |
| Lean's rule where an argument is a function (kept) | 65,072 | 11.8 M | 72.4 | 41.1 |
| the first, nothing shared | 61,755 | 32.1 M | 49.9 | 25.1 |
| the first, values not shared | 64,384 | 18.5 M | 81.7 | 44.7 |

Sharing stays: without it K1 unfolds three times as much. K1 makes half the
nodes K0 does (69 M values to 131 M terms) and takes 1.75 times as long:
what a node costs, four table lookups for each, is what is left to take
out.

**K1 on `reachability`'s proofs, 2026-12-26.** The Arena's `reachability`
is four `decide` proofs, 3 to 11 s each in K0 (17 M to 47 M terms). K1
gave up on them at once; it lacked the quotient rule (`Quot.lift` and
`Quot.ind` at a `Quot.mk`) and K (`Eq.rec` at a premise that isn't
`Eq.refl` as it stands), and applied two of Lean 4.38's rules to older
files. With those, with no inference of the premise's type where the type
is declared in a sort that is never `Prop` (960k inferences to 300), and
with what is known of a value kept by its number and not in a table (the
tables were 25% of the time), K1 accepts `grid_reachable._proof_1` in about
four times K0's time: 23 M values to K0's 17 M terms. With nothing shared
it doesn't end. So on a long computation K1 as built does more than K0,
not less. On `init`, side by side: 65,227 of 67,867 accepted (65,072
before), K1 1.55 times K0's time on those (1.79 before), none that K0
doesn't accept. Sharing is now by tables of 65,536 places where a new thing
takes the place of an old one, nothing cleared between declarations.
`ORLEANS_K1_ANY` lets `only` try K1 on a file older than 4.38, in a build
where `check_plain` lets it.

**From Gruszka's evaluator, and K0's `whnf_core` table, 2026-12-26.** Read
again for what makes a step cheap there (it shares values by content as K1
does): the first thing made on an environment or a spine is kept beside it,
so most lookups read no table; a `casesOn` at a constructor is one step;
rules derived for hot definitions fuse several unfoldings. Taken so far:

- *First child beside its parent* in K1 (`env_kid`, `env_arg`, `env_val`,
  `spine_kid`, `spine_val`).
- *A `casesOn` at a constructor in one step*, in K0's `whnf` and in K1: the
  definition is known by its value, not its name (`k1_cases_shape`), and
  the step gives the minor premise at the fields, which is what the
  unfolding, the recursor's rule and the betas come to. Only for a type
  declared in a sort that is never `Prop`.
- *K0's `whnf_core` table for shared terms only* once a declaration has
  made 2^20 lookups in it with fewer than one in sixteen answered. (By the
  number of terms made, the first rule, Mathlib's heaviest proof took 24%
  longer and a third more memory: there the table answers.) Counted: on `reachability` the table answered 0.3 M of
  15.3 M lookups. Without it everywhere, `init` and Lean are 5% slower;
  with it everywhere, `reachability` is 25% slower.

On a quiet machine, 8 threads, wall time before and after: `reachability`
16.4 s to **9.2 s** (1.6 GB to 1.0 GB), cedar 9.7 to 9.0 s,
`Lean438.ndjson` 10.0 to 9.6 s, `init` 4.8 s both. K1 beside K0 on `init`,
one thread, quiet: 65,354 of 67,867 accepted, K1 15.8 s to K0's 14.4 s on
those (1.10; it was 1.55 to 1.8 under load before these), none that K0
doesn't accept. On `grid_reachable._proof_1` K0 now takes 1.4 s and K1
3.9 s; the others in the Arena take 0.2 to 1.6 s for all four proofs.
Next from the same source: derived rules, and arguments a body never reads
left unmade.

**A wrong step, found by Mathlib and not by the tests, 2026-12-26.** The
first direct `casesOn` (commit `cb89076`, on `main` for twenty minutes)
took `Nat.recOn` for a `casesOn`: both pass their minor premises as they
are, and `recOn`'s get the results for the fields too. Mathlib's
`AnalyticOn.hasFTaylorSeriesUpToOn` was rejected; the 505 Arena tests, the
97 cases and the oracle all passed. Fixed in `7bfc224`: a minor premise
passed as it is must be given, by the recursor's rule, the fields alone.
The Arena entry's pinned revision was never the wrong one. **A change to a
reduction rule is checked on Mathlib before it is pushed.**

Timed after it, 8 threads unless said, the machine nearly quiet: Mathlib
(4.37, 16 threads) accepted in **91.3 s**, 1,161 s of processor time,
12.3 GB (94 to 141 s and 20 GB before); `reachability` 9.5 s;
`con-leche` 6.7 s; cedar 9.1 s; `Lean438.ndjson` 9.5 s; `Lean.ndjson`
8.6 s; `init` 4.6 s.

**K1 after the lists and eta for structures, 2026-12-26.** The things made
on one environment or spine are in a list from it, eight at most, before
the table (`CHAIN`): `grid_reachable._proof_1` in K1 12.8 M values to
9.0 M, 5.9 s to 3.9 s beside K0's 1.5 s; `init` level. Eta for structures
(`k1_eta_struct`: a constructor at its fields against a thing whose
projections they are) takes the argument mismatches on `init` from 1,083 to
890 and what K1 accepts to 65,665 of 67,867, none that K0 doesn't accept,
there or on the Arena's small tests. What is left of the mismatches and the
1,014 that run out of 20,000 steps is the next thing to read by trace
(`ORLEANS_TRACE` prints each comparison that fails).

**The Arena's large tests, the same container, 8 threads, quiet machine,
2026-12-26** (wall time; slean at the pinned `9e2e6eb`, which is older than
the one the Arena runs, and Gruszka `8600997`; `tools/arena/big.sh` builds
the files):

| test (its Lean) | Orleans | slean | Gruszka |
|---|---|---|---|
| `reachability` (4.34.1) | 9.8 s | 17.6 s | 1.9 s |
| `navier-stokes-euler` (4.34.0-rc2, 1.6 GB) | 50.2 s, 1.5 GB | 45.8 s | 5.4 s |
| cedar (4.36.0) | 9.0 s | 7.5 s | 2.8 s |
| `con-leche` (4.37.0) | 6.5 s | 7.8 s | 2.2 s |
| `init` (4.38.0-rc2) | 4.6 s | declines 4.38 | 1.3 s |

Orleans accepts all five, as they do. `cslib` and `mathlib` (4.38.0-rc1)
were not built: each builds Mathlib, and the shared disk went down to
15 GB while `navier-stokes-euler` did (a core file of 11 GB from an
experiment of mine was part of it; experiments now run with `ulimit -c 0`
and a memory limit). Gruszka is 3 to 9 times ahead on every one.

**One declaration to a claim, 2026-12-26.** A worker took sixteen records
at a time, and `reachability`'s four long proofs sit side by side: one
thread did all four. With one record a claim, on a loaded machine and 8
threads: 21.0 s to **6.8 s** wall for the same 18.7 s of processor time;
`init`, cedar and `con-leche` the same as before. The longest of the four
is the floor now.

**Checked after the direct `casesOn`, 2026-12-26.** The 710 crafted files
by 4.37's rules against Lean's verdicts in `/tmp/vec/lean.txt`: 288
accepted, 371 rejected, none wrong. The two that neither Lean nor Orleans
finishes in a minute (`bad_m48_pad_env`, `bad_m48_pad_env_reads`) take over
16 GB within half a minute, in every build of the last day: no limit on a
declaration's memory is an open point. The Arena's pull request (602): its
maintainer asked for the conflict with `master` to be resolved (Blood had
been added as a language beside Rattle); merged, and the checks pass again
on the pinned `c719498`. The entry's revision has not been moved to today's
faster one: that is for the user to say.

**Two cheap paths in K0 that Lean's kernel doesn't take, 2026-12-26.** The
Arena's small tests with Gruszka beside Orleans showed K0, the port of
Lean's kernel, 100 to 300 times behind on tests made to have a cheap path:

| test | before | now | Gruszka |
|---|---|---|---|
| `proj-applied-struct` | 9.4 s | 13 ms | 28 ms |
| `proj-app-lazy-delta` | 1.1 s | 13 ms | 28 ms |
| `unfold-before-literal` | 9.4 s | 13 ms | 28 ms |
| `unfold-before-literal-fallback` | 9.8 s | 13 ms | 33 ms |

- `PROJ_APP_LAZY`: `a.i x` against `b.i x`, the same arguments term for
  term, is settled when unfolding the structure with the higher hint, eight
  steps at most, makes the two structures one term, and it is tried only
  while `whnf` of one of them isn't known. Two wider forms each took Mathlib
  past 20 GB (59 GB once, killed by the VM): comparing the structures as
  Lean compares those of bare projections, and comparing the arguments by
  `is_def_eq`, which Lean never does where the field drops its argument.
- `NAT_WAITS`: arithmetic on arguments that aren't literals yet waits while
  the other side can be unfolded; two additions are compared by their
  arguments, and as `a + (j - k)` against `b` for literal second arguments,
  four such guesses deep at most (without the bound `slowA` against
  `slowA - 1` went 2^19 deep).

Mathlib accepted with both, 12.3 GB, the same time as with neither on the
same loaded machine (153 s against 153 s); the 505 tests, 97 cases, oracle
and the large tests as before. Mathlib runs go through
`/work/bin/guarded.sh GB COMMAND`, which stops a program past GB resident.
Still far behind on tests of this kind, and K1 has several of them already:
`ite-taken-branch` 3.7 s (K1 0.14, Gruszka 0.05), `app-lam` 3.9 s (0.04),
`short-circuit-and` 3.7 s (0.07), `magma-list-deep-n36` 27 s (0.8),
`gf3-matrix-product` 6.1 s (1.1), `grind-field-kernel-cancel` 4.4 s (0.4),
`beta-ladder` 1.4 s (0.04), `discarded-argument-chain` 1.1 s (0.03),
`let-ladder` 0.8 s (0.03). K1 run first agrees with K0 on all 506 small
tests (261 accepted, 191 rejected).

The Arena's `mathlib` test is built: `/work/big/mathlib.ndjson`, 6.7 GB,
Lean 4.38.0-rc1 (`tools/arena/big.sh mathlib`), not yet run.

**The slean that the Arena runs, 2026-12-26.** Its entry is not `main`
(Lean 4.36, the `slean-kcheck` this file compared with until today) but the
branch `wip/lean-4.38.0-rc2`: a kernel by evaluation with interned terms,
built there with profile-guided optimization. Built here without that step
(`/work/bin/slean438`, `-C target-cpu=native`, revision `b452fd4`), 8
threads as the Arena runs both, same container, wall and processor time:

| file | slean 4.38 | Orleans | Gruszka (16 threads) |
|---|---|---|---|
| the Arena's `mathlib` (4.38.0-rc1, 6.7 GB) | 28.5 s, 202 s, 3.7 GB | 136 s, 939 s, 9.1 GB | 14.8 s, 157 s, 3.5 GB |
| `init` | 2.8 s, 12 s | 4.8 s, 31 s | |
| `std` | 3.9 s, 20 s | 7.9 s, 51 s | |
| `Lean438.ndjson` | 5.0 s, 26 s | 9.7 s, 60 s | |

Orleans at 16 threads on `mathlib`: 93.9 s, 1,163 s, 12.3 GB, accepted;
reading alone 11 s of it (resolve 6.2 s on one thread). **Orleans does not
beat the slean of the Arena: it takes 2.5 times its processor time on Lean
and 4.7 times on Mathlib.** Against `main`'s `slean-kcheck` at `39adbb3`,
16 threads: Mathlib (4.37) 116.5 s and 1,170 s against Orleans' 91 s and
1,157 s; `navier-stokes-euler` 27.8 s against 50 s; `con-leche` 5.9 s
against 6.5 s; `reachability` 10.6 s against 5.0 s. The profile on
`mathlib` is the substitution kernel's: `walk` 29%, `look` 8%, `make` 7.5%,
`map_find` 7%, `equal_at` 6%, `hash_of` 5%. `tools/references.sh` follows
the branch too now, as `slean-arena` (a second clone in `~/src/lean`).

**What slean's 4.38 kernel does that K1 doesn't, and the first of it,
2026-12-26.** Read in `~/src/lean/slean-arena/engines/slean-kernel/src/nbe`:
a value is a term with an environment cut down to the variables the term
reads (a 32-bit mask a term, made at load: `trim_node`), interned exactly;
what is known of a value (its `whnf_core`, `whnf`, type, unfolding, "it
checks") is an array read by its number and lives across declarations, a
"session" of 2^18 values; a lambda is checked against the type expected,
its own never built (`check_against_v`); unfolded bodies and recursor rules
are kept as values per constant and levels; declarations go in the order of
their namespaces; comparing arguments before unfolding has a budget. With
K1 at its largest budget on `init`, K1 took 77 s where K0 took 35 s on the
same 66,642 values: K1 was twice as slow as K0 on the long ones, and 46% of
it was the interning of spines, values, environments and arguments.

- **Environments cut down** (`Values::trim`, masks for made terms in
  `Terms` while K1 runs): on `init`, 77.1 s to 50.6 s for the same values
  accepted, none that K0 doesn't; `unfold` 30.1 M to 10.5 M, `whnf_core`
  61 M to 32 M, `infer` 12.2 M to 9.2 M. The Arena's long computations got
  a fifth slower by it (`magma-list-deep-n36` 47.9 s to 58.3 s in K1): to be
  looked at. K1 beside K0 on the 506 small tests: no disagreement.
- **Shared exactly, up to a bound** (`EXACT`, 2^18 of a kind, by tables
  that grow; past it the fixed table as before). With environments cut down
  the table that forgets made `init` 5.7 to 7.3 GB of the same things again;
  shared exactly it is 0.8 GB (1.5 GB before any of this). Quiet machine,
  `init`, largest budget, the 66,642 values both accept: **K1 57.7 s to
  37.4 s; K0 27.5 s on the same**, so K1 is at 1.35 of K0 where it was at
  2.0. Exact tables without the bound: `magma-list-deep-n36` 35 s to 101 s
  in K1; with it 52 s, `short-circuit-and` 2.6 s to 3.5 s: what is left of
  that is the cutting down itself. At the usual budget K1 now accepts
  66,301 of `init`'s 67,867 (65,665 before) and runs out of steps on 354
  (1,014); no disagreement with K0 there or on the 506 small tests.
  `Lean438.ndjson` with K1 first, 8 threads: 116 s of processor time to
  104 s, and K0 alone takes 60 s: K0 still checks each type first and does
  over what K1 gives up.
- **A variable given as an argument is the argument it is bound to**, no
  new one (not when that is a function as it stands: K1's rule for
  abbreviations given functions then took two proofs about
  `Char.ofOrdinal` past 16 GB); **bodies and rules kept as values** for the
  declaration (`k1_bodies`, `k1_rules`); `trim`'s cache one record a slot
  and 2^12 slots (2^16 was 6% slower: it doesn't fit the cache). On `init`
  at the largest budget, by the ratio of K1's time to K0's on the same
  values within one run, which the shared machine's load doesn't move much:
  2.04 this morning, 1.35 with environments cut down and exact sharing,
  1.19 with the variable rule, 1.09 with bodies and rules kept, **1.00 to
  1.03** with the small cache. The whole of `init` with K1 first was 1.2
  times K0 alone before the last step (K0 still checks every type).
- The lists in front of the tables two long, not eight (`CHAIN`): the ratio
  on `init` 1.02 to **0.97**, and `magma-list-deep-n36` with K1 first 27.3 s
  to 23.7 s, under K0's 27.4 s for the first time. The bound of exact
  sharing (2^16, 2^18, 2^20) makes no difference there.
- Next in that order: memos that outlive a declaration; lambdas against
  the expected type; bodies and rules kept as values; exact interning.

**K1 first on the Arena's `mathlib`, and equal pairs kept in K0,
2026-12-26.** 16 threads: K0 alone 92.4 s and 1,170 s of processor time;
K1 first 116 s and 1,506 s. K1 accepts 781,712 of 812,805 values in 529 s;
the 12,170 it runs out of steps on cost it 143 s and then K0 448 s, which
is 38% of all K0 does: the long tail is where Mathlib's time is. K1 is
level with K0, so K1 first only adds what it gives up on. What slean has
beyond this is memory across declarations. Its cheapest form in K0
(`KEEP_EQUAL`): two closed terms of the file found equal stay equal for the
thread's later declarations, by their numbers. `Lean438.ndjson`, 8 threads:
67.0 s of processor time to 63.3 s; `mathlib` the same with and without
(1,239 s and 1,230 s, a quiet pair of runs), both Mathlib files accepted,
the suites as before. Closed pairs are few in Mathlib, where terms are
under binders and so are made, not the file's: the memory that would count
is of made terms, which is K1's values kept across declarations.
Taken out on 2026-12-27: a pair was kept without its direction, and by Lean
4.37's rules `X` can be found to be `Y` and `Y` not `X` (DESIGN.md 17.9).

**Where Mathlib's time is, and mode 3, 2026-12-26.** Under K0, 167 of the
Arena's `mathlib` test's 820,355 declarations take 388 s of the 1,170 s;
the slowest, `IntermediateField.algHomAdjoinIntegralEquiv_symm_apply_gen`,
46 s and 103 M terms. Alone, with K1 beside K0 (`only`, a budget of 20 M
steps), K1 settles 12 of the 14 slowest in 13 to 964 ms each where K0 takes
2 to 22 s: 20 to 750 times faster; the other two it gives up on at once
(reason 8). But K1 with no bound runs past 30 GB on the file, and on the
values it gives up on it is the slower one. `ORLEANS_K1=3` (an experiment
as 1 and 2 are): K0 until it has made 2^20 terms on a declaration, then K1
for 4 M steps, then K0 unbounded. On `mathlib`, 16 threads: 288
declarations pass K0's share; K1 accepts 245 of them, and the time in slow
declarations falls from 388 s to 172 s, but 26 run K1 out of steps at about
5 s each, and the whole comes out level with K0 alone on the same loaded
machine (1,431 s and 1,433 s of processor time). So the next step for K1
is not speed on what it accepts but what it does on those 26 and the two
kinds it gives up on; then mode 3 is the entry's gain on Mathlib. Masks for
made terms are kept only while K1 runs: kept in K0's phases too, they cost
K0 a fifth.
With a bound of 2 M values a declaration in K1 (`VALS_MOST`), a quieter
pair of runs: mode 3 89.5 s, 1,139 s and 8.5 GB; K0 alone 90.9 s, 1,146 s
and 12.3 GB. K1 accepts 244 of the 288 in 58 s and loses 68 s on the 27 it
stops on: still level in time, a third less memory.

**What is left of mode 3's loss, and LeanOx, 2026-12-26.** Of the
declarations that stay slow in mode 3, `fromTildeΓ._proof_9` K1 settles in
0.95 s against K0's 2.1 s; `Pentagon.secondMap` and
`commHopfAlgCatEquivCogrpCommAlgCat._proof_13` it gives up on after 3 s
where K0 takes 1.2 s and 0.8 s, with 650 to 710 thousand types of values
asked and 0.9 to 1.1 million comparisons: on category theory K1 asks for
types and compares far more than K0, whose tables by term answer them.
LeanOx (`~/src/leanox/FASTER.md`, read for this) is the same kind of
kernel as slean's 4.38 branch and K1, and what it measured agrees with
what slean's code shows: a worker's values live across declarations in a
session, 65,536 values the best of the sizes it tried at eight workers
(32,768 saved memory and lost time on Lean); on eight threads it is ahead
of slean on Init, Std and Lean, and its cost a step, not the number of
steps, is what it has left to gain. For K1 that makes the order: values
and their memos kept across declarations in a session of about 2^16, which
needs facts tagged by the declaration's universe parameters and a reset
when a declaration names a constant after it (slean's `check_v`); then the
types and comparisons above. That is a change to DESIGN.md's K1 and goes
to review first.

**The Arena entry moved, and the first of the 27, 2026-12-26.** The user
said to move the entry's revision and to work on the declarations K1 loses
on. Pull request 606 on the Arena pins `f19ae0f` (the 505 tests, 97 cases,
oracle, the large tests and Mathlib accepted at it); 602 was merged at
05:29 PST with `c719498`. On `Pentagon.secondMap` the trace shows K1
unfolding `Functor.obj` 196 thousand times and `Functor.map` 128 thousand:
a value is unfolded again for each thing it is compared with. Kept by
value now (`k1_unfolded`): unfoldings there 359 to 175 thousand and 3.3 s
to 2.3 s, still given up on (K0 1.0 s);
`commHopfAlgCatEquivCogrpCommAlgCat._proof_13` is now accepted, 1.9 s to
K0's 0.6 s. `init` unchanged (ratio 1.00), no disagreement on the 506
small tests. What is left there is 850 to 930 thousand comparisons and 600
thousand types of values where K0 gets by on a second: next, the trace of
which pairs are compared again and again, 70 deep.

**Why K1 lost on the category theory, 2026-12-26.** Not the comparisons:
the sharing. Past 2^18 values of a kind K1 fell back to the table that
forgets, the same value was made again under another number, and every
memo by value missed: `Pentagon.secondMap` made 10.8 M values in 14 s
with no bound, and 2.2 M in 3.1 s with exact sharing throughout (K0 1.0 s).
`EXACT` is now 2^22 and `VALS_MOST` 4 M; `init` and
`magma-list-deep-n36` are unchanged by it. Mode 3 on `mathlib`, 16
threads, a quiet pair: 86.5 s, 1,115 s of processor and 8.9 GB against K0
alone 88.5 s, 1,133 s and 12.3 GB; K1 accepts 256 of the 288. A gain of
2% only, because the 288 are a third of the time at most: the other
1,000 s are K0's ordinary cost on 820 thousand declarations, where
slean's 4.38 kernel takes 202 s for everything and Gruszka 157 s. Mode 3
can't close that; K1 as the first kernel with values kept across
declarations can, and that is the design change to review.

**K1 first with a large budget, and the design for review, 2026-12-26.**
K1 first at 4 M steps on `mathlib`: 238 s, 3,418 s of processor time. It
accepts 792,932 values in 1,892 s, where 20 thousand steps accepted
781,712 in 529 s, and loses 1,154 s on 353 it gives up. On `init`, 8
threads: K0 27.5 s, K1 first 31.8 s, slean's 4.38 branch 9.4 s. So K1 is
far faster than K0 on K0's worst and slower in the middle, and level on
the ordinary declaration. DESIGN.md section 16 proposes what follows from
it (K1 on the whole declaration, level substitutions in closures, lambdas
against the expected type, then sessions across declarations and runs of
neighbours a thread) and waits for the user's review with Astra. Nothing
of it is built.

**A proof of `False`, in every revision from `cb89076` on, 2026-12-26.** K0's
one-step `casesOn` took a definition for a `casesOn` if its minor premises
bind at least the constructor's fields. One that binds the fields alone is
given the results for the recursive fields too, and the step left them out.
What it came to has another type, and a projection makes a proof of `False`
of that: Orleans accepted one. Lean refuses it. `f19ae0f`, which pull request
606 had pinned, has the step; `c719498`, the entry that is merged, does not.
Fixed in `3875ce1`; `tests/review2` has the proof and its good twin.

How it got past the 505 tests, the 97 cases, 710 crafted files and Mathlib:
the crafted file for just this mistake was there, and Orleans refused it for
gaps in its ids, so its kernel never saw it. The reader refuses 161 of the 710
whatever the rules, and 284 more by Lean 4.38's, being of the older format; all
were counted as right because Lean refuses them as well. **A bad file is a
test of the kernel only if it is shown to reach the kernel.** All of them are
now also run renumbered and as format 3.2, with Lean 4.38 asked again. Of
those that Lean's kernel refuses, both of ours refuse 342, the reader 4 for a
loose variable, and 11 are declined; the 334 that Lean takes and Orleans
doesn't decline (13) are taken.

**K2 before K0 in the entry, 2026-12-26.** For files of Lean 4.38 K2's
acceptance is now the verdict, by the user's decision of this day; K0 decides
what K2 gives up on, and alone rejects. On the Arena's `mathlib`, in the
shared VM and so to be taken roughly:

- K2 takes 812,102 of 812,805 definitions and theorems; both kernels on
  everything: 236 s of thread time in K2 against 1,310 s in K0. K0 agrees with
  each acceptance there, on Lean's own library (219,240) and on Std (118,992).
- The replay's start: 8 s to 2.2 s (parents counted, names hashed and constants
  gathered on all threads; the prelude's fingerprints only of what it reaches,
  4.8 s to 0.05 s). Pages are written before they are read: a page first read
  is the system's zero page, and its first write interrupts every processor.
- The reader, on all threads from the first byte: 11.8 s to 3.8 s on 8 threads,
  13.3 s to 2.4 s on 16. It never refuses a file: on anything unexpected the
  old reader starts again and says what is wrong.
- The file's order and runs of up to 1,024 declarations a thread: a sixth
  fewer steps than single ones in the replay's order. Sessions of 2^18 and
  2^20 values make fewer values and take longer, 2^15 is no better: 2^16.
- What K2 copies is paid for in steps (`COPIED`): under 65,536 binders each
  closure keeps all that it may read, and the Arena's `bvar-index-overflow`
  took 21.9 s and 8.4 GB within the budget; now 0.25 s and 0.1 GB.
- In all, `mathlib` with 8 threads, one after the other in a quiet VM: 23.9 s and
  24.7 s, 176 and 181 s of processor time, 3.9 GB. The merged entry, `c719498`:
  140.3 s, 957 s, 8.8 GB. With 16 threads 15.3 s, 207 s, 4.2 GB. On the
  Arena's machine `c719498` took 60.7 s and 402 s; the new one hasn't run there.

**The mutator is turned on the kernel** (`tools/mutate-kernel.py`): it breaks one
record of a file that Lean accepts, and asks K2 with K0 behind it, K0 alone,
and Lean 4.38 itself about what is accepted and a tenth of the rest. First
runs, 579 small files: 25,933 copies against K0 and 24,361 against Lean too.
K2 accepted none that K0 refuses, Lean accepts all 1,358 that Orleans did, and
nothing crashed; 23 that Lean takes and Orleans doesn't are the rule that
`Nat.add`, `String` and the like have to be Lean's own.

**Arena PR 606, 2026-12-26.** K2 now gets the head and argument count of
short applications from the spare word in each application. If either field
would overflow, the whole spine keeps the old walk. After the heavy jobs,
workers take runs in namespace order. The visibility of declarations still
follows Lean's replay. The frame counter fix in `591d856` is included.

In the [Ordeal trials](https://github.com/querygraph/orleans/blob/5491e5d5b0b62a9cc62be7a6f374b4e3a48b74b8/experiments/ordeal/mathlib.tsv)
on `90b1ec3`, the two changes together took the eight-thread median on
`mathlib` from 23.00 s to 22.10 s (three runs each without build overlap).
The submission build accepted `init`, `std`, Lean 4.38, `mathlib` and
`reachability` on eight threads. It matched all 331 regression verdicts.
On the 505 small Arena tests it gave no wrong verdicts and declined the
same four as before. All 18 unit tests passed. The VM was busy, so this
run checks acceptance only.

**After PR 606, 2026-12-26.** In the [isolated eight-thread trials](experiments/front606/)
the parallel reader grouped application runs into operand pairs and the
planner sorted dependencies by their precomputed Lean ranks. Another job
may have overlapped the first Mathlib pass. In reverse order the candidate
took 23.23 s against 24.68 s for `9c418c8` and 35.89 s for local release
slean. A separate Linux guest gave 26.37 s against 28.58 s for `9c418c8`.
Back in the shared container Orleans averaged 22.72 s and the Arena build
of AITP 18.44 s. The remaining gap is 4.28 s. All 19 unit tests and 331
regression comparisons passed, with zero wrong verdicts and four declines
on 505 Arena tests. Init, Std, Lean 4.38, Mathlib and Reachability were
accepted. These changes are separate from the submission and from the
experimental evaluator.

**What the Arena measured, published 2026-12-26.** `9c418c8` (version
2026-12-26.3): `mathlib` in 10.71 s where the entry before took 60.7 s, 66.2 s
of processor time, 568.5 G instructions (5,470 G before), 4.0 GB. By time that
is second of 30. The ranking goes by wrong verdicts and then by instructions on
`mathlib`, not by time, and there it is 16th of 35. 500 of 502 tests as
expected, 2 declined, none wrong. slean: 10.80 s and 325.8 G; AITP 8.50 s and
237.6 G; BLean 11.06 s and 467.8 G; LeanOx 21.63 s and 1,050.7 G.

**First copies, 2026-12-26.** All of `mathlib` on 8 threads takes 272.4 G
instructions by our counter, which reads 1.04 times the Arena's; `9c418c8`
takes 589.8 G. In the order of what they saved:

- *A term's first copy.* `Node.copy` names one representative of all terms that
  are one term once each loose variable is known by its place among those the
  term reads. The reader finds it on all threads (`export/src/copies.rt`), and
  K2 keeps an evaluation under the first copy and the values of what it reads,
  not under the term and its frame.
- *The file's order.* If every constant of a file is there before it is used,
  only what Lean 4.38 replays first is walked in Lean's order, the rest in the
  file's. If anything isn't accepted, the whole plan in Lean's order runs and
  decides.
- *The usual lines* (`export/src/usual.rt`): applications, functions and
  function types as lean4export writes them, eight bytes at a time.
- *K2 evaluates in fewer steps*, no longer asks how many parents a term has,
  and holds 2^17 values a session, not 2^18.

Its time isn't settled: every measurement of this build had other work beside
it on the VM. The build before it took 16.6 s twice where `9c418c8` took 22.9 s
and 22.2 s.

*Two faults found on the way.* The first short plan, `751c0d9`, let a theorem
be its own proof: with the file's order for a declaration's place, a constant
counted as there when its own value was checked. It was on the branch
`first-copies` for some hours, never on `main` and never in the Arena; `1f755d0`
closes it. And a definition in terms of itself through another ran for ever,
in the submitted build too, without a verdict; `24403ce` ends that in a
rejection. `tests/review2` has both, and what makes a session go wrong: 15 new
cases, 114 in all.

*Checked on this build*: `rat test` 22 passed; the 505 tests with none wrong and
the 4 declines that are known; the 114 cases as both Leans; 710 crafted files,
none wrong; both kernels on every declaration of `init`, Lean 4.38 and
`mathlib`, 1,037,438 accepted by K2 and none of them refused by K0; the reader
on 75,183 damaged files, and in chunks of three sizes against the serial one;
the first copies of eight large files against a slow way of finding them; 44
thousand broken copies of small files, and 1.2 thousand with their declarations
moved or made circular, where Lean 4.38 refuses nothing that Orleans takes;
Mathlib by Lean 4.37's rules.
On 11 of the broken copies Orleans ran past 40 s. Lean runs past a minute on 10
of them. The other, from `good_m41_trap_s1r`, it refuses at once for a constant
that isn't there, where K0 goes on without an end: open, and as old as K0.
Not run: K2 on the large files of format 3.1 (`cedar`, `con-leche`,
`reachability`, `navier-stokes-euler`). The entry checks those with K0 alone.

*A check has to be seen to fail.* Two of these said nothing the first time.
`echo "$(basename $f) exit $?"` prints the exit code of `basename`, so a file
that proves itself would have shown the same 0 as one that is refused. And both
kernels on the four files of format 3.1 ended at once in "declined" or
"refused by the reader", under a heading that read like a result.

**What the Arena measured, published 2026-12-27.** `6dd2fb5` (version 2026-12-26.6, pull
request 614): `mathlib` in 234.3 G instructions, 11.42 s, 67.8 s of processor time, 4.65 GB; 267
tests accepted and 233 rejected as they should be, 10 that have no fixed answer, 4 declined, none
wrong. By the ranking it is 8th of the
31 that accept `mathlib` (16th with the version before), by time 6th: pluplu 7.46 s, AITP 8.50 s,
slean 10.80 s, rpylean 10.90 s, BLean 11.06 s, Orleans 11.42 s. Two things to learn. Its counter and
ours agree within 0.1%, so the 1.04 above was wrong. And half the instructions of the version
before (568.5 G) took no less time (10.71 s then, each a single run). There the threads were busy 5.94 of 8 at a
time: they waited for the file (below, "A file that isn't in memory").

**Less waiting, 2026-12-27.** All of `mathlib` on 8 threads, `6dd2fb5` to the present build: 15.86 s
to 8.58 s here, two runs of each in turn, and 234.1 G to 173.1 G instructions; `init` 1.9 s to 0.6 s and `std` 2.7 s to
0.9 s, with 7.5 threads busy where 4.6 and 5.6 were. In the order of the time they saved:

- *What the kernel evaluates.* A term is matched with the value it probably has before one is made;
  a value lies next to the newest of its parts, where the cache still has them; numbers in open terms are
  computed as Lean 4.38's `whnf` does; proofs aren't compared field by field; functions known to
  be of a type have it; values found equal are one class (Lean had such classes until 4.33;
  why they are right by 4.38's rules is in DESIGN.md, 17.4).
- *The reader without windows* (`export/src/ahead.rt`). A thread takes a chunk through all its
  steps, and nobody waits at a barrier: 2.65 s to 1.95 s.
- *Sets of variables for every term* (`term/src/deep.rt`). A term with a loose variable of 32 or more
  had no exact mask, so each frame evaluated it anew. Those were the declarations on which K2 burnt its
  budget: one took 16 million steps and was given up, and takes 90 thousand now.
- *What was serial* between reading and checking (0.23 s) is done faster, or beside other work.
- *Smaller sessions*: 2^18 values, which costs 4 G instructions more than 2^20 and takes 0.25 s
  less.

*Tried and left*: K2 for inductive blocks (5 G more); binders compared as terms and a table of checked
heads (nothing); a cheaper hash; tables four times as large; touching rows ahead of their use (5 G more,
no time saved); half-size tables of copies (2.5% of the reader); constants found by one record a name
(8.8 s against 8.4 s on one thread and a smaller file); a bit for arguments that read no variable;
the small tables on huge pages (3% slower).

*Checked on this build*: 53 unit tests; the 114 cases as both Leans; the 505 tests of the Arena, none
wrong and the 4 declines that are known; 451 new crafted files about proofs, terms with many
variables and numbers (`tests/oracle`), no verdict that Lean 4.38.0-rc2 contradicts; both kernels on
every declaration of `init`, Lean 4.38 and `mathlib`, nothing accepted by K2 that K0 refuses; the
ten large files read as by `6dd2fb5`, in chunks of four other sizes too; 59 thousand broken copies of small
files and 2 thousand with their declarations moved, where Lean refuses nothing that Orleans takes; 66
thousand damaged files, read alike by both builds; `init` and Lean 4.38 with sessions that end at every
declaration; Mathlib by Lean 4.37's rules, 78 s on 16 threads, 12.5 GB.

*Open in it*, and closed by what follows: `perf/ite-taken-branch` and `perf/short-circuit-and` took 6 s and
7.5 s where they had taken 0.04 s and 0.4 s. K2 used to stop at rules of Lean's that it didn't have, by
chance on the short way; with them it follows Lean's order until its budget is spent, and K0 after it
(Lean itself takes 12 s and 13 s there). No check noticed, for the checks look at verdicts. And a broken copy of
`nat-lit-open-op` ran out of stack in K0 and ended without a verdict, as in the build before.

**A second way to try, 2026-12-27.**

- *A declaration that spends K2's budget is tried once more the other way round*: of two unlike heads the
  lower is unfolded first, for 256 steps a pair and only while that isn't in vain too often. The two tests
  above take 0.5 s and 1.0 s on one thread. It says "equal" where the usual comparison of what came out does,
  so nothing is accepted by a new rule.
- *K0 looks at how much stack is left*, in `whnf` and wherever it counts its depth, and every way round
  goes through one of them (`check.rt`, `room`). The broken copy is declined in 12.7 s, in 4.6 GB on one
  thread, where Lean 4.38.0-rc2 gives no answer in 100 s. A count in `whnf` had done that too, but
  declined three of the Arena's bad tests that go 192 MB deep before they are rejected;
  `tools/arena-slower.sh` had shown two of them as tests that got faster, and looks at the verdicts now.
- *Half of the reader's table is an array* (`export/src/copies.rt`): 35 of 87 million applications that
  read variables come right after the newest of their parts, and 29 million more are copies of such a one.
  Each term has a word for the row after it, which the threads come to in the file's order. The reader
  takes 1.73 s for 1.87 s on 8 threads, and 160 MB less at the peak.
- *A measured profile guides the build* (`cli/orleans.profile`, `tools/profile.sh`): Rattle's `-O3`
  inlines the 143 calls that make up 90% of all on Mathlib, and goes by how often each block ran for what
  it keeps in registers and how it lays out the code. `mathlib` takes 165.8 G for 173.4 G, and 8.33 s
  for 8.60 s (four runs of each in turn, 8 threads, 4.88 GB).
  DESIGN.md had said that Rattle can't do this. What it can't do is make the profile: its tool for that is
  a patch that has the compiler count its own blocks, so `tools/profile.sh` builds a compiler with it that
  counts Orleans's (UPSTREAM.md).

*Checked on this build*: 56 unit tests; the 114 cases as both Leans; the Arena's 505 tests, none wrong, the 4 known
declines, and only those two much slower than with `6dd2fb5` (0.5 s and 1.0 s for 0.05 s and 0.4 s);
the 451 crafted files; both kernels on every declaration of `init`, Lean 4.38 and `mathlib`, nothing
accepted by K2 that K0 refuses; the ten large files read as before; 52 thousand broken copies of small files,
of which Lean takes all but one that Orleans takes, and runs out of depth on that one (`[slow, 1].sum = slow + (1 + 0)`,
with a larger number inside `slow`, which it computes); 1,927 files with their declarations moved; 64 thousand damaged ones;
Mathlib by Lean 4.37's rules, 84 s on 12 threads, 13.3 GB. Four broken copies got no verdict in 30 s on one thread.

*Tried and left*, four runs of each in turn on 8 threads against 8.28 s: a second table for constants alone, of
2^14 places 8.46 s, of 2^16 8.75 s; values looked for within 64 or 128 places next to their newest part
and not 256, 8.24 s, 8.27 s and 8.40 s, which is no difference by such times (one build's differ by 0.4 s);
chunks of 2 MB as of 1 MB, and smaller ones slower. And applications checked as terms, with their types
from the types of their functions, before a value is made of them: 39.2 G for 38.8 G on a sixteenth of the
checking, and no faster. Their arguments' values are needed soon after.

*doppio* (99.1 G, `leanprover/doppio`, Apache 2.0) was looked at for the first time. It is assembly without
comments or a description of its algorithm: Lean's own way by substitution, over terms that are shared for
the whole file and keep their types and normal forms with them, 10.7 GB. It takes 55.8 s on one core of an
EPYC 9R14, half an instruction a cycle. So its way saves instructions and not time, as every larger table
did here.

**Shared universe levels, 2026-12-27.** A chain of 8,192 maxima used to
exhaust a depth allowance just asking whether the level was positive.
A graph of 128 shared levels can expand to a tree too large to traverse.
Two bits of each class now answer whether a level always represents zero
or is always positive. Both may be false. Checking for an unbound parameter
still visits both operands of an `imax`, even when the second is zero.
It walks the graph with a stack and starts marking classes after 16 steps.
The trace prints at most 128 nodes. Instantiation and normalization keep
their own depth limits.

The old code failed the long chain test. The new code passed it, the shared
graph, and a direct comparison with the syntax on 1,200 level records. All
62 unit tests passed. With the profile of `6957560`, the binary
`fe7800155d57` agreed with both Leans on the 114 cases and with Lean on
15 nested inductive cases in 120 runs. On the Arena's 505 cases there were
the four known declines and no wrong answers. Mathlib 4.37 passed under
the 20 GB guard with 16 workers (75.14 s, 12,854,012 KiB peak).

On the 820,355 declarations of `mathlib` in the bench container, eight
workers and six interleaved runs per build, the minimum and median were
7.87 and 8.23 s for `6957560`, 7.94 and 8.28 s here. Peak memory was
4.65 GiB for both. I see no speed gain on this file. The change addresses
the cost of a repeated question on a shared level.

**Parallel replay, 2026-12-27.** [The replay check](experiments/replay616/check.py)
puts a reference to a nested inductive in a
type argument that vanishes on reduction. It pairs each cycle with an acyclic control, through
zero, one or 32 aliases, in both declaration orders. Three more inputs change where a malformed
prerequisite is scheduled. The default checker and K0 agreed with Lean 4.38.0-rc2
on one and eight workers in all 120 checks for each of `756a4fb`, `21b6218`, `c1db6e8` and the
profiled `7d97cd4`.

**Accounting for each verdict, 2026-12-27.** The old check against both Leans
could lose a row and still pass. The Arena check could pass a timeout, a new
decline or an empty table. [Tests with synthetic answers](tools/test_verdicts.py)
reproduced these failures. Both checks now stop on missing answers. Only the
four Arena cases marked unknown may be declined. A fresh reference file is
written only after both Leans have answered. On the universe level change
(`fe7800155d57`), all 114 cases agreed with both Leans. The Arena run with
eight workers on 505 cases had four known declines, no wrong answers and
four files that took at least five seconds. The 15 generated replay cases gave
the same verdicts as Lean in all 120 checks.

**K1 is taken out, 2026-12-27.** The closure kernel (`k1.rt`, `value.rt`, 2,900 lines) was an experiment
that lost to K2 and gave no verdict. The last version with it is `6957560`; what it taught is above, and in
sections 7, 15 and 16 of DESIGN.md. One switch says now which kernels run: `ORLEANS_KERNELS=k0` or `both`,
and with `both` the exit code is 4 if K2 accepts what K0 doesn't. Before, that mode always ended with 3,
which looked like a result and was none.

**lojok's test files, 2026-12-27.** lojok (MIT) keeps 3,336 small exports, each with its verdict; `tools/lojok.sh` runs them, and
asks Lean wherever Orleans and lojok differ. The first run found what no check of ours had:

- *A crash* on five valid files: a nested inductive type whose recursors the file leaves out. The build merged into the Arena
  and `6957560` have it. No Arena test is such a file. Fixed.
- *Malformed JSON taken* in 54 files: in values that the reader passes over, objects with a name twice among them, and numbers with a leading
  zero. Lean's readers refuse them, and now ours does: 0.6 G of 166 on `mathlib`.
- *True equations taken that Lean refuses for a number's size*, in 31 files (`2 ^ 33554432 = 2 ^ (33554431 + 1)`). Both kernels
  compute closed arithmetic now before they compare its arguments (DESIGN.md 17.8), and all 52 files about limits get Lean's verdicts.

A line that Lean's own reader is sure to refuse is now rejected, no longer declined: 152 files more as Lean. What still differs is in
`tests/lojok/known.tsv`: 134 files declined that Lean takes (numbers written as `1e1`, escapes in the format's own
words, lone surrogates, blocks of format 3.1 without recursors), 301 declined that Lean refuses, and 21 refused that Lean takes, because their
`Nat` or `String` isn't Lean's own. None is accepted that Lean refuses.
`cli/src/verdicts.rt` holds 21 whole files of our own, so `rat test` now goes from bytes to a verdict with either kernel.

**Seven ideas timed at once, 2026-12-27.** Sixteen builds, each with half of the seven, 67 runs on `mathlib` with 8 threads (`tools/factorial.py`): each
effect is known to 0.3 s of 65 s of processor time, for which one build against another would need four times the runs. Looking up values
of up to 12 variables first costs 5.0 s, a second table of copies 2.0 s, reading in smaller pieces 0.4 s and as much system time: dropped, though
the first two save instructions. Entries of one word for closed terms and half as large tables of evaluated terms save 0.5 and 0.4 s, and are in: they
cost 1% more instructions. Two more save 0.3 and 0.5 s, for code that is harder to read, and wait.

17 more runs were spoilt, up to twice as slow. The VM's memory was full of cached files, and each huge page had to be made free by moving
others: 20 s of system time for 4.5. A run needs 4.9 GB of them.

**Copies are nearly all found, and all needed, 2026-12-27.** The reader's shared table finds 98.4% of the rows that repeat a term up to the numbers of
its variables (`orleans stat`, against an exact count). Tables of each thread's own would save the reader 1.6 to 2.8 G and up to 2 GB, but the kernel then
spends 11 to 22% more. Even copies further back than a million rows are worth 19% of its instructions. No two closed terms differ in the names of
their binders only: the exporter has merged those.

**What the Arena measured of the next one, 2026-12-27, 08:32.** `6957560` (version 2026-12-27.2, pull request 616): `mathlib` in 165.1 G
instructions, 8.35 s, 45.7 s of processor time, 5.00 GB; none wrong, 4 declined. By the ranking it is 6th of the 31 that accept `mathlib`, by time
2nd: pluplu 8.30 s, Orleans 8.35 s, AITP 8.50 s, slean 10.80 s, each a single run. None of the thirteen in Rust that accept it is faster. I had
expected 5.2 to 6.5 s, because on the VM here 7.9 of 8 threads are busy at a time. There it was 5.47, and 21 of 67 thread-seconds went into
waiting, as many as with the version before (23.5), though the reader no longer made its threads wait for each other.

**Three more ways to go wrong, closed, 2026-12-27.**

- *A projection function* applied to a structure that comes last (`s.x`) is no longer unfolded before the two sides are compared: that had
  made `perf/proj-cheap-struct` go from 12 ms to 500, which `tools/arena-slower.sh` showed. A first version left all projection functions folded, `HAdd.hAdd`
  among them, and ten of lojok's files about limits were accepted against Lean until `tools/lojok.sh` ran.
- *An application that grows at every unfolding*: a wrong file of 1,402 lines, a mutant of ours, made every build so far take 33 GB in 30 to 40 s before it was
  rejected. Both kernels now count the arguments that they copy against a declaration's budget. It is rejected in 0.8 s with 0.5 GB, and K2 gives up the same 552
  declarations of `mathlib` as before. With a tighter count, which rejected it in 0.15 s, `perf/app-lam` went to K0 and took 5 s, not 0.08. Only a comparison with the
  build that the Arena has showed that (`tools/arena-slower.sh`): the newest builds all had it.
- *A key given twice* in a file's first line no longer makes it a file of the older format.

**A file that isn't in memory, 2026-12-27** (DESIGN.md 18). The Arena links `mathlib` from a cache volume and nobody has read it before the
run: that is what its eight threads waited for, a third of the time. In a container with 8 CPUs, 16 GB and 1.2 GB a second from the disk, which is to
our processors about what the Arena's disk is to its own, `7b49b8a` takes 12.3 s, and with K2 at work while threads would wait for the disk it takes
10.2 s (medians of seven and six runs, taken in turn). A file in memory is read as before. In the turn that decided on the build for the Arena:

| `mathlib`, 8 threads, medians | `6957560`, in the Arena | `9c51276` | `de1c356`, whose threads still wait for their turn |
| --- | --- | --- | --- |
| 1.2 GB a second from the disk | 12.6 s (3 runs) | 10.1 s (6) | 10.5 s (5) |
| 1.85 GB a second | 10.2 s (2) | 9.6 s (2) | |
| in memory | 8.9 s (3) | 8.7 s (3) | |

With the file in memory, and 1, 2, 4, 8, 12 and 16 threads, `9c51276` takes 49.3, 25.6, 13.8, 8.1, 6.4 and 5.5 s, one run each.

For a file of 256 MB or more, `check` now writes how long each part took to stderr, which the Arena publishes.

A review of it by a reader that hadn't written it found a theorem that this early check accepted and Lean refuses (true, but past a limit on numbers),
a read of a row that isn't there yet, and a write to another's rows. All are fixed, two with tests that fail without the fix. No check had seen
the first, for two reasons: the mode that offers everything early gave K2 more steps than it has in use, and our own files with numbers had no
`String`, without which there is no short plan. The same difference is older than the early check, in K2's second try: every build up to now, the Arena's
too, accepts `bad_slower_power`, a true theorem where Lean computes for 640,000 steps and then refuses the number's size.

A second review looked for more of that kind and found eleven forms, every one a true equation that K2 finds without a look at a number that Lean refuses to
compute; the build in the Arena takes them all. A rule for each would have been eleven rules. There is one now: K2 lists every power, product
and shift without variables that it makes, computes those before it accepts, and leaves the declaration to K0 if one is too large (`K2::measure`, DESIGN.md 17.8). That
closes nine of the eleven, and costs nothing that shows on `mathlib` (166.4 G on 3 threads before and after).

Astra's review of the whole then found a claim of the design that didn't hold: a function without variables kept the type that it was wanted to have, though
that type could name a variable of a scope that had ended. No wrong acceptance came of it. Now it keeps such a type only if that has no variables, for 1.1 G
instructions more (163.6 G on one thread), and a test goes over the types that are kept. Astra's files also showed one form more of a true equation past Lean's limit (17.8).

*Waiting, once more.* A profile of a run from the disk had 4 to 5 s of the system's time in `sched_yield`: chunks arrive together, eight threads decode them
together, and then seven wait for their turn. Now a thread's chunk waits on its desk while the thread checks declarations (18.2). Between the last chunk and the first
check of the plan lie 133 ms on 4 threads (67 for the plan, 27 for names given twice, 13 for the prelude), and 28 ms at the end: 1.8% of the run, in which K2 could go on.

**What K2's values are, 2026-12-27.** On `mathlib` it makes 83.7 M of them in 316 sessions: applications of definitions 35%, of inductive types
14%, functions 10%, applications of theorems 9%, function types 8%, constants 7%. 28% are neither part of another nor anybody's type. Two thirds of
the new applications come from evaluating types and what is unfolded, not from the proofs' own terms. So a K2 without values for proofs would
save 1 G at most, and that idea is dropped. By what they are made for: 28% are the declarations' terms as they stand, 23% types (13% those of
checked applications), 41% come from unfolding (22% on the way to a normal form, 11% in comparisons, 8% in reductions at the head). Steps to a normal
form that belong to nothing are 10%: not to store them would save 1 to 2% and lose what is found again, so that idea is dropped too.

How long a value stays of use (one thread, sessions of 2^18 values): K2 looks for a value 214 M times and finds it 122 M times. Closed values (26 M) are
found again 56 M times, 86% of that by later declarations, and half of these are more than 90,000 values old. Values with a local variable (66 M) are found
again 66 M times: 42% of that within their own declaration, where 80% are less than 512 values old, and 58% by later ones, since K2's variables are named by
their types. Sessions four times as long make 9% fewer values with 2.4% fewer instructions, and take 3% longer: what they save goes into the caches. Another order of
the light records could at best do what longer sessions do, so it is worth 5 G at most, and that idea is dropped.

Two more ideas end the same way. Values kept from one session to the next would save 3.2% of them at most: of what a session makes, 6.0 M closed values and
2.9 M others of 92 M in all were in the one before. A store of their own for values with local variables, emptied after each declaration, would lose
the 58% that later declarations find again.

By function (`9c51276`, one thread, 162.5 G): the reader 29 G; K2's evaluation 70 G, 30.5 of it `eval_app` in 114 M calls; its checking and comparing 45 G; K0 10 G,
nine of them for inductive types. No single place is left that could give 5%.

**What the Arena measured of it, 2026-12-27, 16:52.** `cdbd67e` (version 2026-12-27.3, pull request 627): `mathlib` in 7.57 s, 174.9 G instructions, 56.0 s of processor time, 5.48 GB. 501 right, one
declined. By instructions it is still 6th, of 33. By time it is 4th: Corn 5.74 s (new, in C), PluPlu 6.85, BLean 7.09, Orleans 7.57, AITP 8.50; slean's new kernel takes 44.5 s. I had expected 6.7 to 7.8 s.
The last of the file came from the disk after 5.27 s, and other checkers' times show that this disk can do more than twice that. Why it doesn't for us, and what to try, is in DESIGN.md 18.5. The 10 G more
are nearly all the early check's, in whose order declarations share less. `cslib`, the other large file that comes from the disk, took 3.74 s, where the version before took 2.85; `std` 0.62 s, before 0.77.

**Files of the older format with K2 first, 2026-12-27** (DESIGN.md 19). On files of format 3.1 K0 was alone, and the Arena has four large ones: `navier-stokes-euler` took 14.8 s there,
where the fastest checker takes 1.9 s. With `--lean=format` K2 now comes first for them too, by Lean 4.37's rules:

| instructions, 2 threads | K0 alone | K2 first |
| --- | --- | --- |
| `navier-stokes-euler` | 1,691 G | 53.1 G |
| `cedar` | 251 G | 22.5 G |
| `con-leche` | 191 G | 22.1 G |
| `reachability` | 76 G | 79.0 G |

Lean 4.37 misses that some levels are one universe, its comparison isn't transitive, and its replay goes through the names in the order of their hashes. So Orleans accepts true statements
there that Lean 4.37 refuses. `--lean=4.37` is still that Lean's own answer.

*Nothing waits behind a long record.* `reachability` has four long proofs by computation, which K2 gives up and K0 decides. What stood behind one of them in a thread's run waited for it, and K0
began a record anew that had used up its patience while others waited. Now a thread without work takes half of what another has still to begin (`kernel/src/share.rt`), and K0 goes on in
place when nothing waits any more: 14 s of processor time, not 19. The first version of this could run for ever on a file with one wrong and one endless record; `bad_endless_behind_slow` is that file.

*One more number that Lean refuses.* In the last 512 of the 2^18 steps of its patience K0 compared the operands of a sum and didn't try to compute them first, so a true equation with a number past
Lean's limit could be accepted. Every build up to `cdbd67e` does that; found by reading, not by a check. K0's patience is a parameter now (`ORLEANS_PATIENCE`), and a test runs our whole files with
1, 100 and 1,000 steps of it: it fails without the fix.

*What a second reader found.* The two changes to K0's patience had passed every check, and a second Claude, asked to read them for faults, found two. A wrong record could be put off without a word, so that an endless one behind it
never stopped; and K0 could decline a right file if its patience ended while it computed a number. A small file shows the second for 1,536 of 1,700 patiences. Both are mended, and a test tries every patience for two files.
Reading the repair, the same reader found a third fault, in every build since 26 December: the equal pairs that K0 kept from one record to the next (`KEEP_EQUAL`, above) had no direction, so that `--lean=4.37` accepted a true theorem
that Lean 4.37 refuses. The pairs are gone, and a replay now counts what it accepted: if a record is missing, it declines. So such a rule is read by somebody else before it lands, and a limit is tried at every value and not at three.
Its last look found one weakness more, which stays for now: K2 joins what it finds equal into classes, so after `g A = g B` and `g B = h B` it accepts `g A = h B` without computing the number that Lean refuses (DESIGN.md
17.8). The equation is true. In files of format 3.2 every build since K2 came first does that, in those of 3.1 it is new.

*That weakness is gone too*, in the version after `a22effb`. K2 keeps pairs and no classes, and the type that a function was checked against only to recognize that type again. It takes 0.7% more instructions on Mathlib, and no time that shows (DESIGN.md 17.4).
A second Claude read that repair as well and found two ways that were left for one declaration to help another: a pair counted for both of its sides, and what a second try finds on its short ways lasted for the session. Both are closed. And it
wrote five small true theorems that K2 takes by itself and Lean refuses for a number's size, because a value brings its own type along. Those stay for now, with their files in `cli/src/cases/left/`, and a test that says so.
Its third look found four ways more, all of them older than the repair: a function counted as checked though one of its domains had only been compared, what was found while `eagerReduce` is compared was shared with what was
found without, in both directions, and a closed value kept what rule K had found with a variable. Now every domain is checked, a declaration in which `eagerReduce` meets a variable, or that comes after such a use of rule K, has its session to
itself, and nothing counts there that was found equal without. One way is left by which one declaration helps another past a number, `left/bad_by_rule_k*`: to close it as well took 1.5% more instructions on Mathlib, and only the file made for it has the form.
**Five ways to a false statement** (DESIGN.md 17.8) were found by reading, four of them by the same reader. A single evaluation could make more values than their numbers have bits for, and one was taken for another: a file of 250 lines passes the version in the Arena
(`a22effb`, and all since `6dd2fb5`), and Lean refuses it. The other four need 16 GB or more of large numbers, of recursors' rules, of the file's own lists or of the list of what names what, whose places then began again. All are closed, with a bound where the things are made and a build with
small limits for the checks (`tools/small-limits.sh`). Together, what was repaired after `a22effb` takes 1.5% more instructions on Mathlib: 166.4 to 168.9 G on two threads. A count of a sixteenth part had said 1%, so count the whole.

*Four faults that let nothing false through* came up in the same reading. A recursor with fewer binders than it says made K0 read past its arrays, and a constructor that claims billions of fields took all memory (DESIGN.md 17.8). A name of
200,000 parts, in a right file of 9 MB, used up a thread's stack. And the reader took 64 zero bytes for the words of a function's line, because the empty places of its table hold zeros: Lean refuses that file, and we checked what we read there and
accepted it. All four are mended, and each has a test that fails without the repair. Twenty thousand files with random damage had come to none of them, so what a test puts into a file has to come from the program's own tables and counts too.
Two more were found too late for that version. A malformed line with `rules` within `rules`, some thousands deep, used up the stack. And where a constructor has more universe parameters than its type, K2, which takes it at the type's levels, read past the end of a list
(a second Claude found that by reading). Lean refuses both files, and so do we now.

*What looks for such faults now.* `a22effb` had passed every check of ours. Twice since then the whole set has run on what comes after it, the second time on the very program, and beside it four new checks:

- *Changed copies of a whole library.* Behind each definition and theorem of an export come copies under names of their own, each with one change: another argument that the same function has elsewhere, another constant of the same type, another variable, number
  or level, two arguments the other way round. A trial build goes on after a refusal, so one run answers as many questions as there are copies. Of 433,273 copies from Lean 4.38's own library K2 accepts none that K0 refuses, and Lean accepts a file with all 17,875 that both accept.
  With more kinds of changes, some of them in every place at once, Lean's own kernel was asked about each copy too: of 41,327 from Init by Lean 4.38's rules and 34,874 by Lean 4.37's, K0 and Lean say the same of all that both could decide.
  `tools/changed-copies.sh` does all of this: `orleans compare` asks the kernels, and `tools/each.lean` asks Lean.
- *Small limits* (`tools/small-limits.sh`) on every small file that we have, and with both kernels on Init and Lean: no verdict is wrong, and nothing is accepted that K0 refuses.
- *Theorems made at random with known answers.* The reader wrote a generator with a model of the theory of its own: 2,350 right theorems, 11,163 wrong ones, 3,000 right and 600 wrong equations of numbers with up to 300 limbs, which no check of `orleans_nat` had looked at by their value, and
  some 4,000 of levels. All get the right answer in each of our ways to check, but nine wrong theorems that Orleans declines as too deep. Lean ends some of these with "deep recursion detected" after more than a minute, and doesn't finish the others in 100 s.
- *Inductive types at random*, 23,845 blocks near the border of what is allowed, and 1,867 small ones with every choice of the flags of format 3.2: there K0 is alone. Lean says the same of each, but for 207 that Orleans declines, because they name a recursor that the file leaves out.
- *Changed blocks of a real library.* The same reader's second generator copies the inductive types of Lean's library with one change each, among them two blocks made one and a type nested once or twice in others. `orleans compare` and `tools/each.lean` ask about each by itself.
  Of 29,493, K0 accepted 21 that Lean refuses: a type nested in another whose constructor is private. Lean names the copied constructor by its type's name in it, a private one hasn't that and keeps its own, and that is declared already. K0 refuses it now too (`is_named_after`).
  Nothing false came through this. One block more is declined, where Lean compares the names of `let`s, which a term of ours doesn't keep. Of 15,659 more, each with one change in its recursors or in its numbers, Orleans accepts 2,727, all of them with Lean, and declines two that Lean accepts, which are
  marked unsafe.
- *Wrong records.* 5,236 blocks, all but 298 with one wrong number, flag, list or term, and behind each some theorems that compute by it, 24,949 in all. Nothing may crash or go on for ever there, and nothing does. 29 of the blocks get another answer than Lean's: 14 are marked unsafe and
  declined, and in 15 a recursor has another name than Lean would give it, which `orleans compare` doesn't look at and `check` does.
- *The short plan too.* K2 works in the file's order only if the file brings what the kernel itself knows, `String` among it, first (`Known::brought_in`). The reader's own prelude had no `String`. So most of its sets had gone through Lean's order only, and we ran them again with one.

*What a check costs others.* Six files of ours make Orleans take memory without end, 4 GB in 15 s, and Lean too, in 100 s: `2 ^ 64 % second x 7` with a variable `x`, where Lean goes through the definition of `%`. `a22effb` does the same. Several of them side by side ran the VM
out of memory twice, at 02:47 and 03:12 on 28 December, and everybody's cached files with it. So whatever may take all memory runs under a limit, one for each process.

*What the machine did.* For a file of 256 MB or more, standard error now also has what Linux counted meanwhile: time in the program and in the system, what all processors did, huge pages, and which processor it is, with
its cores and its last cache. The Arena publishes that and tells nothing else about its machine, and there we use more processor time for `mathlib` and `cslib` than we can explain.

*Timed on 8 processors*, against `cdbd67e` in turn: Mathlib is as fast as before (from memory 8.29 s to 8.19, 12 runs each; from the disk 9.52 to 9.70, 6 runs each; the mean differences are
about one standard error). From memory, one run each: `navier-stokes-euler` 42.6 → 2.7 s, `cedar` 8.0 → 1.3 s, `con-leche` 6.8 → 1.1 s. Another project's nightly job ran on the VM for most of that time, so
the seconds may be too high.

**What the Arena measured of it, 2026-12-28, 00:30.** `a22effb` (version 2026-12-27.4, pull request 634): `mathlib` in 6.00 s, 174.0 G instructions, 44.4 s of processor time, 5.41 GB. 501 right, none wrong, one declined as before.
All 514 tests take 41 s, before 63. By time it is 3rd of 33: Corn 5.74 s, PluPlu 5.80, Orleans 6.00, BLean 8.50, AITP 8.50. By instructions it is 7th, for PluPlu's new version needs 173.0 G.

| | before | now |
| --- | --- | --- |
| `cslib` | 3.74 s | 2.38 s |
| `navier-stokes-euler` | 13.93 s | 1.37 s |
| `cedar` | 2.43 s | 0.77 s |
| `con-leche` | 1.93 s | 0.72 s |
| `reachability` | 1.47 s | 1.22 s |
| `std` | 0.62 s | 0.52 s |

*Its machine, by our own report*: an AMD EPYC at 4.29 GHz with 8 processors on 4 cores, so eight threads share four of them, and a last cache of 32 MB. The file came within 3.7 s this time, and the processors had next to nothing to wait for: 26.8 s of their
time went by meanwhile, 6.9 of them in Linux. For more than half of the huge pages that we asked for there was none (1,930 of 3,467), and 7,532 times a thread waited while Linux looked for one. After that, 17.4 s with 0.3 in Linux, and none refused.
Without any huge page a run on our VM needs 8 to 9% more processor time (measured twice on 28 December; this said 30% until then). The Arena runs its tests by name, and its 16 GB are full of files when `cedar`, the first large one, begins: 149 refused there, 147 for `con-leche`, 1,121 for `cslib`. None is refused
after `mathlib` has ended and left its memory free. So the next thing to try is to give a file's pages back once they are read (DESIGN.md 18.5).

**The version after it, 2026-12-28, 04:00** (`ece6885`, version 2026-12-28.1 in the Arena, pull request 639). It closes the five ways to a false statement and the four faults with malformed files, and the last test with one right answer is accepted. Everything that `a22effb` was checked with ran on this very
program, and the four new checks above on it or on trial builds of the same kernels. It takes 168.8 G instructions on Mathlib by our counter, 1.5% more. Its time isn't measured: so small a difference is lost among the runs. Known and left: true statements with numbers past Lean's limit (DESIGN.md 17.8), a few of format
3.1 (19.3), and two crashes on malformed files (above).

**What the Arena measured of it, 2026-12-28, 08:29.** Every test with one right answer is right (502), and the two that we decline may end either way. `mathlib`: 7.52 s, 178.4 G instructions, 54.5 s of processor time, 5.52 GB; 3rd of 34 by time, behind Corn (5.74 s) and PluPlu (5.80), and 7th by
instructions. It ran on a slower machine. Our tests of 0.3 s or more took a median of 1.69 times as long as in the run before, for the same instructions, and `perf/magma-list-deep-n36`, on one thread, 14.3 s and not 8.5. BLean, measured in the same round, took 1.10 times as long and lojok 1.37 times.

*Memory is short there.* This version reports what Linux did. `mathlib` found 2.6 GB free and 11.7 GB full of files. While it was read, Linux took back 7.7 GB of those, a quarter of it in threads that had to wait for it, and half of the huge pages were refused. `cslib` is the same on a smaller scale: 0.9 GB free,
2.9 GB taken back. `navier-stokes-euler` comes after `mathlib` has left 4.9 GB free: nothing taken back, no huge page refused. For each GB of file and memory together Linux's own work takes 0.6 to 0.7 s of processor time where memory is free, 1.1 for `mathlib` and 1.2 for `cslib`. So the shortage costs these two
some 6 of 54 s and 3 of 23 s, and small pages cost the program more on top. Our VM has 60 GB and shows none of this.

*What small pages cost, and who should get the huge ones.* On our VM, eight threads, six rounds: with small pages for the terms' rows Mathlib takes 0.60 ± 0.21 s longer than 8.48 s, for the reader's two tables 0.36 ± 0.11 s, for both 0.95 ± 0.18 s. The reader's tables are touched first and so get the pages that are free. Rows first would,
by our estimate, give the rows two thirds more of theirs and the tables hardly any: about even. Three builds that make the pages in another order (rows first, or each part of a table only when a thread needs it) are no faster where memory is free, 0.15 ± 0.10 s slower. So the order stays. What would help is that memory stays free, but the first trial of that is slower (above).
Where Linux's 13 s go while `mathlib` is read there can only be guessed from its counts for our six largest files (a fit within 9%, each file left out in turn): 3.5 to 6 s for the file itself, 3 to 5 s for making room for huge pages (7,487 times that a thread waited for one), 2 to 6 s for 225,000 switches between threads.

**What the Arena measured of the next one, 2026-12-28, 16:50** (`ad8dbb4`, version 2026-12-28.2, pull request 643, merged at 16:44). Every test with one right answer is right (502). `mathlib`: 7.42 s, 167.3 G instructions, 53.8 s of processor time, 5.43 GB. So 6% fewer instructions, as our counter had said, and hardly less
time. It had another processor this time, with 96 MB of last cache. The file was read after 4.6 s, not 5.5. But Linux refused 2,140 of 3,605 huge pages, where it had been 1,828 of 3,480, and threads waited 7,987 times for one: 9.9 s of Linux's work until then, where it had been 13.2. The program itself took 42.9 s for its fewer instructions,
where it had been 40.5: more of its memory was on small pages. `cslib` 2.78 s (3.39), `cedar` 0.82 (0.92), `con-leche` 0.72 (0.97), `navier-stokes-euler` 2.17 (1.68), all tests together 66.6 s (67.8).

*PluPlu takes 4.40 s in the same run*, for 172.1 G instructions: 33.1 s of processor time, of that 1.9 s in Linux. It asks for huge pages only as far as `/proc/buddyinfo` says that they are ready, for its tables, and not for the 2.7 GB of its rows. It had 899,000 page faults and only 491 searches for a huge page. So small pages cost Linux little, and
the searching costs us most of what it does. And it reads the file past Linux's cache (`O_DIRECT`, 16 threads for 48 buffers of 2 MB), so Linux needs no room for the file at all. Rattle's library doesn't allow that (UPSTREAM.md). (Its machine was a faster one, at 5.1 GHz with 32 MB of last cache, so the times can't be compared to the percent.) With what has been read given back, as in the next version, GitHub's runners refuse hardly any huge page more (the table below), and the searches go from 2,902, 2,938 and 2,784 to 191, 145 and 419, by its rows.

**A set of variables without a number, repaired 2026-12-28, 18:42.** Every version in the Arena since `6957560` (616) accepts a made-up file that proves `False`. A term that reads a variable past 31 has the number of its set of variables where others have the set itself (`deep.rt`). A file of 65,536 terms or more has numbers
for a quarter of them, and when they are used up nobody knows what a further term reads. The reader still looked for such a term's first copy, by what its parts read. K2 then kept a function by that first copy and by all values that the term itself might read, and later took from these the variables of the first copy: the wrong ones.
So `a → q` was taken for `a → b`. It needs some 17,000 terms with sets of their own; the test's file has 70,000 terms and 2.9 MB. Mathlib gives 3.5 million numbers and has 27 million. I found it by reading the use of first copies once more for a smaller table (DESIGN.md 22), against the note at `Node::copy`, which says that it is
known of both terms what they read. The second reader, who attacked that smaller table and hadn't been told, found it within the hour, with a file of its own, and the other way round too: K2 read past the end of its array where the first copy was the term that nobody knew. Now such a term is a copy of none, and none is one of it.
A second place of that kind concerned files of 2^28 terms or more: variables have the number 2^28 − 1 for a first copy, and there a term has it too. Now they have their own there.

*No check showed it.* None of our files, broken or random, came near that limit, and the build with small limits left this one as it was. It shrinks it now, and so do the reader's unit tests. But that alone wouldn't have been enough: 569 small files, the Arena's and ours, all get the right verdict from the unrepaired program with hardly any numbers,
for hardly one of them has a term that reads so far.

**Whether K2 finds a right declaration wrong, 2026-12-28, 18:50.** That is what shows it. K0 is asked then, so no verdict tells of it, but it means that K2 had a wrong value. `ORLEANS_SLOW=1` names each with the reason. In Lean's library and in Mathlib K2 finds none wrong: all that it leaves it isn't asked about. `tools/right-copies.sh` writes copies that
are still right, with 33 to 132 binders pushed in between a declaration's own, with a place under 40 or 140 binders more at as many values, with constants or numbers in `let`s, with `max u u` for `u`, and counts again. Of 6,445 copies of `Init`'s with binders pushed in the version in the Arena finds 20 wrong, the unrepaired one with small limits 394, and the
repaired one none with either limits. The variables have to stand once at the file's beginning, as in an export: with copies that brought their own nothing showed. Copies with a mistake in them didn't show it either, 38,632 of them: K2 has to come to the one wrong value that makes the statement true.

**Orleans in Rust, with every sum and every index checked, 2026-12-28, 19:50.** Rattle's build checks neither overflow nor bounds, and the proofs of all but `orleans_nat` are open. So a program of 45 lines turns the sources into Rust, by some two dozen replacements of text and a small crate for what only Rattle's library has, and `cargo` builds that with its own checks. (The pointers in `Pages` and in the
reader's rows go unchecked there too, and huge pages and `readahead` are left out.) It checks Mathlib in 23 s with five threads and Lean's library in 4 s, on the Mac itself, without Docker. Mathlib, Lean's library, 164,677 right copies from that, and 4,687 small files as usual, by both kernels, with everything offered early, with 40 numbers for sets
and with small limits: no sum and no index fails, and every verdict is Rattle's. Of 143,000 random statements about open terms K2 accepts none that K0 refuses. The second reader wrote the translator to find the fault above without the machine that we share. It stays outside the repository for now.

*It also counts cycles.* The VM hides the processor's counters and macOS shows them (`/usr/bin/time -l`): instructions repeat within 0.1%, cycles within 2%, also beside other work. Rust's build takes a third more instructions than Rattle's with its profile, so this compares two designs and says nothing of Orleans's own time. Two things that only instructions had said hold for cycles too
(one round each, with a trial build that has a smaller table of copies). With eight threads on Mathlib, sessions of 2^18, 2^17, 2^16 and 2^15 values take 261, 260, 262 and 272 G cycles, so their length hardly matters. And eight threads need 261 G where two need 200, for 213 and 206 G instructions:
the threads are in each other's way at the memory.

**Three verdicts that are still not Lean's, 2026-12-28.** In format 3.1 with `--lean=format` a file whose `Nat.zero` or `Nat.rec` is marked unsafe is refused, for it isn't Lean's own then; Lean 4.37 accepts it. A file of format 3.2 whose header has an unknown key before its format is declined, where Lean 4.38 refuses it (`first_line_is_3_2` in `read.rt`). And a constructor or a recursor in another type's record makes a file of format 3.1 declined, whether Lean 4.37 finds it right or not.

**The way a file is read, and the types in blocks, 2026-12-28, 13:00.** Two changes that stood on branches since the night go into the next version, which follows the one of the next paragraph. One light thread asks the disk ahead, and the eight others read for themselves (DESIGN.md 18.2). And K0
asks K2 first for the types of constructors and recursors (DESIGN.md 21). The user decided that they needn't wait for Astra's review if every check passes. A third Claude had read both for faults. It found no way to a false statement. It found that a true equation with a number too large for Lean gets through in an
inductive type as well: 13 of the 46 files that it made for that are accepted (DESIGN.md 17.8). On Mathlib this version takes 156.0 G instructions with two threads, where the one in the Arena (`ece6885`) takes 168.8.

*Timed with the file dropped from the container's memory*, 12:23 to 12:33, eight threads, in a container with 8 processors and 16 GB, which other files had filled before each run, as in the Arena. The means of nine rounds for Mathlib and four for `cslib`, by the clock that doesn't jump (AGENTS.md). BLean
found afterwards that only the first such run on this Mac comes from the real disk, and later ones probably from macOS's own memory below the VM. So the pull request's words "coming from the disk" say too much:

| | `ece6885` | this version | and what has been read goes back to Linux |
| --- | --- | --- | --- |
| Mathlib, seconds | 10.05 | 9.06 | 9.23 |
| processor time | 79.0 | 71.2 | 72.6 |
| of that in Linux | 8.5 | 8.3 | 7.3 |
| taken back by Linux meanwhile | 7.6 GB | 7.6 GB | 1.0 GB |
| the last piece of the file after | 5.2 s | 3.0 s | 5.5 s |
| accepted by then or soon after | 253,000 | 199,000 | 365,000 |
| `cslib`, seconds | 3.82 | 3.64 | 3.57 |
| processor time | 29.7 | 28.4 | 27.8 |

(The build that was timed has the code of the last column, switched off.) *Giving the pages back is dropped*: Mathlib takes 0.17 ± 0.05 s longer. It does what it was made for, and saves Linux 1.0 s of processor time. But the thread that asks ahead then stays within 40 chunks of the others, the file comes as slowly as they read it, and they check
nearly twice as much in the file's order, which is dearer than the plan's: 2.4 s more. If it comes back, the asking mustn't wait for the giving.

**What has been read goes back to Linux after all, 2026-12-28, 15:42.** Now a thread that has done a chunk does it, and nobody waits (DESIGN.md 18.2, 18.5). Our VM has 60 GB and can't show what a full memory costs, so this was timed on GitHub's runners, as the user decided: 4 processors on 2 cores and 16 GB.
The branch `trials` has the job (`tools/trial/`). A runner's own disk is too slow, so the file lies on one made of compressed memory that answers a millisecond late, and comes in 3.7 to 4.3 s, as in the Arena. Other files fill the memory before each run but for 2.6 GB: in pieces of 64 KB (`small`), or page by page in
no order, so that Linux has to move others for each huge page (`scattered`). Mathlib, every run accepted, medians, and the mean difference in the same round:

| rounds and processor | `ad8dbb4` | what has been read goes back | and one thread makes the pages | `ece6885` |
| --- | --- | --- | --- | --- |
| 12 `small`, Xeon 6975P-C | 13.46 s | −0.42 ± 0.05 | −0.40 ± 0.04 | |
| 8 `scattered`, the same | 14.09 s | −0.47 ± 0.09 | −0.48 ± 0.09 | +2.39 ± 0.08 |
| 8 `scattered`, Xeon 6973P-C | 15.28 s | −0.50 ± 0.10 | −0.48 ± 0.08 | +2.65 ± 0.11 |
| all processors' time, the first row | 53.4 s | −1.57 ± 0.18 | −1.51 ± 0.14 | |
| of that Orleans's in Linux | 5.1 s | −0.95 ± 0.14 | −1.00 ± 0.07 | |
| huge pages refused, by row | 578, 498, 421 | 0, 3, 13 | 16, 28, 13 | –, 475, 672 |

The first is quicker in every one of the 28 rounds, by 0.46 ± 0.04 s or 3%, and stays. The second saves nothing more, so it is left out. `ad8dbb4` itself takes 15% less time here than `ece6885`. With four processors nobody waits for the disk, so that is processor time: 8 to 10 s of 64 to 70.

**What the Arena measured of the version with the repair, 2026-12-29, 00:31** (`0f89275`, version 2026-12-28.3, pull request 654, merged at 00:24). All 502 tests with one right answer are right. `mathlib`: 6.35 s, 165.0 G instructions, 47.4 s of processor time, 5.36 GB: 3rd by time after PluPlu (3.94) and Corn (5.74), and 6th by the Arena's rule.
*Giving the file back didn't save Linux's work there*, against what GitHub's runners said. Linux took back 206,000 pages and not 1,829,000, but it worked 10.2 s until the file was read, where it had been 9.9. It refused 2,719 huge pages of 4,050. Threads waited 9,689 times for one, 8,924 times in vain, and 6.0 s in all for pages. So the time goes into looking for huge pages,
and room alone doesn't make them. That the run was 1.1 s faster has another cause, or is chance: the program itself took 36.4 s, where it had been 42.9. What to try next is PluPlu's way: ask for huge pages only as far as `/proc/buddyinfo` has them ready. (PluPlu takes 30.4 s of processor time in the same run of the Arena.)
With 165.0 G we are 4.9 G before PluPlu, so the small table (3.7% more) would cost that place.

**Huge pages only if they are ready, timed on GitHub's runners, 2026-12-29** (branches `pages-ready`, `rows-on-small-pages`, `copies-by-rows-2`; `tools/trial` on branch `trials`). The version in the Arena against three trials. `ready`: an array gets huge pages only if
`/proc/buddyinfo` has as many and 128 more. `rows`: the terms' rows never ask. `table`: the small table of copies. Seconds against the version in the Arena in the same round, on `mathlib` with four threads:

| memory before the run | rounds | `ready` | `rows` | `table` | the Arena's version: refused, waited for |
| --- | --- | --- | --- | --- | --- |
| full, free pages side by side | 8 | +0.99 ± 0.06 | +0.81 ± 0.05 | +0.02 ± 0.06 | about 1, 150 |
| full, read in no order | 8 | +0.68 ± 0.07 | +0.34 ± 0.05 | −0.33 ± 0.09 | 18, 370 |
| 1,100 free and 5,000 cached pages held in place | 4 | −0.63 ± 0.25 | −0.91 ± 0.41 | −1.11 ± 0.47 | 840, 5,200 |
| 1,100 and 12,000 held in place, on three machines | 12 | **−4.25 ± 0.16** | −3.60 ± 0.20 | −2.31 ± 0.20 | 2,060 to 2,310, 8,900 to 9,700 |

The last row is most like the Arena (2,719 refused, 9,689 waited for), and there the Arena's version takes 17 to 24 s. What it saves is Linux's work: 11.5 s of 16 to 23. In the Arena that work is 10.2 s in all, on eight threads, so the gain there has to be smaller than here. *Where Linux can make huge pages, asking for them is worth 5 to 7%*,
so `ready` loses on a machine with little memory that isn't broken up. The earlier trials (28 December) had only the first two rows' memory, which is why they said nothing about this.
A pipe of a user whose pipes hold 16,384 pages has room for two more pages at most, and a write into it then waits for ever: that held up one job for 80 minutes.

**The checks of `ready`, 2026-12-29, 05:04** (`b29aa3c`, whose program is byte for byte this one's). The whole set, all 26 steps, with seed 105, and none was left out: nothing is accepted that wasn't before. Instructions on Mathlib with two threads: 155.9 G, as before. A build that never gets a huge page accepts Lean's library, `mathlib`, `cslib` and
`navier-stokes-euler` too. Timed again as `b29aa3c`: with memory as in the table's last row 3.7 to 4.2 s less of 22 to 23 on each of three machines, quicker in all 12 rounds; with empty memory +0.07 ± 0.07 s in 5 rounds.
Two things came up. The test for the count of ready pages found that the zone `DMA32` was read as a number, before the checks. And `ORLEANS_PATIENCE=1` with K2 first by Lean 4.37's rules refuses one file (`lifted`) that any longer patience accepts, in `0f89275` too: it uses `Quot.lift` before the declaration of `Quot`, so Lean's replay and K0 alone refuse it, and its statement is true.

**The small table together with that, 2026-12-29, 19:15** (`0ee7564` on `table-and-pages` against `51edb40`, GitHub's runners, two machines each, 6 rounds each). With memory as broken up as the Arena's: −0.44 ± 0.07 and −0.65 ± 0.10 s of 15.3, or 3 to 4%. With empty memory: +0.05 ± 0.12 and +0.25 ± 0.07 s of 14. So most of the 2.3 s that it saved alone was the search for huge pages, which `ready` ends too.
It isn't proposed: 3.7% more instructions would cost the place before PluPlu.

**Four checkers on one machine, 2026-12-29, 19:00** (the VM, 8 threads, files in memory, plenty of it free, median of 8 rounds; timed by PluPlu's session). `0f89275` takes 8.01 s on `mathlib` and 2.86 on `cslib`, BLean 10.50 and 3.93, LeanOx 29.70 and 11.15. In the Arena PluPlu stays the one to follow, by processor time.

**The checks of the version with the repair, 2026-12-28, 22:32** (`f62c476`; later commits change tests, tools and notes only). The whole set, all 24 steps, ran from 18:42 to 19:58. On Mathlib with both kernels it had met its time limit, so that ran again with four threads until 20:05. Nothing is accepted that Lean refuses but for the true equations above and three files
on which Lean ends with "deep recursion detected". The Arena's 505 tests as of `0f1680b` have no wrong outcome, whether everything is offered to K2 early or not. Of 432,957 changed copies of Lean's library and 6,889 of `Init` K2 accepts none that K0 or Lean refuses. (On one, of `Nat.extendedGcd_zero_left`, Lean hadn't ended after seven minutes. K0 leaves it undecided, and K2 doesn't accept it.) In 197,594 right copies K2 finds none wrong.
Of 3,544 files of others and of ours 40 end otherwise than with `ad8dbb4`, each because of a change that is described here, in six ways of running Orleans; the first reader's 28 sets, 91,678 files, in three, all end as with that. 8,000 slow equations between numbers get Lean's verdict, and so do 16,000 small files with changed lines, but where Orleans declines.
With two threads Mathlib takes 156.0 G instructions, as before.

**The checks of this version, 2026-12-28, 14:17.** The whole set of checks ran on this very program, all 24 steps, from 12:34 to 13:57 with a pause for PluPlu's timing, and nothing is accepted that Lean refuses but for the true equations above. The Arena's 505 tests as of `0f1680b` have no wrong outcome, whether everything is offered to K2 early or not.
3,409 files of others (con-leche, pestka, con-ron, pestycyd, Gruszka, the reports about Lean's kernel, literals made with themselves) get the verdict of `0ef2d6a` in six ways of running Orleans, and the first reader's 28 sets, 91,678 files, in three.
Of 432,915 changed copies of Lean's library and 6,886 of `Init` K2 accepts none that K0 or Lean refuses. Of 135 files about today's small faults one ends otherwise than with `0ef2d6a`: a power too large for Lean in a constructor's type, as above.

**The version before that, 2026-12-28, 10:20.** `6c8c8b3` has the better order (below), refuses the malformed files that crashed the one before, declines blocks with names that only Lean's own generation makes, and refuses a nested type whose constructor has a name from elsewhere (17.8). It compares 40 names with
Lean's, and by 128 bits of a SHA-256. It closes the two ways to a false statement that were found this morning (the next two paragraphs). On Mathlib it takes 163.1 G instructions with two threads and 165.2 G with four, where the version in the Arena takes 168.6 and 171.5.
With the file in memory and eight threads it takes 8.5 s where that one takes 9.0, and 67.2 s of processor time where that takes 70.7: in the same rounds 0.48 ± 0.09 s less, the mean of twelve runs and six.

The whole set of checks ran on this very program from 08:59 to 09:55, all 24 steps, and nothing is accepted that Lean refuses. So did the first reader's 28 sets, 91,678 files, in three ways beside the version of 05:50: no verdict differs. Gruszka's 650 test files give the same verdict in five ways: as in the Arena, on one thread,
with everything offered to K2 early, with both kernels, and with limits 128 times smaller. Lean accepts every file of theirs that Orleans accepts. Orleans refuses eleven that Lean 4.37 accepts, for they bring a `Nat`, `Nat.add` or `String` of their own.

**Four names were missing, 2026-12-28, 08:41.** `--lean=format` refuses a file that declares a name of Lean's prelude otherwise, if the kernel takes that name for Lean's. We compared 36 names and need 40. Where it generates a recursor, Lean's kernel (`consume_type_annotations`) puts `α` for `outParam α`, `semiOutParam α`,
`optParam α v` and `autoParam α t`, by the names alone. A file that has none of Lean's prelude can declare `inductive outParam (α : Type) : Type` without constructors. It gets the recursor `outParam.rec : ∀ (motive : α → Prop) (t : α), motive t`, which proves `False` in 25 lines without an axiom. Lean 4.37.0 and 4.38.0-rc2 accept
it, and so does every version of Orleans in the Arena up to `ece6885`. No test there has such a file. Lean doesn't support a prelude of one's own: `lake comparator` compares these names since 30 August 2026, with the words "the kernel makes no guarantees when fed other definitions here". A second Claude found the gap by comparing our
list with every name in Lean's kernel. The lesson: Lean keeps a list of its own, and ours is now compared with it.
Nothing false comes of the other places where Lean's kernel takes these names off. It checks the type of every recursor that it has made (`check_recursors`), and there each parameter, index and field is used by something that still expects the type with its mark. Only the last variable of a type without constructors is
used by nothing else. PluPlu made 288 files that try every place with each of the four names, in both formats. Lean accepts no wrong one but those of the known kind, K0 by Lean's rules says what Lean says, and as the Arena runs Orleans it accepts none of them.
The second Claude then made 1,287 blocks with these names in every place, and compared each recursor with one made without taking a mark off: the same in 587, which Lean accepts, and another in 692, which it refuses. The other eight are two of the known kind and six for which Lean's own rule gives no recursor.

**What else a kernel takes for granted, 2026-12-28, 12:00.** Four questions followed from that, and none of them has shown another way to a false statement.

- *Which names does our code know?* Forty of them have a print. Six have none and need none. `Quot`, `Quot.mk`, `Quot.lift` and `Quot.ind` compute only past the quotient's own record, which is accepted only if all four are as in Lean. `Eq` is looked at once, there, by its type and its constructor's. `_nested` only refuses: the
  names that Orleans gives itself are numbers that no file can write.
- *Where is a constant compared by its name alone?* Lean and K0 compare with `Bool.true` so (lean4 #16780, #17202), and a file's own type `Bool.true.{u}` proves `False` in both Leans. It is among the forty. The other places are `String.ofList`, where the terms are compared with their levels afterwards, and
  `eagerReduce`, which only chooses a way to compute.
- *Can a literal be made with itself?* By Lean 4.37's rules `"a"` stands for `String.ofList [Char.ofNat 97]`, so a file can define `String.ofList` by a text. With a `String` of its own that has no elements it proves `False`, for Lean 4.37.0 and for both kernels by its rules. At 269 places in Lean's own exports we put a
  text or a byte array into the functions that literals stand for and into what these call. Lean takes every such file, and so does each kernel by Lean's rules. As in the Arena Orleans refuses the 122 in which something is computed otherwise, and accepts the 147 where only a proof, or
  something that only a proof calls, has changed: the statement is still Lean's own.
- *What have others found?* From the reports about Lean's kernel, nanoda and con-leche come 580 files made from Lean's exports, and 1,801 more are test files of con-leche, pestka, con-ron and pestycyd, of closed pull requests to the Arena, and out of the reports themselves. As in the Arena and in five other ways Orleans accepts five that
  Lean refuses, all true: a text with a raw control character in it (3.1), three with a structure whose fields have one element each, which Lean 4.38 takes for a type with one element and 4.37 doesn't, or with two proofs of one proposition, and one where Lean's order of replay misses `Quot.lift`. con-leche's 27 files on the
  flags of format 3.2 end as con-leche and Lean 4.38 say.

Numbers were tried too: 80,000 random statements about numbers of up to 1,103 bits, texts and byte arrays, half of them false, 25,523 of PluPlu's, and 3,000 of which Lean 4.38 was asked each. Neither kernel accepts a false one, nor does the build with small limits. Without a variable every true one is accepted.
Of the 5,820 true ones with a variable K2 gives up 687, and K0 refuses 145 and leaves 433 without an answer. On the 3,000 K0 says what Lean says every time.
What stays open is Lean's as well: an axiom counts for what it says. A file that declares `Quot`, `Iff` or `Nonempty` itself and adds Lean's axioms `Quot.sound`, `propext` or `Classical.choice` over them proves `False`, in Orleans as in Lean.

**Six small faults, repaired 2026-12-28, 13:00.** None of them let anything false through, and no test of the Arena showed one.

- By `--lean=format` a file whose prelude isn't Lean's own is refused only if its header names one of the seven Leans whose libraries we have (`pins::LEANS`). For any other it is declined. It went by "4.34 to 4.38" before, and the first Arena on 4.38.0 would have seen honest files refused.
- The prints leave metadata out, so an honest export with `--export-mdata` is taken.
- A `partial` definition called like one of the quotient's four constants is left out in format 3.2, as Lean's replay does.
- In format 3.1 a recursor that stands in another type's record is declined. Lean goes by the names there, and we refused it.
- A byte below 0x20 in a string refuses the line in format 3.1 too, as Lean 4.37's reader does. In the first line, which that Lean doesn't look at, it makes the file declined.
  A second reader found on the same day, at 16:09, that this has to hold for a key too that nobody asks for (in format 3.2 the header has such), that Lean 4.37 refuses such a key when it comes twice, and that it reads U+FFFD where bytes aren't UTF-8. So we said yes to
  `"<0xff>" = String.ofList [Char.ofNat 7]` and Lean no. A file of format 3.1 that isn't UTF-8 is declined now.
  Then we changed one or two lines of small honest exports at random, as JSON (odd bytes, escapes, keys twice, missing or foreign, numbers, brackets, lines) and asked Lean and Orleans about each file. We refused a file of format 3.1 for an
  unknown key in its first line, which Lean 4.37 doesn't look at: declined now. The second reader found four more: that Lean's JSON parser takes no more than 10,000 levels within each other and no exponent above 100,000; that we refused an axiom with a `rules` that weren't a recursor's,
  because we read a key by what it means elsewhere; and that Lean ends with "too many bound variables" on a variable of 1,048,575, where we had room for 24 bits. All are repaired with `680ebbf`. Of 48,000 such
  files of format 3.1 and 16,000 of 3.2 none has a verdict against Lean's any more; of 8,000 of the latter `ad8dbb4` accepts 12 that Lean refuses, each for a control byte in a key of the header.
- The second reader's last find, repaired at 17:20: K0 refused some true equations that Lean accepts, in both formats and in every version so far. Two sums that take more than 512 steps to compute are first compared by their arguments, which Lean doesn't do. If that met a power
  past Lean's limit, K0 refused the declaration for it, though Lean never makes the power where a function drops it. K2 gives such a declaration up. Now a refusal within this guess counts for nothing (`good_powers_dropped`, and 18 files of the reader's with Lean's verdicts).
  None of our checks had such an equation, so `tools/slow-numbers.sh` makes them at random. Of 6,469 true ones that Lean accepts, `ad8dbb4` refuses 605, in both formats alike. With the repair 20,300 equations, a third of them false, all have Lean's verdict.
- An `Eq` whose constructor has the unsafe mark, which Lean 4.37 passes over, is declined.
- By Lean 4.38's rules only a type with one constructor counts as a structure.

**The quotient's record was taken for checked, 2026-12-28, 08:53.** While a file arrives, K2 takes its definitions and theorems one by one, and the plan then marks their records as done. By Lean 4.37's rules a file's `Quot.mk`, `Quot.lift` and `Quot.ind` stand where the `quot` record stands, whatever they are. If one of them was a definition, K2 took it, and
the plan marked the quotient's record as done, which nobody had looked at: with `Quot : False` in it a file of 1.4 KB proves `False`. It concerns only files of format 3.1 that have 268 MB or more and come from a slow disk, and two versions in the Arena, `a22effb` and `ece6885`: the ones before gave K2 nothing of that format early. The second Claude found it while it asked what the kernels take for granted about a name. Now
a record is done only if K2 took that very record; the file is among the tests (`bad_quotient_beside_definition`), which run each case with an early start too. None of our broken files calls a definition `Quot.mk`, so none showed it.

**A better order, 2026-12-28, 04:50.** How much K2 finds again depends on which records follow each other on a thread. In the order of the types of their first eight variables Mathlib takes 161.9 G instructions on one thread, by namespace, as we had it,
166.4 G, and as the file has them 174.4 G (DESIGN.md 17.9). With runs of up to 16,384 records and not 1,024, four threads take 164.8 G; they took 171.5 G. What is checked while the file arrives still goes in the file's order. That costs some 3 G when the
file comes as slowly as in the Arena, and is most of the difference between the Arena's count and ours.
Sorting what a thread takes doesn't get that back. By types only within so many records of the file after one another, one thread takes 173.8 G with 4,096 of them, 173.3 with 16,384, 172.6 with 32,768, 169.8 with 131,072 and 167.7 with 262,144: what helps
stands far apart in the file. Offering K2 only larger declarations early doesn't either: 168.9 to 169.8 G for four limits, and 169.2 without one, with four threads and the file at 600 MB a second.

**The types in inductive blocks, 2026-12-28, 05:45**. K0 checked these blocks alone. When it asks K2 first for the types of constructors and recursors, Mathlib takes 156.1 G instructions on two threads, not
163.1 (DESIGN.md 21). The first trial accepted wrong files, one of them a proof of `False`: a session keeps the values of closed terms, and a constructor's type found one that names what isn't there yet. Now K0 looks at every name first. Astra's
review is still to come.

**Files from a disk, 2026-12-27, 22:50.** One light thread asks the disk ahead, and the eight that decode and check read the chunks themselves (DESIGN.md 18.2, 18.5). At 1.2 GB a second (in the Arena's run of
`a22effb` the file came at 1.85) Mathlib takes 9.4 s where `52464d0` takes 11.1, with 75 s of processor time and not 87. A faster disk helps no more: without a limit the file is there after 2.6 s, not 4.6, and Mathlib takes 9.7 s either way.
`cslib` takes 3.7 s, not 3.9, and with the limit 3.8 either way. Astra's review is still to come.

**The last test with one right answer.** Orleans declined the Arena's `perf/discarded-argument-chain`, a chain of 128 definitions the last of which does nothing with its argument. In a second try K2 now goes into any
definition's arguments for a 256th of its steps and then unfolds, and accepts it in 0.02 s (DESIGN.md 17.7).

**Large numbers, 2026-12-28.** PluPlu and Orleans swapped how long each declaration of Mathlib takes them, one thread each. Most differ by the machines alone. A few proofs by reflection stood out: `den_duplication_ne_zero_or_…`
of the elliptic curves' formulas took 105 ms for 44,000 evaluations, half of it for hashing large numbers, 32 bits after another, and a quarter for copying them. K2 now reads a number where it lies and hashes it in four chains: 48 ms, and the
Arena's `gf3-matrix-product` takes 3.4 s of processor time, not 4.9. The other difference is inductive types, which K0 checks: 2.0 s of the 62 for those of 0.2 ms or more. K0 goes through the types of a
structure's fields three times from nothing, as Lean does: for the constructor, for each field, and for the recursor made from them.

**A product of a long number by a short one, 2026-12-28, 15:46.** `gf3-matrix-product` multiplies matrices of 781 by 781 whose columns lie in numbers of 610,000 bits: 9,531 words, some 781 of them not zero, by a row of 13. The product went through the shorter
factor, and so 13 times through all of the longer. Now it goes through the one that makes less work, and passes over zero words (`orleans_nat::mul_school`, proved like the rest): 5.95 s and not 8.13, on one thread of a busy machine. Other files multiply no such numbers.

**Small changes that don't show, 2026-12-27, 23:03.** Eight builds in turn, Mathlib from memory, seven rounds, seconds of processor time as the mean of the best four: the base 69.0; without classes 64.5; sessions of 2^17, 2^16,
2^15 and 2^14 values 67.1, 65.5, 65.0 and 66.6; an application that knows the first copy of its argument 65.7; that with four more small changes 66.3. All are quicker than the base, the smallest as much as the largest. So the base was
unlucky, or lies badly in the memory for code, and none of them has shown that it is worth its lines. Nor does it help to check only large declarations while the file arrives: with those of 64, 256 and 1,024 rows or more, Mathlib at 1.3 GB a second
takes 9.5 to 10.2, 9.5 to 9.8 and 10.1 to 10.7 s, and 9.0 to 9.9 with all.
Three more on 28 December, on one or two threads and beside other work: a mark at each application whose head is a constant, so that the constant's own row needn't be read (checking takes 57.4 and 55.9 s, and 56.6 and 57.0 without), a look over a declaration's rows before it is checked (58.3 and 60.1 s),
and a look over the parts of the next 64 applications before their rows are made (reading takes 7.10 s, and 7.16 without, for 0.7% more instructions). The machine code shows the waiting at just these reads, but the processor already does other work meanwhile. By the new order of the
records, sessions of 2^17, 2^19 and 2^20 values take 1.8% more, 1.0% and 1.7% fewer instructions than those of 2^18.
Three more on the evening of 28 December, by the processor's own counters on the Mac, with the sources translated to Rust. A function whose result has one type whatever its arguments are keeps that type (branch `kept-results`): Lean's library takes 29.0 G instructions with it and without, and only `beta-ladder` an eighth
less, so it is left. The rows of the next 32 applications' parts are read before they are needed: the reader takes 59.2 G cycles on Mathlib, and 58.8 without. And copies are looked for only in the row right after the newest part, with no table (on the branch with the small table): the reader takes 47.3 G cycles and not 58.8,
but K2 then evaluates more, and reading and checking together take 245.9 G instructions and not 205.2, and 235 G cycles and not 208. So the table earns its place.

**What K2 does on Mathlib, counted, 2026-12-28, 08:00.** It evaluates 110.6 M applications: 33% while something is unfolded or a recursor goes on, 25% are what has to be checked, 23% types of results, 6% terms to compare, 6% wanted
types, 5% go down into functions. Of the 92.5 M values that it makes 7.8% are proofs. A check asks for 12.5 M comparisons, and they take 40% of the time: 6.3 of 14.0 s are equations with variables, 5.8 other types with
variables, 1.9 whatever has none. No length stands out, from 1 µs to 1 ms, nor does a definition: the one unfolded most, `DFunLike.coe`, is one unfolding in twenty. So there is no hot spot left to take out. Five ideas went with that:

- *No values for proofs*, as Diesis and lojok have it: worth less than 1%, by the count above.
- *The wanted type goes down with the check*, so that a result's type is compared with it and not made first: 0.5 to 5% more instructions on three samples, in five forms. Probably because many results' types have
  a beta redex and most domains are a variable, so the comparison as terms fails where it would save something.
- *A table of checked beginnings*: an application's type and instance arguments, up to the first explicit one, are checked once for each list of them. 162.3 G and not 163.1: too little for its lines.
- *Each session has rows of its own*: the reader keeps three plain words of a record and looks at no other, and K2 takes the terms that it needs over, with masks and first copies found there. Such a reader takes 5.1 s of processor time where ours takes 13.0, and 1.5 GB where ours
  takes 4.8. But the sessions look at 154 million rows together (207 million with sessions of 2^15 values), and the file has 119 million. In a trial each session took over 215 to 264 million, at some 100 ns a row, mostly spent waiting for memory: 25 to 29 s more than the 53 of the whole check. A better take-over could halve that and still save nothing.
- *A piece of the file is checked as soon as it is decoded*, while its rows are still in the cache: 67.7 s of processor time on one thread, where 46.0 are enough in our order. In the file's order without that it takes 51.2.
- *A term in 16 bytes*, not 24, with what a part is (a variable, closed, an application, a function) beside its number, so that K2 needn't read the part's row to know it. Built at 14:00 for K2's evaluator, beside the rows as they are, in three forms: two
  arrays of 8 bytes, the same with an application's closed beginning evaluated as one value, and one row of 16 bytes. K2 takes 10, 11 and 8% more processor time than now, each form beside the present build on two threads, Mathlib in memory, two rounds. The second form
  takes 172.3 G instructions, not 156.0, the making of its arrays included. An application's arguments stand mostly in the rows right before it, so a shorter row saves few misses, and taking it apart costs more. slean found the same: as many cycles with 16 bytes as with 24.

**Three looks at where the time goes, 2026-12-27, evening.** None of them is a change yet.

- *Values with two lifetimes*, BLean's way: those without variables stay for a long session, and the others are forgotten between declarations once there are more than so many. On a sixteenth of the
  checking (7.76 G) that costs 0.4% more instructions with 2^17 of them, 0.9% with 2^16, 2.2% with 2^15, 3.7% with 2^14 and 6.4% with 2^13. Simulated caches miss 3% less often at the second level and 4% at the third with
  2^15. Too little, so it is dropped. Our values take less of the time than BLean's: 37% of what misses cost is the store's rows.
- *Terms of a session's own*, copied from the store when a session first evaluates them: tried on 28 December and dropped (above).
- *The tables of copies* cost the reader a third of its time and none of its instructions: on one thread it takes 11.0 to 13.4 s with them, 7.0 to 7.9 s without, for 31.4 and 31.3 G. That is waiting for memory.

**Where the memory goes, 2026-12-28.** Of the 5.4 GB for Mathlib 2.85 are the rows, 2.0 the reader's table of copies, which goes when the file has been read, and 0.5 the rest. The threads touch the table before the rows. So where huge pages are short, as in
the Arena, the table gets them for its four seconds, and the rows, which everything reads until the end, get small ones. Giving memory back shows too: from the verdict to the end of the process our VM takes 36 ms with huge pages and 274 with
small ones, and the Arena 109. Of the 13 million terms of `Lean.ndjson` 58% are in proofs only, and nothing after the proof names them. A store that forgets them would be less than half as large; Corn needs 0.7 GB.

**One queue for all work, 2026-12-30.** slean's build tool got faster with one pool of threads, one place that says what is begun ahead, and then without the one lock in front of it (`d53294ac`, `405d6459`). Orleans has that already:
`share.rt` hands out all records from one counter, a thread takes a run of them with one atomic step, and one that has nothing left takes half of another's. No lock is on that way. In the Arena's run of `51edb40` the eight processors stood
idle for 1.43 s of 46.2, or 3.1%: 1.29 s while the file was read and 0.14 s after that. So threads that never wait would save 0.18 s of 6.00 at most, and nearly all of it in the reader. More is in the work itself and in Linux's 6.4 s.
From the verdict to the end of the process, the start included, it took 0.23 s there: one thread gives 3 GB of small pages back. Unmapping them in parts by several threads can't help, since Linux lets one unmap at a time;
`madvise(MADV_DONTNEED)` goes side by side, and Rattle's library has none.

**Proofs by computation, 2026-12-30** (section 20 of DESIGN.md; `4213c8a`). Where a proof runs a program, K2 finds the program's states by its own rules and goes from one to the next with registers, and doesn't make a value for every step.
On the VM, one run each, with other work beside it: `perf/magma-list-deep-n36` takes 0.66 s where `51edb40` takes 42.9, and 23 MB, not 5.2 GB; `perf/magma-list-pair-n21` 0.49 and 20.6 s; `perf/magma-string-pair-n9` 0.40 and 6.5 s. Mathlib gains nothing: 155.0 G
instructions on one thread where it was 154.8, and on GitHub's machines, with the file from the disk and 16 rounds each, +0.12 ± 0.16, -0.12 ± 0.06 and -0.14 ± 0.10 s. No verdict changed on the Arena's 505 tests, and both kernels agree on every
declaration of both Mathlibs. A trial build let a file with a `String` of its own that has two constructors prove `False`. A reader who hadn't
written it found that, and three ways to take all memory or to crash, after all checks had passed (claims 24 to 26); `tests/computation` has the file. With 3,500 variables for K2 itself and not 4,006, the Arena's `app-lam` went to K0 and took 6 s for 0.06: `tools/arena-slower.sh` showed it.

**Lean's kernel after 4.38.0-rc2**, read on 28 December up to `af6fc3207d`: 20 commits. Orleans follows rc2, and so has none of the three that change a verdict:

- #17319 hides the value of a `have` (a `let` with `nondep`) from its body, so it is checked as a function applied to that value. Our terms keep the mark (`NONDEP`), and neither kernel looks at it.
- #17291 takes metadata out of a nested occurrence's parameters before it looks for the auxiliary type. With it, `leanexport` writes terms apart that differ only in this mark or in a binder's name or kind.
- #17366: an auxiliary type has no projections, is impredicative if the block or the type that it copies is, and eliminates into every universe only if both do. That is one line in `inductive.rt`.

The others are for speed. Two of them are ideas that K0 hasn't: variables are used again for binders with equal types (#17517), so that what was found under one binder counts under the next, and an application's arguments are checked before anything is put into its type (#17516). K2 does both
by its nature. #17620 doesn't replace universe parameters by themselves. In K2 all constants that are used at their own parameters share the checked declaration's substitution already, and K0 has too little of Mathlib left to gain by it.
The newest, #17621, takes the type of a term that was checked already where only its type is wanted. K0 still has the two tables apart, as rc2 has them. K2 has one type for a value, checked or not.

**slean up to `1b29183468` and Gruszka up to `a2746bb`**, read the same day: 29 commits in slean's kernel since the last review, two in Gruszka. None changes a rule for an export, and there is nothing to port. Gruszka now keeps the type of a checked application under its value, so that another term with that value isn't checked again (`8ff97c5`). K2 does so from the start: it checks values, and marks them (`OK`). What they repaired, held against Orleans:

- *A file's own `Nat.add` that gets longer at each step* took slean 7 minutes, and a `Nat.brecOn.go` that calls itself 22 GB (`64cbc31288`). It ran the operations to see whether they are Lean's. Orleans goes by the prints of `pins.rt`, and slean now has such a table too (`c8fea6a538`).
- *Two theorems that prove each other*, each in a module where the other one is right (`0c2aba26d1`), and definitions that unfold to themselves (`637d19439f`). A file has one declaration of a name, the plan refuses circles, and partial definitions are left out as in Lean's replay.
- *Right proofs refused* for too many steps, because a normal form wasn't kept for the terms that led to it (`6ba65cb710`). Nothing in Orleans refuses for the number of steps: K2 gives up after so many, and K0 puts a record off until no other waits, but then goes on to its end.
- *Two lists of levels with one name* past 2^30 words (Gruszka). Ours have their limit where they are made, in the reader, the store and K0.

**What the Arena measured of huge pages only if they are ready, 2026-12-30, 00:29** (`51edb40`, version 2026-12-29.1, pull request 667, merged at 00:23). No verdict changed. `mathlib`: 6.00 s where it was 6.35, 43.9 s of processor time
where it was 47.4, 165.0 G instructions, 5.37 GB. Until the file was read Linux worked 5.9 s, not 10.2, though all pages are small now: 57 huge ones were given and 6 refused, where 2,719 had been refused. The two runs were on different machines, this one with
a last cache of 32 MB and the one before with 96, so the difference isn't the change's alone. Orleans is 3rd by time, after PluPlu (5.10) and Corn (5.74), and 7th by the Arena's ranking, for PluPlu now needs 155.7 G.

**slean up to `405d645945`, Gruszka up to `ab10c2b`, Lean's kernel up to `67213c7801`**, read on 30 December: nothing changes a verdict on an export. Lean's four commits are for speed: #17629 takes a projection's type from the constructor's text at once, without a normal form for each parameter
and field, which K0 could follow. slean now runs a closed `Bool` as a program (`rules/`, with a proof that its `true` is right), after its kernel has spent as much on the question as on all of the check before it. That is what branch `cases-3` is for here (section 20 of DESIGN.md there).
Its reader takes a file with N threads and not 2 N + 4: 15.4 s of processor time became 11.3 with eight threads, on its authors' machine.

**The review of 30 December** is `PODIUM.md`: where Orleans stands by time and in the Arena's order, the ten rounds, what I got wrong, what holds for us of BLean's review and of Astra's additions to it, and the plan. Its findings in one line each: no processor
is idle, so only fewer seconds of processor make us faster; instructions don't say what the time is; a far read costs the test machine as much as the Arena (350 ns), but huge pages take a third off here and nothing there; `ORLEANS_EARLY=0` turns off three things, so the
early check was never measured alone; over all tests Orleans takes 54 s to PluPlu's 21, and six wrong files are 9.5 s of that, all of it K0 at 2^19 additions.

### Next

1. **Time and instructions on `mathlib`**. By time Orleans is 3rd in the Arena with 6.00 s, where Corn takes 5.74 and PluPlu 5.10. What decides is processor time, 44 s to Corn's 36 and PluPlu's 39. 6 of ours are Linux's, on a machine
   with hardly any free memory (above). Since `ad8dbb4` the threads read the file themselves, and in the version after it what has been read goes back to Linux. The rest goes to memory that isn't in a cache, a quarter to the reader.
   Corn keeps a term in 4 bytes, where we have 24, and begins anew after 24,576 values, where we do after 262,144. It needs 291 G instructions, and each takes 40% of the time of ours.
   The Arena ranks by instructions: at 165.0 G Orleans is 8th, after PluPlu (155.7) and, since 30 December 16:43, sieve (156.65). The place before those two needs less than doppio's 99.1 G. With the file in memory and two threads 156 G: 29 G are the
   reader's, 9 G K0's on inductive types, the rest K2's.
   Next, by `PODIUM.md` (the review of 30 December, with the plan and how a change is judged from now on): the candidate of 31 December has first copies with 0.13 GB of tables and not 2 (section 22 of DESIGN.md), an early check that runs only while the disk is behind (18.6), and a report of what the threads spent their time on. On GitHub's runners with the Arena's memory Mathlib takes 0.84 ± 0.08 s less of 16 to 18 with it and 1.19 GB less, and as long as before where the disk is slow. It costs 3.7% more instructions. On 29 December I shelved the table for those instructions, which was the wrong measure. Then a file read without filling Linux's cache (UPSTREAM.md), by what the report says in the Arena. 9 G instructions fewer would give 6th place back, and nothing in sight gives them. K2 checks the types within inductive blocks too now, and all that K0 still does for them is 2.3 of 156 G. So recursors that are compared with the constructors, as lojok does, and not generated, could save 1.4% at the very most: not worth the code that soundness would rest on.
   An application's text and row in one step is lojok's way and takes 63 instructions, where ours are 171. It fits one thread. With chunks decoded side by side a third of a chunk's operands are in the chunk before it, so the rows would have to be made one chunk after another.
2. **Format 3.2 and Lean 4.38**: done but for the edges. A spec reader for a
   refused line (RFC 8259 and the schema), so every malformed file is a
   rejection; names with two ids; the name of a `let`; the prelude check the
   Arena wants; the two slow tests.
3. **Store**: proofs' terms apart from the rest, so they can be dropped when their theorem is checked.
4. **Kernel** (G9.2), in `kernel/`: levels are in, by 4.37's rules (4.38's
   complete comparison comes with format 3.2); next the checker that follows `type_checker.cpp`, each
   declaration from nothing, fresh variables always. Fast paths come after,
   may only say "equal", and each needs its proof.
5. **Tools before tricks**: `tools/arena-slower.sh` names the tests that a new build takes much longer for; a build that computes every memo hit again; both projects'
   710 crafted files, as they are and as format 3.2, in the repository's own checks.
6. **Proofs by computation** (section 20 of DESIGN.md) are in for a closed `Bool` against `Bool.true`. What gains nothing yet: other comparisons, which `reachability` needs, and `perf/gf3-matrix-product`.
7. **`num-bigint` in the den** (G7): make Rox give `adc` a portable body.
8. **Mathlib**: both Leans' exports are in the container and accepted, by K0 alone too. K0's memory on it is 11.6 GB with four threads, too much for the Arena's machine if it ever had to do all.
9. `rat run --with FILE` is in rat's `main`: try it on Mathlib's file, and see what `tools/bench.sh` can
   leave to it.
