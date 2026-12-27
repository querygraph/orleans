# The first copy

Look at these two expressions from the point of view of a reader of an export.

```text
f #2 #0
f #5 #1
```

The little numbers count binders, starting at zero for the nearest. You can get the second expression from the first by putting it deeper inside a function and introducing a few variables it never uses.

Lean's exporter has gone to some trouble to write an expression only once. It still has to write both of these. A difference in the number of a variable is a difference in the expression. Now put an evaluator on the job.

| Variable | First frame | Second frame |
| --- | --- | --- |
| `#0` | `b` | `u` |
| `#1` | `v` | `b` |
| `#2` | `a` | `w` |
| `#3` | | `x` |
| `#4` | | `y` |
| `#5` | | `a` |

In the first frame the first expression asks for `f a b`. In the second frame the second expression asks for `f a b`. We would like to find the result of the first calculation when we come to the second one, even though neither the expression number nor the frame number matches.

Opus taught the reader to recognize the two expressions as copies.

## What survives a change of address

Make a list of the variables an expression uses, starting with the nearest. Replace each reference by its position in that list.

| Expression | Variables in order | After renumbering |
| --- | --- | --- |
| `f #2 #0` | 0, 2 | `f #1 #0` |
| `f #5 #1` | 1, 5 | `f #1 #0` |
| `f #1 #5` | 1, 5 | `f #0 #1` |
| `f #1 #1` | 1 | `f #0 #0` |

There are three shapes here. In particular the last row talks about the same thing twice. Keeping only the number of arguments or even a list of the two names of the functions applied would have been hopeless.

For the first two rows we can use one representative. We still have to supply it with the right values. In both of the frames in the previous table the list of values in order is `b, a`. If we change the second frame so that `#5` stands for `c`, the shape remains a match and the list of values changes. We have no right to reuse the answer.

This gives us a division of labor. The reader, which has never heard of `a` or `b` as values in a running calculation, can do the work of recognizing copies. The worker that actually has the frame can gather the values. It must account for the universe parameters too, and for whether it is checking the expression as it stands or allowing a function to take its argument.

Most of our examples have two arguments because they fit comfortably on paper. Imagine a shared expression appearing a thousand times under slightly different towers of binders in a formal development about algebra. Each time you get back to the same problem you would like the expense to be that of finding an old answer.

## First by whose clock?

The source of this idea matters. We were reading the accounts of how other entrants dealt with the expense of making values. One of the most instructive was lojok, written in Mojo. It had stood out on the Arena with a very low instruction count. Its work on shapes, and the approach taken in Diesis, suggested a way to deal with repeated terms in Orleans. The code for finding copies was written for our own reader.

There was a complication. Several threads were filling rows at the same time. Which of several copies would be first?

We let any one of them win. A representative is a name by which we can meet again. Its usefulness does not depend on its position in a historical sequence. The table has to establish an exact match before sharing a name. It records the kind of the expression, the representatives of the parts and how the parts use the variables of the whole. A hash gets us to a candidate. A collision is no evidence of equality.

There is also a limit on how hard the reader looks. A term with too many variables can be left as its own representative. So can a term whose place in the table is expensive to find. In this direction we can afford to make mistakes of omission. The consequence is duplicate work.

The word *first* came back to trouble us when we later began checking a file before the end had arrived. A perfectly good representative number could then refer to a row the checking thread had no right to read.

## The thirty-third variable

For every expression we had a handy answer to the question of which variables it used. A bit was set in a word for every variable it mentioned. To combine two expressions, take the union of their bits. Pass under a binder in the other direction, from a body to the function that binds its nearest variable, and the bit for that variable drops away. The others move down one.

For the first expression of the chapter the low three bits are `101`. The function that binds its nearest variable uses just one of the outer variables. Its low bits read `10`.

Suppose a term mentions variable 32. We have run out of bits.

The safe old answer was to say we no longer had an exact mask and be sparing about reuse. We had been telling ourselves this was an unusual inconvenience. Then we found what the inconvenience cost on a particular declaration. K2 spent an allowance of sixteen million evaluation steps and handed the job back. With a separate table that could record the more distant variables it needed about ninety thousand.

The ordinary word stayed. A flag tells us when to read the word as the number of a larger set. That set can describe variables up to 127. Beyond the reach of the representation, or if the table cannot take a set, there is still a way to say we do not know. Once enough surrounding binders have absorbed the distant variables we may have a small exact set again.

There is an instructive parallel with the spare word in Ordeal. Two things that look like the same question, *how big a number fits in a word?*, led to quite different priorities. Losing the summary of a long chain of applications cost us a walk. Losing the set of variables could cost us the entire attempt at a theorem.

## Memory close at hand

Another observation went in the opposite direction. Most of the applications that refer to variables find those variables in a small neighborhood in the frame. Orleans could gather up to eight words, using a table that says how to pick them out. It could then compare and hash them a few words at a time.

The reader had a neighborhood of its own. Very often an application came in the row immediately following the newest of its parts. If you have just visited that part, you have a fine place to look for a little information about the application. A later implementation put a word there and saved much of the space of the general table of copies.

These are decisions about which memory a processor is likely to have seen lately. They change the virtues of the data structures. A bigger table could save some instructions and keep a worker away from the data it wanted longer. In one of the last experiments before our fourth entry, a smaller session cost us about four billion instructions on Mathlib and saved a quarter of a second. I had asked for elapsed time to come first. Opus chose the smaller session.

## The risk in a shorter route

While the reader and evaluator were changing, so was the plan of work.

The complete plan reconstructs the order in which Lean replays the declarations. On a file that puts everything it needs before it, we could do something cheaper. Account for the records Lean takes first, then let the other records keep the file's order. If the whole job does not pass, go back and ask in Lean's order.

There is a tiny word of English in that description worth a test all by itself. *Before.*

In the first version on the experimental branch a theorem could be available when its own proof was checked. It was possible to finish the job of proving `ask` by citing `ask`. The revision was repaired on the branch. It had never been on the Arena.

Once again the test harness gave us an opportunity to miss it. Consider this line from an attempt to report the outcome of a command in a shell.

```sh
echo "$(basename "$f") exit $?"
```

The intervening command can change the status you think you are reporting. Save the status when the checker returns. In a shell with exit-on-error enabled, take care to reach the recording code on failure too.

```sh
code=0
./orleans check "$f" 8 --lean=format || code=$?
printf '%s exit %s\n' "${f##*/}" "$code"
```

And try a file that has to fail.

When the third entry appeared, the instruction count beside Orleans on Mathlib had come down from 568.5 billion to 234.3 billion. The time I cared about had gone up from 10.71 seconds to 11.42. We now had much less work to do in the ordinary theorem. It was time to see what the workers were doing between theorems.
