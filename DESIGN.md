# Orleans kernel: design for review

Status: **proposed, not built.** Written 2026-12-25 for review before any of it is built. What
exists today is the reader, the frozen store and the universe levels (`GOALS.md`, status). The
four reviews this rests on are in `reviews/`.

## 1. What is being decided

How Orleans checks a Lean export: the store's layout, the kernel's structure, how it runs on
many cores, how it follows Lean's versions, and how it is tested and proved. Section 10 lists
the questions on which a reviewer's answer would change the design.

## 2. The contract

**Orleans gives Lean's verdict.** For a file that Lean's `leanchecker` of the file's version
accepts, Orleans accepts; for one it rejects, Orleans rejects. Orleans may *decline* (exit 2)
what it can't do within a stated limit, and never accepts by declining.

The method is the one agreed on 2026-12-25: **function by function.** Every kernel function
names the function of Lean's `src/kernel` that it ports and does its steps in its order. Speed
comes from the data under the functions, from laziness that can't be seen in a result, and from
parallelism; never from a different algorithm, unless that comes with a proof or stays behind a
comparison with the literal one (section 6).

Why so strict: in one week slean deleted its unproved shortcuts after a proof of `False`;
Gruszka shipped proofs of `False` from the same shortcut; three of the four Arena checkers read
have it too. The fast checkers are fast partly by what they haven't proved.

## 3. The store

Frozen after reading, shared by every thread without locks. Changes from what exists:

| Part | Now | Proposed | From |
| --- | --- | --- | --- |
| Term | 20 bytes: head, three operands, mask | 16 bytes: kind and flags (1+1), loose range (2), two operands, mask; binder name and info, `let`'s third operand and `proj`'s index in a cold table beside | slean DEC-20 (Mathlib peak 4.41 to 3.66 GB) |
| Proofs | among the other terms | a term reached only from theorems' values is marked at reading and its pages can be dropped once its theorem is checked | aitp (Mathlib in 0.8 GB), Gruszka's file |
| Ids | export id is the term's place | the same; ids that aren't places are declined, as Lean 4.38's reader does | Lean `Parse.lean` |
| Levels, names | interned | the same; levels get one id per content in the kernel (`Levels`, built) | |
| Hash index of terms | none | none; the exporter already shares, and the kernel hash-conses only what it makes | slean DEC-15 |

