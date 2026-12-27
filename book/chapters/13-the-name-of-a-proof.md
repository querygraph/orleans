# What was proved last night?

Put yourself in charge of the build. Somebody has left you an excellent piece of news.

> We proved orleans_nat 0.1.1 last night.

By now you are in a position to ask a mildly embarrassing question. Which one?

We had made two private candidates of the same proposed version. We can tell them apart without looking inside by taking the digest of each archive. Here and in the next few tables we print the first twelve hexadecimal digits of a digest so that you can recognize it. The programs use the whole thing.

| What was in the package | Archive |
| --- | --- |
| Published 0.1.0 | `d5af18c0a1be` |
| Length bound, first draft | `719dfb93192d` |
| Digits and conversions, second draft | `68c2d7fea893` |

When somebody gets a release from the Den, there must be only one answer to the question. We used separate private copies of the shelf for our rehearsals. To ship the two drafts in succession would require two versions.

There is a useful interval in the life of a release when it has a name, there are several proposals as to what should go in it, and nobody has put it on the shelf. A surprising part of the work of continuous integration happens in that interval.

## Two files on my desk

Rat already had a way to ask what had changed between releases. At Ordeal we needed to put two proposals side by side without the charade of publishing one to give the other something to compare against.

The change we made to Rat lets us save an archive from `rat pack`, walk over to the directory of the next proposal and ask

```sh
rat diff --against "$ARCHIVE"
```

Against the original package, the second draft showed the eight new postconditions and an import used in the specifications. The import lets the specifications talk about a digit at a position, with a default beyond the end. This is *ghost* code. It is needed by the proof and has no work to do in the executable. An inventory of changes to the machine code would have missed the whole story.

We had to teach the comparison about changes in the versions of dependencies too. An entirely unchanged function can be of remarkably little use to somebody who can no longer put the two libraries they need in the same build.

The comparison is a reader's aid. To appreciate its limits, consider the question it would have to answer to take the place of the reader.

## Whose side of the contract changed?

Let P stand for the condition the caller must establish on entry. Let Q stand for the promise the function makes on return. Suppose the inputs, possible results and observable effects in the two editions can be put in correspondence.

We want a customer who was in good standing yesterday to be able to call the new function. For every input that met the old requirement, the new requirement must hold.

```text
P old  ⇒  P new
```

And on every such call, the new result must be good for everything this customer was entitled to expect.

```text
P old  and  Q new  ⇒  Q old
```

The words *on every such call* are doing some work. Suppose the new edition takes an empty vector for the first time. A promise that used to mention the first digit might not even make sense for that vector. No customer meeting the old requirements had a right to demand anything of that call.

It is easy to get the first arrow the wrong way round. A new requirement of at most one limb in the decoder would make some proofs in the library easier. It would throw away the old customer's right to send `[0, 1]`. On the other side, adding a promise that trimming preserves digits gave an old caller something extra to use.

In a real review we also ask about new effects, errors, assumptions, and changes to the definitions the clauses refer to. A change in the text deserves a look. Failure to find a proof of one of the implications is a good reason to hold the change. A witness like `[0, 1]` tells us considerably more.

## An empty table

We took the published arithmetic package down from the Den, unpacked it and compared the Rattle files with the ones in the project. They agreed. We made a fresh proof of the library and compared our record with the one we had made in the project.

They differed.

There was a difference in `rat.toml`, the package manifest. One had an empty table of dependencies. That was all it took.

There are two reasonable wishes here. One is that the computer should be clever enough to know the empty table makes no difference. The other is to be able to take the exact material someone claims to have checked, feed it back to a specified prover, and see the same question asked. We chose to make the second job simple first.

When Rat prepares a package for distribution, it writes the manifest that belongs in that package. So the operation that ought to come immediately after packing a candidate was now clear. Unpack it somewhere clean and prove **that**.

Here are some of the questions as our experimental Rat identified them. The entries in the last two columns identify inputs to a proof. We have printed a little of the answer beside the one that failed.

| Source | Library | With tests |
| --- | --- | --- |
| 0.1.0 project | `e901369943af` | `2e0f56bee223` open |
| 0.1.0 archive | `4fe36ce4a516` | — |
| First project | `b0773eef3a0c` | `84cce2a3e556` |
| First archive | `8023f64d879f` | `a63552c7fee8` |
| Second project | `6d1c18823869` | `c5dd00d45d58` |
| Second archive | `d618633e8d6f` | `49065f3397f4` |

Every other printed question got a successful proof. The dash makes no claim. In particular one mustn't get the missing entry by looking at the row above. That would defeat the purpose of the exercise.

## Naming the question

We started calling this digest an address for the proof. There is a slight abuse of language in that. We can work out the address before we know whether any proof is going to succeed. We need it just as badly for a failure.

Start with the particular package unit to be proved. Say whether we have included the tests. Record the selected files and manifest, the target machine, the conditions under which we compiled the source, and the exemptions and axioms the author declared. Add the identities of the proofs of the dependencies we selected. Add the prover archive and the recipe for asking it the question.

A change in a library underneath us can now change our question even if none of our files changed. In the prototype a change of a body can do this for the whole dependent package. We pay for some proofs we could probably have saved. To collect those savings safely we would need to know which smaller facts each proof actually depended on.

The other end of the experiment is just as important. The keeper of the Den can reconstruct the address out of the archive and the record of what went into the proof. In one of our tests we gave both parties the *same wrong digest*. Agreement between the two copies was perfect. Reconstruction caught the mistake.

Knowing a file's address gives nobody the authority to speak for the person who ran the prover. We still need to know where the record came from, what the prover answered, whether the work ran at all and how much of it ran from memory of a previous result.

## A job for the build system

The three identical programs suggest making a separate record at the other end of the build. In a second Rat experiment we added a way to ask a release build for a machine-readable account. Which compiler and library, which sources and target, which ordered arguments, which profile? If there is an executable, what bytes came out?

We made a rule for an awkward case. Yesterday's program might still be sitting in the output directory when today's compiler refuses the source. Finding an executable there is no evidence that *this* build made it. There is a result for a refusal and no successful executable attached to it.

To make the first two measurements in the diagram we unpacked the second draft and asked for two proofs. For the third we took the same arithmetic source and built the program by the recipe of the fourth Arena entry.

The comparison against an archive and the named workers we will meet next made their way to Rat's main branch. The full proof addresses and the program record here describe work on review branches. The distinction matters if you try a command in your installed Rat.

We now had names for the thing sent to the registry, the question asked of the prover and the thing timed on the Arena. We had also discovered a very cheap way of improving our figures for how recently we had proved everything.

Ask Rat twice.
