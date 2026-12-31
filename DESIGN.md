# Orleans kernel: design for review

Status, 2026-12-27: **K0 and K2 are built. K1 was an experiment and has left the repository.** Sections 7, 15
and 16 are about K1: they stay as the record of what was proposed, reviewed and learnt, and the last version
with its code is `6957560`. K2 has the place that section 16 proposes for K1; that section's status says how.
Sections 1 to 15: revision 2 with experiments (section 13). Revised 2026-12-25 after
[ASTRA-REVIEW1.md](ASTRA-REVIEW1.md) (on revision 1 at `0e3d763`). Section 12 says what changed
and section 13 what is still open. The four reviews of other checkers are in `reviews/`.

The review's findings that I checked against Lean 4.37.0's sources and Orleans's code held:
`update_max` keeps a node by pointer identity (`level.cpp`), there is no equivalence manager
(`type_checker.h` says why), a `letE`'s name is decoded and dropped unresolved, `decl_of` can be
shorter than the names. I did not rerun its 22 exports.

## 1. What is being decided

How Orleans gets from an export file to a verdict: what the verdict means, which declarations
the kernel is given and in which environment, the store's invariants, the literal kernel K0,
what a faster kernel K1 has to reproduce, how many cores are used, and the order of building.

## 2. The contract

**The oracle is one program at one revision:** `leanchecker --from-export` of Lean **v4.37.0**
(`8ace68f13a4e`) on exports of format **3.1.0**. Orleans checks that a file names a supported
pair of format and Lean version before anything else; today the reader tests only a `3.1.`
prefix. Lean 4.38 with format 3.2 is a second pair with its own oracle, qualified separately.

A run ends in exactly one of five ways, kept apart in every report:

| Outcome | Meaning | Exit |
| --- | --- | --: |
| accepted | the oracle accepts this file | 0 |
| rejected | the kernel refuses a declaration, as the oracle does | 1 |
| malformed | the file isn't an export the oracle's reader takes | 1 |
| declined | Orleans can't decide within a documented gap, with the reason | 2 |
| crashed | a defect in Orleans | other |

Declines are coverage gaps, reported by reason and counted by version. **The named benchmark
exports (`Lean.ndjson`, `Mathlib.ndjson`) must have none.**

**The domain: a standard prelude.** Lean's kernel finds `Nat.add` and its like by name and
computes them natively whatever the file defines (`type_checker.cpp:660–689`); the review's file
with `def Nat.add x y := x` is rejected by Lean where plain unfolding accepts, and the reverse.
So Orleans has no "fallback to unfolding": when a file uses a primitive and the definitions that
primitive rests on are not established to be Lean's, Orleans **declines, naming the primitive.**
Establishing them is by checking the definitions and what they rest on, without assuming the
operation under test, and not by trying fixed arguments. Whether those checks can be complete
for `div`, `mod`, `gcd` and the bitwise operations is open (section 13).

**Function by function.** Each kernel function names the function of Lean that it ports and
does its steps in its order. Section 5 says what "the same" has to include.

## 3. From the file to the kernel

Revision 1 gave the kernel a file prefix as its environment. That is wrong in both directions:
Lean accepts `axiom x : A` written before `axiom A : Prop`, and rejects it when `A` is missing.
What the kernel receives is decided by Lean code that isn't in `src/kernel`, and Orleans ports
it too:

| Orleans | Lean 4.37.0 | What it decides |
| --- | --- | --- |
| `replay/check.rt` | `LeanChecker.lean:61–91` | what is read, which roots are replayed |
| `replay/replay.rt` | `Lean/Replay.lean:74–197` | the order, by following each constant's dependencies through a map of the file's constants; what is skipped |
| `replay/consts.rt` | `Lean/Util/FoldConsts.lean` | which constants a term names |
| `kernel/env.rt` | `kernel/environment.cpp` | `add_decl` by kind |

These three files join `references.lock`, so a release that changes which declarations reach the
kernel shows up in `tools/references.sh status lean4`.

The design fixes **one serial replay order** and, for each step, the environment visible to it:
the constants replayed before it, never "everything above this line" and never the whole map.
It covers, each by its lines in `Replay.lean`:

- a constant's dependencies replayed before it, wherever they stand in the file; a cycle or a
  missing constant is an error;
- **partial and unsafe roots are skipped**: `def x : Prop := Prop` is accepted marked partial and
  rejected marked safe;
- an inductive block is added whole, and **what Lean regenerates is what the environment holds**:
  the first block of `Lean.ndjson` with `List.numIndices` changed to 12 is accepted by 4.37, so
  the file's numbers are not compared there; 4.38-rc2 does compare them
  (`Replay.lean:135–139`), a difference kept in the version rules;
- constructors and recursors named by the file are compared with the regenerated ones after
  their block, as Lean postpones them; **no declaration ever reduces with a recursor that the
  file supplied and the kernel didn't generate**;
- the four quotient constants are added together;
- the dependencies that string literals bring.

## 4. The store

Frozen after reading and shared without locks, as today. What changes is what it guarantees.

**An id is an object.** Lean builds one object for each `in`, `il` and `ie` line, and its kernel
observes which object a level is (section 5.1). So the store keeps a file's levels and terms
each under its own id even when two have one content, which it already does, and the kernel may
not merge them. (Names are compared by content everywhere; they stay interned.)

**Every mandatory field is resolved before any is dropped.** A `letE` whose name is 99 in a file
with two names is malformed for Lean (`LeanExport/Parse.lean:211–224`) and read by Orleans
today. The reader checks every id of every record, including binder names and other fields the
kernel never reads, and the tests include malformed records that nothing uses.

**Invariants, stated beside the types and then proved:**

- every id in a node, a list or a declaration is in range, and a term's children are before it;
- `decl_of` covers every name (padded at freeze); a file may end in a name with no declaration;
- **the mask is exact or marked inexact.** Today `bvar(32)` has mask zero and stays zero under
  a binder, where it then reads slot 31. A node carries an *inexact* flag that every parent
  inherits; an inexact mask is never used to trim or compare environments, and the kernel walks
  the term or keeps the whole environment instead. Test: two environments that differ at slot 31
  only;
- the loose range saturates into an escape value and is never wrapped; an escaped range means
  "ask by walking".

**Layout.** The kernel reads terms through accessors only, so the layout can change under it.
16-byte terms are a separate experiment after K0 is timed: on this export four bytes a term
save 49.6 MiB, and a dense four-byte side index alone costs as much. It is kept only if peak
RSS and total check time both say so.

**Proof bodies stay in memory** for the first release. In 4.37 a theorem has a value that
`is_delta` and `unfold_definition_core` use (`declaration.h:447–449`, `type_checker.cpp:543–570`),
so a later constant can need a proof's body with no edge to it. And proofs share: of
`Lean.ndjson`'s 13,014,199 terms, 4,378,717 are reachable from a permanent root, 7,598,803 from
one theorem's value only, and 1,036,679 from two or more theorems' values. Those are counts of
nodes, not pages. Dropping is revisited with 4.38, where theorems are opaque, and needs mixed
pages, stable ids and reloading specified first; Rattle has no `mmap` or `madvise` yet
(`UPSTREAM.md`).

**Parallel placing** is an optimization of reading, measured after the serial kernel works.
Each thread gets a disjoint output range from prefix counts and checks every id it decodes
against its expected place before it writes; the same holds for list, text and cold-field
offsets. A thread reads only completed earlier windows and its own earlier nodes; deferred nodes
are finished in order after the join. Tests: duplicate ids across chunks, ids out of range,
references that become valid only at a chunk's end, and every field compared with serial placing
at several split points. The 45% of terms that are deferred says nothing yet about time saved.

## 5. What "the same as Lean" includes

### 5.1 Three relations, kept apart at every call site

| Relation | Lean | Orleans |
| --- | --- | --- |
| identity | `is_eqp`, pointer equality | object ids |
| structural equality | `==` (`expr_eq_fn.cpp:61–112` for terms) | a structural key, computed apart from identity |
| definitional equality | `is_def_eq` | the ported procedure |

**Identity changes verdicts.** `instantiate` on levels keeps a `max` or `imax` node when its
children come back pointer-identical and otherwise rebuilds it with `mk_max` or `mk_imax`, which
simplify (`level.cpp:268–275`). With `X.{a,b} : Sort (imax b (a+1))`, the constant `X.{a,b}` has
type `Sort (imax b (a+1))` when its second level is the very object that `X`'s type names, and
`Sort (max b (a+1))` when it is another object for `b`; 4.37's `normalize` tells those two
apart. All four cells of the review's table are regression tests.

The `Levels` built on 2026-12-25 interns levels by content and is **wrong on this**: it loses
the distinction in both directions, one of them a false acceptance. It is rebuilt before K0:

- a level is an object; the file's levels are the store's ids, and each level the kernel makes
  is a new object wherever Lean allocates, and an old one wherever Lean returns its argument;
- each object has a structural key (an id of its content) beside it, used for `==`, for hashing
  and for the normal-form memo; never for "did this child change";
- the same holds for what contains levels: a `Sort` or a constant made by the kernel holds level
  objects.

For terms, structural equality ignores binder names and binder info and compares metadata and
a `let`'s `nondep`; the original fields are kept for what inspects them.

### 5.2 The state of a `type_checker`, per version

There is no equivalence manager in 4.37 and none may be added: `is_def_eq` is incomplete, so
success on `(a,b)` and `(b,c)` doesn't give `(a,c)`, and closing successes transitively would
make verdicts depend on order (`type_checker.h:33–41`).

| State | Rule in v4.37.0 |
| --- | --- |
| Keys | structural equality of terms as in 5.1 |
| `m_infer_type[2]` | inference and checking are two tables (`type_checker.cpp:318–348`); a hit in the first never discharges the second |
| `m_whnf_core` | read in cheap mode too; **never written by a cheap call**; some full calls return before the insertion (lines 456–538) |
| `m_whnf` | apart from `m_whnf_core` |
| `m_success` | recorded at the `is_def_eq` wrapper; plain pairs |
| `m_failure` | only for the comparison of arguments of two applications of one definition (lines 1006–1018, 1216–1220) |
| `m_unfold` | as Lean fills it |
| Lifetime | one state per construction of a `type_checker` in Lean: a safe definition shares one for its type and its value; many questions inside an inductive block get fresh ones (`environment.cpp:185–190`, `inductive.cpp:202–222, 845`) |

The same table is written for 4.38 when that pair is qualified. "Each declaration from nothing"
in revision 1 was too coarse: the unit is each `type_checker` that Lean constructs.

## 6. K0, the literal kernel

K0 allocates and substitutes as Lean does: terms and levels are objects in a worker's arena on
top of the frozen store, `instantiate` and `abstract` build new terms, free variables come from a
counter that never repeats, and the tables of 5.2 are keyed by structural keys. It is written to
be obviously Lean's. Its modules, each after one file:

| Orleans (`kernel/src`) | Lean (`src/kernel`) |
| --- | --- |
| `level.rt` (to be rebuilt) | `level.cpp` |
| `term.rt` | `expr.cpp`, `expr_eq_fn.cpp`, `instantiate.cpp`, `abstract.cpp`, `replace_fn.cpp` |
| `env.rt` | `environment.cpp`, `declaration.cpp` |
| `infer.rt`, `whnf.rt`, `defeq.rt` | `type_checker.cpp` |
| `inductive.rt` | `inductive.cpp` |
| `quot.rt` | `quot.cpp` |
| `literal.rt` | `type_checker.cpp`'s `Nat` and `String` paths; big numbers need `rox:num-bigint`, blocked today (`UPSTREAM.md`) |
| `rules.rt` | every rule that differs between releases, chosen by the supported pair |

**Lean judges K0.** K0 is held against the oracle on every test; nothing else vouches for it.
Full literal coverage isn't promised until `num-bigint` and `num-traits` are in the den.

## 7. K1, experimental until it earns more

K1 is the closure kernel of revision 1: an expression is a term with an environment and levels,
denoting one Lean term; Lean's functions run over closures. It stays **experimental**, and no
verdict of a release build rests on it alone, until both of these hold:

- **Readback and state equivalence.** K1's term operations and key code are independent of
  K0's. Tests: readback under binders, lifted open substitutions, partial application, forced
  hash collisions, two closures of one term, distinct fresh variables of one type. K1 and K0 are
  compared query by query under a consistent renaming of fresh variables. A cache is debugged by
  replaying from the same prior state in isolation: recomputing in the live checker changes
  later hits, and a cheap reduction may rightly compute less than a cached full one.
- **The accepting path is covered.** Replaying rejections with K0 protects one direction only:
  if K1 accepts a bad declaration, K0 is never asked. So K1's acceptances need section 2's proof
  or comparison too. A proof of a fast path covers the immediate answer **and** what Lean would
  have put in its tables and which exceptions it would have raised: skipping proof irrelevance,
  say, skips an inference and comparisons that fill tables.

How K1 carries the identity of levels through lazy instantiation isn't designed (section 13).

**When K1 fails a check**, the whole check is replayed from fresh state by K0 with the same
verified dependencies, and only a confirmed failure is published. A provisional failure that
cancelled a later real one and then vanished would lose the real one. Differential tests fail on
any disagreement, in either direction. A release build finishes with K0 where it can decide and
passes a limit on as a decline. Test: a failure at job 5 that K0 reverses and a real one at 9.

Fast paths, in the order to try and each kept only with its proof and a measured gain, are those
of revision 1 less the equivalence manager: identity of closures and agreement on the variables
read (exact masks only), "surely no proof" from a constant's type, `casesOn` to its alternative,
a compiled evaluator for closed terms, derived rules. Never: reused variables, state across
`type_checker`s, failures remembered beyond `m_failure`, budgets and races, transitive closure
of equalities, an expected type pushed into a lambda.

**One departure was built in K0 on 2026-12-25 and taken out the same day** (`Checker::failed`:
every pair that `is_def_eq` found unequal, by the two terms themselves and `m_eager_reduce`,
for one `type_checker`). Review 2, section 4, refuted it with 22 of 45 exports that Lean 4.37
accepts and K0 then rejected. What the argument left out: Lean remembers a success for both
directions, and a comparison that fails can hold later in the same declaration, once another
comparison has taught the checker an equality that lets a cast compute. An inner pair just
learnt can change an outer one too, so no key of the two terms alone is enough. The cases are
`tests/review2` (`tools/cases.sh`). The gain it had bought, a theorem of Mathlib from 31.6 s
to 1.6 s and Mathlib's memory from 20 GB to 12 GB, is a measurement of the experiment and no
longer K0's. The list above stands as written.

The same review refuted K1's working rule, "any reduction that is a valid conversion may be
used to say equal". Lean does not reduce a proof that is a recursor's major premise to weak-head
form, and rejects a theorem that needs it (`proof.ndjson`); K1 did, and accepted. So K1 may say
equal only where Lean's own algorithm would, which is a stronger thing to show than soundness,
and K1 stays a tool for comparison: run whole declarations with each engine from fresh state,
and publish only K0's verdict.

## 8. Many cores

The serial replay of section 3 defines the result; the parallel checker must give the same.

- A job has its **replay position**, its **block** and its **source position**. One atomic
  counter hands jobs out in replay order once the environment a job needs is available.
- A job blocked by a failed dependency establishes no failure of its own.
- **The first error in file order is Orleans's convention for what it reports**, not the oracle's
  behaviour; it is published by `fetch_min` only after K0 confirmed it.
- Each worker owns what it writes; the store is the only shared state.
- Serial and parallel results are compared on: a dependency declared later, a cycle, a forged
  recursor, two independent errors; with 1, 8 and 16 workers and forced delays.

## 9. Tests

- **A pinned oracle runner** first: for each case the input's digest, Lean's revision, the
  format, `LEAN_NAT_MAX_SIZE`, the exit code and the stage that failed (parse, replay, kernel).
