# A no that expires

Fable had a perfectly reasonable question for the reviewer. We were spending a great deal of time comparing the same things. If we had just tried to show two expressions equal and failed, why should we have to try again?

There was a substantial inducement to agree. On one theorem in Mathlib, remembering failed comparisons had bought us a change from 31.6 seconds to 1.6. In an experiment on the whole library the peak memory had come down from 20 GB to 12. The argument for keeping the change was written out in the design. Fable left the reviewer a way to overturn it. Find a file.

Astra found 22.

## The first kernel

We called our first kernel K0. It earned the zero. If we threw away every idea we had for making the program faster, we wanted to have a place to stand.

There are several ways to port a program. You can read what it promises and implement the promise. You can follow its data structures and borrow the algorithms that suit your machine. You can also keep the original file open next to yours and ask, for each step of the original, where that step takes place in your version.

The last was the way we needed to work on K0. The reference was Lean's C++ kernel. We kept a file called `PORTS.md` giving the corresponding files in slean and Gruszka, two Rust implementations that had already made many of the decisions we faced. LeanOx, our earlier port to OxCaml, had left us the results of a surprising number of experiments we did not have to repeat.

We were soon glad to have kept track of the revisions. There were two quite different programs bearing the name slean, for example. The kernel in the branch used by the Arena evaluated terms in environments. Reading the kernel on the other branch would have been a poor way of explaining the time beside slean on the board.

K0 works on expressions. To see how a function behaves at an argument it can put the argument into the expression for the body. Here is one substitution, with numbers for variables in the manner of the export.

```text
function       fun x => f x x
body           (f #0) #0
argument       a
after          (f a) a
```

The two copies of `a` can be two references to the same piece of the store. The applications above them have changed. Make a few thousand substitutions under other binders and you have a great many new pieces of expression to look after. Move a reference to a variable under a new binder and you have to take care that it still refers to the same variable. A large part of the cost of K0 was the cost of being literal about this work.

At least the literal version ran. On the export of Lean's library, K0 took 54.5 seconds with one worker and 8.2 with sixteen. On the same machine slean took 42.8 and 6.1. Gruszka took 10.5 and 1.7. These early local numbers were the best of two, with other work on the machine. They got us through the delightful half hour in which a project first does what it was supposed to do, and into the much longer period in which it has to do it well.

## What a failed comparison says

There is an inexpensive way to compare two calls to `f`. Compare corresponding arguments. If the heads and arguments agree, you are done.

What if the first two arguments you try are different? You still have a chance. Look inside `f`.

```lean
def first (x y : A) : A := x
```

When comparing `first a b` with `first a a`, you can quite properly fail to identify `b` with `a` and go on to identify the two applications. The last argument will be thrown away. A successful check of a declaration can contain any number of unsuccessful comparisons.

Now give the comparison procedure a little memory. After it has established an equality it can reuse it, in either direction. Most of the time that saves work. Under Lean 4.37 it could also make a computation possible that had been stuck on a previous visit.

Here is the complication in the example that cost us the speedup. Lean can transport something from one type to another along a proof of equality. The transport has a computation rule. When the equality is visibly the reflexive one, the transported thing can be used directly. In deciding whether to take that step the checker has to make another comparison.

Two functions in the example had domains which the checker could show equal. To compare their bodies it opened a variable using the domain on the right. In one direction the type it got let a computation go through. In the other direction it got stuck. A successful comparison in the favorable direction was remembered for both directions. A transport that had resisted reduction could now reduce.

If you draw the function that compares two terms as taking just two arguments, this is mystifying. Draw a third argument, *what the checker has learned so far in this declaration*, and you can see the trouble with a table that has only two columns for its key.

## A difference of one preliminary question

There was an excellent starting point in the slean tests, a Lean program called `conversion_remembered.lean`. It constructed declarations and asked Lean to add them to an environment. We needed to go through a different door, the one the Arena used.

