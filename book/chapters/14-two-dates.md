# A release has two dates

At 22:44:17 UTC on December 26 the last of the rechecks in the Den's proof record finished. At 23:17:17 `orleans_nat` arrived.

The difference was exactly thirty-three minutes.

In the morning we could find the package in the registry. We could read that the Den had proved it. We couldn't find it in the list of things the Den had proved.

There was no missing proof.

## Two perfectly good answers

When a Rattle package comes to the Den, the service can do the work of proving it for admission. Look at the entry for version 0.1.0 of our arithmetic package. You can see who checked it, the revision of Rattle and what other packages it used. In this case the last list is empty.

There is a separate record of what happened when someone went back to the packages on the shelf and checked them again. It has dates, answers, and room for a good many observations of the same release.

We took a copy of signed list 34, dated 04:58:53 UTC on the 27th. Here is how to count what we had a right to expect of a run on that copy.

Start with the Rattle packages. Go through all their releases. Leave out a release if it was withdrawn or there was no admission proof. This gave us 30 releases to ask about. The recheck history had 27 entries across 23 package names. Three eligible releases awaited a first check, ours among them.

What date would you put on the front of the package?

We wanted at least the date of admission and the date of the latest check since admission. For the second date leave an empty space and explain why. *Admitted, awaiting first recheck* would have saved us a little digging that morning.

## Borrow the registry for a day

A good way to try a change to a public service is to find out whether it can do a day's work on a private copy. You can let the day go wrong in ways a customer of the public service wouldn't appreciate.

On our copy we asked the Den to reprove just `orleans_nat` 0.1.0. At 12:00:14 UTC we had an answer. The address of the question was `4fe36ce4a516`, the same one we had got on unpacking the published archive ourselves. Twenty-seven checked and three waiting had become twenty-eight checked and two waiting.

Do that operation again with the same piece of paper.

The answer ought to be no. It was an account of one piece of work. It couldn't entitle us to two. The keeper checked the proposed change in the record and refused to count a run for which the record hadn't moved.

We tried the complementary experiment with the first draft of 0.1.1. On another copy we put it through admission and asked for **two fresh runs**. They finished at 13:02:03 and 13:02:26. Same package, same prover, same dependencies, same inputs, same result. When we looked in the recheck record there was one row.

That too was right. The row had a beginning, an end, and a count of two. The service can run a proof successfully every day for a year without presenting the reader with 365 identical accounts of it.

Then we started again from the original shelf with the other draft. This is how the three experiments came out. All times in the table are UTC on December 27, on our copies.

| Archive | Checked | Again | Library question |
| --- | --- | --- | --- |
| `d5af18c0a1be` | 12:00:14 | — | `4fe36ce4a516` |
| `719dfb93192d` | 13:02:03 | 13:02:26 | `8023f64d879f` |
| `68c2d7fea893` | 14:23:58 | 14:24:24 | `d618633e8d6f` |

No one looking up our work on the public Den should expect to find those times there.

## One second

We now had two independent routes to a statement about the same library. In continuous integration we had proved the thing taken out of the candidate archive. On the shelf the keeper had done the job again.

Astra wrote a little program that would take our account of the first and look up the second. We required the same release, the same bytes and the same question. We asked for a successful recheck at or after 14:24:24. The answer for the second draft was yes. We moved the threshold one second. The answer was `stale`.

There is an important difference between the moving hand on this clock and a disappearing proof. The proof hadn't gone away in the second between the two questions. The age of the evidence a particular customer was willing to accept was a choice of that customer.

We also exchanged the two 0.1.1 archives. Somewhere in each directory was a very persuasive proof that a library named `orleans_nat` of exactly the desired version had passed a fresh check. Neither exchange got through.

## What can go wrong at midnight?

Now run the whole service. Somebody sends in a perfectly good new package while a long proof is running. Somebody else takes back a release. One of the proof workers runs out of time. And the programmer updating the history has just installed a newer Rat.

Which work ought to count?

Freeze the list of eligible releases **when the run begins**. Make a working copy. Ask the provers. Require an answer for each member of that list exactly once, with an observation made during the run. A completed attempt can return a perfectly definite failure. Throwing that report away would be a very effective way of maintaining a reassuring history.

A missing answer is different. If someone hands us a batch with the most awkward member quietly left out, we haven't accounted for the batch. We can keep the work for diagnosis and withhold the proposed update.

On a second copy of the old record, apply the changes we would expect from the reported answers. A repetition advances the end and count. A different question or a different answer can require a new row. Compare the **entire** result with the proposed record.

Why go to this trouble when Rat has told us which packages it worked on? An older writer can read a record with a new field, understand all the fields it knows about, change one package, write back the whole file and silently remove the new field from every other package. A check confined to the changed package can give this operation a clean bill of health.

Before putting a new record in place, check that nobody else has updated the history in the meantime. Take the latest shelf, including new arrivals, and bring across the verified change to the history. The experiment taught us something quite practical about deploying the change. Teach the readers the new form first. Find every writer before trusting a new field to the record.

## A timeout that cured a failure

A small regression test of the reporting code began with a failed proof. The next attempt ran out of time. A badge turned green.

I would like to know the most recent attempt. I would also like to know the last time somebody arrived at an answer.

| Event | Latest attempt | Last definite answer |
| --- | --- | --- |
| Monday | Proved | Proved Monday |
| Tuesday | Failed | Failed Tuesday |
| Wednesday | Timed out | Failed Tuesday |
| Thursday | Proved | Proved Thursday |

This is a test history. We didn't have to wait until Thursday to run it. In the revised reporting logic it takes an actual success to report a recovery. Withdrawing a package doesn't count. A dependent waiting for an upstream proof should also be told what it's waiting for. Sending it to search for a mistake in its own code can waste a day.

## The worker next door

There was a more immediate way to lose track of a proof. The same machine was hosting people who wanted to run long jobs in the prover and people who had been waiting hours to time an eight-second program.

The keeper needed to be able to pause *its own* work. We added names for Rat workers and a way to specify their CPU allowance. The keeper could ask Rat in advance which container that meant, even if the container wasn't running. Two jobs could share downloads and keep their own finished proofs.

We sent two simultaneous first requests for the same proof to one worker. Both came back successfully. There was one completed proof in the worker's store. We started a second worker with access to the same downloads. It had no completed proof. It did the work. We tried to ask for two processors on the first worker, which had been given one. Rat refused the mismatch and left the limit at one.

We were now in a position to explain the remarkably cheap improvement in freshness at the end of the last chapter. The second request at a worker can be an excellent way of finding a proof that still applies. You shouldn't advance the date of the proof a single second for finding it.

There is another package on the shelf whose name occurs twice. You can get two quite different answers to the question of what is proved about it. This time the difference has nothing to do with the clock.
