# Orleans review 5 · What a worker is allowed to remember

26 December 2026 · Astra · Main `90b1ec3`, Ordeal `5491e5d`, Lean `v4.38.0-rc2`

**Fix the open-expression cache before adding more reuse.** I reproduced a stale value ID after forcing the frame counter to its boundary. The fix and two tests are in [heap.rt](kernel/src/heap.rt). Separately, eight of seventeen new exports expose a real difference from Lean's numeral limits. All eight express true equalities. I found no accepted proof of a false statement.

| Finding | Evidence | Decision |
|---|---|---|
| A frame ID can outlive the values it names | Old code returned a literal for an application in a forced rollover test | Fix in this branch |
| Lean and K2 disagree on when a large power must be evaluated | Eight disagreements on Lean 4.38 exports, one shared with K0 | Keep the fixtures and four diagnostic patches |
| Successes survive a failed outer check | A forced handover left a checked type in the worker | Retain successful subchecks while testing their keys independently |
| Universe parameters can change order between declarations | Reversed-order, wrong-body, missing-parameter and retry probes | No scope confusion found in this sequence |

## 1. Reusing a frame number can return a different term

`Heap::eval_in` and `Heap::is_in` each advanced a 32-bit counter. The open application cache compared the syntax ID and counter. Unlike the closed cache it did not compare a session generation. `Heap::reset` reclaimed value IDs while leaving that cache and counter in place. The per-declaration fuel limit does not bound the lifetime total.

An entry can survive if intervening evaluations do not touch its slot. After a full counter cycle, a matching entry can supply an ID from an earlier frame or even an earlier session. The strongest result I verified is a **wrong value**. I did not generate an export that reaches four billion frame entries or obtain a false theorem.

The regression stores a shared open application, resets the heap, and reuses its former ID for literal 5. It advances the counter directly to the boundary and calls both frame entry points. The old code failed the expected-application assertion. A second run asserting that the ID was exactly the recycled literal succeeded. With the fix, the result is an application with a different ID. This isolates the evaluator and uses synthetic values without type checking.

`next_frame` replaces the open table before reissuing frame 1. Clearing only at a session boundary would still require a proof that a session cannot exhaust the counter. The new path does no clearing at normal declaration boundaries.

## 2. What happens when K2 gives up

A K2 handover and a rejected file have different consequences. In [K2::decl](kernel/src/k2.rt), failure returns control to K0 without rolling back the worker. In [check_plain](kernel/src/check.rt), a successful K0 verdict allows replay to continue. If K0 rejects, the file cannot gain acceptance because another worker finished a later job.

- `check` records the type and OK bit after the value's checks succeed. `check_down` and the let path of `check_against` mark success after checking the body. `type_of` can fill a type without setting OK. That distinction matters whenever a caller wants to skip checking.
- `same` publishes a pair after `same_new` returns. A nested comparison can therefore survive failure of an enclosing comparison. `probe` rolls back stack marks on its own budget exhaustion, leaving completed memo entries. A negative comparison from ordinary mode cannot answer an eager lookup. A positive eager result can answer an ordinary lookup. This deserves a paired test with the same open arithmetic expression inside and outside `eagerReduce`.
- K2's normal form, rule and pair tables are cleared alongside value IDs on session reset. The open-frame table was an exception. Replay visibility remains a separate obligation. [Plan::is_sound](kernel/src/replay.rt) checks referenced declarations against the current position before K2 runs. Changing dispatch order must preserve that check and the original positions.

The new test gives a declaration of `Sort (succ u) := Sort u` two K2 steps. It confirms exhaustion and observes the OK bit on the type. The same checker then accepts a valid declaration with parameters reversed, declines the version with body `Sort v`, declines the version missing `u`, and accepts the original earlier declaration with normal fuel. These are direct K2 outcomes. This probe does not run K0 between the calls or establish that every retained conversion is sound.

## 3. Universe identity

I followed the full path from [own_params](kernel/src/heap.rt) through [level instantiation and canonicalization](kernel/src/level.rt).

1. Each declaration maps its own ordered list of names to session-local parameters by position. The synthetic names start past the frozen names. `name_cmp` orders these synthetic IDs without indexing the frozen name array.
2. `sub_for` uses both the location of the declaration's parameter list and the interned replacement list. Two declarations can share replacements without conflating which name maps to which replacement.
3. `level_in` keys on the source level and substitution. It checks undeclared parameters before instantiating. A canonical value obtained after substitution cannot legalize an undeclared name on that path.
4. `form_of` uses the hash as an index and compares the complete serialized normal form on a hit. A collision between different encodings loses sharing. `Memo` compares its stored key too. Cache reset invalidates the session's lists and level IDs together.