Reading stays two stages. Decoding is parallel today. Placing becomes parallel: each thread
writes its chunk's terms at their ids and builds loose range and mask for those whose children
are built; the rest wait for file order. Measured on Lean.ndjson with 4 MiB chunks: **45% of
terms wait** (6.7% have a child in another thread's chunk; the rest depend on one that does), so
the second pass is real work and the gain is bounded. Names, levels and declarations stay on
the thread that works in order.

## 4. The kernel

### 4.1 Modules, each after one file of Lean

| Orleans (`kernel/src`) | Lean (`src/kernel`) | Functions |
| --- | --- | --- |
| `level.rt` (built) | `level.cpp` | `mk_max`, `mk_imax`, `normalize`, `is_equivalent`, `is_geq`, `instantiate` |
| `term.rt` | `expr.cpp`, `instantiate.cpp`, `abstract.cpp`, `replace_fn.cpp` | `instantiate`, `instantiate_rev`, `abstract`, `lift_loose_bvars`, `instantiate_lparams`, `head_beta` |
| `env.rt` | `environment.cpp`, `declaration.cpp` | lookup of a constant as of a declaration; `add_decl`'s checks by kind |
| `infer.rt` | `type_checker.cpp` | `infer_type_core` and its cases, `ensure_sort_core`, `ensure_pi_core`, `check` |
| `whnf.rt` | `type_checker.cpp` | `whnf_core`, `whnf`, `reduce_recursor`, `reduce_proj`, `unfold_definition`, `reduce_nat`, `reduce_native` (by version) |
| `defeq.rt` | `type_checker.cpp`, `equiv_manager.cpp` | `is_def_eq_core`, `quick_is_def_eq`, `lazy_delta_reduction`, `is_def_eq_proof_irrel`, eta, unit-like, `is_def_eq_app`, the equivalence manager |
| `inductive.rt` | `inductive.cpp` | `add_inductive`: checks, recursor and rules made and compared with the file's; nested types |
| `quot.rt` | `quot.cpp` | the four `Quot` constants are Lean's own |
| `literal.rt` | `type_checker.cpp`, `runtime/mpz` | `Nat` and `String` literals; big numbers by `rox:num-bigint` from the den |
| `rules.rt` | (differences between releases) | one switch per rule that differs, chosen by the file's Lean version |
| `check.rt` | `environment.cpp` | one declaration; the pool that checks many |

### 4.2 What a term is while checking

Lean's kernel substitutes: it instantiates a binder's body with a fresh free variable, and its
caches are keyed by terms. Ported literally that costs what Lean's kernel costs (20 CPU-minutes
on Mathlib against slean's one). The proposal keeps Lean's functions and changes only what an
"expression" is:

- **A checker's expression is a closure**: a term of the store (or one the worker made) with an
  environment for its loose variables and a list of levels for its universe parameters. It
  *denotes* exactly one Lean term, the one that substitution would have built. Substitution is
  never done eagerly; `instantiate` extends an environment.
- **Every function of 4.1 is written over closures** and does Lean's steps in Lean's order on
  what they denote.
- **Caches are Lean's, keyed as Lean keys them: by the denoted term.** Two closures of one
  denoted term must hit the same entry and two of different terms must not, since a hit or a
  miss changes what Lean does next. This needs one canonical key per denoted term (slean's FR87,
  which it proved; hash by structure with the height, then full comparison).
- **Free variables are always fresh.** A counter for each declaration, never reused, never
  shared by two binders. This is the one rule that both `False` proofs broke.
- **Nothing crosses declarations.** A worker's arenas, tables and counter are emptied before the
  next declaration; what stays is capacity. The frozen store and the canonical levels are the
  only shared state.

What may differ from Lean without being seen: when work is done (lazily), where memory is, and
which of two equal ids is held.

### 4.3 Two kernels, one of them the judge

- **K0, the literal kernel.** Substitution on hash-consed terms in a worker-local overlay,
  exactly as Lean does it, written for being obviously Lean's and not for speed. Small.
- **K1, the closure kernel** of 4.2, the one that is timed.

K0 judges K1: on every declaration of Lean.ndjson and Mathlib.ndjson and on every crafted
file, the two must agree on the verdict and, in a test build, on each `whnf` and each inferred
type up to the denoted term. K0 is also what a fast path falls back to (section 6) and what an
ill-typed declaration is checked with again before Orleans rejects, so that **a rejection always
comes from the literal kernel**.

### 4.4 Built-ins

Native `Nat` operations, literals and `String` are used only after the file's own definitions
are checked to be Lean's (slean FR63 and FR64, Gruszka's validation by equations), once, before
the parallel check. A file whose definitions differ is checked without the native paths.

## 5. Many cores

- Workers take declarations **in file order from one atomic counter** (slean DEC-26: Mathlib on
  64 threads 20.8 s to 14.6 s against namespace order).
- A declaration sees the constants declared before it in the file, by one comparison of
  declaration indices; the reader has already refused forward references.
- **The verdict is the first failing declaration in file order** (`fetch_min` on its index);
  later checks stop at their next poll, earlier ones finish.
- Each worker owns everything it writes. No locks, no shared tables.
- Proof terms are dropped behind the lowest declaration still being checked.

## 6. Where speed may come from, and the rule for it

Allowed without ceremony, because no result can differ: layout (16-byte terms, values with
their memo beside them, spines as shared prefixes, environments as runs), tables sized to the
cache and below their growth thresholds (hyperlean: 15.5%), laziness, parallelism.

**A fast path may only answer "equal" or "this is the weak head normal form", and only with a
proof in AnTT that Lean's functions give the same.** Otherwise it hands the question to the
ported function. Candidates, in the order to try, each measured before it is kept:

1. identity of closures, and agreement of two environments on the variables a term reads
   (exact sets only; slean FR10);
2. "surely no proof" from a constant's type (hyperlean's `sort_class`), which only skips a
   proof-irrelevance test that would fail;
