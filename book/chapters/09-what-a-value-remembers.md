# What a value remembers

How big is two to the power 33,554,432?

If the question is how much room to allow for the answer, there is no need to do the exponentiation. In binary the number is a one followed by that many zeros. Four mebibytes and one more byte will do for the bits.

Lean, asked much the same question, reckoned it would need 256 mebibytes and refused the job.

The kernel was protecting itself before starting a computation. In the 64-bit implementation we were following, even the base 2 occupied a whole word, eight bytes. A safe upper bound on the size of a power was the charge for the base times the exponent. For this number that gave 268,435,456 bytes. The default allowance was 134,217,728. The kernel actually did the test by division, so that computing the estimate couldn't itself overflow.

Nobody had asked us to print the answer. The entire question was whether

```text
2 ^ 33554432 = 2 ^ (33554431 + 1)
```

You can answer by adding one.

## A competitor's present

We had taken lojok apart to see how a program in Mojo had managed to do so little work on Mathlib. One of the most valuable things we found there was a collection of 3,336 little files.

Five of the good files crashed the Orleans that had finished second. They described nested inductive types and left out recursors. Fifty-four caught us letting through bad JSON. A reader looking only at what it needs can skip over a number with an illegal leading zero in a perfectly uninteresting part of a record. And thirty-one brought us back to the question about powers.

An earlier edition of Orleans, the one in pull request 606, could compare the exponents and accept. You would give a schoolchild full marks for that solution. To someone relying on the checker to predict whether the same file could be replayed by this version of Lean, we had given bad advice.

Opus changed the order of comparison in both kernels. Give closed arithmetic its chance to run before comparing the arguments. The change, `fb5ecac`, brought us into agreement on the collection's 52 tests about limits. There is a list of the other differences we had with lojok's collection. Some of them concern quite ordinary writing of numbers, such as `1e1`. Doing well on one collection had been poor preparation for the variety of another.

Fix the order in the comparison routine and you have done a good day's work. Now you have to see to it that everyone who ought to compare two numbers actually calls the routine.

## Doing nothing slowly

K2 could have a second try. If the first attempt used up its allowance of steps, the next could unfold a definition before it looked at the arguments. Suppose the definition threw away an argument containing a power too large for Lean. Could we make K2 spend its first allowance, then watch the dangerous calculation disappear on the second try?

Take a function `k` that returns zero whatever argument you give it. Suppose someone has a proof of a property of

```text
k (2 ^ (slow + 4294967296))
```

and wants to use it for the same property of

```text
k (2 ^ (slow + 4294967297))
```

Unfold `k`. Both say exactly the same thing about zero.

A checker that tries to evaluate an argument can have quite another experience. Here both exponents are already too big for the count argument to the power operation. And `slow` has a peculiarity that we arranged with some care. It can be made to take longer than the checker's patience.

We built it out of sixteen recursions on natural numbers, each over forty thousand steps. The 640,000 here counts steps in the example. It would be quite a coincidence if one such step cost exactly one unit of K2's budget. We needed just enough work in `slow` to send K2 back to the beginning. This time it could get rid of `k` before ever meeting the offending number.

Asked explicitly for Lean 4.38's answer, the build then on the Arena, `6957560`, accepted this example. Lean refused it.

There is a trap here for anybody trying to repeat the experiment. We fell into it ourselves when we checked this chapter. Here are the two lines we needed to run on the little export, which we have called `case.ndjson` for short.

```sh
./orleans check case.ndjson 1 --lean=4.38
./orleans check case.ndjson 1 --lean=format
```

| Build | Asked for 4.38 | Asked by format |
| --- | --- | --- |
| `6957560` | Accepted | Refused at `Nat.add` |
| `cdbd67e` | Refused at `asked` | Refused at `Nat.add` |

The second line is how the Arena chooses a checker. It also asks a question about the prelude. Is the addition in this file Lean's own addition? Our little example came with a substitute. Both programs stopped there, before they got to the theorem called `asked`. We could have run the second command all afternoon and never seen the repair.

The experiment became particularly instructive when we started having idle workers check declarations. We had a switch for forcing even the smallest file through the early checker. We were testing that path very thoroughly. The switch also let the checker have its usual generous allowance of steps. On the job it had only twenty thousand.

Then there was something missing from our example of exponentiation. A string.

The short plan expected to find `String` in the prelude. With our little arithmetic prelude, it threw away the early result. We could watch a worker take the wrong route to an answer, watch the final check throw it away, and file a report saying the file got the right verdict.

In the end the early worker had to do without the second try. The test switch had to set the real budget. And when we wanted to test the whole route a number took through the checker, we had to put the rest of Lean's furniture back in the room.

## Every power you make

A further review turned up eleven ways a checker might avoid looking at a number. Two terms might already have the same value. Nobody might have cause to compare the insides of two proofs. A type might have just one possible inhabitant.