- Regression cases from the review: the four level cells; the declaration before its
  dependency, the missing and the self-typed one; partial against safe; `List.numIndices`; the
  redefined `Nat.add` in both variants; the unused `letE` name; slot 31.
- Both projects' 710 crafted files and the Arena's tests, each labelled by the pair it applies
  to. The Arena's `bad-prelude/` cases are labelled apart: there the Arena's expectation and the
  official checker differ, and Orleans declines.
- The mutator, on the reader and on the kernel.

## 10. Proofs

In AnTT, in this order: the store's invariants of section 4, so that indexing needs no check;
exclusive writes in parallel placing; the level functions; one structural key per term; then
each fast path as it is proposed, including its effect on the tables.

## 11. Measuring, targets and order

Same container, same input, slean built `--release` there. Every report gives wall time, CPU
time, peak RSS, the revisions and the coverage (declines by reason), as interleaved minima and
medians, with reading and validation included in end-to-end runs. **One thing varies per
measurement.**

Targets: beat slean first, on `Lean.ndjson` and `Mathlib.ndjson` at 4.37 with zero declines.
Gruszka is the next target under G1; running it with `SK_SESSION_DECLS=1` isolates one of its
costs and says nothing about whether its verdicts are Lean's.

Order:

1. The oracle runner and the regression cases. Rebuild `Levels` with identity. Reader: resolve
   every field, pad `decl_of`, the inexact flag, the supported-pair check.
2. Serial replay and K0 on self-contained examples, small inductive types early. Definitions
   checked against recursors taken from the file are for debugging only. `num-bigint` and
   `num-traits` into the den.
3. Serial K0 verdicts on both 4.37 exports and the crafted files that apply. Then, one at a
   time and each measured: layout, parallel placing, the scheduler with 1, 8 and 16 workers,
   and last K1.
4. Lean 4.38 with format 3.2 as a second pair: its replay, its state table, its rules, against
   its own exports and the Arena's cases; proof reclamation looked at again there. Fast paths
   after that, each with its proof and its gain.

Nothing of steps 2 to 4 starts before this revision is reviewed.

## 12. What changed from revision 1

| Review | Change |
| --- | --- |
| 1. Level identity | Levels and kernel-made terms are objects; identity, structure and definitional equality are three relations (5.1). The built `Levels` is wrong and is rebuilt. |
| 2. File to kernel | New section 3: `LeanChecker.lean`, `Replay.lean` and `FoldConsts.lean` are ported and tracked; the environment is what was replayed, not a prefix; regenerated inductive data. Scheduler by replay position (8). |
| 3. Prelude | No fallback to unfolding; a nonstandard prelude is declined by name (2). |
| 4. State | The equivalence manager is gone. The state table (5.2) and the lifetime per `type_checker`. K1 is experimental; failures are confirmed before they are published; the accepting path needs its own evidence (7). |
| 5. Store | Every field resolved; `decl_of` padded; inexact masks; saturating loose range; the discipline for parallel writes (4). |
| 6. Proofs | Proof bodies stay in memory for the first release (4). |
| Decisions | K0 first. 4.37.0 first with a pinned pair. Accessors now, 16-byte terms as an experiment. Declines as counted gaps, none on the benchmark exports. Beat slean first. |

## 13. Open questions, and what experiments said (2026-12-25)

`tools/oracle.sh` now asks Lean 4.37.0's `leanchecker` in the bench container; the first
review's cases are in `tests/oracle` and all reproduce (`expected.tsv`).

1. **Where else Lean observes identity. Answered by reading; one experiment.**
   Every `is_eqp` and `update_*` in `src/kernel` at v4.37.0 was listed. Three kinds:
   - *Changes a result:* `update_max` and `update_succ` in `level.cpp:261–275`, through
     `instantiate` on levels, since `mk_max` and `mk_imax` simplify. This is the review's case.
   - *Changes what work is done, not what is built:* the `update_*` of terms (`expr.cpp:262–312`,
     `replace_fn.cpp`) rebuild a node of the same content; `is_def_eq_core` asks whether
     `whnf_core` returned its argument by pointer (`type_checker.cpp:1168, 1194`) and otherwise
     tries `quick_is_def_eq` again or recurses. K0 models these by allocating as Lean does, a
     table hit returning the stored object.
   - *Only a shortcut:* `is_eqp` at the head of `==`, `is_lt`, `is_norm_lt`, and the caches of
     `expr_eq_fn.cpp` and `replace_fn.cpp` keyed by pointer.

   Two things the list turned up that the design didn't have:
   - **Two substitutions of levels exist.** The kernel's `instantiate_lparams` uses
     `level.cpp`'s `instantiate`; `Expr.instantiateLevelParams` (`replace_fn.cpp:92–182`) calls
     Lean's own `Level.instantiateParams` (`Lean/Level.lean:518–624`), whose `updateMax!`
     simplifies with different rules and even when nothing changed. Which callers in the kernel
     reach which has to be read off `instantiate.cpp` before `term.rt` is written.
     `Lean/Level.lean` is tracked now.
   - **A theorem's type and value are shared before the check** (`sharecommon_persistent_fn`,
     `environment.cpp:199–203`), which could merge two objects of one level. Asked of Lean with
     four cases (`level-sharing-{def,thm}-us{2,6}`): **a theorem gives the verdicts a definition
     gives**, so an identity by the file's ids holds in both. Why sharing doesn't merge them
     wasn't looked into.

2. **Identity under lazy instantiation.** Still open, and narrower: the only identity that
   reaches a result is "did `instantiate` on this level return its argument", which depends on
   the levels substituted, known when a closure is made. Not yet tried.

3. **Establishing the prelude.** Still open.

4. **One replay order. Answered by reading** `Replay.lean:74–197`. The order is a function of
   the file: `remaining` and each constant's used constants are `NameSet`s, walked in
   `Name.quickCmp` order (by hash first), and the hash map only feeds them. A constant's
   dependencies are replayed before it, so **which declarations are accepted doesn't depend on
   the order**, only which error comes first. Reproducing Lean's first error needs Lean's
   `Name.hash`. A literal is no exception, by argument and not by experiment: a checked `Nat`
   literal's type is the constant `Nat`, which has to be compared with a type that reaches that
   constant by naming it, through used constants that are all replayed first; `Nat.succ`,
   `Nat.zero` and the arithmetic are found by name only when the other side names them. Strings
   are the one case Lean handles by hand (`String.ofList` and `Char.ofNat` first,
   `Replay.lean:186–190`), and the port does the same.

5. **K0's cost. Measured.** Lean 4.37.0's own checker on `Lean.ndjson` in the bench container:
   **234 s of CPU on one thread, 1.5 GB**, reading included (one run). slean takes 68 s there
   and Gruszka 14 s. A K0 that allocates as Lean does is about 3.5 times slower than slean on
   one thread, so K0 is the judge and the fallback for a failing declaration, and can't be the
   kernel that is timed. The release question for K1 (section 7) is therefore the main one for
   the next review.

**LeanOx on the same cases** (`reviews/2026-12-25-leanox.md`): the build on this machine
differs from Lean 4.37 on eight of the nineteen: it accepts the four level cases Lean rejects
(levels by content), and refuses a forward reference, a partial definition, a file whose
`numIndices` is wrong and the redefined `Nat.add` that Lean accepts. Each is a choice this
design made the other way after the first review, and the cases now show what the choice costs.

Also found while doing this: Lean 4.37's reader takes a line with keys it doesn't know, and
Orleans declines it (as Lean 4.38's reader refuses it). That is a decline on a file the oracle
accepts; Lean never writes one.

## 14. From the review of the Arena's Rust leaders (2026-12-25)

`LEAN-KERNEL-ARENA-RUST-LEADERS.md` was written for BLean, the sibling in Blood; it reads the
twelve Rust entries at Arena revision `dd49b66` and takes a census of Init and Mathlib. What it
changes here, each with what was measured on our side:

1. **The Arena's contract is 502 scored cases on Lean 4.38, and two entries get all of them.**
   AITP and Kefir are right on 502 of 502; bee-lean leads on instructions (74 G on Mathlib, one
   thread, 10.9 GiB) and AITP on wall time and memory (8.5 s, 0.8 GiB). Being right on Lean
   4.37 alone can't be entered. *Change:* the pair (format 3.2, Lean 4.38) moves from "second
   pair, later" to the pair K0 is finished on, with 4.37 kept as the pair whose incomplete
   level comparison needs identity. The oracle runner gets a second Lean.
2. **Mathlib has 113,031,998 expression rows, and each word on a row is 431 MiB.** Our node of
   20 bytes is 2.1 GiB there, and the table of hashes K0 just got is 431 MiB more. *Change:*
   K0 gets its hashes only for the terms that a declaration reaches, and the node of 16 bytes
   is tried before anything else is added to a row.
3. **A mask of 32 variables is too narrow.** On `Lean.ndjson`, by `orleans stat` (new lines):
   of 13,014,199 rows, 756,444 (5.8%) have a loose bound over 32 and 242,807 (1.9%) over 64,
   the largest being 449, and **910,531 (7.0%) have a mask that isn't exact**. The review's
   census of Mathlib has 1.49% of rows over 64, holding 19% of the variable slots. *Change:*
   K1's "agreement on the variables read" can't lean on the 32-bit mask for one row in
   fourteen; the choice is a 64-bit mask beside the node, or a side table for wide rows as
   sokonanoda has, to be decided by counting slots copied and hashed when K1 runs.
4. **The export has no two rows of one content** (the review interned both files: no
   duplicate). So a global index over the store finds nothing in the file itself, and would
   cost 1 GiB on Mathlib; its only use is terms made while checking. *No change:* the store
   has no such index, and K0's terms aren't interned.
5. **Applications are short.** On `Lean.ndjson` 3,892,679 whole spines: 64.3% have at most
   four arguments and 97.3% at most eight (longest 321); Mathlib 57% and 94%. *Change:* every
   place that unpacks an application takes eight arguments in place and spills the rest to a
   reused vector, once for each side, never argument by argument.
6. **The order of conversion decides whole cases, in both directions.** `unfold-before-literal`
   costs bee-lean 16.7 G instructions and AITP 4.9 M; `args-before-unfold-tree` the other way
   round. The review's answer is a probe with a work limit that gives up and resumes the
   general comparison. This design forbade budgets after the first review, because a budget
   that decides a verdict depends on sharing. *Change, for K1 only:* a probe is allowed when
   its success alone proves the equality, when giving up leaves no entry in any table, and
   when the general comparison then runs as if the probe had not been tried; a limit never
   answers "not equal" and never declines. K0 keeps Lean's own order, `lazy_delta_reduction`.
7. **Scheduling.** nano-lean claims `max(1, remaining / (4 × workers))` declarations, so
   chunks shrink towards the end; LeanOx takes the 512 heaviest first. Both go into the
   scheduling experiment, with whole mutual blocks kept together and the first failure by
   replay position.
8. **What a job may see is an argument, not a habit.** Kefir's lookup of a constant takes the
   declaration limit, the safety mode and the universe scope; LeanOx's `latest` is the same
   idea as one integer. *Change:* K0's `Environment::get` takes the job's replay position, and
   there is no lookup without one.
9. **The prelude** (open question 3). Gruszka validates a native operation by checking its
   equations on fresh variables with the operation switched off; AITP samples three pairs,
   which proves nothing; LeanOx compares 941 pinned declarations. Lean itself checks nothing
   and computes. *Proposal:* K0 does what Lean does, since that is the contract, and reports
   apart, as a warning and not a verdict, when the file's primitives fail Gruszka's test.
10. **Three binder-reuse cases are mandatory** for every change to a table:
    `binder-local-reuse`, `-deferred`, `-value`. slean accepts a proof of `False` on the third.

Not taken: a pair compiler in assembly (bee-lean), a second evaluator for closed arithmetic
before the first is measured, rollback of regions before whole-declaration resets are shown to
cost memory.

## 15. K1 after Mathlib (2026-12-25): a proposal, not built

Section 7 keeps K1 experimental and last. This is what the first runs of Mathlib say about it,
and the plan they suggest. Nothing here is built; it waits for the review.

**Measured** (bench container, 16 threads, a VM other work was using; GOALS.md has the runs):

| Mathlib 4.37, 759,038 declarations | wall | processor | memory |
|---|---|---|---|
| Orleans K0 | 3:59 | 2,000 s | 12.9 GB |
| Gruszka | 0:30 to 0:35 | 191 to 222 s | 3.3 GB |
| Gruszka, a session ended at every declaration | 0:37 | 211 s | 3.4 GB |

- K0 is where slean is and ahead of Lean (one theorem with what it needs: Lean 64 s, K0 41 s
  before failures were remembered, slean 25 s), and seven to nine times behind Gruszka.
- **Gruszka's state across declarations is worth a tenth**, not the gap: with a session ended
  at every declaration it loses 10%. The unsound history of that state (variables reused
  across declarations) need not be followed to get the speed.
- The gap is in single declarations: `CategoryTheory.instIsIsoIndCoimageImageComparison` takes
  K0 18 s (86 M terms made), slean 19 s and Gruszka 0.34 s. Remembering failures, a fast "equal"
  for two terms of one content, and made terms kept once by content were each tried on it in
  K0: no gain, and the last made it 2.5 times slower with 2.5 times fewer terms. K0 substitutes
  and then compares what it substituted; the work is the substitution.
- So the speed is in section 7's K1 and nowhere else that was found: closures instead of
  substitution, arguments evaluated when asked for and once, values made once so that equal
  is the same.

**Proposed shape**, each point a question for the review:

1. **Under 4.38's rules only, at first.** Section 7 left open how the identity of levels goes
   through lazy instantiation. Under Lean 4.38 levels are compared completely, so a closure can
   carry its level substitution by content and nothing reads which object a level is. A file
   of format 3.1 stays with K0. The Arena runs 4.38.
2. **Values**: weak-head forms over the store's terms, which are never copied: a closure
   (a term, an environment, levels), a delayed argument with its result kept, a neutral (a
   variable or constant with its spine), a sort, a literal. Made once by content, in one
   thread's arena, for one declaration; nothing outlives the declaration (10% is not worth the
   proof it would need).
3. **Lean's functions over values**: `infer`, `whnf_core`, `whnf`, `is_def_eq` and lazy delta
   in Lean's order with Lean's tables, keyed by value. Where laziness skips a step Lean takes,
   the step is one that could only raise or fill a table (section 7); under 4.38's rules a
   table can't change an answer (the argument for `Checker::failed` above), so what is left to
   cover is exceptions: K1 must raise wherever Lean raises on a term it didn't evaluate. That
   list is the proof obligation and has to be written before the code.
