# Orleans kernel design review 1

25 December 2026 · [DESIGN.md](DESIGN.md) at `0e3d763`

**Revise before building K1 or the parallel checker.** Keep the frozen store,
fresh variables, a literal K0 and the same-container benchmark. Start with
the oracle and serial replay. Two assumptions already fail on small files
that the reader takes. Lean 4.37 can distinguish two occurrences of the same
universe parameter, and it can accept a reference to a later declaration.
Both errors would survive agreement between K0 and K1 if they shared the
proposed levels and environment.

I ran 22 small exports through `leanchecker --from-export` at Lean **v4.37.0**
(`8ace68f13a4e`) on x86-64 macOS and Linux. All exit codes agreed across
platforms. I checked the reader separately with `orleans stat` in
`orleans-bench`. A successful read says nothing about type correctness.
The 4.38 observations below come from reading **v4.38.0-rc2** (`f0762daa8872`).
Lean source paths are relative to `src/` at the stated tag.

## 1. Level identity changes the verdict

**Blocks the K0 baseline (§§3, 4.2, 8).** The claim in
[level.rt](kernel/src/level.rt#L11) that the pointer/content difference is
unobservable has a counterexample. Save this as a 3.1 export and run the
4.37.0 checker. Each row of the table below changes only the `us` of
`X` and the final definition's `type`.

```jsonl
{"meta":{"exporter":{"name":"lean4export","version":"3.1.0"},"format":{"version":"3.1.0"},"lean":{"githash":"8ace68f13a4e75a6379035dc8cb6366221ca8c1d","version":"4.37.0"}}}
{"in":1,"str":{"pre":0,"str":"a"}}
{"in":2,"str":{"pre":0,"str":"b"}}
{"in":3,"str":{"pre":0,"str":"X"}}
{"in":4,"str":{"pre":0,"str":"T"}}
{"il":1,"param":1}
{"il":2,"param":2}
{"il":3,"succ":1}
{"il":4,"imax":[2,3]}
{"il":5,"max":[2,3]}
{"il":6,"param":2}
{"ie":0,"sort":4}
{"ie":1,"sort":5}
{"const":{"name":3,"us":[1,2]},"ie":2}
{"axiom":{"isUnsafe":false,"levelParams":[1,2],"name":3,"type":0}}
{"def":{"all":[4],"hints":"abbrev","levelParams":[1,2],"name":4,"safety":"safe","type":1,"value":2}}
```

| Levels of `X` | `T.type = 0` · `Sort (imax b (a+1))` | `T.type = 1` · `Sort (max b (a+1))` |
| --- | --- | --- |
| `[1,2]` | accept | reject |
| `[1,6]` | reject | accept |

Levels 2 and 6 are separate objects for `b`. Lean's `kernel/level.cpp:268–275`
keeps the old node if its children are pointer-identical. Substituting 6
triggers `mk_imax`, which simplifies to `max` because the right side is a
successor. The 4.37 normalizer sorts a raw `max` but can leave the `max`
produced while normalizing `imax` unsorted. Orleans already tests that
[last distinction](kernel/src/level.rt#L637).

[`Levels::new`](kernel/src/level.rt#L76) interns 2 and 6 together.
[`instantiate_at`](kernel/src/level.rt#L339) then sees identical children
in both rows. A checker using only those ids loses the distinction in both
directions, including a **false acceptance**. Always rebuilding fails the
other row. Preserve object identity through substitution wherever Lean
observes it, alongside the structural key for equality. Cover generated
levels too. Make all four cells regression tests before trusting K0.

## 2. Specify the path from file to kernel

**Blocks the environment and scheduler (§§2, 4.1, 5, 7).** Port
`LeanChecker.lean:61–91` and `Lean/Replay.lean:74–197` alongside
`kernel/environment.cpp`. Add both Lean files and `Lean/Util/FoldConsts.lean`
to the paths tracked in [references.lock](references.lock). The current
paths miss changes to which declarations the kernel receives.

The reader checks that a constant's **name** exists and its levels are
available ([store.rt](term/src/store.rt#L253)). Lean builds a map, follows
dependencies and reconstructs declarations. These are 4.37.0 results.

| Input, with names and expression ids already in scope | Lean result | Design consequence |
| --- | --- | --- |
| `axiom x : A` before `axiom A : Prop` | Accept | A file prefix is the wrong environment. |
| Omit `A`, or give `A` itself as its type | Reject | Exposing the whole map would also be wrong. |
| `def x : Prop := Prop`, marked partial, then safe in a second file | Accept partial, reject safe | Replay skips partial and unsafe roots. |
| First inductive block of `Lean.ndjson` with only `List.numIndices` changed from 0 to 12 | Accept | Use the regenerated inductive information. A blanket comparison would reject this file. |

Define one serial replay order and the environment visible at each step.
Include the special dependencies for string reduction, the joint addition
of the four quotient constants, mutual inductives and postponed constructor
and recursor comparisons. In 4.38-rc2 replay also compares the regenerated
inductive information (`Lean/Replay.lean:135–139`). Keep these differences
in the version rules. Never let another declaration reduce with an unverified
recursor supplied by the file.

The atomic counter can still hand out work in file order once the necessary
environment is available. Give each job a replay position, its block and
its source position. Treat the first error in file order as an Orleans
diagnostic convention. A job blocked by a bad dependency cannot establish
an independent failure. Compare serial and parallel results with a delayed
dependency, a cycle, a forged recursor and two independent errors.

## 3. Decide what a nonstandard prelude means

**The fallback in §4.4 can change both verdicts.** I kept the first 142
lines of `Lean.ndjson` through the real `Nat` block, then appended the
following declarations using literal nodes for the numbers and an
`abbrev` hint for the definition.

```lean
def Nat.add (x y : Nat) : Nat := x
axiom P : Nat → Prop
axiom p : P 1
theorem test : P (Nat.add 1 2) := p
```

Lean 4.37 **rejects** this and **accepts** the variant with `p : P 3`.
`kernel/type_checker.cpp:660–689` recognizes the constant by name.
Ordinary unfolding gives 1 and reverses both answers. Both files pass
`orleans stat`. The Arena explicitly sets `bad-prelude/` apart from the
official checker. Its expected results need a separate label.

I recommend **decline with a specific reason** when the standard prelude
needed by a primitive cannot be established. Document that domain in §2.
Prove or check the required definitions and dependencies without assuming
the operation being validated. Testing fixed arguments, as slean FR63 does
for some operations, cannot establish equality for all inputs. If Orleans
offers ordinary unfolding for other preludes, give it a separate contract.

## 4. Specify the state that K1 must reproduce

**Correct the port map (§§4.1–4.3, 6, 8).** There is no
`kernel/equiv_manager.cpp` in v4.37.0. The comment in
`kernel/type_checker.h:33–41` explicitly rules out transitive closure.
Lean's comparison procedure is incomplete. Success on `(a,b)` and `(b,c)`
does not license returning success on `(a,c)`. Remove the equivalence manager
from both §§4 and 6. Write down a short table for each version.

| State | v4.37.0 rule to preserve |
| --- | --- |
| Expression keys | `expr_eq_fn.cpp:61–112` ignores binder names and binder info for ordinary `==`. It compares metadata and `let`'s `nondep`. Preserve original fields for operations that inspect them. |
| Inference | `type_checker.cpp:318–348` separates inference from checking. A hit in the first cannot discharge the second. |
| Reduction | `whnf_core` can read a full result in cheap mode. Cheap calls cannot populate that table. Some full calls return before insertion (lines 456–538). Keep `whnf` separate. |
| Conversion | Record success at the `is_def_eq` wrapper. Record failure only for the specific same-definition argument comparison (lines 1006–1018, 1216–1220). |
| Lifetime | Follow each construction of a Lean `type_checker`. A safe definition shares one for its type and body. Many questions inside an inductive block get fresh ones (`environment.cpp:185–190`, `inductive.cpp:202–222,845`). |

Keep K0's substitution and structural comparison independent of K1's key
code. Test readback under binders, lifted open substitutions, partial
application, forced hash collisions, two different closures for the same
term, and distinct fresh variables of identical type. Compare matched
queries under a consistent renaming of fresh variables. For cache debugging,
replay from the same prior state in isolation. Recomputing in the live
checker can change later hits, and a cheap reduction may legitimately
compute less than a previously cached full reduction.

**A rejection replay protects only one direction.** If K1 accepts a bad
declaration, §4.3 never calls K0. Keep K1 experimental until it meets §2's
proof or comparison requirement on the accepting path too. A proof for a
fast path must cover relevant later cache observations and exceptions as
well as the immediate answer. For example, skipping proof irrelevance can
skip inference and comparisons that would have populated the tables.

On a K1 failure, replay the whole affected check from fresh state with K0
and the same verified dependencies. Publish `fetch_min` only after
confirmation. Otherwise a provisional failure can cancel a later real
failure, then disappear. Fail differential tests on any disagreement.
In a release build, finish with K0 if it can decide the file. Propagate a
limit as a decline. Test a reversed failure at job 5 and a real one at 9.

## 5. Establish store invariants before optimizing placement

**Validate data even when the kernel discards it (§§3, 8).** I changed a
well-typed `letE.name` from 1 to 99 in a file with only two named entries.
The [decoder](export/src/record.rt#L742) discards it. Both files read
successfully, but 4.37 fails parsing the second with `Name not found 99`
(`LeanExport/Parse.lean:211–224`). Require and resolve all mandatory fields
before discarding any. Test malformed unused records too. Separately,
[`decl_of`](term/src/store.rt#L379) can be shorter than the names array.
Pad it at freeze or bounds-check lookup, including a file ending in a new
name with no declaration.

**The mask already loses information.** [`bvar(32)`](term/src/store.rt#L239)
has mask zero. After [one binder](term/src/store.rt#L287) with a closed
domain, the body now reads slot 31, but the mask is still zero. Even
`loose <= 32` at the root cannot certify the mask. Carry an explicit
inexact flag through the parent nodes and fall back to the full environment
or an exact traversal. Test two environments differing only at slot 31.
For the 16-bit loose range, give 65,536 an escape representation. Wrapping
it to zero could make an open term appear closed.

**Prove exclusive writes before indexing by input ids.** Assign disjoint
output ranges by prefix counts and check each encoded id against its
expected position before writing. Apply the same discipline to list,
text and cold-field offsets. Read only completed earlier windows and
earlier local nodes until the join. Then finish deferred nodes in order.
Test duplicate ids across chunks, out-of-range ids, and references that
become valid only at the end of a chunk. Compare every field with serial
placement at multiple split points. The 45% deferred figure measures
terms, so it does not predict the fraction of CPU time saved.

## 6. Keep proof bodies resident for the first release

Two independent problems rule out dropping a proof at its theorem (§§3, 5).

1. **Unfolding.** In 4.37 `constant_info::has_value()` includes theorems
   (`kernel/declaration.h:447–449`). `is_delta` and `unfold_definition_core`
   use it (`type_checker.cpp:543–570`). A later constant reference can
   require the body without a direct expression edge. This changes in 4.38.
2. **Sharing.** I walked the 13,014,199 expression ids of the local
   `Lean.ndjson` backwards, propagating root ownership to children. All
   types, non-theorem values and recursor rule right-hand sides were
   permanent roots. I marked each of the 83,142 theorem values separately.

| Direct expression reachability | Distinct ids |
| --- | ---: |
| Reachable from a permanent root | 4,378,717 |
| Only from one theorem value | 7,598,803 |
| Only from two or more theorem values | 1,036,679 |

These are node counts. They give no estimate of reclaimable pages. Even
with opaque theorems, a page must outlive its last consumer, including K0
replay. Specify how mixed pages, stable ids and reloading work before
claiming memory savings. The file backing used by aitp matters here.
[UPSTREAM.md](UPSTREAM.md) records the current Rattle limitations.

## Decisions on §10

| Question | Recommendation |
| --- | --- |
| 1. Two kernels | **K0 first.** Keep one set of versioned checking rules where practical, with independent term operations. Lean remains the judge of shared code. |
| 2. Closures | **Yes, conditional on readback and state equivalence.** Distinguish structural equality, identity tests and definitional equality at each call site. Time K0 before estimating the gain. |
| 3. Rejections | **Yes, repeat failures.** Confirm before cancellation and count reversals. Run both directions in differential tests. |
| 4. Declines | **Yes, as documented coverage gaps.** Report reason and count by version. Separate malformed input, kernel rejection, unsupported input and crashes. Require zero declines on the named benchmark exports. |
| 5. Version | **4.37.0 first.** Pin the exact oracle and format pair. [The reader](export/src/read.rt#L192) tests a `3.1.` prefix and records the Lean string. Add an explicit supported-pair check before replay. Start 4.38 fixtures now. |
| 6. Layout | **Accessors now, 16 bytes as a separate experiment.** On this export four bytes per id saves 49.6 MiB before side tables. A dense four-byte side index alone consumes that entire saving. Measure peak RSS and total check time. |
| 7. Target | **Beat slean first.** Keep Gruszka as the next target under G1. `SK_SESSION_DECLS=1` isolates one cost and cannot establish verdict parity. |

## Suggested order for §11

1. Add the pinned oracle runner and regression cases above. Record the
   input digest, Lean revision, `LEAN_NAT_MAX_SIZE`, exit code and failure
   stage. Fix the level distinction and reader validation first.
2. Build serial replay and K0 on self-contained examples. Include small
   inductives early. Checking definitions against imported, unchecked
   recursors is useful for debugging only. Resolve the `num-bigint` and
   `num-traits` blockers in [UPSTREAM.md](UPSTREAM.md) before promising
   full literal coverage.
3. Establish serial K0 verdicts on both **4.37** exports and the applicable
   crafted files. Vary one thing per measurement, starting with layout,
   then parallel placement, scheduling and finally K1. Test worker counts
   1, 8 and 16 with forced delays. Include packing, reading and validation
   in end-to-end runs. Report wall time, CPU time, peak RSS, revisions and
   coverage beside interleaved minima and medians.
4. Qualify the pinned 4.38 replay and format together against its own
   exports and Arena cases. Revisit proof reclamation there. Keep each
   proposed shortcut only after its proof and a measured win.