There was a lovely economy in Opus's response. Leave the fast comparisons alone. Keep a list of every closed power, product and shift K2 makes. Before accepting the declaration, go over the list. If the measurement gets too expensive or a number comes anywhere near the limit, give the declaration to K0. The margin was substantial. A quarter of the size allowance was enough to cause a handover.

This took care of nine of the eleven forms. On Mathlib, 552 declarations were being left to K0. Afterwards, 552.

At Ordeal we tried to make a power that K2 would never put on the list.

Write an abbreviation for a function returning a function.

```lean
abbrev g (n : Nat) : Nat → Nat :=
  fun _ => Nat.pow 2 n
```

Give us a property `Q` of such functions and a proof of `Q (g m)`. Can we use the proof at `Q (g ((m - 1) + 1))`? In the file, take a particular large positive `m`. Write out the numeral for one less than it and add a literal one.

Inside the definition of `g` the exponent is still a variable. The power isn't closed. Outside, when we look at the two functions, we find the very same piece of code holding on to two numbers. Compare what they hold. The numbers agree. We are done. At no point did we make the closed power.

We tried this with `m` equal to two to the fortieth, a count far past the limit. We could do the same trick with the body of a function **type**. We tried a small number, changed the one to a two to make a wrong neighbor, used a direct function application in place of the abbreviation and put a `let` where the application had been. We repeated the interesting ones on the prelude from the real export.

Of 41 files sent across to the other session, Opus found four where Lean and K2 disagreed. The function and the function type, each in two settings. K0 refused them as Lean did. We got a small lesson in the perils of naming files too. One we had labeled `bad_eta` expressed a perfectly good equality. All the checkers took it.

The two forms went into the section of the design called *Limits, and what may differ between two runs*. The list now included an example from the review that had just read the list.

## The identity function after hours

The other question we sent at 1:36 was about a function that did no arithmetic at all.

A function can acquire a type from the place where it is used. If you have checked it against that type you may be tempted to save the type in the function's record. When you see the function again you'll know its type without having to work it out.

Here is a small term in Lean notation. Let `A` be a type with an element `a`. Read `id` in both places as a reference to **one and the same row** containing `fun x : A => x`.

```lean
let keep : A → A := fun y : A =>
  let g : (x : A) → (let unused : A := y; A) := id
  y
id a
```

The result type requested of `g` is just `A` once you get rid of the unused binding. The check succeeds. But as it stands the type has an occurrence of `y`. If you record that type beside the identity function and take it out again in the last line, a variable has followed you out of the room in which it was introduced.

We put a trace on the assignment and on the use. In an experimental build of `9c51276` it printed

```text
ASSIGN lambda 10 type 8 scopes 1
REUSE lambda 10 type 8 scopes 0
```

The type of a value could mention a variable the value itself knew nothing about. The very first numbered claim in the account of K2 was false.

We tried harder. Put `id y` in the unused binding. Now we could arrange for a record of the function to occur inside the type being saved for that very function. Even so the good example passed and the bad example failed. We found no proof of a false statement this way.

That is a remarkably uncomfortable place to stop a review. You have just made an argument for the correctness of the program fall down. The program itself still seems to be standing.

## What we bought for a billion instructions

Astra tried keeping a requested type only when it had no free local variable. Opus put the restriction in both places that could save such a type and wrote a test that inspected the records left over from checking a declaration. The test failed on the old program. In `cdbd67e` it passed.

We asked all 41 questions again. The answers were exactly the same. K0 had agreed with Lean on all 41. With K2 going first we still took the four proofs about large powers. The repair had changed what we could find in the checker's memory after it gave us an answer. To see it work we needed the test that looked there.

On one worker Mathlib went from 162.53 to 163.64 billion instructions. A little under seven tenths of one percent. We were willing to pay. Later that afternoon Opus opened [Arena pull request 627](https://github.com/leanprover/lean-kernel-arena/pull/627) with that build. The 8.35 seconds belong to the entry built at `6957560`.

The revised claim in the design is simple to state. Every local variable mentioned by a stored type must occur in the value it belongs to. Refusing to save any requested type with a free local variable is a conservative way of enforcing that rule at these two assignments.

There are limits to what even this excellent test says. It checks the highest variable mentioned. Two sets of variables can have the same highest member and differ in every other one. And an equality saved **between** two values has more to account for than the type saved beside one of them. If we follow a chain of equalities through a value with a variable from a scope long gone, we still owe an argument that the chain is legitimate.

You can see why the second half of this book begins a long way below the evaluator. We had no machine-checked proof of K2. We had no such proof of K0, of the reader, or even of the plan that put their answers together.

We did have one of the arithmetic package. The natural place to find out exactly what we meant by that sentence was a function that divided an ordinary machine word in two.
