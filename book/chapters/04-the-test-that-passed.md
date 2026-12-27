# The test that passed

The name of the theorem was `AnalyticOn.hasFTaylorSeriesUpToOn`. You might reasonably expect a bug found there to have something to do with analysis. We had made a mistake about what comes after zero.

## Two ways to look at a number

There are two very convenient questions to ask of a natural number.

* Is it zero, or was it made by taking the successor of a smaller number? If the latter, give me the smaller number.
* Can I compute something about it if I know what to do at zero and how to go from the answer for a smaller number to the answer for its successor?

The first is a distinction by cases. The second is recursion. Here is the difference on the number one. Write `z` for the answer at zero and `s` for the function to call in the successor case.

```text
cases      1 z s    gives    s 0
recursion  1 z s    gives    s 0 z
```

For two, the last expression becomes `s 1 (s 0 z)`. An answer has to travel up from the bottom.

Lean can implement the first operation using the second. It supplies a function that accepts the extra answer and discards it.

```text
fun k previous => s k
```

For a checker this is a fine opportunity to save work. If we know what the number is made of, why build the application of the recursor, construct the arguments of the little function and go through the motions of throwing one of them away? Recognize the wrapper. Go straight to the answer for the case.

There is some protection against fooling ourselves. We can inspect the definition supplied in the file. Somebody calling a function `casesOn` is no reason to believe that it does anything of the kind. Our shortcut looked at the definition.

It looked at too little of it.

## The first mistake

Fable put the direct step into Orleans. The Arena tests passed. Our own 97 cases passed. Our smaller collection of questions for Lean passed.

Then we asked about Mathlib. The checker stopped at the theorem about Taylor series. It had mistaken `Nat.recOn` for a distinction by cases. The function for the successor really needed the answer for the predecessor. The shortcut had left it out.

The change had been on the main branch for twenty minutes. It had never been the revision running on the Arena. Fable fixed the recognition of a branch passed straight through to the recursor. We changed the instructions for working on Orleans. Anybody changing a reduction rule was to run Mathlib before pushing it.

This was a good rule. It did not save us from the second mistake.

## The missing argument

Read these two lines slowly.

```text
fun k previous => s k
fun k          => s k
```

Both mention just `k` on the right. The first can receive two arguments and has finished its work when it returns `s k`. Give the second two arguments and there is still one to apply to the result. You get `s k previous`.

In a typed language that second version can be perfectly legal. The result of `s k` may itself be a function. Looking at the number of arguments on the right tells you nothing conclusive about the number of arguments the surrounding rule will supply.

The corrected recognizer for a branch passed straight through still had a companion test for a branch written as a function. For a constructor with one field it was satisfied that the function bound **at least one variable**. Either of our two lines could pass. One of them leaves a function of a different type where a result is expected.

The example in our archive makes the difference visible using the first component of a pair. It has two pairs called `z` and `a1`. Here is a simplified reading of the relevant parts. The star is the single inhabitant of the unit type.

```text
z.first  a1 ★    gives    True → True
a1.first    ★    gives    True → False
```

The successor step at zero takes the first component of the answer handed up from the previous step. In the legitimate computation the answer handed up is `z`. Leave that argument out, then supply `a1` in the ordinary course of applying the result, and the projection takes the first component of the wrong pair.

The file ends with a proposition `P` built from this calculation, a theorem `h` with type `P`, and a last line that in ordinary Lean notation would read

```lean
theorem bad : False := h True.intro
```

The body of `h` just takes a proof of `True` and gives a proof of `True`. To get `False` out of it we need the checker to let the same proposition do two different jobs. The faulty computation gave it the opportunity.

That is what unsoundness looks like up close. A single missing argument in an operation on a natural number has made it possible to certify a contradiction.

## Why our count was so encouraging

We were in possession of a test for the very distinction we had missed.

We had collected 710 files, 650 from the Gruszka work and 60 from slean. Some had been written to tease out differences between implementations. We knew what Lean said about them. The particular file that exercised the rule had gaps in its numbering. Our reader wanted a row number it could use as a place in an array. It refused the file before the kernel could see the troublesome expression.

If your test asks whether a bad proof got through the program, this is a useful result. If it asks whether the new reduction rule is safe, you have learned nothing.

We went back over the collection. The reader alone could account for 161 refusals. With the newer format rules, another 284 files in the older spelling could stop there too. We had been giving the kernel credit for work it had never been asked to do.

The repair to the experiment was to retain the originals and make another set. Close the gaps in the numbering. Write the records in the newer format. **Ask Lean again.** A transformation that looks like housekeeping may change what the reference checker decides. There is no justification for copying yesterday's labels onto the new files.

We kept a pair in the Orleans archive. One is the proof of `False`. The other is a valid calculation that depends on keeping the argument. A wholesale refusal of such functions can pass the first test. It will fail the second.

## What was actually shipped

There were three places a change could be at the time. It could be on our main branch. It could be the precise commit named in a pending pull request at the Arena. It could be the one the Arena had already merged and run. Confusing them would give a rather alarming account of the incident.

The first merged entry, `c719498`, predated the faulty step. A revision named in the open pull request for its successor, `f19ae0f`, contained it. Opus repaired it in `3875ce1`. The version eventually entered through that pull request included the repair.

For this book we went back and built all four revisions, each with the compiler named in its own build script. We ran each on both files with one worker and the format selected from the header. Then we gave each the two files from chapter 2.

| Program | Proof of False | Valid twin | One-digit pair |
| --- | --- | --- | --- |
| First entry | Rejected | Accepted | Both right |
| Pending revision | **Accepted** | **Rejected** | Both right |
| Repair | Rejected | Accepted | Both right |
| 8.35-second entry | Rejected | Accepted | Both right |

On the pending revision the refusal of the valid file names declaration 53, `good`. On the repaired one the refusal of the invalid file names declaration 53, `bad`. Both files got through the reader.

The change in the decisive test was small. Count the arguments the rule for this constructor will really supply. Require the wrapper to bind **exactly that many** and check which of them it passes along. Whenever we cannot establish this shape, give the ordinary reduction rules their turn.

A performance test on one good library had found the first mistake. A small bad proof found the second. A small good proof kept us from congratulating ourselves for a repair that simply turned the feature off.

## A rule for writing the next test

In the lab at the end of the book we run the pair through both the old and the repaired checker. There are three things to bring back from such a run.

1. The exact input, including the parts you thought had nothing to do with the question.
2. An observation that the operation you meant to test actually ran. A trace, a specific diagnostic or a counter can tell you this.
3. An old or deliberately damaged implementation that makes the test fail for the reason you expect.

The third is unusually valuable. Without it you can spend a long time dutifully repeating a test that has never been capable of disappointing you.

Keep that last requirement in mind when someone shows you a package carrying a hundred successful proofs. We are going to ask what change to the program would make one of them fail.
