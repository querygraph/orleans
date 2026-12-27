# Two tickets for the same ferry

There are five seats left on the ferry. At the head of the queue is a party of three. Next a party of three, and behind them a party of two.

The ferryman won't separate a party. He also won't let anybody jump the queue.

How many seats leave port empty?

The answer is two. It is quite astonishing how little of the software for this job has to go wrong to get the ferry away full.

## Read the two tickets

Here is the name that turned up in the first ten rechecks. On our copy of the Den we asked Rat two questions.

```sh
rat info brattle_ferry
rat info blood:brattle_ferry
```

The first package, version 0.1.0, was written in Rattle. The second, also 0.1.0, was written in Blood. The two little programs go with our book *Blood and Rattle, Side by Side*. We used the same example so people could compare the languages. It turns out to be an even better way to compare what a publishing service can say for them.

Read the Blood report from the bottom up. There was one precondition and there were three postconditions. They were being checked when the program ran. Above that, five safety checks involving overflow and bounds had all been proved ahead of time. Above that again, the Den had run six tests both on the compiled program and in the interpreter. All six passed each way.

One of the tests, with the very good name *no queue jumping*, gives the function `load` the three bytes `332` and a capacity of 5. It asks for the pair `(1, 2)`. One party boarded, two seats left.

The postcondition on `load` in this program bounds the number of parties by the length of the queue and the remaining seats by the original capacity. Try sending the boat away with the first and **last** parties. Two parties, zero seats left. Both bounds hold. The test would catch the change on this queue. The bounds, even if proved for every queue in the world, would let it through.

Now read the corresponding Rattle package. It too supplies both bounds. And it promises that the answer is the result of an operation called `manifest`. You can go to the specifications directory in the package and read that operation.

Start with a count of zero. If the queue is empty, return the count and the free seats. Otherwise the first byte had better be an ASCII digit from 1 through 9 and the party had better fit. If so, increase the count and decrease the free seats by that many and carry on with the rest. **Otherwise return immediately.**

No queue jumping. There it is, in the arm that makes no recursive call.

The Den's admission proof for that Rattle library covers the contract equating the result to this specification. We still have to read the specification to see that it says what we think a ferryman should do.

It would be quite possible to choose the Blood implementation. Its native code might be just what you wanted on the machine at the gate. You would take the tests with you. You would know precisely which rule you still wanted to prove. That last piece of information is one of the most valuable things the Den can deliver.

## A colon with a job to do

A single package name would have made a mess of our two tickets. The part before the colon tells Rat which shelf to look on. It also tells it which sort of answer to expect. Here is the division of labor at this stage of our work.

| Ask Rat about | Material to identify | Tool the programmer uses |
| --- | --- | --- |
| `orleans_nat` | Rattle archive and lock | Rat |
| `blood:brattle_ferry` | Blood source and report | `blood pkg` |
| `rox:percent-encoding` | Particular Rust crate, revision and features | Cargo |
| `vox:` and a name | OCaml source, patches and switch | opam |

Rat could read reports across languages. You didn't have to give up the installer that knew how to put the software in your project. There was a separate question for each installer. Did the program it gave you correspond to the one the report was about?

The fourth line describes support in the tools. Our signed list 34 had no Vox shelf. We will go to a source example for that one.

## A Rust function with two answers

On the same copy of the Den we asked

```sh
rat info rox:percent-encoding@2.3.2 --functions
```

Rox examines Rust using Rattle's Rust dialect. It can also make a changed copy of a crate to get more of it through the checker. This release has a particularly good reason to mind the word *revision*. There are two accounts of a changed copy for this one version of the Rust crate. The second describes changes to code that compared raw pointers and used `transmute`. A person who installed the original from crates.io would have a different question to ask.

For revision two, on the named Linux target with the `alloc`, `default` and `std` features, we found 25 functions. The summary for the crate gave all 25 credit for safety. Ask for the functions and Rat will give you twelve proved and thirteen partial.

