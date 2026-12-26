# Orleans review 2

25 December 2026 · [DESIGN.md](DESIGN.md) revision 2, K0 at `3b726c6` and the K1 work in progress

**Restore a trustworthy K0 before using it to judge K1.** The release build at `3b726c6` accepts
files that both supported Lean checkers reject, including a theorem using the standard prelude.
It also rejects valid Lean 4.37 exports. I reproduced these with all experimental switches
unset. The K1 experiment has a separate false acceptance.

| Priority | Change | Test that should pass |
| --- | --- | --- |
| P0 | Match Lean's numeral limits | Both versions reject the first exponent above the limit and accept the boundary |
| P0 | Decode fields by record kind and version | An extra field cannot turn a failing safe definition into a skipped one |
| P0 | Port the 4.37 quotient wrapper | Replay sees the same roots as `leanchecker` and performs its final check |
| P0 | Remove the extra negative conversion cache from the reference path | All 45 non-quotient history cases agree with 4.37 |
| P0 | Separate diagnostic runs from whole-file verdicts | A partial check cannot print `accepted`. Zero threads gives a usage error |
| Before merging K1 | Run it in isolation and require independent confirmation | Changing the fuel or setting `ORLEANS_K1=0` cannot change a verdict |

The parts I would keep are the frozen expression graph, distinct level objects with structural
keys, fresh locals, the separation of inference and checking, and computing replay order before
scheduling. All eight level identity and sharing cases from [review 1](ASTRA-REVIEW1.md) now
agree with Lean. The dependencies, partial definitions and redefined `Nat.add` cases also agree.
The most valuable addition is a set of small exports one can change by a single field.

## 1. A standard-prelude false acceptance on both versions

[check.rt](kernel/src/check.rt) at `3b726c6`, lines 65–66 and 1854–1903.
Generate this file with each matching Linux toolchain. Save the following as `Pow.lean`.

```lean
import Lean
import LeanExport.Basic
theorem expBudgetTest : Nat.mod (Nat.pow 2 123) 2 = 0 := rfl
open Lean
run_meta do
  LeanExport.dumpEnv (← getEnv) (some [`expBudgetTest])
```

```sh
lean Pow.lean > small.ndjson
sed 's/"natVal":"123"/"natVal":"16777216"/' small.ndjson > limit.ndjson
sed 's/"natVal":"123"/"natVal":"16777217"/' small.ndjson > over.ndjson
leanchecker --from-export over.ndjson
orleans check over.ndjson 1
```

| Exponent | `LEAN_NAT_MAX_SIZE` | 4.37.0 and 4.38.0-rc2 | K0, both formats |
| ---: | --- | --- | --- |
| 123 | unset | accept | accept |
| 16,777,216 | unset | accept | accept |
| 16,777,217 | unset | reject | **accept** |
| 123 | 512 | reject | **accept** |

Lean charges one machine word for a scalar. On x86-64 the base 2 costs eight bytes, so the
default 128 MiB permits 16,777,216 in this check. K0 charges one 32-bit limb and hard-codes
the default. The modulus keeps the expected answer at zero. Lean refuses the intermediate
power before computing it, even though the equality is true.

**Port the size policy separately from the arithmetic.** Match `lean_nat_size_in_bytes` and
the operation-specific test sites in `kernel/type_checker.cpp` (4.37 lines 287–313, 608–680,
4.38 lines 310–335, 657–737). Lean checks a product after multiplication, while K0 bounds it
by the sum of input lengths. Left shift uses another estimate. Exercise scalar, heap, odd
limb count and carry boundaries with a small configured limit. Record the effective limit
alongside the verdict. Until a limit is supported, decline runs requesting it.

## 2. A field from another record can disable checking

Start with [safety-safe.ndjson](tests/oracle/safety-safe.ndjson). It declares `x : Prop := Prop`.
Both oracles and K0 reject it. Change only its last line as follows.

```sh
sed 's/"safety":"safe"/"isUnsafe":true,"safety":"safe"/' \
  tests/oracle/safety-safe.ndjson > extra.ndjson
