# K1 as a rescue inside `is_def_eq` (2026-12-25): taken out, kept to read

Not built and not part of the workspace. `k1.rt.txt` was `kernel/src/k1.rt`: conversion over the
values of `kernel/src/value.rt` (unfolding, projections, recursors on constructors, literals).
`rescue.diff` is what joined it to K0 at commit 3b726c6.

Why it is out: it reduced a proof that is a recursor's major premise, which Lean doesn't, and so
accepted a theorem that Lean rejects (ASTRA-REVIEW2.md, section 6; `proof.ndjson` in
`tests/review2`). The measurements are in GOALS.md, "K1 as a rescue".

What it is for now: the start of K1 as a checker of whole declarations beside K0, by Lean 4.38's
rules, whose verdict is compared with K0's and never published.