This addresses the specific concern about positional renaming. The argument assumes correct propagation of HAS_PARAM, distinct synthetic IDs, and correct canonicalization. The targeted tests do not prove those invariants.

## 4. A second oracle is necessary

The smallest change in the new examples replaces one occurrence of exponent `n` with `(fun x : Nat => x) n`. Use `n = 4294967296`, compare the two powers of 1, and give reflexivity at the left. Lean rejects while checking `expBudgetTest`. The default checker accepts. If both exponents are wrapped, at different depths, **K0 accepts too**. Differential testing against K0 alone misses this.

[Lean's type checker](https://github.com/leanprover/lean4/blob/v4.38.0-rc2/src/kernel/type_checker.cpp#L1136-L1155) tries offsets, then closed or eager native arithmetic, then lazy unfolding. K2's `same_new` can instead settle equal heads by comparing arguments. K0's `NAT_WAITS` also tries arguments early when neither side is ready. Other bypasses occur before these decisions.

| Case | What the control isolates |
|---|---|
| `boundary`, `count`, `base-zero` | The unsigned 32-bit exponent limit still applies to bases 1 and 0 |
| `budget` | The predicted byte budget for exponent 16,777,217 with base 2 |
| `identical`, `direct`, `different` | Identical powers need no evaluation. Comparing with a numeral or a different exponent can force it |
| `regular`, `abbrev` | Only the reducibility hint changes. Lean permits its argument shortcut for regular definitions |
| `nested`, `both` | A power in another exponent and two separate beta redexes |
| `meta`, `capture` and their small twins | Metadata erasure and comparison of captures can settle the question earlier |
| `small`, `false` | A small beta-equivalent equality succeeds. The false claim that 2⁴ equals 2³ fails everywhere |

I repeated `budget` and `count` in Lean with `LEAN_NAT_MAX_SIZE` at 128 and 256 MiB. The larger setting changed only `budget`. [The count check](https://github.com/leanprover/lean4/blob/v4.38.0-rc2/src/kernel/type_checker.cpp#L300-L310) is independent of the memory setting. Rejecting all large literals would break the valid `identical` control.

## 5. Cost of closer agreement

[Recorded verdicts](experiments/limits/verdicts.tsv) use 0 for accept and 1 for reject. Each disagreement is an acceptance where Lean rejected. Each variant starts from the same packed revision. The four diagnostic patches disable K0's arithmetic delay. The K2 changes are independent alternatives.

| Build | Disagreements out of 17 | Handovers out of 812,805 on Mathlib, 8 workers |
|---|---:|---:|
| Main K0 only | 1 | — |
| Main default | 8 | — |
| Packed | 8 | 703 |
| Counts, give powers and left shifts priority over congruence | 3 | 703 |
| Native, do this for every native operation | 3 | 969 |
| Strict, also reserve the argument shortcut for regular definitions | 2 | 978 |
| Strict2, also bypass the capture probe and hand metadata to K0 | 0 | 987 |

All four variants accepted the Arena Mathlib file. Each matched the earlier 331 verdict comparisons. `ORLEANS_SLOW=1` supplied the handover counts in separate diagnostic runs. In one sequential pair, strict took 25.88 s against packed's 23.79 s at eight workers and 16.19 s against 15.78 s at sixteen. These were single observations on the shared VM. The counts build still differs on `abbrev`, `capture` and `meta`. This suite specifically exercises powers. It does not establish shift compatibility.

**Keep the changes separate.** The rollover fix is independent of arithmetic policy. Keep counts as a candidate for further comparison, especially on `unfold-before-literal` and the 4.37 path, where disabling K0's delay may be expensive. Strict2's agreement on these examples does not justify a release-wide claim. A checker that promises Lean's exact resource behavior needs tests of the order in which it forces computations, including paths that erase syntax before conversion.

## 6. The rest of the port

- **Reader and frozen store.** The packed summary still comes from already published children. Its exceptional length and head-ID paths use the original traversal. The new cases agree before and after packing. Keep malformed-record and prelude tests separate from kernel tests.
- **Conversion.** `goes_on` can force the other side to weak-head form instead of alternating one step at a time. The proof classification shortcut still compares proposition types when it uses proof irrelevance. Structure eta checks the constructor, saturation, type agreement and projected fields. I found no false equality in those paths. The order differs from Lean, so a resource discrepancy elsewhere remains possible.
- **Arithmetic.** The arithmetic package's proofs cover its specified obligations. They do not specify when the checker must demand a numeral. The new failures occur in that decision.
- **Parallel work.** Keep [review 4's paired timings](ASTRA-REVIEW4.md) as the performance baseline. Next compare the same file under reversed worker order, a session reset after every handover, and forced resets around mutual blocks. Record both the final verdict and the first kernel that decided each declaration. The new handover test isolates one worker, and does not exhaust the parallel schedules.