```

**K0 accepts the edited file.** Lean 4.37 ignores the extra key and rejects the definition's type. With the
3.2 header from the 4.38 export, Lean rejects the unknown key and K0 again accepts. I also
reproduced this with an `isUnsafe` field on a theorem.

[record.rt](export/src/record.rt#L185) checks a subset of required fields. Its
[flags function](export/src/record.rt#L444) merges `isUnsafe` and `safety` without knowing the
record kind. [Replay](kernel/src/replay.rt) then correctly skips what it was told was unsafe.
The same decoder accepted each of the following edits. Both Lean versions failed to parse them.

- Delete `isUnsafe` from the first axiom in [order-later.ndjson](tests/oracle/order-later.ndjson).
- Delete `all` from [safety-partial.ndjson](tests/oracle/safety-partial.ndjson).
- Append `{"ie":2,"mdata":{"expr":0}}` to `order-later.ndjson`. Adding `"data":4` also fails in Lean.

Give each tag a required and allowed key set. Interpret only that tag's fields. For 3.1,
ignore extra fields exactly where its parser does. For 3.2, report unknown and missing keys
as malformed where the oracle does. Validate discarded fields, including metadata, before
dropping them. Keep the parallel decoder by selecting the schema from the header or by
retaining the seen-key mask until resolution. Generate field-deletion and field-insertion
tests for every tag, including unused records.

## 3. Quotients must follow the command-line wrapper

In 4.37, keep only the header of `safety-safe.ndjson` and append these four lines.

```jsonl
{"ie":0,"sort":0}
{"in":1,"str":{"pre":0,"str":"Quot"}}
{"in":2,"str":{"pre":1,"str":"lift"}}
{"axiom":{"isUnsafe":false,"levelParams":[],"name":2,"type":0}}
```

K0 accepts. Lean 4.37 prints an initial acceptance, then fails its quotient post-check and
**exits 1**. I got the same result for `mk` and `ind`. Lean 4.38 accepts the plain axiom.
There is also a normal quotient export in the appendix, `quot.ndjson`. Lean 4.37 rejects it
while replaying `thm` with unknown constant `Quot.lift`. K0 accepts it.

The missing step is in `LeanChecker.lean:61–91` at v4.37.0, outside `Lean/Replay.lean`.
It removes `Quot.mk`, `Quot.lift` and `Quot.ind` by **name** from the replay map, even if the
record claims another kind. A reference to a removed name cannot trigger early initialization.
The wrapper then checks each supplied quotient name against the final environment.
[replay.rt](kernel/src/replay.rt) lines 616–645, 713–722 and 847–861 instead schedule the
records separately. [inductive.rt](kernel/src/inductive.rt#L2300) checks the package when a
quotient record runs, which misses the plain axiom entirely.

Keep the original map for the post-check, filter both roots and dependency lookups in the
4.37 replay map, and publish all four kernel declarations at the single initialization point.
Keep the 4.38 rule separate. Test the same cases against both wrappers and use the final exit
status even if the first line looks successful.

## 4. The counterexample requested in DESIGN §7

**Remove `Checker::failed` from K0.** Its extra early return at
[check.rt](kernel/src/check.rt) lines 2530–2543 changes the verdict even with the
`levels.parted` guard. Keep Lean's own much narrower `m_failure`. This is a measured
regression on 4.37. I have no corresponding 4.38 counterexample for this cache.

The appendix builds `control.ndjson` and `history.ndjson`. They differ by a preliminary
comparison in one theorem. The source calls the two proofs `[learn, equal e gx]` and
`[cheap e, learn, equal e gx]`, with `e = castFuns gQ`. The first step in the longer proof
tries a comparison inside an argument that the outer definition discards. The step succeeds
even though the inner comparison failed.

1. The two functions `s` and `t` have convertible domains. Comparing their bodies opens a
   variable with the **right** domain (`is_def_eq_binding`, lines 1948–1973). One direction
   lets an equality recursor compute. In the other direction it stays stuck.
2. The `learn` step establishes `s = t` in the successful direction. Lean remembers the
   success for both directions. Now the cast can compute.
3. K0's extra table can return a stale failure before `quick_is_def_eq` consults successes.
   A previously failing *outer* comparison can also depend on an inner pair just learned.
   Trying the direct positive table first would still leave that dependency unaccounted for.

I exported 43 accepted `addDeclCore` cases from slean's `conversion_remembered.lean` and five
order controls of my own. Three of the 43 fail the **export** oracle on `Quot.lift` as in §3.
The table isolates the remaining 45, all accepted by `leanchecker --from-export`.

| One-thread release build | Accepted | Wrongly rejected |
| --- | ---: | ---: |
| Before the extra cache, `319f094` | 45 | 0 |
| Reviewed K0, `3b726c6` | 23 | 22 |
| Same revision, only make the failure key directional | 24 | 21 |
| Same revision, only bypass the early return on a failure hit | 45 | 0 |

For the five controls I used a regular `skipF : funs → Nat` returning zero. Let `a` prove
`skipF t = skipF s` by reflexivity after unfolding, `b` be `learn` and `c` prove `t = s`
by reflexivity on `t`. K0 passes `[a]`, `[b]`, `[b,a]` and fails `[a,b]` and `[a,b,c]`.
The directional key still fails `[a,b,c]`. Exact object IDs, the eager bit and a fresh
checker per declaration do not make repeated failure stable within that declaration.

Rebaseline the slow Mathlib slices with the extra lookup disabled. Keep the published speedup
as a measurement of the experiment. For any replacement, demonstrate why **every** change
to conversion state between the two calls preserves the answer. Complete comparison of
universe levels alone supplies no such argument for term conversion in §15.

## 5. Separate full checks, partial runs and version selection

- `ORLEANS_ONLY=typo orleans check tests/oracle/safety-safe.ndjson 1` printed `accepted`
  and exited 0. [The worker](kernel/src/replay.rt) skips every nonmatch at line 958 and
  the final reduction starts with success. Move this filter to a diagnostic command,
  report matched and checked counts, and give a partial run a distinct result even on a hit.
- `orleans check tests/oracle/safety-safe.ndjson 0` exited **139** on both builds I tried.
  [main.rt](cli/src/main.rt) accepts zero. The reader creates at least one batch, but
  `uses` starts no gatherers, then indexes the empty `all` for the first span
  (`replay.rt:398–437`). Reject zero and nonnumeric values before reading. Enforce a
  nonzero worker count at the library boundary too.
- `Info::has_oracle` in [read.rt](export/src/read.rt#L35) is unused by `check`, which
  chooses by format prefix. On `level-identity-us2-type1`, I kept the 3.1 header's format
  and replaced its Lean block with 4.38's. K0 and 4.37 rejected, while 4.38 accepted.
  Using the full 3.2 header flips K0. Make the target explicit. Default to the two
  supported pairs in DESIGN §2 and decline mismatches under G5. Provide an explicit target for
  mixed-version corpora and record it in the result. Keep `stat` permissive.

## 6. K1 can make a rejected theorem pass

**Work in progress only.** I tested two K1 revisions, identified by the first
12 hex digits of `shasum kernel/src/k1.rt`, `4fe944598bd8` and `ff2f65139755`.
The committed `value.rt` evaluator alone does not enable this path.

The appendix builds `proof.ndjson`. In the source's notation, let `p = (fun x => x) Q`
where `Q` is a constructor proof of `Acc R ()`. The theorem claims `g p = 0` with 1,050
`Nat.succ` applications around each side and offers reflexivity on the left. The identical
wrappers make the comparison long enough to reach K1. I set `ORLEANS_K0_BUDGET=1`
(1,000 steps) so the test exercises both snapshots despite the default budget changing.

| Run on format 3.1 | Actual result |
| --- | --- |
| Lean 4.37, committed K0, either snapshot with K1 unset | Reject |
| Either snapshot with `ORLEANS_K1=1` | **Accept** |
| Either snapshot with `ORLEANS_K1=0` | **Accept** |
| Either snapshot with `ORLEANS_K1=2` | Diagnoses disagreement, then declines with code 2 |

K0's `inductive_reduce_rec` avoids reducing a proof major premise to weak-head form
(lines 1442–1447). K1's `k1_iota` forces it before inspecting the constructor. Even forcing
can beta-reduce the identity, exposing `Q` and allowing `g` to compute. The later snapshot
also calls `k1_whnf` on the result. The CLI maps every set value except `"2"` to mode 1,
and the experiment runs on 3.1 despite §15's 4.38-only scope.

**Keep K1 as a comparison tool for now.** Parse modes explicitly, exclude 3.1, and count
actual handoffs so a higher budget cannot make the test silently stop exercising K1.
Retain the unreduced argument and its environment until the recursor rule permits forcing.
Test proof and data majors both as constructors and behind beta, let and definition steps.

Mode 2 also needs an independent control. In the later `check.rt:2635–2697` the retry uses
the same checker after the interrupted K0 attempt and K1's own inference and unfolding.
Restoring depth and eager mode leaves table writes in place. Both the fast yes and the
confirmation branch can return before the normal success insertion. `renew` clears K0's
tables but the K1 tables clear only in `begin`. Run a whole declaration independently from
fresh state with each engine, record accept, reject, decline and exception separately, and
fail the test on disagreement. Only the clean reference run should publish a verdict.

## 7. What the existing tests establish

I built in isolated copies with `rat build --release` and ran the binaries in
`orleans-bench` on x86-64 Linux. The committed build was `3b726c6`. I ran the broader
suites on the first working snapshot with K1 unset and rechecked the main counterexamples
on the committed build. Source line numbers above refer to that commit unless marked K1.
The Linux oracles were 4.37.0 (`8ace68f13a4e`) and 4.38.0-rc2 (`f0762daa8872`).

| Existing inputs | Files | Both accept | Both reject | Orleans declined | Other |
| --- | ---: | ---: | ---: | ---: | ---: |
| Repository oracle cases | 19 | 9 | 8 | 2 | 0 |
| Gruszka and slean files in `/tmp/vec` | 710 | 263 | 245 | 193 | 9 |
| Arena, compared with existing `lean438.tsv` | 505 | 281 | 220 | 4 | 0 |

I found no opposite verdicts in these three suites. The new cases above are separate.
I ran Lean afresh on the first two suites, picking 4.38 for 3.2 and 4.37 otherwise, including
one file without metadata. Nine vector runs exceeded my 12-second Lean timeout. The four
Arena declines include one cached Lean timeout. The Arena comparison uses its 4.38 results
even for five 3.1 headers. These are corpus comparisons, with synthetic and older versions
included. The 21 `bad-prelude` disagreements with Arena policy still matter separately.
The local declines are `let-name-99` and `list-block-indices-12`.

The snapshot accepted both `Lean.ndjson` and `Lean438.ndjson` with four threads.
The isolated build bypassing the extra failure lookup accepted the Arena exports of
`Init.Prelude`, `Init` and `Std` with two. I did not rerun Mathlib or measure a speed ranking.
`rat test` passed all 14 tests. None exercises whole-file replay, inductive reconstruction,
conversion through `Checker` or CLI exit status directly.

### Make the comparisons fail when they should

- [oracle.sh](tools/oracle.sh#L35) uses the installed `/work/bin/orleans`. It diffs only
  the Lean columns, and a later successful command can hide even a failed diff. Build or
  require the intended binary, record its digest and the full input hash, compare outcomes
  and stages, and explicitly fail on a difference. The quotient example also defeats the
  current `*accepts*` stage classifier. Keep a reviewed list of allowed declines by case
  and reason. Add 3.2 cases and the reproducers here.
- [build.py](tools/arena/build.py) omits failed builds from the manifest and reports
  success. [orleans.sh](tools/arena/orleans.sh) uses inner joins and prints disagreements
  without failing. Require the same unique case IDs in every input. Fail on missing rows,
  crashes and verdict reversals. Report timeouts, declines and Arena-policy differences
  separately. Test the harness with a missing row and one deliberately reversed verdict.
- [bench.sh](tools/bench.sh#L75) times a pipeline ending in `cut`. A failed checker can
  win the minimum, with the last round's message attached. Save each exit code and output
  before formatting, alternate engines, retain each sample, and publish minimum, median,
  CPU time, peak RSS, revisions and load. Report unavailable counters explicitly.
  `fuzz` runs only `stat` and calls even a 3.2 malformed exit 1 a crash. Keep the byte
  mutations and add schema-aware mutations through `check` and the matching oracle.

## 8. Engineering priorities after the verdict fixes

**Separate visibility from validation.** [replay.rt](kernel/src/replay.rt) assigns `pos`
before workers start and schedules large jobs first. `Checker::find` can return a file
recursor as soon as its planned position is in scope, even while another job is still
validating its block. `major_induct` (`check.rt:1319–1328`) follows `.b` as if every skipped
node were a Pi. A later minimum over failed jobs cannot protect that earlier access.
This is a code-review risk, distinct from the reproduced zero-thread crash. Publish validated
block data for consumers or gate those jobs on block completion. Test a forged recursor with
a delayed producer and a heavy consumer at 1, 8 and 16 workers. Use replay order for the
first failure and report the file position alongside it. Update §8, which promises file order.
The separate stop load and store can raise the cutoff again in a race. Use atomic minimum
for pruning. The final minimum over workers already handles the result.

**Start the proofs at the store boundary.** `rat prove --offline --timeout 60` exited 1 on
`3b726c6`. The first open goal is `(head & 15) < 13` in [Node.kind](term/src/expr.rt#L79).
The comment assumes construction through `head` while the field is public. Make construction
private and carry the tag invariant on the type. Prove child order, list extents, name
coverage and exact masks next. Distinguish building, freezing and kernel preparation
(`check.rt:213–257` still fills side tables). Use checked offsets or `usize` for `Uses.at`.
The concatenated dependency lists can exceed a 32-bit count even when each file ID fits.

**Measure the cost of parallel planning separately.** `gather` allocates a `u16` stamp for
every term per worker and `own_u16` touches each page before the first claim. At the
[Arena census](LEAN-KERNEL-ARENA-RUST-LEADERS.md#L381) of 113,031,998 rows and 16 workers,
that alone is **3.37 GiB** by calculation. The small-job cap runs after planning. Cap gatherers
by available spans first. Compare a smaller gathering pool and sparse page allocation with
the existing code, including stamp wrap, peak RSS and end-to-end time. For shared universe
graphs test `u₀ = p`, `uᵢ₊₁ = max uᵢ uᵢ`. `has_undef_param` can visit the same subgraph twice
at each level. Memoize this predicate per parameter scope while preserving level identity.

**Keep structural representatives local to structural comparison.** I also built the later
`term.rt` experiment (`shasum` prefix `4aec42ecce59`). It preserved the 19 oracle results
and all 48 history results, including the mismatches. `canon_join` links the larger ID to
the smaller only after structural equality. This is a useful distinction from closing
definitional equality transitively, which would be wrong. Keep the original IDs for level
substitution and reduction. Measure maximum chain length and bytes per useful hit. A
single join involving the 86 millionth generated term grows this dense vector to about 328 MiB on one
worker, before spare capacity. Compare a sparse table on that slice before retaining it.

**Keep the closure experiment narrow.** The Mathlib slices in §15 justify measuring
substitution. Start on 4.38 with readback, partial application, proof majors, forced hash
collisions and variables at slots 31, 32 and 64. Compare the same declaration with the
same fresh-variable discipline. Count terms made, arguments forced, environments retained,
fallback cost and changed outcomes. Revisit masks and interning only with those counts.
In the later snapshot, `k1_same_at` tries congruence before unfolding and uses declaration
index to choose a side. Lean uses reducibility hints. Test permutations of
independent declarations before trusting this strategy.

**Bring the project record up to date.** [PORTS.md](PORTS.md) still calls the kernel
unstarted. [DESIGN.md](DESIGN.md) calls the level rebuild pending and gives conflicting
guidance on prelude checks. [GOALS.md](GOALS.md) records working K0 and the different
Arena policy. Keep one current table of supported targets, default behavior, known declines
and experimental switches. Map each implemented module to its tagged Lean source,
including `LeanChecker.lean`, and include the slean conversion fixtures in
`references.lock`'s watched paths. As proof boundaries settle, separate the numeral policy
from [nat.rt](kernel/src/nat.rt), conversion from inference, and quotient replay from
inductive construction. Update stale comments on arithmetic and nested blocks as part
of those changes.

**My next checkpoint would be a clean K0 run** on the examples here and the existing suites,
followed by both named benchmark exports with the extra cache disabled. Preserve the new
verdicts as regression tests before measuring any K1 gain.

## Appendix · Reproduce the conversion cases

Run the following command in a scratch directory with the slean checkout available.
Save the Python block as `make.py` beside `input.lean`. The script changes how the
fixture reports results, then builds the K1 negative test from one exported expression graph.

```sh
git -C "$HOME/src/lean/slean" show \
  834615fb6958:ports/slean-kernel-lean/tests/data/conversion_remembered.lean > input.lean
