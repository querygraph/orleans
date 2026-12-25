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
| Evaluation instead of substitution; values, environments and levels hash-consed per worker; what is known of a value stored beside it | to take, in slean's present form: lazy values, a memo beside each, one key per term |
| Closures keep only the slots their term reads, so equal closures are one value | to take, with the exact set of variables (slean FR10: a "maybe" decides nothing) |
| Environments as runs in a slot pool; a push at the top copies nothing | to take; compare with slean's runs of six over frames |
| Small direct-mapped caches for `eval` and `infer`; exact tables for conversion | to take only where Lean's own tables allow: within one declaration, keyed as Lean keys |
| The 512 largest bodies first, then chunks of 64 neighbours, with stealing | open: slean went to file order from one counter and gained on 64 threads; the verdict must be the first wrong declaration in the file either way |
| `latest`: the last declaration a term names, so visibility is one comparison | open: slean deleted its table (428 MB on Mathlib) and checks in file order |
| Workers reuse facts across declarations; sessions of 2^16 to 2^17 values | **not to take**: each declaration starts from an empty checker (slean FR85) |
| Free variables reused under a binder of the same type | **not to take**: this is the family that proved `False` in slean |
| An argument that the codomain doesn't mention is never evaluated; a spine checked in one pass over the Pi chain | **not to take without a proof**: slean deleted its argument masks as verdict-changing |
| Congruence probe within a step budget before unfolding; reductions that meet stop early | **not to take**: Lean compares arguments first only for two regular definitions of one height |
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

Checkpoint of 2026-12-25. Measured facts first, then what is next.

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
  55 ms warm) and Rattle can't ask for huge pages (`UPSTREAM.md`).
- Reading a term's children while resolving costs about 0.2 s of the 0.66 s.
- Not kept: resolving one window while the next is decoded. It measured
  slower (resolve 1.0 s against 0.66 s), but under load, so it is unproved
  either way. Measure again on a quiet machine before deciding.

### Reviewed on 2026-12-25

- **slean to 9e2e6eb1e955**, in `reviews/2026-12-25-slean.md`, and pinned. It
  gave up its unproved shortcuts for Lean's verdict and now checks
  Lean.ndjson in about 10 s on eight threads where the revision of a week
  before took 5.4 s (single runs under load). Gruszka takes 1.9 to 2.9 s.
- The review changed G3 and G6 above, and the reader: metadata stays a term,
  and blank lines, unknown keys and format 3.2 are refused.
- Lean itself: the exporter is in Lean's own tree now (`src/LeanExport`), and
  v4.38 brings format 3.2 (flags on inductive types, byte array literals) and
  new kernel rules (complete level equality, wider unit-like eta, theorems
  opaque, no large elimination of recursive `Prop` types). Not reviewed in
  detail yet.

### Next

1. **Review Gruszka** (`docs/architecture.md` and `src`): it is five times
   faster than slean now. For each of its shortcuts, is it one that slean
   deleted, and if so why is it sound there?
2. **Place terms in parallel**, as slean's reader does: ids are places, so
   each decoding thread writes its terms at their ids into a zeroed array,
   reports the first id, the count and the largest need of each kind, and
   builds the loose bound and mask for terms whose children are built. The
   thread that works in order then only joins the reports, interns names and
   declares.
3. **`num-bigint` in the den** (G7): make Rox give `adc` a portable body, and
   revise the roxie, so the kernel can depend on `rox:num-bigint`.
4. **Kernel** (G9.2), in `kernel/`: levels first, with Lean's order by name;
   then lazy values, `whnf`, inference and conversion in Lean's order of
   steps, with tests that hold each rule against Lean's verdict.
5. **Lean 4.38**: read format 3.2 and review the new kernel rules.
6. **Mathlib.ndjson** in the container (6.5 GB to copy).
7. `rat run --with FILE` in rat, so a program can be given its input.