4. **K1 accepts or hands over.** A declaration K1 accepts is accepted. Anything else (a
   failure, a limit, a case K1 doesn't do: inductive blocks, the quotient, literals of bytes)
   is checked again by K0 from fresh state, and K0's answer is the verdict. So K1 only has to
   be sound and to accept what is common, and a wrong rejection by K1 costs time, not a
   verdict.
5. **Evidence that K1's acceptances are Lean's**: every file of the Arena, the oracle and the
   710, and all of Init, Std, Lean and Mathlib, checked by both kernels with every
   declaration's answer compared (K1 accepts implies K0 accepts); the mutator on K1's inputs;
   then the proofs of section 10 for the value table and the evaluator.
6. **Order**: the value arena and evaluator with readback, tested against K0's `instantiate`
   and `whnf` term by term; `is_def_eq` on values; inference in `infer_only` mode, then
   checking; theorems first (most of Mathlib's time), definitions after.

**Target**: Gruszka's 211 s on this file with per-declaration state, then its wall time by
the scheduler.

**What K0 still owes meanwhile**: memory (12.9 GB to Gruszka's 3.3 GB: proofs dropped when
checked, section 14), and 20 s of processor time before the first declaration (hashing and
scanning the store on every thread).

**Settled by experiment since (2026-12-25).** A reduction machine inside K0's `whnf_core`,
which read a function's body in an environment of unsubstituted arguments and built the term
at the end, gave terms of one content with substitution on every call of Init, and was slower
(51 s to 40 s, more terms made). Reading values back into terms gives the gain away. So K1
isn't a reducer under K0's checker: comparison and inference work on values, and a term is
made from a value only for a message. Point 6's order changes with it:

1. `value.rt` as it is (closures, delayed arguments, heads with spines, made once), plus free
   variables that carry their type as a value, and constants made once by content.
2. `whnf_core` and `whnf` over values, each value's result kept with the value: projections,
   recursors (rule K, structure eta, literals), the quotient, `Nat` operations, unfolding by
   K0's instantiated body read in the empty environment (lazy level substitution later).
3. `infer` as Gruszka and LeanOx have it: `infer(term, env, check)` gives a value; a bound
   variable's type is the type of its environment's value; a lambda's type is a closure marked
   as "the type of".
4. `is_def_eq` over values in Lean's order: identity first (the gain), then Lean's steps.
5. One declaration at a time through K1 with K0 as the judge of everything K1 doesn't accept,
   and every answer of both compared on all the files before K1's is used.

From Gruszka's and LeanOx's notes, to measure before adopting and not before: a call that
walks a function's lambdas as (term, environment) pairs and makes a value only for the
result; a `casesOn` that reduces only its major premise and the chosen alternative; one cache
entry holding a term's inference with the environment it was made in. Not to adopt without a
proof: a binder taking the first variable of its type not in scope, a budget on comparing
arguments, proofs not compared.

**Why the first inference over values was slow, read from Gruszka (2026-12-25,
`reviews/2026-12-25-gruszka-inference.md`).** Gruszka has the representation that K1 tried and
found slow, a lambda's type as a closure that infers the body at each argument. It pays for it
with three things K1 lacked: a mode that infers without checking, used for every inference
after the first; inference remembered by the term and the part of the environment it reads;
and a lambda that is an argument checked against the type expected of it, so that its own
type is never made. Step 3 above is built with these from the start. What Gruszka does that
Lean doesn't (a proof that is a major premise reduced, proofs compared before reduction,
variables reused, budgets) stays out.

## 16. K1 as the first kernel (2026-12-26): a proposal, not built

**Status, 2026-12-26, afternoon.** Not built as written. The experiments after review 3 led to
another kernel, K2 (`kernel/src/k2.rt`, `heap.rt`), which checks values and not terms with
environments. It has the place that this section proposes for K1, for files of Lean 4.38: its
acceptance is the verdict, by the user's decision of that afternoon, which goes against review 3's
"keep K0 responsible for verdicts". K0 decides what K2 gives up on, and alone rejects. K1 stayed an
experiment until 2026-12-27, when it was taken out. What 16.6 asks for, applied to K2:

- Point 12, done: both kernels on every declaration of the 506 tests, the 97 cases (99 now), the
  oracle, the crafted files (also as format 3.2, without which K2 saw few of them), `init`, `std`,
  `Lean438` and `mathlib`. K0 agrees with each acceptance. Not done: every one of them with 1, 8
  and 16 threads, and with sessions ended at every declaration and never.
- Found by Astra on files made for it: K2 accepts some true equalities that Lean 4.38 and K0 refuse,
  because Lean computes a number past one of its limits where K2 compares the arguments first.
  `2 ^ 33554432 = 2 ^ (33554431 + 1)` is one. Where a power's exponent is past 32 bits, K0 accepts
  one such case too (`NAT_WAITS`). No false statement is accepted. To follow Lean's order exactly
  costs `mathlib` 275 more declarations for K0, and isn't planned.
- Point 13, done in part: small files for cycles, undeclared parameters and parameters in another
  order (`tests/review2`, `*_session_*`), and the mutator on files that one session checks whole.
  Not done: a session ended in the middle of a mutual block.
- Point 14, not done: neither of section 7's two conditions is met. The rules of `k2.rt` were read
  against Lean's once by their author, and nothing of K2 is proved.

Sections 7 and 15 stand. K1 was built as section 15 has it, under 4.38's rules only, and it was
an experiment when this was written: the Arena's entry was K0. This section says what K1 measured, why it
isn't yet the faster kernel, and what is proposed. Each numbered point is a question for the
review; two of them ask to lift a "never" of section 7 and say so.

### 16.1 Measured

Same container, the Arena's `mathlib` test (Lean 4.38.0-rc1, 820,355 declarations), 16 threads
unless said; a VM that other sessions use, so pairs were run back to back. GOALS.md has the runs.

| | wall | processor | memory |
|---|---|---|---|
| Orleans K0 (the entry) | 88 s | 1,133 s | 12.3 GB |
| K0 to 2^20 terms, then K1, then K0 (`ORLEANS_K1=3`) | 87 s | 1,115 s | 8.9 GB |
| K1 first, 20 thousand steps, then K0 (2026-12-26 morning) | 116 s | 1,506 s | |
| K1 first, 4 M steps, then K0 | 238 s | 3,418 s | 11.5 GB |
| slean, branch `wip/lean-4.38.0-rc2`, 8 threads | 28.5 s | 202 s | 3.7 GB |
| Gruszka | 14.8 s | 157 s | 3.5 GB |

`init` (67,867 values), 8 threads: K0 27.5 s of processor time, K1 first 31.8 s, slean 9.4 s.

What these say:

- **Where K1 is good.** K0's 14 slowest declarations of Mathlib: K1 settles 12 in 13 to 964 ms
  each where K0 takes 2 to 22 s. Substitution is K0's cost there, as section 15 found.
- **Where it isn't.** With 20 thousand steps K1 accepts 781,712 values in 529 s. With 4 M steps
  it accepts 11,220 more and spends 1,363 s more on them, and 1,154 s on 353 that it gives up;
  K0 does all of those in under 500 s. On declarations of the middle size K1 is slower than K0.
- **The ordinary declaration.** On `init` K1 is level with K0, which is three times slean. A
  profile of K1 first there: a third of the time makes values (`env`, `trim`, `val`, `eval`,
  `arg`, `spine`), and a quarter is K0's term code (`walk`, `look`, `make`, `hash_of`,
  `equal_at`): the declaration's type checked by K0 before K1 starts, and each unfolded body
  instantiated at its levels as a term, again in every declaration.
- **Sharing has to be exact.** Past 2^18 values of a kind K1 used a table that forgets; one
  proof then made 10.8 M values where 2.2 M exist, because every memo by value missed. Exact
  to 4 M now. A design that bounds memory by forgetting shared values is wrong; it has to end
  a session.
- **State across declarations is not the whole gap.** Section 15 measured Gruszka with a
  session ended at every declaration: 10% slower. LeanOx found 65,536 values a session the
  best of the sizes it tried. So 16.4 below is proposed as one step, and not the first.

### 16.2 The proposal in one paragraph

K1 checks a whole declaration by itself: type and value, with nothing of K0's run first. It
accepts or hands over, as section 15 point 4 has it, and K0 from fresh state is the verdict on
everything K1 doesn't accept. K1 gets the three things that the evaluating kernels have and it
lacks (16.3), then its values and what is known of them live across declarations in a
thread's session (16.4), then the threads take runs of neighbouring declarations (16.5). The
entry becomes "K1 first" only by the user's decision after 16.6's evidence. Files of Lean 4.37
stay with K0.

### 16.3 K1's own cost, before any state is shared

1. **The type too.** Today K0 checks the declaration's type (`check_constant_val`) and K1 the
   value. Proposed: K1 infers the type's sort and checks the value against the type's value.
   What K0's pass also checks and K1 must: that the universe parameters are distinct, that the
   type has no free variable and names only declared parameters and constants, and for a
   theorem that the type is a proposition. Any of these failing is a handover, not a
   rejection.
2. **A body at its levels is a value, not a term.** `unfold_definition_core` makes the body
   with the levels put in, as a term, for each use in each declaration. Proposed: a closure
   carries a level substitution (the question section 7 left open; under 4.38 levels are
   compared completely, so only their content is read), and the body is the store's term read
   under it. The key of a value gains the substitution's id, made once by content.
3. **A lambda against the type expected of it.** Section 7 lists "an expected type pushed
   into a lambda" under never. **This asks to lift it for K1 under 4.38.** Lean infers the
   lambda's type and then compares it with the expected one. K1 would check the lambda's
   domain against the expected domain and its body against the expected codomain at one new
   variable, and never make the lambda's own type. The claim to review: where Lean's two steps
   succeed, this succeeds with the same conversions (the comparison of two function types is
   the comparison of domains, then codomains at a new variable); where it fails or the
   expected type isn't a function type as it stands after `whnf`, K1 hands over. Section 15
   notes that Gruszka pays for lambdas' types this way.
4. **Inference without checking after the first time.** Kept by value and by term with the
   part of the environment it reads (the masks that `trim` uses), so that a second inference
   of the same thing in the same session is a lookup and an `infer_only` one never checks.

Gate: after 1 to 4, K1 first on `init` and `mathlib` against K0, and against the table above.
If K1 with a session ended at every declaration isn't well ahead of K0 on the ordinary
declaration, 16.4 won't make it so and the cause is looked for first.

### 16.4 Sessions: what outlives a declaration

A **session** belongs to one thread and holds: the values (closures, neutrals, arguments,
environments, spines, made once by content), the terms and levels that K1 itself made, and
for each value what K1 knows of it. It ends at a declaration's end once it holds more than N
values (N by experiment from 2^16 to 2^18), and everything in it is dropped together: nothing
is forgotten one entry at a time.

5. **What is kept**, and why it stays true in a later declaration:

   | kept | true later because |
   |---|---|
   | a value's `whnf_core`, `whnf`, what it unfolded to, the value of a body or of a recursor's rule at its levels | they are functions of the value and of the declarations it names, which never change |
   | pairs found equal | the same, under 4.38's rules where no table changes an answer (section 7) |
   | pairs found unequal | the same argument; **asked of the review**, since section 7 says never beyond `m_failure`, and review 2 refuted the like for 4.37 |
   | a value's type, inferred without checking | a function of the value |
   | "checked": this term in this environment was checked and has this type | only with the two conditions of point 6 |

6. **Two conditions under which a kept fact may be used.**
   - *Constants.* A value may name a constant that is later in the file than the declaration
     now being checked: a thread doesn't take declarations strictly in order, and a mutual
     block or a forged file can point forward. Lean rejects such a declaration; a kept
     "checked" would accept it. The session keeps the latest position of any constant it has
     looked up. A declaration at or before that position starts a new session. In replay order
     a thread's declarations ascend, so this ends a session only in the odd case.
   - *Universe parameters.* "Checked" includes that every parameter named is one of the
     declaration's. A kept "checked" is stamped with the declaration's parameter list, made
     once by content, and is used only under the same list, or under any list if the term
     names no parameter. The other facts don't depend on which parameters are declared.
7. **Free variables.** K1's variable is its depth and its type's value, so two binders at one
   depth with one type are one variable, already within a declaration. Section 7 says never
   to reuse variables. **Asked of the review**: the claim that a fact about values holds for
   any variables of those depths and types, because Lean's conversion reads nothing of a
   variable but its type, lets are evaluated away, and a type that depends on earlier
   variables has them in its value. If the claim fails within a declaration it fails today
   and K1 is wrong already; sessions add no new kind of reuse, only more of it.
8. **Limits and determinism.** With kept facts, whether K1 runs out of steps on a declaration
   depends on what the session held, so which kernel answers can differ from run to run. The
   verdict can't, if K1 accepts only what K0 accepts: that is the same obligation as before,
   and 16.6 is its evidence. A declaration's limit stays in steps and in values made by it,
   and a session over its size ends at the next boundary whatever happened.
9. **K0's arena is apart.** Today K1's values point into the made terms that `begin` clears
   for each declaration. A session's terms and levels get their own arena with the session's
   life; a handover to K0 uses K0's, and nothing of K0's is read by K1 afterwards.

### 16.5 Threads

10. Each thread has one session; the store stays the only shared state (section 8). One
    declaration to a claim, as now, leaves neighbours on different threads and their shared
    values in different sessions. Proposed: a thread claims a run of k neighbouring
    declarations and others steal single declarations from the far end of a run that is
    still long; k by experiment. The four long proofs of `reachability` that sit together are
    the test that stealing works. slean orders by namespace for the same reason; file order
    is tried first because a module's declarations are already together.
11. The reader: 11 s of `mathlib`'s 88 s, 6 s of it one thread resolving names. Independent
    of the kernel and can be built without this review.

### 16.6 Evidence before K1's answer is taken

12. Sessions on, both kernels on every declaration (`ORLEANS_K1=2`), no declaration that K1
    accepts and K0 doesn't: the Arena's 506 tests, the 97 cases of review 2, the oracle, the
    710 crafted files, `init`, `std`, `Lean438`, `mathlib`, and the other large tests; each
    with 1, 8 and 16 threads, and with N so small that a session ends at every declaration
    and so large that none ends.
13. Tests made for sessions: a declaration that names a later constant after an earlier one
    of the same thread used it; two declarations with the same term under different
    parameter lists, one of which doesn't declare the parameter; the same proof under a
    forged recursor in a second file read in the same process; a session ended in the middle
    of a mutual block; the mutator on a declaration whose neighbours filled the session.
14. Section 7's two conditions still hold for a release verdict resting on K1 alone. What
    this section adds to them is the list in point 5 with its reasons, to be proved or
    refuted line by line.

### 16.7 Order and targets

a. 16.3 points 1 to 4, each measured alone on `init` and `mathlib` with K1 first. Target:
   K1 with a session ended at every declaration at half of K0's processor time on `init`.
b. Point 9, then point 5's first three rows, then "checked" with point 6. Target: slean's
   4.38 branch on `init`, `std` and `Lean438` in processor time.
c. Points 10 and 11. Target: its wall time on `mathlib` at 8 threads.
d. Point 12 and 13 throughout, not at the end: every step is run in mode 2 on all the files
   before it is kept.

Not proposed: a budget on comparing arguments, proofs left uncompared, a proof reduced as a
major premise. Profile-guided builds and huge pages stood here too, as things that Rattle can't do.
Both were wrong, and Orleans has both since: `tools/profile.sh`, and `Pages` in `term/src/pages.rt`.

## 17. K2 as built (2026-12-27), for review

K2 (`kernel/src/k2.rt`, `heap.rt`, `eight.rt`, `kept.rt`) grew out of experiments between two reviews,
and no section above describes it. This one does, and says for each shortcut why Lean's answer would be
the same. **Every numbered claim is a question for the review.**

### 17.1 Its place

K2 sees each definition, theorem and opaque constant before K0 does. It says
"accepted" or nothing. What it accepts is accepted, by the user's decision of 2026-12-26; what it leaves
goes to K0, from fresh state, and only K0 rejects. Inductive blocks, the quotient and axioms are K0's
alone; section 21 proposes to ask K2 for the types in blocks. Section 19 says what is different for a file of Lean 4.37. On the Arena's `mathlib` it takes 812,253 of 812,805 definitions
and theorems. Of the others 550 stand before the constants that literals are made of, and K2 checks nothing
there; two spend its budget, and K0 needs a millisecond for each. K2 has 80 s of processor time for its share, and
K0 alone would need 905 s for the same.

So a fault of K2 can be of one kind only: it accepts what Lean refuses.

### 17.2 Values

A **value** is a term's meaning with every variable and level parameter filled in, up to nothing but β
where a function meets its arguments. It is found by its content, so equal content is one number, and a
memo of a value is a field of its record: its type (`ty`), its weak-head form without unfolding (`core`),
its one-step unfolding (`unfold`), and bits: checked (`OK`), known to be a proof or data.

