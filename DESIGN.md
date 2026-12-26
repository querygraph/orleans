# Orleans kernel: design for review

Status: **proposed, revision 2 with experiments (section 13), not built.** Revised 2026-12-25 after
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
