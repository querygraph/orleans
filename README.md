# Orleans

A checker for Lean 4 exports, written in [Rattle](https://github.com/anthropics/rattle).
It reads the ndjson that [lean4export](https://github.com/leanprover/lean4export)
writes and says whether Lean's kernel would accept it.

```sh
orleans check FILE [THREADS] [--lean=4.37|4.38|format]
```

It exits with 0 if every declaration is accepted, 1 if one is rejected, and 2 if
it declines the file. With `--lean=format` a file of format 3.2 is checked by the
rules of Lean 4.38 and one of format 3.1 by those of Lean 4.37.

## How it works

- The export is read by several threads into one flat store of terms, which is
  then frozen and read by every worker without locks.
- The kernel is a port of Lean's own (`src/kernel` of Lean 4), function by
  function, working by substitution on terms. `PORTS.md` says which file each
  module follows.
- Declarations are checked in parallel, each from an empty state, so the verdict
  doesn't depend on the number of threads.
- Recursors must be those that Lean generates.
- With `--lean=format`, the declarations that the kernel computes with natively
  (`Nat.add`, `String` and the like) must be those of Lean's own library, by a
  fingerprint of each and of what it rests on. Lean itself doesn't check this,
  so `--lean=4.37` and `--lean=4.38` don't either. The fingerprint is not a
  cryptographic hash.
- `nat/` is the big-number arithmetic. Rattle proves that it has no overflow and
  no index out of bounds; the rest of the program is not proved yet.

A second kernel over closures (`kernel/src/k1.rt`) is an experiment. It is off
unless asked for and never gives a verdict.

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