| Value | Content |
| --- | --- |
| application | a head that is no application, and a run of values |
| function, function type, `let` | the first copy of the term, the levels, and the values of just the variables that the term reads; if nobody knows which these are, the term itself and all that it may read |
| the type of a function | the function: its domain, and the type of its body, are asked for when needed |
| variable | its type and a number |
| constant | its declaration and its levels |
| sort, literal, projection | what they are made of |

1. **Variables.** A variable is its type `T` and the lesser of two numbers: one more than any variable's in
   the values that its binder is opened in, and how many scopes of the type `T` are open (`Heap::fresh`).
   Both are above the number of every variable of that type in those values, so the new one is none of them,
   and two binders opened at different places often share a variable, and with it all that is known of the body. *Claim:* whatever is kept with a value (its type, its reducts, its bits) names only
   variables of the value's *support*: those in the value, those in their types, and so on. So a function keeps the type that it was wanted to have only if that has no variables. Up to `9c51276` it always did, and Astra's review
   showed a function without variables whose type named one of a closed scope. No wrong acceptance came of it. The test `a_type_that_is_kept_names_no_variable_that_is_gone` compares the highest numbers
   only: it can show a fault, and not that there is none. An equality is kept with two values, and may join one without variables
   to one that has a variable of a closed scope: 17.4 says what that rests on.
2. **Levels.** Each universe has one number, by its canonical form (`Levels::canonical`), and the
   parameters of the declaration at hand are the session's own, by their place. *Claim:* by 4.38's rules
   two levels are equal just if their canonical forms are; where the form costs too much a level stands for itself,
   and is found equal to less.
3. **Constants.** A constant becomes a value only if `Env` has it before the declaration at hand, and
   with as many levels as it has parameters. What is kept is good for another declaration if whatever is reachable from
   that one's terms is before it too: `Plan::is_sound` asks that of the names in its terms, and what a
   name stands for was asked the same.

### 17.3 Evaluation

`eval` puts values in the places of variables and gives the number of the result. It never reduces, but
for β where a function that was just put in meets its arguments. A term that is still to be checked is
evaluated **as it stands**, without that β, so that the check sees each application that Lean sees
(`AS_IS`, a bit of the keys below).

What a closed term, a head, or an application evaluated to is kept by the term's first copy, its levels
and the values of the variables it reads, in small tables that forget (4, 8 or 12 variables).
*Claim 4:* such a key determines the value, whatever the frame and the declaration.

So whoever looks at a function finds its values by the variables that the *first copy* reads. That is right only if it is known of a term and of its first copy which variables they read, and the reader has to see to it: a term of which nobody knows that is
a copy of none, and none is one of it. Nobody knows it of a term that reads a variable past `Set::MOST`, nor of one that reads a variable past the mask when no number is left for its set: a file of 65,536 rows or more has numbers for a quarter of them (`deep.rt`).
Until 28 December 2026 the reader looked for copies of the latter too, and K2 accepted `False` for it (`a_term_whose_variables_nobody_knows_is_no_copy`).

### 17.4 The claim that the shortcuts rest on

Section 5.2 forbids an equivalence manager for Lean 4.37, and section 7 lists more that K1 may never do,
because 4.37's `is_def_eq` isn't transitive. `tests/oracle/chains.py` shows it with 20 files about one
proposition whose recursor computes at a proof written as a constructor's application and at no other:
4.37 accepts `A = B` and `B = C` and refuses `A = C`. It isn't symmetric either: a variable under a binder gets the
type of the right side, so in two of the files 4.37 finds that `X` is `Y` and not that `Y` is `X`.

Lean 4.38 has taken away what made that possible:

- a proposition eliminates into data only if it is empty, has eta or has rule K
  (`inductive.cpp`, `check_large_elim`): its recursor computes at every proof, or at none;
- `Quot` of a proposition is data (`Sort (max 1 u)`), so `Quot.mk a` isn't equal to any other of its type;
- levels are compared completely.

*Claim 5:* by 4.38's rules no reduction tells two equal values apart. So what is equal through a third value
is equal, a value may stand for an equal one anywhere, and Lean, which in the end unfolds and compares everything,
finds what K2 finds by a shorter way, unless it meets one of its limits (17.8). This is about files whose `Nat.add`, `String` and the like are Lean's own, as `--lean=format` makes
sure: with others, a literal's arithmetic and the definition's own steps could give two answers.

*What K2 finds equal doesn't add up to more any more.* Up to `a22effb` it joined values that it found equal into classes, and took the wanted type that a function had been checked against for the function's own. By the
claim both are right but for numbers past Lean's limit, and there they accepted true equations that Lean refuses, depending on what the session had seen (17.8). Now it remembers pairs only, and a function's kept
type only to recognize that very type again (`proof_class` reads it too, and only whether it is a proposition). In turn with the build before, seven runs of Mathlib from memory each, it took 64.5 s of processor time against 69.0 (the best four of each). The host was busy with other
things, so that says only that the difference doesn't show in the time. Counted, the pairs take 0.7% more instructions on Mathlib (166.4 to 167.6 G on two threads), and all that was repaired
after `a22effb`, here and in 17.8, takes 1.5% (168.9 G).

A pair has a left and a right, since the comparison has them: the variable of two binders gets the left one's type here, and the right one's in Lean. Lean's own sets of pairs don't tell the sides apart, but they end with the
declaration, and K2's last for a session. For the same reason a second try (17.7) has a session to itself, and so has a declaration in which `eagerReduce` meets a variable: there numbers are computed in terms with variables too, so more is equal and
reduces further than others find, and Lean may meet a number on the way that they never met. Nor does anything count under it that was found equal without it, so whoever compares two function types under it comes to the variables
again. What a closed value keeps doesn't say that there was a variable, and the one rule that compares anything for it is K. So `K2::by_rule_k` remembers that a closed value was reduced by this rule after a comparison with a variable or by a kept
pair, and from then on a declaration with `eagerReduce` leaves the session. None of the 6,288 declarations of Mathlib that use it has a variable there, and 12 come after such a comparison. (A session for each of them would cost 13 G instructions.)
That leaves one way: where the rule was used under a binder, to find whether a closed value is a proof, what its type is, or whether a type has one value only, nothing remembers it (`left/bad_by_rule_k*`, 17.8). To remember every comparison with a variable closes it, but then 508 declarations of Mathlib need
a session to themselves, and that takes 2.5 G instructions more, 1.5%. Two cheaper forms of it weren't: to let others follow in the new session where nothing speaks against it (0.1 G less), and a second K2 for these declarations, so that the first
keeps its session (0.4 G more, since the mark stays there too, and more declarations have to go aside). What is wanted is a mark at the value, an open one's too, which whoever reads it hands on.

A third value is still there in the rules themselves, as the last four rows of the table below show: whatever stands for a variable brings its own type along, and not the one that the binder names.

The third value may have a variable of a scope that has ended. Take the whole chain in one scope with all the variables of its values: an equation stays one when there are more variables.
There the two ends are equal, and if neither has the variable, comparing them as Lean does never needs it, for no step brings in a variable from outside a value's support. The last step is claim 5
again, and not a matter of course: if Lean had eta for an empty type, a variable of that type would make any two terms equal.

What K2 does by this claim, and what it would have to give up without it:

| Shortcut | Without the claim |
| --- | --- |
| the arguments of two applications of an abbreviation are compared before it is unfolded, if either has variables | only for a definition of a regular height, as Lean does |
| two functions of one term are equal if what they hold is | down the binders |
| a function is checked against the wanted type down the binders of both | the function's own type is made and compared |
| a variable has the type that the function gives it, and not the wanted one; of two binders the left one's, and in eta the function's | the wanted one while the two types are compared, and so the right one's |
| the result of a function that is written out, at an argument, has the type that follows from the argument's own | the one that follows from the type that the function names |
| so has the body of a `let`, from the value's own type | the one that the `let` names |
| two proofs that are arguments of one head, or fields of a structure, aren't compared, nor are their types (17.7, 8) | their types are |

All 20 files hold by Lean 4.37 already for a proposition with eta and for one with rule K, and by 4.38 as well.

### 17.5 Checking

`check` finds a value's type and sets `OK` once every part is checked as Lean's `infer_type_core` does.
`check_against` checks a value to have a type: a function goes down its binders and the wanted type's
together (section 16.3, point 3). Each of its domains is checked to be a type: `OK` alone says that a value is well typed, and not that it is one.

6. **Arguments.** Each argument is checked by itself first; then `fitting` walks the function's type and
   needs one comparison of numbers for an argument whose type is the wanted one, found without making the
   wanted type where the argument's type has the same content.
7. **What stays checked.** `OK` lasts for the session. It holds for another declaration because level
   parameters are by place (2), an undeclared parameter never gets into a value, and constants are
   as in 3.

### 17.6 Reduction

`core` is `whnf_core`, `whnf` adds unfolding, `unfold` is one step of it. The rules are Lean 4.38's:

- a recursor of a type without large elimination has no rules; with rule K the major premise becomes the constructor if their types
  are equal; a premise that is a proof isn't reduced, and with eta it is the constructor at its projections;
- `Quot.lift` and `Quot.ind` at `Quot.mk`, whose premise is reduced first;
- the operations on literals, on closed values, or under `eagerReduce` on any; `whnf` alone also computes an open one whose
  arguments reduce to literals;
- a projection function's application goes straight to the field, and a field of a definition whose body is a
  constructor's application is evaluated without the others. Both are what the steps one by one give.

### 17.7 Comparison

In order: one number, or a pair already known; two binders, down both; two sorts or literals;
two proofs, by their types; a closed value against `Bool.true`, by `whnf`; then `core` of both, eta for
functions, the arguments if the heads are one, and unfolding by Lean's hints, both sides if those say nothing. In the end
numbers against `Nat.succ`, eta for structures, and types with one value.

8. **Proofs.** Whether a value is a proof is read off its head's declared type (`info`), else inferred. Arguments that the
   head's type says are proofs aren't compared (`proofs_of`). *Claim:* they have equal types, since the
   arguments before them are equal, and the two applications have types.
9. **A second try.** A declaration that spends its budget is tried once more, with comparisons that unfold
   from below within 256 steps before they go Lean's way (`short_way`). And where one definition is at the heads of both, its arguments
   get a 256th of the steps that are left, but at least 256, and then both are unfolded: a definition may do nothing with them, as at the end of the chain of 128 in the Arena's
   `perf/discarded-argument-chain`, which Lean itself doesn't finish. *Claim:* what the first try may find, the second may find too, since
   whatever either accepts is measured afterwards (17.8). That the arguments' comparison was cut off says nothing, and equal arguments give equal
   results, so what is unfolded says it.

### 17.8 Limits, and what may differ between two runs

A declaration has 500,000 steps, 32 evaluated arguments for each, 6 million values, and a depth of 20,000. Whether K2 stays within
them may depend on what the session holds, so on the threads. The answer doesn't, as long as K0 accepts whatever K2 does.

It doesn't always. Lean refuses a declaration for which it has to compute a number of more than 128 MiB, or a power or shift by
more than 32 bits say, and it stops where its own stack ends. A true equation can so be refused: `2 ^ 33554432 = 2 ^ (33554431 + 1)`, which
K2 used to find by the arguments, while Lean computes both sides first. So both kernels compute closed arithmetic before they compare its arguments:
a power, a shift or a product whatever it takes, and any other operation within a few steps (256 in K2, 512 in K0). Where these run out, its arguments
are slow to compute and are compared first, which Lean doesn't do; but K0 goes on as Lean does if they ran out inside a power, a product or a shift.
That comparison may meet a number too large for Lean, in an argument that Lean never computes. In K0 this counts for nothing, and Lean's way comes next (`Checker::guess_by_args`).
An abbreviation at the heads of two closed values is unfolded in both before their arguments
are looked at, as in Lean. One of them waits: a projection function whose last argument is the structure (`s.x`, not `x + y`, which is a field of an instance at
two arguments more). Lean compares two of these by their structures as they are, K2's unfolding would reduce the whole structure, and the Arena has a
test (`perf/proj-cheap-struct`) where that is all the budget. K2 gives a declaration up if a number is over the limit, without a second try, and K0 refuses it.

That alone isn't enough. A review found eleven forms of true equations that K2 accepts without a look at the number: two terms with one value, two names
that unfold to one, proofs, which nobody compares, terms of a type with one value, and more. So K2 keeps a list of every power, product and
shift without variables that it makes (`Heap::grown`), and before it accepts a declaration it computes those (`K2::measure`). If one is larger than a fourth of Lean's limit,
or takes more steps than are left, the declaration is K0's. *Claim:* a sum gets past the limit only from numbers near it. On Mathlib that costs nothing that
can be measured, and K2 leaves as many declarations to K0 as before, 552.

lojok's 52 files about these limits get Lean's verdicts (`tools/lojok.sh`), and so do the ten `bad_…_too_large` in `cli/src/cases`. `6957560`, which was
in the Arena for eight hours, accepts all ten. Known to be left, all of them true equations that Lean refuses for a number's size:

- two abbreviations with a variable in them, of which Lean unfolds both before it looks at their arguments, and then has a power without variables; K2 compares the arguments;
- an abbreviation that unfolds to a function or a function type with the power inside it, as `g n := fun _ => 2 ^ n`: K2 compares what the two functions hold, two equal
  numbers, and never makes the power (found in Astra's review);
- two applications of something that can't be unfolded, as arguments of a definition: Lean compares their arguments from the first on and meets a power, K2 from the last on, finds that these differ, and unfolds the definition, which has no
  use for them (`left/bad_by_order`);
- an argument that is a variable of a `let` whose value begins with `eagerReduce`: K2 has the value, and compares as `eagerReduce` says, and Lean looks at the argument as it is written (`left/bad_by_let_eagerly`);
- a declaration that K2 accepts only in its second try, where Lean's order would have come to a number after more steps than the first try has;
- `[slow, 1].sum = slow + 1` with `slow` a sum of 2^64 + 19 steps;
- `big + 1 = big + (0 + 1)`, where `big` comes to `2 ^ (2 ^ 40)` by a recursion of more than 512 steps: K0 stops on the way, doesn't know that there is a power at its end, and
  compares the arguments;
- five by a third type, from the last four rows of the table in 17.4 (`cli/src/cases/left/`, found in the second Claude's review). With four propositions of which each is the next without the power, but `X` is `Z` and `Y` is `W` by the power alone, and
  `x : X`: `(fun y : Y => y) x` and `let y : Y := x; y` are taken for proofs of `W`; `∀ x : X, R x` for `∀ y : Y, R w`, as a type and as that of a function; and `S x` for `S z`, where `S` asks for a proof of `Y`.

Since K2 is asked about the types within inductive blocks as well (21), it accepts these equations there too, where K0 alone looked before and refused them as Lean does (`left/bad_by_order_in_a_block`, found by a third Claude in its review; it made 46 such files, and 13 are accepted).

One form more is closed since: `g A = h B`, with `g n` and `h n` both `fun _ => 2 ^ n` and `A` and `B` both 2 ^ 40, after `g A = g B` and `g B = h B`. The first of these holds by the arguments and the second because the two
functions hold the same, so K2 had them in one class of equal values (17.4), said yes to the third, and never made the power. The type that a function keeps could do the same. The three may stand in one declaration, or in three
that the same thread checks in one session, so with several threads the answer could change from run to run (found in the second Claude's review, 17.9; `cli/src/cases/bad_joined*.ndjson`). `cdbd67e` and `a22effb`, which were in the Arena, accept it.
The repair left smaller ways for one declaration to help another. The next review found two: a pair counted for both of its sides (`bad_other_way_round`), and what a second try finds on its short ways lasted for the session
(`bad_after_second_try`). The one after that found three more, all of them older. A function whose domain was the wanted one as a value was `OK` without a look at that domain, also for whoever met it later without that type (`bad_domain`).
What was found equal without `eagerReduce` counted under it (`bad_eager_pair`, `bad_eager_closed_pair`). And what `core` keeps didn't say whether it was found under it (`bad_eager_reduct`, `bad_eager_hidden`), nor what a closed value keeps of a comparison for rule K (`bad_eager_closed_reduct`).
All of these are closed. One way is still known by which one declaration helps another past a number, because closing it costs 1.5% on Mathlib (17.4): what rule K found under a binder of a closed value, met again by a declaration
that uses `eagerReduce`: whether it is a proof (`left/bad_by_rule_k`), its type (`left/bad_by_rule_k_a_sort`), or whether a type has one value only (`left/bad_by_rule_k_one_value`).

*False statements* could get through in five ways until 28 December. In each, something was counted in fewer bits than there could be of it, and one thing was taken for another. The same reader found four of them by reading the code, and I found the
last when I went through every conversion to fewer bits. The first takes a small file, and the others more memory than the Arena's machine has.

- *Too many values for their numbers.* The small tables of closed terms keep a value's number in 23 bits, beside a part of the key. A declaration stops at six million values, but only `K2::step` looked at that, and one evaluation makes as many as it can pay for: a function
  that applies `S` 64 times, doubled 17 times, makes 2^23 of them in one call. The literal 5, evaluated next, got the number 2^23 + 44. The table gave back 44, a 7, and so `Q 5 7` was taken for `Q 7 7`. A file of 250 lines that does this was
  accepted in a second by `a22effb`, for three of six ways to number its terms; Lean and K0 refuse it. The fault came with `751c0d9` on 26 December, which made evaluation faster and lost the look at the count. So the Arena's versions from
  `6dd2fb5` to `a22effb` have it. Now `make_room`, which is asked before the arrays grow, ends the declaration at `LAST`, and the tables take no number that is too long (`Closed::keep`). The bounds stand together in `heap.rt` with an assertion, and a test makes such an evaluation.
  Nothing that we had checked with came near such a limit. So `tools/small-limits.sh` builds a program in which all of them are 128 times smaller (`SMALL`), and which stops where a value has no number.
- *Too many limbs for their places.* A value says in 32 bits where its arguments begin in the session's array of them, and a large number where its limbs do. Nothing bounded the two arrays, and K2 can add to a number without a step. So a recursion that makes 512
  numbers of 32 MiB each, 16 GiB of them in one thread, got to where the places begin again at 0, and one number was taken for another. A build with places of 16 bits confirms it with smaller numbers: it accepts `N (it 600 * 1)` from `N (it 88 * 1)`, where `it n` is
  `n` more than a number of 128 limbs. The Arena's machine has 16 GB for everything together, so there it can't have happened. Now a session has room for 2^27 limbs, and K2 gives up a declaration that needs more. A session ends as well when it has that many arguments; one
  declaration can add as many again at most, since evaluations pay for them.
- *Too many rules of recursors.* K2 keeps a place for the value of each rule of a recursor at some levels, and nobody paid for those or counted them. 300,000 recursors of a type with 14,400 constructors, each at other levels, take 2^32 places, 17 GB in one
  thread, and then a recursor gets another one's rule. Now they are paid for as arguments are, and a session with 2^20 of them ends.
- *Too many words of lists.* While K0 adds a block of inductive types, its own lists come after the file's, and nobody asked whether their places still fit into 32 bits. The store lets a file have nearly 2^32 words of lists, 16 GB of them. Then K0's own constructor would
  begin where the file's first list does, and the file could choose what it is compared with. Now K0 declines such a block (`words_at`), and so it does where the names that it makes would be too many (`fresh_name`).
- *Too many dependencies.* The full plan (17.9) has one list of what each declaration names, and kept where each one's part begins in 32 bits. 65,536 declarations with one term that names 65,536 constants need more, from a file of some 30 MB: 17 GB in the threads' parts, and as much
  again in one list. K2 asks that list whether a declaration names only what is before it, and may otherwise take what it has kept of a later one. So two declarations that rest on each other could have passed. Now the places have 64 bits.

Levels, names, terms, texts and lists of a file, and the levels, terms and numbers that K0 makes, have been refused where they are made if there are too many for their numbers (`LIMIT`).
But a name of 2^31 bytes or more lost the top bit of its length when one thread alone read the file, and could be taken for a shorter name with the same hash. It is refused now, and so is a constant with a list of 2^32 levels.
What a block says of itself, like its number of parameters, is kept as 2^29 at most: K2 may meet a wrong block before K0 has refused it, and adds such numbers up in 32 bits.
For the same reason nobody goes down the binders of a recursor, or makes a term for each field of a constructor, without a look whether there are so many. Until 28 December a small wrong file could take all memory in this way (`bad_many_fields`), or
make K0 read past its arrays and crash (`bad_short_recursor`). A name with 200,000 parts used up a thread's stack in the short plan, which asked for its hash by a call for each part (`Single`, `name_hash`); the parts wait in a list now. And a constructor may say that it has more universe parameters than its type.
K2 takes a structure's constructor at the levels of the type, and paired the constructor's parameters with them without a look whether there are as many: it read past the end of the list, which ended the program or gave a level that nobody had written. No such file was ever accepted, since K0 refuses the block.
Parameters are now paired with levels in one place, `Heap::sub_for`, which looks first, and one function finds a structure's one constructor (`K2::constructor`), where three did.

For a file with one of the forms that are left the answer could differ from run to run where a comparison takes about as many steps as it is given: 500,000 for a declaration, and within that 256 for the arguments of an abbreviation if a function is
among them, for what two functions of one term hold, and for a closed operation that is no power, product or shift. How many it takes depends on what the session holds. With `left/bad_by_rule_k*` it depends on whether one thread checks both declarations in one session. K0 alone refuses the first four of the list, and the five by a third type.

### 17.9 Sessions and the order of work

A thread's values last until there are 2^18 when a declaration begins; then all go together. For
a file in which every record comes after what it names (`Store.in_order`), the records are checked in another order than Lean's:
the 512 largest first, then runs of up to 16,384 in the order of the types of the variables that each record's type begins with (`Plan::order_light`): two theorems over the same rings and modules have
more in common than two of one namespace. On Mathlib and one thread that order takes 161.9 G instructions, the one by namespace that we had before 166.4 G, and the file's own 174.4 G. The order doesn't matter for the verdict: what K2 found for one record of a session counts for the next, but it would find the same again, if it takes no more steps than it is given (17.8). Whatever wouldn't hold for that has a session to itself, but for `left/bad_by_rule_k*` (17.4). Anything that isn't accepted there is checked again in Lean's order of replay,
which alone gives a rejection, and its place.

*Nothing waits behind a long record* (`kernel/src/share.rt`). A record is long by what it computes, which its size doesn't show, and the rest of its run would wait for
it. So a thread for which nothing else is left takes the second half of what another has still to begin of its run, and then the next half. 16.5 proposed that, with `reachability` as
its test: its four long proofs stand next to each other, and one thread took them all.

*K0's patience.* K0 leaves a record for later after 2^18 steps, for a record before it may be wrong and not checked yet, and by a wrong one its reductions need not end. If no record
waits for a thread any more and none was left, K0 goes on instead (`Shares::goes_on`). Every record that isn't done is then in the hands of a thread that won't leave it. The first wrong one among them
stands behind right ones only, so K0 checks it as Lean does and rejects it, and that ends all behind it (`Env::failed`). Once a record was left, all long ones are, and are checked anew when
every thread is done: the wrong one may be the one that was left. In a short plan that ends with the first long record (a file of fewer than 4,096), and behind one that is known to be long, K0's patience always has its end.

*Claim: no verdict depends on how much patience there is.* K0, unlike K2, begins every record from nothing: whatever it found for one doesn't count for the next. It leaves a record only where `spend` refuses a step (`Checker::left`), and it has asked `Shares` before. Up to there it takes the steps that it takes
with patience without end. So what it says of any other record counts, and a rejection counts at once. A record that can't be decided ends all behind it as well, for what that says is nothing, and need not end. Within the 512
steps for a number (17.8) the patience isn't looked at, and nobody is asked.

A file is accepted if as many records were accepted as the plan has. If one is missing though nobody rejected or put off anything, the fault is Orleans's, and it says so and declines (`Stop::Lost`).

Two versions before this one were wrong, and never in the Arena. The first asked only whether a record waits, and never ended on `cli/src/cases/bad_endless_behind_slow.ndjson`. The second took every failure past the end of the patience
for a record left: one that was found wrong with its very last step was put off and nobody told, and the endless one behind it went on (`bad_endless_behind_quick`, at one patience). In that version K0 could also be told to go on in the
middle of a number, and then had neither patience nor that leave at the next step: it declined the right file `good_slow_last` for 1,536 of the 1,700 patiences from 1 on. A review found both by reading (a second Claude), after every check
here had passed. Now `patience_may_end_at_any_step` tries each end for these two files, and `patience_changes_no_verdict` three for every file (`ORLEANS_PATIENCE` for any other).

Two faults are older, and in the Arena up to `cdbd67e`. Near the end of its patience K0 no longer tried to compute an operation on numbers first, and could accept a true equation with a number that Lean refuses.
And K0 kept pairs of closed terms that it had found equal for the later records of the same thread, without saying which of the two had been on the right. By Lean 4.37's rules that matters (17.4): after a theorem that asks whether
`X` is `Y`, the thread accepted one that asks whether `Y` is `X`, which Lean 4.37 refuses. It is true, but with `--lean=4.37` Orleans is to say what that Lean says, and with several threads, or another patience, the answer could be another.
The same review found it, when it read the repair, and then K2's classes (17.8). The pairs saved 5% of K0's time on Lean 4.38's `Lean` and nothing on Mathlib, and are gone; `cli/src/cases/older/one_way.ndjson` and `one_way_late.ndjson` are two such files.

### 17.10 Evidence

- Both kernels on every declaration of the Arena's 505 tests, `init`, `std`, `Lean438` and `mathlib`: none that K2 accepts and K0 doesn't.
- 51,958 broken copies of the Arena's tests, and 1,927 with their declarations in another order, Lean asked about whatever Orleans accepts:
  what differs is 29 files that redefine Lean's own constants, which Lean takes as they are, and one equation as in 17.8.
- 451 files written against single rules (`tests/oracle/proofs.py`, `deep.py`, `numbers.py`), and `chains.py`.
- Astra's review of 17 and 18 at `9c51276`, with 41 files of its own, each asked of Lean 4.38.0-rc2: claim 1 failed for the type that a function keeps, which is mended and has a
  test (`a_type_that_is_kept_names_no_variable_that_is_gone`), and one form more for the list in 17.8. No false statement was accepted.
- Not done: nothing of K2 is proved. Claims 1 and 5 are the ones to prove first.

## 18. Checking while the file is read (2026-12-27), for review

### 18.1 Why

The Arena's harness links the file from a cache volume, and nobody has read it before the run. There Orleans's eight threads were busy 5.47
of 8 at a time (`6957560`, 616's result), on the VM here 7.9. Its disk seems to give about 1.6 GB a second, and its processors are 1.37 times as
fast as ours. So the measurements here are made in a container with 8 CPUs, 16 GB and at most 1.2 GB a second from the disk: Mathlib took 12.3 s there
with the file on the disk (`7b49b8a`, median of seven runs), and about 8 s with it in memory.
In a later turn, with fewer huge pages to be had, `6957560` took 12.6 s and 8.9 s (three runs each).

### 18.2 What is done

Only if the file has to come from a disk: `probe` reads four pieces of 256 KB, and that is so if they take more than 0.5 ms
together (here 0.16 to 0.4 ms from memory, and 1 to 3 ms from the disk). Otherwise nothing changes.

- *One more thread follows the disk* (`Course::watch`). It asks the system for each chunk 24 chunks before its turn (`readahead`), and says when it is in
  memory, for which it reads one byte of each piece of 128 KB. So the disk always has its next requests, whether or not a thread gets a processor in time to
  make them. If the system can't be asked for a file, each thread waits for what it reads.
- *A thread copies the next chunk itself and decodes it, as soon as it has come.* While it hasn't, the thread gives K2 definitions, theorems and
  opaque constants that are there already (`kernel/src/early.rt`), in runs of 2,048 in the file's order, and asks after each whether the chunk has
  come. It leaves out one with more than 8,192 rows and gives one up after 20,000 steps: the plan begins with the long ones.
- *It does the same while its own chunk has to wait for others*: for its turn at the shelf, and for the rows of the chunks before it. The chunk stays
  on the thread's desk with the `Step` that comes next, and K2 is asked until that `is_ready`. In the first version the threads span and yielded
  there. Chunks come from a disk several at a time, as many threads decode them together, and then all but one have to wait: that took 4 to 5 s of
  the system's time in a run on Mathlib, and more of the threads' own.
- *What has been read goes back to the system* (`Course::give_back`). The thread that has done the last of 16 chunks says that 16 others, which end 64 before it, needn't stay in memory. So the
  file takes about 100 MB at a time and not 6.7 GB, and the system needn't look for something to drop whenever the store asks for a page (18.5). Nobody waits for that.
- *What K2 accepts so, the short plan leaves out* (17.9). All else is as before: what K2 gives up early, or doesn't come to, is the
  plan's, and so are inductive blocks and all that K0 does.
- *The store* hands out a view (`Growing::look`, `Store::so_far`): the store as it was at the end of a chunk such that all chunks up to it are done.
  It is an ordinary `Store` over the same memory (`Pages::share`). Only the table from names to declarations is the thread's own, for the
  reader writes to it at names that are there already.
- *K2* takes in what the store has got since (`K2::extend`): new levels get their classes behind those that are there,
  and a new session begins, since the parameters of a declaration are numbered from the last name on.

With the first way of reading, which had as many threads again that did nothing else, Mathlib took 10.1 s in that container (median of six runs in the later turn), and about 350,000 of 812,805 declarations are accepted before the last chunk
has come. With 1.85 GB a second from the disk it takes 9.6 s, not 10.2 (two runs each), and with the file in memory 8.7 s, not 8.9 (three each).
A checked declaration costs more this way than in the plan, whose order is a better one (17.9): if all were checked in the file's order, the whole would take
174 G instructions, not 162.

What was tried and left:

- As many threads again that do nothing but read, a chunk each, into places that the others empty in the file's order (until `34044b8`; 18.5).
- More threads, which check while the others read: they took from the reading what they saved, at the lowest priority too.
- Two reading threads for each of the others: 11.2 s.
- A thread goes back to the file only when four chunks wait for it (11.1 s, with two reading threads), or the threads go back one after another (no difference).
- A thread begins to decode only when three times as many chunks wait as there are threads before it, so that few decode at a time: 10.0 s against 10.1 (six runs each).
- Early runs ordered by namespace within the stretch of the file that is there: 1.6% fewer instructions if all is checked so, less than 1% in practice.
  By the plan's present order it takes stretches of 100,000 declarations and more to come to 3%.
- Only declarations of 64 rows or more are checked early, or of 128, 256 or 512, since a large one has less from its neighbours: no difference.

### 18.3 Why the verdict is the same

**Each numbered claim is a question for the review.**

10. **A view doesn't change.** A row is written once, before its chunk is done, and the view has no row of a chunk that isn't.
    Names, levels, lists, text and declarations are only added to, by the thread that has the shelf. A thread that wants a view needs the
    shelf too, for as long as it takes to copy the arrays' addresses. If an array has to move, the thread that moves it has the shelf and waits till
    nobody looks at a view. One word of a row may name another that isn't in the view: `copy`, the first of a term's copies that some thread found,
    which may be in a later chunk. K2 uses it as a number there, and never reads that row (`Heap::of_copies`). A damaged file's chunk may claim rows
    that are another's: before that is noticed nothing is written to them (`Rows::own`). The table of the sets of variables (`Deep`) is the one exception to
    the shelf: threads that fill in rows add to it at any time. It never moves, and a set is written before the head of the row that names it.
11. **K2 needs no more of a file than what is before a declaration.** Before it uses another declaration it asks `Env::pos`, and gives up at a place that
    isn't earlier. Where it only asks what kind of thing a name is (`info`, `is_proposition`, `shape`), it reads the record without that question; what it reads there is
    the same later, and a file that names something before its place has no short plan. Whether K2 accepts within its steps also depends on what its session holds, so on
    the threads. That decides who checks a declaration, not whether it is right. Here a declaration's place is the number of its record's first declaration in the file. The
    short plan has the same order, but for the first records (what Lean replays before all else): for those an early "accepted" isn't
    used, they are checked again. K2 has fewer steps here, and therefore no second try: that one unfolds in another order than Lean, and would find
    equal what the plan's first try gives up, and Lean refuses, for a number's size.
12. **The constants that K2 brings in by itself** (`Nat` for a literal and the like) count by their place too (`K2::base`). One that isn't there
    yet comes later than every declaration that is, and a declaration that needs it is given up.
13. **What only the whole file can say is asked of the whole file.** Whether the declarations are in order, whether a name is there twice, and with
    `--lean=format`, as the Arena runs it, whether `Nat.add` is Lean's own (Lean's kernel doesn't ask that, and nor does `--lean=4.38`): each of these is asked when the file has been read, as before, and if the answer isn't the usual one, there is no short plan or
    no verdict, and nothing that was found early is used. That a declaration's terms are closed has to be known before K2 evaluates them, so
    each thread asks it for what it takes in.
14. **Lean's order.** If a single record isn't accepted, by either kernel, the full plan checks every record again in Lean's order, the early ones too.

### 18.4 Evidence

- `ORLEANS_EARLY=all` offers K2 every declaration of any file, however small, and the file is read in chunks of a 2,000th of its size. That way
  nothing changes in the Arena's 505 tests, the 114 cases with both Leans' verdicts and lojok's 3,336 files. Of 13,043 broken copies of the
  Arena's tests, 20,328 of lojok's files and 1,384 with their declarations in another order, none is accepted that Lean refuses.
- `rat test`: 29 whole files, and a chain of 2,000 declarations of which one is wrong, first, in the middle or last. K2 has all the others
  before the last line is read. With an early check that accepts everything, both tests fail.
- A review of the first version (`965f395`) by a reader that hadn't written it found three faults, all in what claims 10 and 11 now say: the second try
  (`bad_slow_power` in `cli/src/cases`, accepted against Lean), the row of a copy that isn't there yet, and the write to another chunk's rows. The first
  two have tests that fail without the fix. No check that we had could see the first, because `ORLEANS_EARLY=all` gave K2 all steps. It has 20,000 now, as in use.
  The same reader's second look, at `de1c356`, was at 17.8 and at claims 10, 11 and 13; what it found is in both.
- Both kernels on all of Mathlib, Lean and Init (3.2): the substitution kernel accepts every declaration that K2 accepts. Lean 4.37's Mathlib is accepted by
  4.37's rules, and ten large files are read to the same digests, in chunks of other sizes too.

### 18.5 What the Arena's run of it showed

`cdbd67e` ran there on 2026-12-28, 00:44 UTC: 7.57 s, 174.9 G instructions, 56.0 s of processor time, 5.48 GB. The version before took 8.35 s, 165.1 G and
45.7 s. The last chunk had come after 5.27 s, 396,196 declarations were accepted by then, and the rest took 2.2 s. So the file came at 1.28 GB a second, and
that decides most of the time.

**The disk can do more.** Corn, a new checker in C, reads the whole file first and checks then, and takes 5.74 s for both with 35.7 s of processor time. If 200 of its 291 G
instructions are for checking, its file came in 2.7 s at most. PluPlu has 16 threads that read, twice ours, 2 MB at a time and past the system's
cache, into 48 places, and takes 6.85 s. The four machines weren't the reason: a step that every job has in common took 0.41 s on ours, and 0.59, 0.62 and 0.48 s on
Corn's, PluPlu's and BLean's.

*What I think happens*: sixteen threads share eight processors there. One that reads sleeps while the disk works, several times for each chunk, and each time it has to wait for a processor
that a decoding or checking thread is using. So the disk often has nothing to do. The effect is there in the container too, when its disk may give 1.85 GB a second: the version before has the file after 3.7 s, which is that limit, and
`9c51276`, with eight threads that read and eight that check, after 4.6 to 4.8. At 1.2 GB a second both take 5.7 s, for there the limit holds whatever the threads do. I had chosen that number from the Arena's
times, as if they were the disk's.

*`cslib` got slower*: 3.74 s and 27.6 s of processor time, where the version before took 2.85 s and 18.8 s, on a machine that ran the small tests 10 to 20% slower. Its 2.75 GB came at 1.46 GB a second. Before, by the processor
time that its check needs, they must have come at 2.4 or more. `std` (0.7 GB) went from 0.77 to 0.62 s. Only 4 G instructions more were run on `cslib`, so each took 38% longer. That can be our way of reading, or the machine in
those four seconds: one run of each doesn't say.

PluPlu has compared its way with the one it had before, on a file that isn't in memory, and found it faster. That says nothing yet about any one part of it, because three things changed at once: sixteen threads
read ahead, they read past the system's cache, and records are checked meanwhile.

*What followed*: one light thread asks for the chunks, and the eight that decode and check read them themselves (18.2). So no more threads work than there are processors. Timed in the container on 27 December, 22:50, the two builds in
turn (`52464d0`, and the same with the new way; medians of 5 rounds with the limit, 11 without, 3 from memory):

| seconds | before | one asks ahead |
| --- | --- | --- |
| Mathlib, 1.2 GB a second | 11.1 | 9.4, quicker in every round |
| Mathlib, no limit | 9.7 | 9.7, quicker in 7 of 11 |
| `cslib`, 1.2 GB a second | 3.8 | 3.8 |
| `cslib`, no limit | 3.9 | 3.7, quicker in 8 of 11 |

With the limit the processors' time falls from 87 to 75 s, for the eight threads that only read had to take it from the others. Without it the file has come after 2.6 s, where it took 4.6, and that saves little:
then the processors are the limit. From memory Mathlib takes 8.3 s and 65 s of processor time, from the disk at least 70. A file in memory that arrives as if from a disk says where that goes: at 2 GB a second the early check spends 12.8 s of the threads'
time on 170,000 declarations, and the plan is 8.4 s shorter for it; at 1.3 GB it is 27.0 s for 387,562, and 22.2 s less. So the early check costs a fifth to a half more than the same work in the plan, which has the order of namespaces and
nobody beside it who fills the last cache with other rows. The other 3 s are Linux's, for a file that isn't in memory yet. The host was busy with other things for some of the runs, so single ones differ by up to 3 s.

*In a memory full of files*, as in the Arena, timed on 28 December (GOALS.md has the table): Mathlib takes 9.06 s, where `ece6885`, with a second reader beside each thread and without section 21 and the order of 17.9, takes 10.05. The last piece comes after 3.0 s, not 5.2. This way of reading goes to the Arena before Astra's review, as the user decided.

*Giving the file back.* Once a chunk is decoded nobody needs it again, unless the file has to be read once more on one thread to be refused. In the first form `watch` told Linux after each 16 chunks that it needn't keep them (`fadvise64` with `POSIX_FADV_DONTNEED`), and stayed within 40 chunks of what the others had begun. The file then holds 100 MB at a time, not 6.7 GB. Linux
took back 1.0 GB from other files and not 7.6, and saved 1.0 s of processor time. But the last piece came after 5.5 s, so more was checked early, in the file's order: 0.17 ± 0.05 s slower in all.

In the second form, which stays, `watch` has nothing to do with it and waits for nobody. It was timed on GitHub's runners, which have 16 GB like the Arena's machine (GOALS.md): Mathlib takes 0.42 to 0.50 s less of 13.5 to 15.3. Linux refuses hardly any huge page then, where it refused 421 to 578 of 2,700.

*Tried and left: one thread makes the pages.* A huge page of the rows is asked for by whichever thread comes to it first, and the others that touch it meanwhile wait or ask as well. With `Course::make_pages` one thread writes to each before the others come to it, for the next 28 chunks (`1630cf8`, on the branch `trials`).
On top of the second form that saves nothing: over 28 rounds it takes 0.01 ± 0.04 s more.

*What it says of its machine*: for a file of 256 MB or more Orleans writes to standard error, which the Arena publishes, what Linux says of the machine until the file was read and after (`cli/src/machine.rt`): the time in the
program and in Linux, the processors' idle and stolen time, how often they went from one thread to another, page faults, how many huge pages were given and refused, and what Linux took back of the memory that files had. It also says how much memory
was free at first, names the processor, on how many cores its eight threads run, and how large the last cache is. The first such report is in GOALS.md ("What the Arena measured of it, 2026-12-28"). Since 28 December, 13:40, it also says how long Orleans's own threads took to read
the file and to get the pages of the rows and of the table of copies, and for how long some thread of the machine waited for memory or for a disk, where Linux counts that (`/proc/pressure`). Those two were most of Linux's 13 s there, by a guess from the counts, and this is to tell which.

### 18.6 Who is late (2026-12-30)

A thread that can't go on with its chunk checked early at once (18.2). That is right while the file waits for the disk, and wrong while it waits for the threads: a thread in an early check sees its turn only between two
declarations, 50 microseconds on average and a millisecond at worst, and every thread whose chunk follows waits with it.

Both happen. In the Arena the file waits for the disk: by our report there for `51edb40` the last chunk came after 3.24 s and the file was read 0.15 s later, 220,380 declarations were accepted meanwhile, and the processors
were idle for 5% of that time. On GitHub's runners, where trials are timed, four processors have the file read two seconds after the disk has given it. No thread ever waits for the disk there, and the early check does 100,000 to
134,000 declarations in 9.4 s of the threads' time, all of it between a chunk's steps.

**The rule** (`Course::is_late`): a thread that can't go on checks early only while the disk is what the file waits for. That is while no chunk has come that nobody has begun, and the last chunk hasn't been begun. Otherwise it
sleeps for 100 microseconds and looks again. If Linux refuses `readahead`, the disk reader skips early checking for the whole file. For `When::Idle` and `When::ToTheEnd`, by which a file in memory is measured and tested, nothing changes: they check early at every wait.

**The verdict is the same**, by 18.3: the rule says only when `Beside::go_on` is called, and what that sees and does is as before. With fewer calls fewer declarations are accepted early, and the plan checks the others.

**Measured** on the runners (PODIUM.md 5.1 to 5.3), Mathlib, differences within rounds and within one build, in seconds:

| | The rule against an early check at every wait | against none |
|---|---:|---:|
| Memory as in the Arena, three machines, 36 rounds, 15.0 to 17.6 s | −0.47 ± 0.06 | +0.06 ± 0.09 |
| Empty memory, 8 rounds, 14.0 s | −0.35 ± 0.04 | +0.16 ± 0.04 |
| A disk that takes 11.7 s to give the file, 10 rounds, 17.4 s | −0.01 ± 0.05 | −3.42 ± 0.05 |

So the early check is worth a sixth of the time where the disk is behind, and costs 2% where the threads are. The rule there was a first form (`d6c7a28`), which went on checking early after the last chunk had been begun: the 0.16 s
against none with an empty memory are that, for then the disk has no more to give and an early check only makes the end of the reading later. The form that stays (`0ef5aaa`) ends them there.

**Tried and left** (PODIUM.md 5.2): a thread that spins until its turn and doesn't sleep, 0.43 to 0.49 s more, since four processors are two cores there; the light declarations in the file's order, 1.15 ± 0.08 s more;
reading past Linux's cache in the threads that decode, 1.4 to 7.1 s more.

**What the report says since** (`Spent` in `ahead.rt`, `threads` and `disk` in `cli/src/machine.rt`). Of the threads, by the clock and on a processor: making the table's pages, reading the file, decoding, taking chunks in, rows,
rows that waited, giving the file back, early checks; how long they were idle for the disk, for their turn to take a chunk in and for the chunks before; how long they had no processor; how many chunks had rows that waited. Of
the thread that asks ahead: what it took of a processor, and how long it had none. Megabytes read and megabytes from storage, Linux's version, the file's device and file system with the largest request, the read-ahead that Linux
does unasked and the order of requests, and what a far read costs within 2 MB and anywhere among the rows. A thread reads two clocks at each change of what it does, a dozen times a chunk.

On the runners the thread that asks ahead takes 2.0 s of a processor in the 3.3 to 3.6 s until the last chunk has come, and waits 1.1 to 1.4 s more for one: Linux does its work for the cache's pages in whichever thread asks. In
the Arena PluPlu has the same file after 2.29 s and we after 3.24 s. Whether that is this thread, the next round's report says, and the way of reading follows from it.

## 19. K2 for files of format 3.1 (2026-12-27)

### 19.1 Why

K0 was alone on these files, and that was slow. The Arena has four large ones:

| | K0 alone, in the Arena (`6957560`) | K2 first, our counter |
| --- | --- | --- |
| `navier-stokes-euler` | 1,691 G, 14.8 s | 53.1 G |
| `cedar` | 251 G, 2.6 s | 22.5 G |
| `con-leche` | 191 G, 2.2 s | 22.1 G |
| `reachability` | 76 G, 2.2 s | 79.0 G |

K2 gives up few of their declarations, nearly all because they stand before the constants of literals. `reachability` has four long proofs by computation, on
which it spends its budget; K0 decides them, side by side since 17.9's last rule.

### 19.2 What it does

- *Who asks for what.* `--lean=format`, as the Arena runs it, asks K2 first for format 3.1 too. `--lean=4.37`, and a file of that Lean without the
  option, still get K0 alone: that is Lean 4.37's own answer, with what that Lean misses.
- *What a type offers.* K2 goes by three flags of format 3.2: large elimination, projections and eta. The reader works them out for a block of 3.1
  (`Store::works_out_flags`): large elimination if the recursor has a universe parameter more than the type, projections if there is also one
  constructor and no index, and eta if the type isn't recursive either.
- *Two rules of K2 are other ones* (`K2::v438`). A string's literal is `String.ofList` of its characters wherever a field of it is asked for (`K2::of_characters`), and has no byte
  array's literal for its first projection. And `Quot.lift` stays at a proof.
- *The short plan* (17.9) is for both formats. Before all else come `String.ofList` and `Char.ofNat`, as in Lean 4.37's replay, and what 4.37's
  kernel brings in by itself has to be among what they need. With it K2 can begin while the file is read (18).

### 19.3 What is claimed

15. **Whatever K2 finds equal here is equal by Lean 4.37's rules, or by a chain of them, if levels that are one universe are equal.** The rules in which 4.38
    differs, one by one (`git diff v4.37.0 v4.38.0-rc2 -- src/kernel`):

    | Lean 4.38 | K2 on a file of 3.1 |
    | --- | --- |
    | levels are compared completely | so does K2; 4.37 misses some |
    | types with one value: also functions into them, and structures of propositions and such types | the same; by 4.37 it takes eta on both sides, so a chain |
    | a partial application of a recursor is given its missing arguments | K2 has only eta against a function, as 4.37 |
    | the first projection of a string's literal is a byte array's literal | 4.37's own rule: the literal is `String.ofList` of its characters |
    | theorems aren't unfolded | nor by K2: it may find less |
    | a recursor of a type without large elimination doesn't reduce | nor in K2: it may find less, and only proofs are concerned |
    | eta for the premise of a recursor needs the flag | the same: 4.37 has it for a structure whose recursor eliminates into every universe |
    | projections need the flag; no look at whether the field is a proposition | the flag asks for one constructor, no index and large elimination. 4.37 gives a type in `Prop` that recursor only if each field is a proposition or stands among the arguments of the result; without an index these are parameters, so every field is a proposition |
    | `Quot` is in `Sort (max 1 u)` | the type is the file's own; see claim 16 |

16. **No reduction of K2 tells two equal values apart** (claim 5, for 4.37's rules). In 17.4 three changes of 4.38 make that so. Here: levels are compared completely by K2;
    a recursor of a proposition that has neither eta nor rule K stays, wherever its premise is a proof, `Acc.rec` among them (`K2::iota`, as in 4.38); and
    `Quot.lift` stays if the quotient is a proposition, and `Quot.ind` with it, though its result is a proof anyway (`K2::quot`). The 20 files of `tests/oracle/chains.py` are about the second.
17. **A flag that K2 goes by is right in a file that is accepted**: if it is set, 4.37 allows what it stands for. The flags follow from the number of universe parameters, constructors and
    indices and from `isRec`. K0 checks each block, makes the recursors itself and compares all of these; one that differs is a rejection or no verdict. The other way round
    it doesn't hold: 4.37 projects from some types whose flag isn't set, one without large elimination for example. There K2 finds less, and K0 decides.
18. **What is accepted beyond Lean 4.37 is true.** By claim 15 that is so whatever the file. The observed extensions are of three kinds; that there are no others is not
    claimed. Lean 4.37's comparison isn't transitive: it takes two values of `Unit` for equal, and
    not two of `Unit × Unit`. Of `L z` and `L (mk p)`, where `L` is a recursor on proofs and `z` a proof of the same type, it unfolds the second to what the rule gives, and has nothing
    left to compare with the first; K2 leaves both (claim 16) and sees that they are one function of two equal proofs. Nor is it symmetric (17.4). Its normal forms of levels miss that two are one universe (six of the 114 cases of `tools/cases.sh`, `level37…` and `level38…`). And its replay leaves out
    `Quot.lift` when it looks for what a declaration needs, so a theorem that names `Quot.lift` and not `Quot` may come before the quotient, and fails; the short plan goes by the file's order.
    Of twelve such theorems that differ only in their name, Lean accepts three and refuses nine: it goes through the names in the order of their hashes.
    Orleans would accept such files with `--lean=format` and still refuse them with `--lean=4.37`. In the trial none of the Arena's 43 tests of format 3.1 changed its outcome.

### 19.4 What has been shown

For files of format 3.1, against the verdicts of Lean 4.37.0. The numbers are of `52464d0` and `8354dbc`, which have the same kernels. After them K0's patience and its memory of equal pairs changed (17.9), and then what K2 remembers of equal values (17.8). What was
repeated with the version that lands, and with what result, is in its pull request to the Arena.

- *Both kernels on every declaration* of the Arena's four large files, of two smaller exports, and of Lean 4.37's `Lean` and Mathlib: K2 accepts nothing that K0 doesn't.
- *Small files.* 3,105: our own, cases about numbers, and lojok's, written as format 3.1. Each was asked of Lean, of exact Orleans (`--lean=4.37`, K0 alone), of Orleans with K2 first, and by `--lean=format`.
  Exact Orleans refuses none that Lean accepts. It declines 190 of them, mostly because inductive types can't be checked from what the converted file says of them, and accepts one that Lean refuses, a true theorem on which Lean says "deep recursion detected".
  K2 first accepts four more, whose two levels are one universe (claim 18). `--lean=format` refuses 30 that Lean accepts, as their `Nat`, `Bool` or `String` isn't Lean's own.
- *Broken copies.* 51,269 copies of 401 accepted files, one record changed in each: five are accepted that Lean refuses. Three are copies of a file whose two levels are one universe,
  and two of chains of equalities that Lean's comparison doesn't follow to their end; both kinds are in claim 18.
- *The order*, which running both kernels says nothing about, since that takes the short plan too. 4,686 files with their
  declarations moved or made circular: 2,384 are taken, 1,999 refused and 303 declined; none is accepted that exact Orleans and Lean refuse. One thread, four threads and the early check answer alike.
- *A full plan loses what the short plan had accepted* beyond Lean 4.37, if another record fails: `the_full_plan_forgets_what_the_short_one_accepted` in `cli/src/verdicts.rt`.

Before, on the trial build `0bf9774`: 1,289 small files, each checked exactly, with both kernels, by `--lean=format` and with everything offered early. Exact Orleans says what Lean says wherever it decides, but for
four files of `tests/oracle` (`level-identity-us6-…`, `level-sharing-…-us6`), where Lean goes by whether two levels are one object in memory; the build without this section answers those four the same.
`--lean=format` accepts 22 that Lean refuses, all of claim 18: 7 for a level, 4 of `chains.py` and 2 for types with one value because Lean's comparison isn't transitive, and 9 for the order of names. Those nine are the twelve
theorems of claim 18 less the three that Lean accepts, exported with the constants of texts. Without these constants there is no short plan, and the order is Lean's: Astra ran the same twelve so, as exported
and with the quotient moved, on three builds, and each accepts the three and no other. And of
37,552 broken copies of 401 accepted files, one record changed in each, two are accepted that Lean refuses, both for a level.

Files of format 3.2 are checked as before: the same answers as by `cdbd67e` on the Arena's 505 tests, the 114 cases of `tools/cases.sh` and lojok's 3,336 files; of 49,841 broken copies and 1,760 files with their
declarations moved, none is accepted that Lean 4.38 refuses; both kernels agree on every declaration of Lean 4.38's `Lean` and of `mathlib`, which takes 166.5 G instructions on 2 threads, where `cdbd67e` takes 166.2.

## 20. Proofs by computation (begun 2026-12-27, in use since 2026-12-30)

The code is in `kernel/src/k2/cases.rt`. It takes 2^26 steps for one declaration at most; `ORLEANS_CASES=0` turns it off.

### 20.1 Why

`decide` proves a statement by running a program: the kernel has to find that a closed term of type `Bool` comes to `true`. Some of the Arena's tests are such programs, with millions of steps, and so are four proofs in
`reachability`. K2 makes a value for every step and keeps it, so it uses up its 500,000 steps. Then K0 decides by substitution, with the caches that Lean has, and takes about as long as Lean:

| Seconds in the Arena, 27 December, 16:52 | Orleans | Lean | the quickest |
| --- | --- | --- | --- |
| `perf/magma-list-deep-n36` | 8.98 | 18.89 | 0.03 |
| `perf/magma-list-pair-n21` | 2.72 | 11.48 | 0.03 |
| `perf/gf3-matrix-product` | 2.57 | 1.62 | 0.21 |
| `reachability` | 1.47 | declined | 0.12 |
| `perf/magma-string-pair-n9` | 0.77 | 1.47 | 0.06 |

It is no matter of `mathlib`, where K2 runs out of steps on two declarations. It is one of G1: every input faster than every other checker.

### 20.2 What others do, and what was tried here

- PluPlu, sieve, AITP, doppio and lojok each have something of their own for these programs: a machine by need beside the kernel (PluPlu), a compiler for closed terms (AITP), a head machine inside `whnf` (doppio), rules for
  library functions such as `List.get` (PluPlu, sieve). sieve proves each of its rules before the first use, by running the file's own definition with symbols in its own machine. That is where this section comes from.
- (A) A machine by need for K2's closed values (branch `closed`): `reachability` 23.4 → 4.9 s, `magma-list-deep-n36` 40.5 → 8.7 s, and `magma-string-pair-n9` 3.1 → 46.7 s, which is why it isn't used.
- (B) A head machine in K0's `whnf`: `Init` took 51 s and not 40.
- (C) Rules for library functions, proved as sieve does it: not built. Each new version of the library could need others.
- (D) What sieve does for its rules, for every definition that a program calls: this trial.

### 20.3 The idea

What a program does next mostly depends on one thing that it looks at: is this list empty, is that number 0? So K2 runs the program with *variables* in the places of its data, by its own rules, down to where it looks at one
of them. That is a **state**: a value with variables, and the variables are its **registers**. For each constructor that the one looked at may be, K2 goes on to the next state, once, when the first such data
comes. From then on a step is a look into a table.

`xs[i]!` is an example. By the definitions, an element that is passed costs K2 four unfoldings, three recursors and two projections. Here it is two states:

- *get* with the registers `xs` and `i` looks at `xs`. Is that `x :: rest`, it goes to *found*;
- *found* with `x`, `rest` and `i` looks at `i`. Is that 0, the answer is `x`. Is it `n + 1`, it goes to *get* with `rest` and `n`.

Nobody has written these two down: they are what is left of `List.get!Internal`, its `brecOn` and its matchers, when K2 has reduced them.

### 20.4 States

- *What a register holds* is data: whatever the program computes with. A function, an instance or anything else whose value has no register stays in the state, so that the program is specialised to it. A proof is replaced by one
  variable that stands for every proof, and a type by one that says nothing of the registers in it (`Cases::role`, `part`).
- *From a state on.* K2's own functions do the reductions: `unfold`, `iota`, `beta`, `zeta`, a projection of a constructor (`step`). They go on until a recursor or a projection looks at a register, or something is there: a number, a
  constructor's application, a function (`derive`). A list or a tree without registers counts as data too, and is put into one: else each of its elements would be a state.
- *What the next registers are made of* is a **plan** in terms of those before: a register as it is, a number, a constructor's application, a part of the program that waits, or a function that holds some registers.
- *Quotients.* `Quot.mk` is a constructor with one field, and `Quot.lift` looks at its quotient.
- *Rule K.* A program over a `Finset` goes through `Eq.rec` with a proof of `f q = q`, where the quotient `q` is in a register. Lean goes on if the two sides are equal, and doesn't look at the proof. So the state keeps what the proof claims,
  with registers (`claimed`). If the sides are equal whatever the registers hold, the step is taken when the state is made. If not, the state looks at the register at which the last side gets stuck, and what it finds is put
  everywhere, not only where it looked, since the other side may have the same register (`compared`, `State::everywhere`).
- *What it gives up:* a program that looks at a proof in another way (`Acc.rec`), or at a type; a cast from `T n` to `T m` with two numbers in registers; more than 40 registers, 4,096 states, 4,096 words for what one state hands to the next, 10,000 levels of a value within each other or 2^23 words of memory alive; whatever K2 itself gives up
  while it finds a state. Then K2 goes on as if nobody had asked.

### 20.5 The machine

A word is a number below 2^63 or the place of a cell. A cell is a constructor with its fields, a function with what it holds, a large number, a part of the program that waits (its state and its registers), or one of K2's closed values that nobody has looked
at yet. A cell that waits is evaluated when somebody looks at it, once, and then holds what came of it. What waits for the value is on a stack: which state looked, with its registers, or which operation needs its second number. When
the memory is full, the cells that something still leads to are copied to a new one.

### 20.6 Where it is asked

In `K2::same_new`, for a closed value against `Bool.true`, after K2 itself has tried 2^16 steps of `whnf`. Its answer is a constructor of `Bool`, and that is remembered as what the value comes to.

### 20.7 Why the answer is right

19. **A reduction stays one if something is put in the place of a variable.** So a state's transition holds for whatever its registers hold. It is found with K2's own rules, the ones of section 17, less eta for the premise of a recursor. Rule K compares two
    things, and what is equal with variables stays so as well.
20. **A register holds something that is equal, by reductions, to what stands in its place in the program.** At first it is that itself. Evaluating it is a chain of reductions inside an argument, and by need or not makes no
    difference to what it comes to.
21. **What is left out isn't needed.** For a proof, and for data in a type or in a constructor's parameter, a state has a variable that no word belongs to. No reduction gets past such a variable, and if the program looks at one, the machine gives up.
    But rule K compares, and one variable stands for all data that is left out: `T n` and `T m` are the same value then, and a cast from one to the other would go through though Lean stops there. With an axiom that says that two such types are equal
    a false statement could follow. So `K2::iota` doesn't compare what names that variable (`leaves_out`), here or in any reduction that K2 does on the way. Proofs may be compared by their one variable: what a proof proves is said by the function that it is given to and by
    the arguments before it, which have been found equal by then. This was missing in the first version with rule K; found when this claim was read again, before anything was built.
22. **Nothing of a state gets into K2's own values.** Its variables have numbers from 4,006 on, and K2 stops where one of its own would get there (`Heap::fresh`). The variable that stands for every proof has a
    proposition for its type of which K2 takes whatever is applied to a proof of it for another proof, so nothing else may ever be that variable. The first version let K2's own numbers go on to 4,093, so a theorem under 3,500 binders
    `Prop` could have met it; found when this claim was written down. What K2 keeps for a value is kept by the value, so what it finds for one with registers is never
    taken for one without.
23. **Numbers.** The machine checks a large successor as addition with one when it computes it. It does not put powers, products or shifts on the list for `K2::measure` (17.8).
    Two paths in `Cases::step` can skip a computation that Lean may require. A recursor can take apart a successor without measuring it. Rule K can compare powers while the exponent
    is still a register, before a closed exponent would exceed Lean's limit. The first case needs a small limit and the second can arise at the default limit. Both are findings from
    reading the code and remain untested (PODIUM.md 5.7).
    What two numbers of a word give isn't measured, by K2's own step either; so the machine is asked only where the limit has room for it, 16 bytes of K2's
    quarter, which is what `K2::operate` asks before it takes that way (`K2::come_to`). Until 30 December 2026 neither was so, and with a small `LEAN_NAT_MAX_SIZE` the machine found right what Lean refuses: with 4,096 the
    successor of a literal of 4,096 bytes, and with 12 a shift of 1 by 40 places, for which Lean wants 14 (`tests/computation/bad-successor-at-4096` and `bad-shift-at-12`, with a right file beside each). With Lean's own
    limit neither is reached: the successor would need a literal of 128 MiB, which takes 323 million digits, and a shift of a word fits it.

24. **A literal of a string is a constructor's application only by eta.** In 4.38 a recursor at a literal of `String`, or of its bytes, looks at its projections, and only a type with one constructor and eta has those. So `Cases::spelled` asks for both, and for the
    fields that Lean's own type has. Until 30 December 2026 it took the type's first constructor: a file with a `String` of its own that has two proved `False` (`tests/computation/bad-two-strings`).
25. **A definition may be used before its own check is over.** The theorem that uses it may then be found right, and the file is refused for the definition. So nothing here may rest on a definition being right, for memory either: a projection asks whether its
    type and its field are there, as `K2::field` does.
26. **What isn't a step of K2's has its limits here.** `plan` writes a value out as a tree, so one that names its parts twice at each of 32 levels would take 2^32 words; it counts them as it goes. What follows a value on the thread's own stack counts its depth. All
    searches for states together have 2^22 of K2's steps, and a question that comes up inside one goes K2's own way. All questions of a declaration together have 2^26 steps, where
    four words of a plan are one, and an operation on large numbers, or a look at one, as many as its limbs ask for: Lean and K0 keep what a closed term came to and the machine doesn't, so there are right programs that it would never finish
    (`tests/computation/good-slow`). The search for the states of a question has 2^22 evaluations, and each part of a value that is looked at on the way is one; the Arena's programs take 1% of that. A question may add 2^26 words of arguments, which cost K2 no step.

A reader who hadn't written it found the reasons for 24 to 26 on 30 December 2026, by reading. All checks before that had passed. Another found the successor of claim 23 the same evening, and the
shift was found by asking Lean the same question about small numbers. No check had a limit other than Lean's own: `tools/computation.sh` now asks a file whose name ends with `-at-N` with that limit.

### 20.8 What has to be shown before it lands

- *Each state is compared with what it was made from* (`Cases::is_of`, always on). To make a state takes some 200 lines and many decisions: what is data, what is code, which parts get a register. To see that it is right takes 40 lines
  and none: with the parts in the places of the registers it has to be the value that K2's reductions came to, one of K2's values against another, except where a variable of claim 21 stands.
- *A second program that follows the first* (tests only): the machine writes down each step, and a small checker replays them with terms. It puts what the registers hold into the state, takes the reductions one by one, and compares with the next
  state. It has to find a wrong branch, a wrong index and a wrong constructor that we put into copies of such a record.
- *Both ways.* With `ORLEANS_CASES_ALL` every question of this kind goes to the machine and to K2, and the answers are compared: on the Arena's tests, on lojok's files, on `mathlib`.
- *Broken copies* of the files with such proofs, Lean asked about whatever is accepted.
- Time and memory on every test, against the build without it.

### 20.9 Measured so far

One run each, one thread, beside other work on the machine:

| Seconds | K2, then K0 (as on `main`) | with the machine, after 2^16 steps of K2 |
| --- | --- | --- |
| `magma-list-deep-n36` | 40 to 53 | 0.38 |
| `magma-list-pair-n21` | 21.7 to 24.1 | 0.24 |
| `magma-string-pair-n9` | 4 to 5.3 | 0.28 |
| `magma-list-deep-n21` | 2.0 to 3.3 | 0.15 |
| `magma-list-pair-n7` | 0.37 | 0.06 |
| `gf3-matrix-product` | 6 | the same: its time goes into numbers of 600,000 bits, and it doesn't ask for a `Bool` |

The left column is from hours with other work on the machine, the right one mostly from a quieter minute, so the ratio is a little flattered. `reachability` isn't tried yet.

### 20.10 Open

- Only `Bool.true` is asked for. A comparison of two numbers, or of two lists, could go the same way.
- Casts between `T n` and `T m`: two registers would have to be compared as numbers. And what a state leaves out would need a variable for each thing, not one for all.
- *A wrong proof by computation takes as long as before*, since only K0 refuses, and it goes Lean's way: the Arena's five wrong ones of this kind take 0.8 to 1.5 s each, others' best 0.01 to 0.06 s. K2 or the machine could refuse
  where it has a reason that no kernel can get past: a type that a term has and the one that it has to have come to two different constructors, or to two numbers, or to one inductive type at arguments of which one pair does. If Lean's rules made these
  equal, `false = true` would hold by `rfl`. So Lean may run out of time on such a declaration but can't accept it. That is a new kind of verdict for K2 and needs a section of its own; here only the question whether the argument holds.
- A step takes about 85 ns. The plans are read word by word; most of them are two or three registers.

## 21. K2 for the types in inductive blocks (2026-12-28): built, for review

### 21.1 Why

Inductive blocks are few, 7,542 on Mathlib, but K0 checks them alone, and that takes 9.4 G of some 165 G instructions. Two steps take 7.1 G of it: whether each constructor's type is a type
(3.4 G), and the same for each recursor's (3.7 G). They are plain type checks, of the kind that K2 does for every theorem. With K2 asked first Mathlib takes 156.1 G where it took 163.1 (two threads), 4.3% less.

### 21.2 What it does

- K0 goes through a block as before (`Checker::add_inductive`) and makes the recursors. Only where Lean infers the type of a constructor's type (`check_constructors`) or of a recursor's (`check_recursors`), K2 is asked
  first (`Checker::check_type_of`, `K2::type_in_block`). Where it says nothing, K0 checks the type. On Mathlib K2 takes 17,998 of 18,746.
- K2 is asked about a declaration of the file. So it is asked only if that has the type that K0 is about to check, under the same level parameters: for a constructor the very term, for a recursor one that is equal to the type that K0
  has made. The types that K0 makes for a nested occurrence are left to K0, and so are the recursors of such a block.
- Beside what is before the block, a constructor's type may name the block's types, and a recursor's the types and the constructors (`OfBlock`, `Heap::visible`).
- For files of format 3.2 only.

### 21.3 Why the answer is the same

24. **K2 looks only at what Lean has by then.** A session keeps the value of a closed term and finds it again without asking `visible`. For a definition or a theorem that is right, since all that it names is before it (`Plan::is_sound`).
    For a block it isn't: in the file's order one constructor's type may name another of the same block, and in Lean's order one of several types can bring the block before something that the others name. Such a file is wrong, but the value may be
    there, from a larger theorem that was checked first. So K0 looks at every name in a constructor's type: a constant has to be before the block or be one of its types, and the structure of a projection has to be before the block. If one isn't, K2 isn't asked.
    What is reached from those through types and bodies is before the block as well, or a record before it fails, as for any other record; the types of the block themselves K0 has checked by then.
    K0 goes over these terms anyway (`check_uniform_ind_occs`, which is Lean's). For a recursor there is nothing to look at: its type is equal to one that K0 has made of the constructors' types, which have been checked, and of the block's own names.
    The first trial had no such look. It accepted `cli/src/cases/bad_names_a_constructor.ndjson`, and in the review a file that proves `False`.
25. **K2 finds nothing that hangs on a type of the block being inductive.** To Lean 4.38 these types are axioms while the constructors' types are checked. K2 uses that a type is inductive for projections, for eta, for types with one value only and for the rules
    of recursors, and in all four it needs a constructor or a recursor by name, which `visible` refuses: it gives up, and keeps nothing of it. What is left is what the session kept from a later record. A projection from the type is kept out by 24. That the type has one value only, or eta,
    could matter to a constructor's type only if a variable of the type is in it, a bound one perhaps, as in a field `F T (fun x y : T => …)`. Then the type's name is in a field's type. Lean calls a block recursive if one of its types is named anywhere in a field's type as it is written, whatever that
    reduces to, and a recursive type has neither, or `compare` refuses the block. Lean refuses a type of the block in a parameter's type and in an index of the result by itself.
26. **What K2 keeps of these checks is right for the records after the block.** Those see more: the constructors, and rules that weren't there. More reduces then, and what was equal stays so (claim 5).
27. **It doesn't matter that nobody has compared the block's numbers yet.** K2 meets such records already, when a larger theorem about the block is checked before the block. A wrong number can make it say anything about a term, but the file is refused at the
    block's `compare`, whatever was found before. It must not make K2 read past the end of a list: that was so until `ece6885` for a constructor with other level parameters than its type's (`Heap::sub_for` looks now).

In one respect the answer isn't the same: a true equation that Lean refuses because a number in it is too large for it. K2 accepts some of them in theorems, and now also in the type of a constructor or a recursor (17.8). The file has to state the block's recursors for that, or K0 makes them and checks their types itself.

K0's later steps for the block rest on the types being right and on nothing that K0's own check would have left behind.

### 21.4 What has been shown

- *Both kernels* on every definition, theorem and type in a block of `init`, Lean 4.38's `Lean`, `mathlib` and Cslib: K2 accepts nothing that K0 doesn't.
- *Changed blocks.* 206,002 blocks with one change each, most of them from Lean's own library, the others from the review: with K2 first, K0 alone and both the same blocks are accepted, and no type is disputed. K2 takes 175,764 types
  of constructors there and 8,721 of recursors; six of the eight sets have no recursors in their files. A build that takes K2's yes for granted has 11,652
  disputed types in four of these eight sets, and accepts 445 blocks that K0 refuses.
- *Wrong records.* 5,236 blocks, all but 298 with one wrong number, flag, list or term, and 24,949 theorems behind them that compute by it (`genwreck.py` of the review): the blocks get the same answers with K2 first and with K0 alone (50 are marked unsafe and weren't asked), and nothing crashes or goes on without end.
- *Names that aren't there yet* (`genseen.py` of the review). In 260 files a constructor's type has a constructor or the recursor of its own block, or a projection from its type, inside a term that a larger theorem uses as well. The first trial
  accepts 129 of them. This form refuses all, as Lean does, and accepts the 100 right files beside them.
- The review read the change line by line, by the claims above, and a second reader attacked it again before it went to the Arena. Neither has found a way to a false statement. Astra has not seen it yet: the user decided on 28 December that it needn't wait for that.
- *Not done:* a time of its own. Together with the new way of reading (18.5) and the order of 17.9 Mathlib takes 9.06 s where it took 10.05. Nothing is proved.

## 22. A term's first copy is found by its row (2026-12-28): a trial, for review

On the branch `copies-by-rows-2`. Nothing of it is on `main`.

### 22.1 Why

`Node::copy` names the first of the terms that are one but for the numbers of their loose variables, and K2 keeps an evaluation under that name (17.3). Until now the reader found it by a table whose places hold all that makes a term a copy, 16 bytes each, 2^26 of them for Mathlib, and by
one word of 8 bytes for each row. That takes 2.0 of the 4.9 GB that reading Mathlib needs, and a third of the reader's time, nearly all of it waiting for memory. In the Arena the memory costs time once more, for Linux has to find it on a machine that is full.
PluPlu does without: it keeps, in the rows themselves, links from a row to the first that is made of it, and compares the rows. The idea here is from that; the code isn't.

### 22.2 What it does

`export/src/rows.rt` has the store's rows while the threads fill them in, and `export/src/copies.rt` finds the first copy of each. For a row `id` that is made of two parts, whose first copies are known, let `next` be the row after the newer of those two first copies.

1. If `next` is `id`, the row is a first copy. Nothing is looked at.
2. Otherwise the row `next` is compared with this one (`Rows::is`).
3. If that isn't a copy, the row is looked for in a table of 4 bytes for a place: the id of a row, and 4 bits of a hash. There is one place for four rows, in lines of 16. A row is looked for in three lines. The first is one of four beside each other, which it shares with the rows whose newest parts are near its own: with one for a well-known part, that line was full, and all 16 places of it were looked at. Each row there with the same
   4 bits is compared as in 2. If none is a copy, the row takes the first free place on its way, and is a first copy in any case.

Two rows are compared by what they are made of. Both have to be of one kind, their first parts copies of one term, and so their second parts. And what the parts read has to lie among each other alike: for the variables that either part reads, from the innermost on, the sequence of who reads it, the first part, the second or both,
has to be the same in both rows (`alike`). The variable that a binder binds isn't among them. Nobody asks whether both bodies read it: bodies that are copies read as many variables, so if one read its own and the other didn't, the rest couldn't lie alike. For a projection the structure's name, the index and the first copy of what it is taken from have to be the same.

A term with a variable past the mask is compared in the same way by its set (`term/src/deep.rt`). One of which nobody knows what it reads is a copy of none, and none is a copy of it (claim 32).

### 22.3 What is claimed

28. **If two rows have the same `copy`, they are one term but for the numbers of their loose variables, which come in the same order in both, and for the names and kinds of their binders, which mean nothing to K2.** By induction over what a row is made of. It is so of two variables. A row that is no copy has its own id there, which is the first claim for that row alone.
    Let a row `t` have the id of `r` there, found by a comparison. Both are made of two parts, `f` and `x`, `g` and `y`. By the claim for the parts there is one way to renumber the variables of `f` that keeps their order and gives `g`, and one for `x` and `y`. As the sequences of readers are the same, the way to renumber all variables
    of `t` in their order, so that they become those of `r`, takes those that `f` reads to those that `g` reads, and those of `x` to those of `y`. Both orders are kept, and there is only one such way between two finite sets. So on `f` it is the way that gives `g`, on `x` the way that gives `y`, and on `t` it gives `r`.
    Under a binder it takes the bound variable to the bound variable, which is the innermost of both or of neither.
29. **The row that `copy` names has its own id there.** One from the table was put there because it is a first copy. The row `next` in step 2 is made of copies of the same two terms as `t`, so when it was filled in, its own `next` was itself.
30. **What a thread compares is there.** A row's head is written last, with release, and read first, with acquire; a row whose head is still 0 is a copy of none for now. A row's parts were there before it. Whoever asks two things of a row
    reads it once and asks both of what was read, for another thread may fill the row in between two looks (`Rows::known`).
31. **Whatever is missed costs time and no more.** The table can be full, two threads can come to two copies at once, and the first copy may have a higher number than the row. K2 uses `copy` as a name for what it keeps, and reads the row only if the view that it has goes so far (`Heap::of_copies`).
32. **A row of which nobody knows what it reads is the `copy` of no term but itself.** It has its own id there (`rows.rt`). A row both of whose parts are within the mask is within it too, and so is known. Where a part of either row reads past the
    mask, the comparison begins with `Rows::known`, which takes such a row for a variable, and a variable is compared with nothing. A projection is known if what it is taken from is, and that one's `copy` is known by this claim. K2 rests on
    this: it opens what it kept for a term by the row that `copy` names, with as many values as that row says it reads (17.3).

### 22.4 What has been shown

- **Every first copy against the definition.** A C program that shares nothing with Orleans reads an export, gives each term a hash of 128 bits of its form with each loose variable known only by its place among those that the term reads, and holds that against the `copy` of each row. With four threads: of Lean 4.38's
  own library 4,852,406 copies and of Mathlib 49,043,091, none wrong, and each names a first copy. 0.9% and 0.7% of the copies are missed, of Lean's library on one thread 0.13%.
- **The unit tests** build random terms in files of their own and say from the text which are the same. Ten versions that are wrong on purpose each fail them: a part's copy, a set, a projection's name or index not compared, only the number of variables compared, or a term taken for a copy, or for a first copy, of which nobody knows what it reads.
- **A second reader** attacked it without knowing what I looked for: 3.8 million random rows, none wrong, no race. It found what `main` had wrong as well: a term whose set has no number any more was still taken for a copy (17.3).
- **A third reader** (30 December) found a race that the second hadn't: `Rows::known` read a row's head twice, once for whether its set is known and once for its kind. Of an empty row everything is known, so a row that another thread filled
  in between the two looks was taken for known, and a term could get it as its `copy` though nobody knew what it reads: claim 32 broken. It takes two threads at one row and a file with more sets than numbers, which is a made-up file with a
  quarter of its rows past the mask, or any file in the build with small limits; Mathlib has one such row in thirty. Whether K2 could be led to a wrong answer by it wasn't traced. Two tests of the reader's fail on that form: one thread fills
  in such rows while another looks for first copies (236 of 17,604 looks and 508 of 32,852 gave such a row), and a file of 2.7 MB read on four threads gave two by its fifth reading. `known` reads the row once now, and both pass. `main`
  never had this code.
- **Right declarations** (`tools/right-copies.sh`): in Mathlib, in Lean's library and in 164,674 copies from it, with numbers for only 2,000 sets, K2 finds none wrong. That ran on the sources translated to Rust, with checks for overflow and for every index, and none of these failed.
- **What it saves.** Memory: Mathlib is read with 3.40 GB, not 4.97, and checked with 3.6, not 5.0. The table takes 134 MB of that, where the two of `main` take 2 GB. Cycles: by the processor's counters on the Mac, with the sources translated to Rust, checking Mathlib with two threads takes 191 and 194 G in two rounds, where the version with the old tables takes 202
  in both (a third round, beside other work, went the other way: 225 and 208). In our VM, with an earlier form, checking Lean's library with two threads takes 8.7 s of processor time, not 9.7.
- **What it costs.** Instructions: 160.5 G on Mathlib with one thread, where the version with the old tables takes 154.8. The reader takes 6.4 G more, for each search in the table is some 190 instructions where a place of the old table was compared by itself, and K2 0.8 G less, for it finds 0.7% more copies, those of terms with more than 17 variables among them.
- **What was tried for less.** Without the table, with step 2 alone, the reader takes a sixth less and K2 so much more that Mathlib takes 40 G instructions more in all. Without copies of terms that read a variable past the mask it is 6 G more, and without those of terms with more than 17 variables 3 G. Rows touched ahead of their use save no cycles.
- **Where the looks go**, on Mathlib with one thread: 45 million terms stand right after the first copy of their newest part, and nothing is looked at. 35 million are copies of the row there. The other 26 million go to the table, where 14.5 million find a copy and 11.5 million take a place. 7,000 find no room.

The rows' form that is here now (four lines, the search as two functions) has 41 of 41 unit tests, the same digest of Lean's library and none of its 4,891,303 first copies wrong, 0.11% missed.

What is left before it can go to `main`: the whole set of checks, and a reader's word on 22.3.
