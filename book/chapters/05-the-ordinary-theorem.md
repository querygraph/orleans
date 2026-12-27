# The ordinary theorem

If you have a list of the fourteen slowest theorems in Mathlib, here is an attractive way to spend the afternoon. Fix them.

We tried. Our new checker dealt beautifully with twelve of the fourteen. Where K0 took between two and twenty-two seconds apiece, the new one took between thirteen and 964 milliseconds. On the whole library we gained about two per cent in one of the arrangements that worked best.

Some of this was the usual arithmetic of parallel work. You can make a job twice as fast without saving the person waiting for it any time at all, if another job running beside it takes longer. The more interesting part was what we were doing to the other eight hundred thousand declarations.

## Putting off a substitution

The simplest version of an evaluator has an appealing answer to the expense in chapter 3. Leave the body of the function alone. Carry a short list giving the values of its variables. If the body actually needs a variable it can pick up the value then.

Consider this call.

```text
(fun x => fun y => f y x) a
```

A substituting checker can produce a new expression, `fun y => f y a`. An evaluator can return the old inner function together with a note that `x` is `a`. This pair is called a *closure*. When an argument `b` arrives for `y`, the evaluator has enough information to produce `f b a`. If nobody applies the function, we may have saved a walk over a very large body.

A useful value need not be the answer to a calculation. We can remember a call by the number of its head and a run of numbers for its arguments. We can keep a constant together with the universe levels at which it was used. We can even represent the type of a function by a reference to the function itself and find the pieces of that type as somebody asks for them.

There is a catch if you are in the business of checking proofs. Consider

```text
(fun x : A => a) p
```

with our old declarations, where `p` proves `P a`. The function has no use for its argument. An evaluator asked for the result has every reason to return `a` at once. A checker has a duty to notice that `p` has the wrong type for `x`.

The distinction runs right through Orleans. In K2 an expression still to be checked can be evaluated *as it stands*, preserving the application for the checker to inspect. When the same expression is being used for computation the evaluator may take the step that supplies the argument to the function. The choice goes into the cache key. Otherwise the more industrious evaluator could remove the very evidence the checker went to look for.

## K1 pays twice

Our first serious evaluator was K1. Fable tried it in several positions in the program. It could come to the aid of a comparison that had taken too long. It could start work on a whole value after K0 had checked its type. It could be asked for a second opinion and have its answer recorded without letting it influence the verdict.

That last arrangement was essential for development. It was an expensive way to run a race.

On our Linux machine we had several turns at the Arena's Mathlib input with sixteen checking threads. Two of the turns gave us a comparison with K0 alone. It is worth printing both readings of K0.

| Turn | Order of work | Wall seconds | Processor seconds |
| --- | --- | ---: | ---: |
| Morning | K0 | 92.4 | 1,170 |
| Morning | K1 first, 20,000 steps, then K0 | 116 | 1,506 |
| Quiet pair | K0 | 88 | 1,133 |
| Quiet pair | K0, K1 on hard cases, back to K0 if needed | 87 | 1,115 |
| Separate | K1 first, four million steps, then K0 | 238 | 3,418 |

The smaller allowance let K1 finish 781,712 values in 529 seconds of processor time. What did we buy by letting it try two hundred times as many steps?

K1 finished another 11,220 values. Those cost another **1,363 processor seconds**. It spent a further **1,154 seconds** on just 353 that it handed back. K0 still had to check those.

There was an earlier bill as well. In the version that checked the value after K0 had checked the type, every ordinary theorem paid for a trip through two representations. An unfolded definition whose universe levels needed instantiating could bring the machinery for constructing expressions right back into the evaluator.

On Lean's small `Init` library we profiled the program. About a third of the time went into making values and the structures around them. About a quarter went into the old expression machinery. We had given ourselves an excellent tool for taking apart the worst examples of substitution, then arranged for it to carry some of the cost of substitution everywhere it went.

## An economy that made eleven million things

