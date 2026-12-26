# Gruszka: how it infers over values (read 2026-12-25, commit 8600997709f9)

Read to learn why K1's first inference was slow (GOALS.md: 6.1 s where K0 takes 2.0 s on the
values of Init it accepted). Nothing was run. Lines are `src/kernel/tc.rs`.

**It has the same representation K1 tried**: the type of a lambda is a closure marked "the type
of" (`Val::CloI`, 835) over the lambda itself, and applying it infers the body again at the
argument (`bind_body`, 4858). What makes that affordable, none of which K1 had:

1. **Two modes.** `infer(term, env, levels, check)` (7113). Checking a lambda opens the whole
   chain of binders once, infers the body with `check = true`, and throws the body's type away.
   Every later inference of that body, at an argument, has `check = false`: no argument, `let`
   or level is checked, and an application's arguments aren't inferred at all.
2. **Inference remembered by what was read**: by (term, environment, levels), with closed terms
   under the empty environment; and by (term, the environment's entries the term reads,
   levels) for terms that read at most 63 variables. A result found while checking answers an
   infer-only question, never the other way.
3. **A table for the case that was quadratic** (`lam_type_record`, `lam_type_at`, 4928 and
   4889): when a checked lambda is the head of an application and its body's type has no free
   variable, that type is kept and given for any argument. Its comment: "Without it a ladder of
   n redexes, each body inferred again at its argument, costs n²".
4. **Checking against an expected type** (`check_against`, 11989) for a lambda that is an
   argument or a declaration's value: the binder is opened once and the body's type compared
   with the expected codomain; no type of the lambda is made.
5. **`let` binds**: type and value checked, the value's delayed argument pushed, the body
   inferred once (8039). No fresh variable.
6. **An application's type** walks syntactic Pis with a cursor (Pi term, environment, levels)
   and makes no closure for each argument; `whnf` only when the codomain isn't a Pi as written.
7. **No type context**: a bound variable's type is the type of its environment's value, kept
   with the value (`infer_val`, 8460).

**Where it is not Lean, so not for Orleans** (ASTRA-REVIEW2.md, section 6):

- A recursor's major premise is reduced to weak-head form whether or not it is a proof
  (`rec_rule`, 5898, step 3), after rule K and structure eta have had their turn. Lean doesn't,
  and rejects what needs it.
- Proofs are compared by their types before `whnf_core` (its documented deviation
  "ProofsComparedBeforeReduced"); lazy delta races unfolding against congruence under a budget;
  arguments in proof positions and arguments never read are skipped.
- Fresh variables are reused: a binder takes the first variable of its type not in scope.
- The caches by arena live for a session of several declarations.

**For K1**: points 1, 2, 4, 5, 6 and 7 are Lean's results reached with less work and can be
taken; point 3 only with the argument for why the type doesn't depend on the argument. The
order of `is_def_eq` and the recursor's rule stay Lean's.