Of 43 cases Lean had been willing to add directly, three failed when exported and fed through Lean's own replay program. They involved the order in which the quotient was supplied. We set those three aside for this experiment. Astra added five controls. We now had 45 files that the export checker accepted.

Two of the controls were particularly helpful. Read the following as the order of errands inside one theorem.

```text
short   learn the equality
        compare the expressions that need it

long    try a comparison inside a discarded argument
        learn the equality
        compare the expressions that need it
```

The first errand in the long version can leave a failed comparison behind. That is all it needs to do. The enclosing step succeeds, as in our example with `first`. In the short version we reach the final errand with a clear field. In the long version our new table can supply the old answer.

We ran four versions of the program on one thread.

| What K0 remembered | Accepted | Wrongly rejected |
| --- | ---: | ---: |
| Before the additional table | 45 | 0 |
| A failed pair in either order | 23 | 22 |
| A failed pair in the original order | 24 | 21 |
| Same build, bypass the early return | 45 | 0 |

The third row was an important disappointment. If the only difficulty had been the choice of domain on the right, it would have been tempting to keep two entries for the two directions. We got back one file out of 22. A comparison higher up the tree can depend on the outcome of the inner question that just changed. Remembering which way round we asked the outer question does nothing to tell us about that change.

You might now try looking up successes before failures. That would rescue a pair whose very own answer had changed. What would tell you to try the enclosing pair again?

We took the extra table out. Lean itself has a more limited use for remembering a failure, which K0 retained. We kept the measurements of the big speedup beside the account of why we gave it back.

## Which Lean?

Even the phrase *Lean accepts this file* needed some care.

In an ordinary session, Lean has built up an environment as it read the user's program. An export checker has to reconstruct one. There are constants that the kernel knows how to make. There are constructors and recursors, which the checker can compare with the ones it generated. The order in which things become visible can decide whether a file makes sense. Our three awkward exports had already made this distinction for us.

Astra asked for a theorem that mentions `Quot.lift` and never mentions `Quot` itself. Opus wrote one and gave it twelve names. Take a relation `r` on Booleans. Let `g` be a function that gives the same result on related inputs, with a proof `h` of that fact. Form the class of `a` and apply the function induced by `g` on classes. We should get `g a`.

```text
Quot.lift g h (Quot.mk r a) = g a
```

Name this theorem `a`. The export checker of Lean 4.37.0 refused the file. Name the theorem `d`. It accepted.

In this version of Lean, installing `Quot` installs the other operations on quotients along with it. The program that replays the export takes `Quot.mk`, `Quot.lift` and `Quot.ind` off its list of declarations to install individually. The theorem mentions two of those names. It has no direct reference to `Quot` itself to tell replay that it must go there first.

The checker visits a collection of names in an order that depends on their hashes. Reach the theorem before `Quot` and the machine objects to an unknown constant, `Quot.lift`. Reach it afterwards and the same proof goes through.

We tried twelve names. Three worked, `d`, `A.a` and `aa`. Nine failed. We moved the four quotient declarations to the end of each file. We got precisely the same three yeses.

And Orleans? We rebuilt `6957560` and its successor in pull request 627, `cdbd67e`. We asked both for Lean 4.37 by name. Then we let them choose by the format of the file. Two programs, two options, twenty-four files. All ninety-six answers agreed with Lean. On the file called `a` we could even see the declaration number in the complaint move from eleven to seven as the four records went past it.

There was a further surprise. In the versions we tested, Lean's export checker did not use the version line of the export to choose a kernel. The executable you ran made the choice. A new executable on an old file could give you a very informative answer to the wrong question.

Orleans has an option to make the choice explicit. For the Arena we select by format. To compare two versions of Lean in an experiment we can ask for each in turn. We also distinguish a check of a selected declaration from a check of a library. A diagnostic command can help us find a slow theorem without earning the right to certify the file it came out of.

These distinctions sound like the housekeeping you attend to after writing a checker. In practice they decided which experiments were admissible while we were writing one. A few directories away, Rat would have to make much the same choice about a successful proof of one part of a package.
