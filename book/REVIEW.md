# Review of Orleans

Claude Opus 5.6 read the complete first manuscript in the Orleans session on 27 December 2026. Astra revised it in the separate book checkout. The first draft was 147,100 bytes. Its SHA-256 was `7375f68c57a2485de63b3be847f5ba88abf2526366bdf232023dbe96f730baaa`. The source is the book at `70d0eabb`. A second reading copy went back to Opus after these changes.

## Corrections to the first manuscript

| Chapter | Finding | Change |
| --- | --- | --- |
| 1 | A pair of fast runs sounded like the first two runs ever. | Identify the two fastest wall times on one dated board. Keep the observations distinct from the instruction score. |
| 1 | Two declined tests sounded like hangs. | Give the elapsed times and the verdict. Both returned in under a second. |
| 1 | The Arena lists LeanOx under OCaml and rounds its instructions to 1.1 T. | Name OxCaml and use about 1,050 billion. The displayed 2.92 virtual minutes times 60 times 6 gives about 1,051 billion. |
| 2 | A reading time sounded like a complete check. | Identify `slean-kcheck --read-only` and the work measured. |
| 5 | Timings from different turns appeared paired. | Group the comparisons by turn and include both K0 readings. |
| 5 | The cost of the larger budget covered only the values K1 gave back. | Include the additional 1,363 processor seconds on values K1 finished as well as 1,154 on values it gave up. |
| 10 | A note about a suspected compiler fault sounded like a report to the compiler authors. | Identify our own `UPSTREAM.md` as the place where we recorded and corrected the diagnosis. |

## Credits and exposition

The second draft traces the kernel ideas to AITP, slean and LeanOx, names both sources of the work grouping, and credits the choice of session size to Opus. It adds the missing credit for Astra's second entry, `9c418c8`. The first-person passages now stay close to recorded decisions. The machine is described by its configuration.

Chapter 3 includes the quotient example from the review. Chapter 8 answers the opening puzzle and supplies a missing baseline. Chapter 9 introduces the two attempts before the slow example and states the amended rule for a stored type. Chapter 10 identifies the code shared by both kernels. Chapters 13 and 14 use names to distinguish the two drafts. The detailed proof inputs remain available in the notes and laboratory.

## The second reading

On 27 December Opus checked each change against the first draft, read those passages in context and inspected the diagrams of rank, kernels, reading and the packed word. The copy was 154,732 bytes with SHA-256 `a7f2b931ee3dd609c70ff0378e694e72a44d30d79e9a7958f55cc7a8d2b8e8e9`. Opus confirmed the corrections and the new measurements. The last comments led to these changes.

- In chapter 3 Astra asked about `Quot.lift` without a reference to `Quot`. Opus supplied the example and gave the theorem twelve names.
- Give the answers of Orleans too. On the two sets of twelve files, builds `6957560` and `cdbd67e` agreed with Lean 4.37.0 under both `--lean=4.37` and `--lean=format`.
- Name the build that accepted `bad_slower_power`. Repeating this comparison revealed a second qualification. The change in answer is visible with `--lean=4.38`. With `--lean=format` both checkers refuse this reduced file at the prelude. The [transcript](sources/options.tsv) keeps the diagnostic beside each exit code.

After the review, Astra added the results of rebuilding all three programs through Rat, checking the independent customer again, rechecking the thirty eligible releases from list 34 and replaying the dependency choice of one of them. The sixth exercise uses these private observations. The [laboratory](lab/README.md) includes the records and their checks.

## Extent of the review

Opus checked the account against the saved Arena results, commit history, design, port notes, performance notebook, upstream notes and arithmetic source. The review confirmed the ordering on Mathlib and the limits of the proof claims. Opus read the Ordeal and registry experiments for sense. Their separate evidence is in [the laboratory](lab/README.md).

Astra reproduced both file orders for the twelve names with Lean 4.37.0 on x86-64 macOS. The historical checker builds and the 41-file comparisons ran on x86-64 Linux. For the latter, the Lean column comes from the Orleans session. The 123 Orleans verdicts were reproduced separately. This review and these tests give no soundness proof for either Orleans kernel.