```

```python
import json, subprocess
from pathlib import Path

s = Path("input.lean").read_text().splitlines()
assert "IO.println" in s[73]
s[73] = '''  if let .ok env := r then
    IO.println s!"--BEGIN {label}"
    LeanExport.dumpEnv env (some [`thm])
    IO.println "--END"'''
Path("History.lean").write_text("import LeanExport.Basic\n" + "\n".join(s) + "\n")
out = subprocess.check_output(["lean", "History.lean"], text=True)
cases = {}
for chunk in out.split("--BEGIN ")[1:]:
    label, body = chunk.split("\n", 1)
    cases[label] = body.split("--END")[0]
for name, key in [("control", "a cast: learned"),
                  ("history", "a cast: compared, learned"),
                  ("quot", "a quotient's function: learned")]:
    Path(name + ".ndjson").write_text(cases[key])

rows = [json.loads(line) for line in cases["g Q = g ax"].splitlines()]
last = rows.pop()
assert last["thm"]["value"] == 283
def node(**kw):
    i = rows[-1]["ie"] + 1
    rows.append(dict(ie=i, **kw))
    return i
def app(f, a):
    return node(app=dict(fn=f, arg=a))
identity = node(lam=dict(binderInfo="default", body=1, name=63, type=223))
x, y = app(264, app(identity, 275)), 242
succ = node(const=dict(name=17, us=[]))
for _ in range(1050):
    x, y = app(succ, x), app(succ, y)
last["thm"].update(type=app(app(263, x), y), value=app(282, x))
with open("proof.ndjson", "w") as out:
    for row in rows + [last]:
        print(json.dumps(row, sort_keys=True, separators=(",", ":")), file=out)
```

Run `python3 make.py` with the 4.37.0 `lean` on `PATH`. The expression numbers are specific
to this fixture and exporter. The last edit constructs an identity lambda at type 223,
applies `g` (264) to that lambda applied to `Q` (275), and compares the result with zero
(242) under the successor chain. Nodes 263 and 282 are `Eq Nat` and `Eq.refl Nat`.

| Generated file | `leanchecker --from-export FILE` | `orleans check FILE 1` at `3b726c6` |
| --- | --- | --- |
| `control.ndjson` | 0 | 0 |
| `history.ndjson` | 0 | 1 |
| `quot.ndjson` | 1 | 0 |
| `proof.ndjson` | 1 | 1 |

On the experimental builds, repeat the last case with
`ORLEANS_K0_BUDGET=1 ORLEANS_K1=1 orleans check proof.ndjson 1`. Change the mode to `2`
to see the disagreement. Keep each generated export intact when reducing these examples.
Combining declarations or changing their names can change the replay order.