3. `casesOn` going straight to its alternative (with Gruszka's 0.2.3 shape check);
4. a compiled evaluator for closed `Bool` and `Nat` terms (aitp's `fast_eval`);
5. rules derived from definitions (35% on reduction-heavy inputs, 0.1% on Mathlib).

Not to be built at all: reuse of variables; anything kept across declarations; remembered
failures beyond Lean's `m_failure`; budgets, probes and races of strategies; union-find over
values beyond Lean's own equivalence manager; an expected type pushed into a lambda.

## 7. Lean's versions

The file says its version. Format 3.1 (Lean 4.35 to 4.37) is read today; 3.2 (4.38) adds five
flags on inductive types and byte array literals (`reviews/2026-12-25-lean-4.38-format.md`).
The kernel takes the Lean version as a value and `rules.rt` holds every rule that differs
(slean does the same in `nbe/rules.rs`): for 4.38, complete level equality, wider unit-like eta,
eta of partial recursor applications, theorems opaque, `Quot` in `Sort (max 1 u)`, the flags
checked and not believed. `tools/references.sh status lean4` lists what changed in
`src/kernel` and `src/LeanExport` since the reviewed release.

## 8. Tests and proofs

- **The oracle is Lean.** `leanchecker` of 4.37 and of 4.38 in the bench container; every test
  is a file and Lean's verdict on it.
- Files: both projects' 710 crafted files, the Arena's about 500 tests, and the mutator
  (`tools/mutate.py`) turned from the reader on the kernel.
- K1 against K0 on everything (4.3). A build that computes every cache hit again and compares
  (nano-lean's `memocheck`).
- Proofs in AnTT, in this order: the store's invariant (every id in range, children before
  parents), so indexing needs no check; `Levels` (the laws that slean proved in
  `proofs/kernel-levels`); one key per denoted term; then each fast path as it is proposed.
  `rat prove` reports open goals for every package today.

## 9. Measuring and targets

Same container, same input, slean built `--release` there (`tools/bench.sh`), wall time on
16 CPUs and CPU time, minimum and median of interleaved runs.

| Checking Lean.ndjson | 1 thread | 8 threads |
| --- | --: | --: |
| slean 9e2e6eb, measured, rough | 67.6 s | 10.5 s |
| Gruszka 0.4.2, measured, rough | 14.0 s | 2.9 s |
| **Orleans, first target** | below slean | below slean |
| **Orleans, stretch** | below Gruszka | below Gruszka |

The first target is the goal as stated (beat slean). The stretch isn't promised: nobody has
shown Gruszka's speed with Lean's verdict, and how much of it survives when each declaration
starts empty is unmeasured (`SK_SESSION_DECLS=1` would say). The Arena (instructions on
Mathlib, Lean 4.38) is entered once format 3.2 is read.

## 10. Questions for the reviewer

1. **Two kernels.** Is K0 worth writing first, as judge and fallback, or should K1 be held
   against Lean's own `leanchecker` alone? K0 costs perhaps a quarter of the kernel's code and
   delays the first timing.
2. **Closures under Lean's functions.** Is "an expression is a closure that denotes one term,
   caches keyed by the denoted term" the right reading of function by function, or should the
   port be literal (substitution) throughout and accept Lean's own speed until fast paths are
   proved?
3. **Rejections only from K0.** Is checking a failing declaration twice acceptable? It costs
   nothing on a file that passes.
4. **Declining.** Fixed limits (nesting of levels past 4,096, ids that aren't places, a name
   written twice) decline. Is that acceptable where Lean itself would accept?
5. **Which Lean first.** The exports at hand are 4.37 (format 3.1); the Arena is 4.38. Build
   for 4.37 and add 4.38's rules after, or go to 4.38 at once?
6. **16-byte terms now or later.** The kernel is written against the store; changing the
   layout first avoids doing it twice.
7. **The stretch target.** Is beating Gruszka required, or is beating slean with Lean's
   verdict the goal?

## 11. Order of building, once this is agreed

1. Store: 16-byte terms and the cold table; proofs marked. Reader: parallel placing.
2. `term.rt`, `env.rt`, then K0: `infer`, `whnf`, `defeq`, `quot`, `literal`, for definitions
   and theorems; Lean.ndjson's non-inductive declarations checked on one thread.
3. `inductive.rt`; the whole of Lean.ndjson; the oracle and the crafted files in `tools/bench.sh`.
4. The pool (section 5); first timings against slean.
5. K1, held against K0; timings.
6. Format 3.2 and 4.38's rules; Mathlib; the Arena.
7. Fast paths, one at a time, each with its proof and its measurement.
