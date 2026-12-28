# Orleans

A checker for Lean 4 exports, written in [Rattle](https://github.com/anthropics/rattle).
It reads the ndjson that [lean4export](https://github.com/leanprover/lean4export)
writes and says whether Lean's kernel would accept it.

```sh
orleans check FILE [THREADS] [--lean=4.37|4.38|format]
```

It exits with 0 if every declaration is accepted, 1 if one is rejected, and 2 if
it declines the file. With `--lean=format` a file of format 3.2 is checked by the
rules of Lean 4.38 and one of format 3.1 by those of Lean 4.37, but it also accepts some true
files that Lean 4.37 refuses: where two levels are always equal and that Lean misses it, where two terms are
equal only by way of a third, or where that Lean comes to a theorem before the quotient that it needs.
`--lean=4.37` gives that Lean's own answer, and takes much longer.

## How it works

- The export is read by several threads into one flat store of terms, which is
  then frozen and read by every worker without locks. Terms that differ only in which
  loose variables they read share one representative, under which K2 keeps their values.
- There are two kernels. Each definition and theorem goes to
  **K2** first (`kernel/src/k2.rt`), which works on values: every term is evaluated to
  a node that is stored once, and a thread keeps its values from one declaration to
  the next. K2 accepts a declaration or gives it up; it never rejects one.
- What K2 gives up goes to **K0** (`kernel/src/check.rt`), a port of Lean's own kernel
  (`src/kernel` of Lean 4), function by function, working by substitution on terms.
  `PORTS.md` says which file each module follows. K0 starts each declaration from an
  empty state, checks inductive types and axioms, and is alone in rejecting. Of
  Mathlib's 812,805 definitions and theorems it is left with about 550. In an inductive
  type of format 3.2 it asks K2 first whether the types of the constructors and recursors
  are well typed.
- Lean refuses some numerals only because they are too large for it. Orleans's limit isn't
  exactly Lean's, so it accepts a few true equations between very large numbers that Lean
  refuses.
- `ORLEANS_KERNELS=k0` leaves everything to K0, as `--lean=4.37` does, and
  `ORLEANS_KERNELS=both` has both kernels check every declaration and says whether K2 accepts
  what K0 doesn't.
- Declarations are checked in parallel. The number of threads can change which of the two
  kernels accepts a declaration.
- If a large file isn't in memory yet, a thread that waits for the next part gives K2 what is there
  already. `ORLEANS_EARLY=0` turns that off.
- Recursors must be those that Lean generates.
- With `--lean=format`, the 40 declarations that the kernel takes for Lean's by
  their names (`Nat.add`, `String`, `outParam` and the like) must be those of
  Lean's own library of 4.34 to 4.38. Orleans compares 128 bits of a SHA-256
  over each of them and all that it rests on. Lean itself doesn't check this,
  so `--lean=4.37` and `--lean=4.38` don't either.
- `nat/` is the big-number arithmetic. Rattle proves that it has no overflow and
  no index out of bounds; the rest of the program is not proved yet.

## Building

Rattle compiles for x86-64 Linux.

```sh
sh tools/arena-build.sh    # gets the Rattle compiler and library, writes ./orleans
```

With [rat](https://github.com/querygraph/rat), `rat build --release` writes
`cli/.rat/orleans` and `rat test` runs the tests.

## Where to read more

- `GOALS.md`: the goals, what was measured and what is next.
- `DESIGN.md`: the design of the kernel.
- `UPSTREAM.md`: what Orleans found in Rattle, rat, Rox and the den.

Orleans follows [slean](https://github.com/vjeux/slean) and
[Gruszka](https://github.com/jasisz/gruszka), and shares ideas with
[LeanOx](https://github.com/querygraph/leanox). It is written by AI agents under
human guidance.

Licensed under the [Apache License, Version 2.0](LICENSE). [NOTICE](NOTICE) names the work that Orleans is built on.