One of the thirteen was `percent_encode_byte`. In the machine-readable answer we found two questions beside the function.

| Question | Answer |
| --- | --- |
| Safe | Proved |
| Never panics | Open |

There was an `unwrap` at line 96 of `src/lib.rs`. The report had left open whether it could meet an error. Stopping with a panic can be a perfectly safe thing to do in this model. It can be an extremely unwelcome thing to do in the middle of sending a request.

There was a further qualification for the person using Cargo. This crate had unsafe code. The conditions on the build for using the report included overflow checks and debug assertions turned on, and abort on panic. A list of features alone would have been inadequate to identify the build.

This was an encouraging result for the design of our service. You can put *safe* and *never panics* in a form a program can read. A customer who needs both can require both. Why ask them to reverse engineer a percentage?

## An OCaml cousin of trim

The example in Vox is called `pack.ml`. It is an OxCaml program for a list of readings, some of which are missing. The function `compact` throws away the missing ones. A second function, `ready`, checks that all the remaining readings are present.

The composition, `full`, should always be true. The proof by induction in the companion AnTT file has three lines of cases. On the empty list we are done. If a reading is missing, go on with the tail. If a reading is present we keep it, the test for that reading succeeds, and again we have just the tail to worry about.

Write the fastest implementation of `compact` you can think of.

```ocaml
let compact (_xs : 'a option list) : 'a option list = []
```

Every reading left is present. We have lost the whole ship's log.

The companion file has a second proof. A function called `contents` reads off the actual values in order. The contents of the result of compacting must be the contents of the input. Give our fast program a single reading, `Some 7`. The empty list and the list containing 7 are quite sufficient to settle its fate.

We tried all three jobs with Vox 0.8.0. On the original program, both AnTT kernels checked the two claims without axioms. We then had our empty program make only the first promise, that all the remaining readings are present. The proof took one line. Both kernels checked it. Put back the second obligation and the proof stopped at the case of a present reading. Its result was the empty list where the proof needed a list with a head.

There is a small kindness to the reader in the two type annotations in that one-line implementation. Without them the function could throw away a list of anything and return an empty list of quite another kind of thing. Vox first asked us to settle the types. A refusal at that stage would have told us nothing about the fate of the readings.

The resemblance to taking a one off the high end of an integer in Orleans is very close. In each case we needed to say both that the representation was in order and that the information had survived.

Vox can extract a statement from an interface and send a model and a companion proof to AnTT. We still want the source, the compiler and libraries, the assumptions about the translation, the exact statement and the proof result. And when a package comes via opam, we need to know about the archives and any patches actually applied on this system. All that work intervenes between a theorem about a model and advice to somebody about to install a package.

## Four languages in one build

Suppose we put a Rust reader in front of Orleans, call a C routine to multiply big numbers and send the figures to a little OCaml reporting program. This is a design exercise. The timed Orleans contains no such assembly of programs.

What connects the proofs?

At the interface with C we have to agree which end of an array holds the low digit, the size of an element, whether the length counts bytes or elements, what represents zero and who owns the storage after the call. The C routine might be perfectly happy with one limb containing zero, and our comparison routine in Rattle would tell you that this number was larger than zero.

A proof of a wrapper might show that it passes a valid slice and that, **if** the routine returns the specified digits, the caller uses them correctly. Record the condition on the foreign function where the customer can see it. A test of the two implementations on the same inputs can go beside it. Someone still owes us the proof of the condition or a decision to trust that implementation.

At the other end, the reporting program may be entitled to assume that a count of instructions and a time in seconds are in different fields. Our opening table ought to have made the cost of confusing the fields apparent.

The part of the system that can be common to all these languages is surprisingly small. Which program, under which conditions, who asked which question, how was it answered, and what would make us ask it again?

For the last question we need one more character in the story. The person who will come on duty tomorrow.