To keep memory down, K1 had a table for sharing values that could start forgetting when there were too many. A forgotten answer in a cache is usually a nuisance of modest size. You work out the answer again.

This table assigned numbers to the things that other tables remembered.

Imagine we have made `f a` before and called it 70. We know its type. We know what happened when we unfolded it. We know that comparing it with value 96 succeeded. Now the table that recognizes `f a` forgets the entry. Next time round we construct another copy and give it the number 205.

All three pieces of information about 70 can still be in memory. We have lost our way to them. Worse, the number 70 may occur inside something else we hope to recognize. Construct `g (f a)` with 205 as its argument and it too looks new.

A proof in category theory gave us the count we needed. With the small exact table and the fallback that could forget, `Pentagon.secondMap` produced 10.8 million values in fourteen seconds. With exact sharing throughout the same job it produced 2.2 million in 3.1 seconds. K0 could still do it in a second.

A cache of answers and a table that gives the questions their names have different obligations. K2 would put a limit on how long a worker kept a whole collection of values. When the collection went, the facts indexed by its numbers would go with it.

## A change of hands

Fable's last credited revision on the morning of December 26 had made a number of pieces of K1 much more economical. Among them were the treatment of arguments already known by value and the way a variable could be named by its type. The first revision credited to Opus took a session of work across the end of one declaration and into the next.

The next large step was a new evaluator. At 12:34 in the afternoon the repository gained K2, experimentally, beside K1. At 1:40 it gained the revision that gave K2 the first look at each eligible declaration.

That hour of commits can give a very misleading idea of how long it took to design K2. The measurements in the previous sections, the abandoned versions of K1, the design review and the work of other implementers were all available on the desk.

What if a worker could check **both** the type and the value in the same representation? What if it could keep universe arguments beside a closure instead of making another copy of the expression? And what if, when it was asked to check a function against a function type, it could go down the two together?

We had good teachers. We learned to check values directly and follow a function down its expected type from AITP. From slean we took the idea of comparing two functions under their binders, with a frame for each side. LeanOx and the Lean 4.38 branch of slean had shown how to keep a session alive across declarations. We wrote our own implementation of these ideas in Rattle.

Following the expected type is particularly easy to try by hand.

```text
wanted     (x : A) → B x
offered    fun y : A => body y
```

Check the domain. Open both bodies with the same fresh variable, say `v`. Check `body v` against `B v`. If the domain of the offered function is written some other way, check that it is a type and compare the two domains. If the wanted type cannot be seen to be a function type, the special procedure can give up.

For a function with many arguments we can keep going down the two columns. We avoid manufacturing a separate long expression for the inferred type merely to take it apart again. We will return to an interesting question about this procedure. Once the check has succeeded, which type can we safely write on the value and keep?

## Permission to say yes

K2 received a very specific job for exports of Lean 4.38. Try a definition, a theorem or an opaque constant. If it checks, say yes. Otherwise hand the declaration to K0. K0 begins its own check from fresh state. Inductive blocks, axioms and the quotient go to K0 in the first place.

There is no vote. A refusal by K2 to take a job has no bearing on the answer. An acceptance by K2 ends the inquiry.

In an early run on Mathlib, K2 took 812,102 out of 812,805 eligible declarations. That denominator can be recovered from our census. Add the definitions, theorems and opaque constants. Only 703 of those declarations went on to K0 in that experiment.

In development we could force both kernels to examine every declaration. In the run recorded at the transition, K0 agreed with every K2 acceptance on Mathlib, Lean's own library and Std. The account for Mathlib came to 236 seconds of thread time for K2 and 1,310 for K0.

On December 26 we agreed to take K2's yes. The decision put the cost of finding a bad yes squarely on us. The path through K0 gives us a way to keep K2 small and to put a budget on it. It does nothing for a declaration that K2 has just mistakenly accepted.

That is why we kept a way to run both. And it is why Astra, in the other checkout, was about to spend part of a precious afternoon trying to make four billion things happen without waiting for four billion things to happen.
