# Tomorrow morning

Imagine coming to work tomorrow and finding that the author of `orleans_nat` has made division twice as fast. There is a release waiting for your approval.

The build is green. All three tests passed. The proof of every function in the library passed. Two clients that used to build won't build any more. And the Arena was last run on this program three days ago.

What do you do first?

I would very much like it to be possible to find out what happened to those two clients **before** anybody presses a button marked Approve.

## CI, CD, CP

Continuous integration brought us the habit of putting our work together frequently, building it and running the tests on the result. Continuous delivery made a habit of keeping something we could actually ship. In *Continuous Proving* I proposed giving a third job to this machinery. Keep track of what the software claims, establish as much of it as we can, and go back and check that it remains true as the pieces change underneath us.

The Orleans experience has made me quite literal about the word *continuous*. The work starts before the author has a release to name. It continues after the shelf has stopped changing. A change to the prover alone can give us a very busy morning.

Here is how I would like to take that release through our shop. Some of the machinery ran in the experiments in this book. I will point out where the shop still has to be built.

## Before the change

Keep a directory in the care of the people responsible for the application. In it put the promises they depend on, the archive they last approved, the inputs for selected tests and the small customer programs expressing their own requirements. A person proposing a change may of course propose a change here too. Get the comparison from the **previously approved** directory.

An early check in Ordeal made this mistake particularly easy to see. Suppose we collect a list of the promises of the current package and ask the same package to satisfy the list. Take one promise out and run the job again. We have a perfect score for a smaller job. A candidate that can edit its own examination paper has very little to fear from continuous proving.

Our trial directory holds a description of the public functions and their clauses and the independent customer of the conversion functions. It has an important omission for tomorrow's exercise. It contains no proof that fast division works.

So add a customer requirement. For a positive divisor b and dividend a, call the quotient q and the remainder r. We want

```text
a = b × q + r
0 ≤ r < b
```

We want to read those as relations on mathematical natural numbers. Testing them by multiplying and adding with the same unchecked library that just did the division could be a fine way to let two errors agree. Define the value of the limbs in the specification language. Make the rule for zero divisor a separate decision. We can start by testing against a different implementation and keeping these two lines visible as open.

That last paragraph is a proposal. Having the sense to ask for the theorem doesn't prove it.

## On the change

Ask Rat what moved. Did a requirement get stronger? Did a guarantee go away? Did a package start asking to use the network or bring in a new assumption? Look at the changed definitions and loop invariants as well as the public signatures.

Prove the selected library, run the tests, prove the tests. Pack it and ask again of the package that would actually go out. Build the independent customers from their own directory with that exact package. Keep the diagnostics from each step, including the failed attempts.

We can do that much with the arithmetic experiment. Now imagine that the two broken clients have different complaints. Our padded conversion can no longer use the theorem about the third digit. The other client depends on a library whose download failed.

One of the most useful things a build system can say at this point is *we didn't get as far as asking*. Get the missing package and retry the second job. Show the owner of the first one the change to the interface and the line where the promise was used. If there was a deliberate withdrawal, we have a decision to make with that owner. We should be able to record it without losing the old result.

## At the gate to the Arena

The person making the fast division change still has an appointment with the rest of Orleans.

Check the application against examples with known answers. Include the bad proof together with its good neighbor. Require all the expected files to come back. A program dying on a file it used to reject hasn't found the error. Keep the cases on which the Arena asks a different question from Lean. On changes of reduction, ask both kernels and run the large library under a memory limit.

If the application gets that far, build the executable for the race. Keep the digest of the profile beside the executable and make sure that particular executable runs the tests we say it did. Alternate it with the old one on the same input, on the same machine, under the same conditions. Separate the cases in which the file is already in memory. Record every answer beside the time.

There are two quite independent reasons we might hold the entry. An old proof may have failed. Or all our proofs may have survived and the expensive new division may have made the checker slower. A third possibility is particularly interesting. Every arithmetic obligation can pass and the checker can still accept our old proof of `False`. That one has a test and a veto of its own.

As for the claim of twice the speed, ask how many of the ordinary theorems call long division.

## After delivery

Suppose we do ship it.

On each new observation, keep the question, who answered, the time, the tool revision, the answer, and the reasons for anything left open. Tell the difference between an answer found in a cache and a proof done again. We have tried these operations on a copy of the Den.

Here is the larger service we want. Given a change to a dependency, find the packages **above** it that relied on the old result. Put the most urgent questions first. If the proof of the arithmetic disappears, it matters very much to the few callers actually relying on it. An application that happens to have the package in a directory of examples can probably wait. Start with package dependencies. Earn the right to leave work out by learning about the dependencies of individual claims.

Give the customers two ways to ask what happened. First replay the exact selection of packages that was used for admission. Then resolve the requirements again and test the selection a new customer gets. When the first works and the second fails we know to look at what changed in the selection. Our Rat experiment can do the pinned replay without writing on the shelf. Keeping up with all the affected applications is work ahead.

The same arrangement gives us a way to cope with a bad prover. Index the observations by the actual tool that made them. When a defect is found, mark the results in question for review and keep them available for diagnosis. Run the fixed tool against the old inputs first. If we change the project, its dependencies and the prover all at once, we may never learn which proofs the defect affected.

## What to count

In the paper I proposed five measures. I would now put the following five questions in front of the person taking the morning shift.

**What share of yesterday's promises can our customers still use?** Start with the promises they asked us to keep. Our second draft had eight new postconditions. The number of public functions changed by zero. Separately list the promises we would like to make and have never proved, such as correctness of division.

**What have we taken on trust to get that far?** One new foreign function can move more of a program outside the proof than a hundred newly proved little functions bring back in. Show the caller and the condition on that function. Make the relevant build settings part of the answer.

**How old is the evidence?** Show the latest attempt beside the last definite answer for these inputs. Leave room for a new package whose second date hasn't arrived yet.

**How long did it take to find out again?** Start the clock when a dependency or tool changes. Keep the applications still waiting on the list. Otherwise the day we lose our slowest proof could be the day we set a record for speed.

**What did we lose?** Put the exact old promise and its customer beside the new result. The day we first tried to prove the arithmetic tests we discovered a missing proof. We hadn't lost a proof. We had gained a question.

If we had kept only one green light for our arithmetic package we could have answered none of these very well.

## Two tables on the morning of the twenty-seventh

In the edition of *Continuous Proving* I have beside me, PluPlu finishes Mathlib in 7.46 seconds and AITP comes second in 8.50. In the table at the beginning of this book, PluPlu finishes in 8.30 and Orleans comes second in 8.35. AITP is still there in 8.50.

Both accounts are of December 27.

One reason for writing a book in the middle of a race is to keep the intermediate results. There was a time when we could only read the file. There was a splendidly fast way of saying no that we had to give up. There was a version that could prove `False` and one that could turn a one into a zero while keeping its promise. There was a day on which the executable didn't change by a single byte and one of our customers could do something new.

When I asked for the fastest Lean, I had a very particular number in mind. The clock above the door as I waited for Mathlib to finish. I still want that number to come down.

Tomorrow I want to be able to ask the other question just as quickly.

*What do we know about the program that just gave us our answer?*
