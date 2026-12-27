# A word to spare

At the time of our first races on Morrobay the computer was an Intel Mac with 36 processors as the operating system counts them and 128 GB of memory. The part that mattered to us was a Linux virtual machine inside it. Rattle produced code for x86-64 Linux. The machine we could actually measure had sixteen processors, and a fair number of people with work for them.

A very short file in the home directory told us whose turn it was.

You could have reproduced the source, the compiler, the input and the command line of some of our measurements, and still been a long way from reproducing the measurement. You would have needed to know whether somebody was building a compiler in the next container. Occasionally that somebody was us.

## Ordeal

Astra's copy of the repository had a peculiar advantage. It could stand still.

We could take one commit of Orleans, call it the control, and build several programs whose differences we could account for on a page. In the sister session Opus was at liberty to move on. We agreed which changes were independent. If two affected the same part of the program, there was somebody who had to put them together and test the result.

The control for this experiment was `90b1ec3`. The reader and K2 had already made the big change. The Arena was still showing the earlier program, with a time of 60.7 seconds. We wanted to know whether to send the new one as it stood or with a few more changes.

Astra tried four. One remembered the evaluation of an application that used just one variable. Another remembered how far along a list of arguments the checker had got the previous time, in case the next call began with the same arguments. A third made related declarations more likely to go to the same worker. The fourth used a word that we were already paying to store.

The first two have an agreeable sound to them. They also bring back the question of chapter 3. When does an answer expire? The fourth had the considerable attraction that its answer would be good for as long as the file existed.

## Walking back to the head

Write `f a b c` on paper. There is one function and a list of three arguments. In the export there are three applications. Give them numbers.

```text
row 20       apply f       to a
row 21       apply row 20  to b
row 22       apply row 21  to c
```

The checker arrives at row 22. It can see `c` immediately. It would like the function `f`, how many arguments it is going to see and, in due course, `a`. The links point the other way.

A row for an expression has to hold enough information for several possible kinds of expression. A binder uses a word for a name. A projection has to say which field of which type it wants and what it is taking the field from. An application has a function and an argument. At the time of this experiment it had a spare 32-bit word, called `c` in the program.

There were about 96 million application rows in the census. Even a small extra array beside them was going to be expensive. We already had a place to write something on each of the rows.

When the reader reaches row 20, it knows the number of `f`. Store that number and a count of one. At row 21, inherit the number and add one to the count. Do the same at row 22. Somebody arriving later at the end of the chain can read the head and count at once. We still have to gather the arguments. We have saved a walk to find out how to gather them.

For a head at row 13 it goes like this.

| Row | Count in the high five bits | Head in the low 27 bits |
| ---: | ---: | ---: |
| 20 | 1 | 13 |
| 21 | 2 | 13 |
| 22 | 3 | 13 |

We could have put the whole number of the head in the word. The distribution of lengths and row numbers in our own inputs suggested we could afford to give five bits to the count. The trade bought us answers to two questions at once.

## On the thirty-second argument

If a field is too small for a number, there are two very different things a program can do. It can lose the answer. It can also lose the information that it lost the answer.

The number 32 in a five-bit field looks remarkably like zero if you keep only the low bits. The following argument can then make it look as though a perfectly good application of length one has turned up.

We made zero in the **whole word** mean that there was no summary. A usable summary has at least one argument, so in the implementation in `9c418c8` even a head at row zero can be represented. The ordinary links are always present. An application with an unavailable summary passes the unavailability along to any application built on it.

This is the heart of the boundary test, in numbers.

| Head row | Actual length | Answer from the word |
| ---: | ---: | --- |
| 0 | 31 | Head 0, length 31 |
| 0 | 32 | Follow the links |
| 0 | 33 | Follow the links |
| 134,217,727 | 1 | Head 134,217,727, length 1 |
| 134,217,728 | 1 | Follow the links |

No array of 134 million terms is needed to test the last two rows. We can give the function that constructs a row the number of its child and the few words it needs to know about that child. This is one of the pleasures of writing down a representation precisely. Its limits become cheap to visit.

## What the quarter of an hour bought

We kept the starting times, the number of workers, three measures of system load, the peak memory and the verdict for each run. When a build overlapped a run we marked it. In the following table the input is Mathlib and all the programs use eight workers. We have left out the runs marked as overlapping a build. The times are seconds in the same Linux guest.

| Build | Observations | Median |
| --- | --- | ---: |
| Control | 23.00, 22.97, 23.02 | 23.00 |
| Spare word | 22.42, 22.66 | 22.54 |
| Spare word and scheduling | 22.10, 22.08, 22.26 | 22.10 |

It is a small experiment. You can see every observation behind the three medians. On another input, the export of Lean 4.38, the comparison went 3.26, 3.26, 3.35. Here the third program had lost a little ground in the one run we had of each.

The scheduling change was an idea we knew from slean. Once a worker had finished a large item of work, give it a run of declarations near one another in the tree of names. A worker that has just been through a sequence of theorems about matrices stands a good chance of needing the same types and definitions on the next theorem about matrices.

Which declaration a worker may *use* is a different question. That is governed by its place in Lean's replay. We could change the order in which the workers took the jobs while leaving the visibility test alone.

All the timed Mathlib builds accepted. We also had 331 comparisons with expected answers on smaller files. The two changes went into the version named in Arena pull request 606. The 3.9 per cent in our little experiment is about as much of the improvement as we could reasonably associate with the pair. Going from a minute on the Arena to eleven seconds had required a new checker and a great deal of work on the reader.

## The number five

The next question in Ordeal concerned a different 32-bit word. This one numbered frames. A frame tells the evaluator which values to supply for the variables of an expression. While we stay in that frame a cache can save us the trouble of looking them all up again. A match on expression and frame number is a particularly cheap test.

A worker can check thousands of declarations. We had a budget for how many steps it could take on any one of them. What limit did that put on the number of frames it could enter over its lifetime?

None.

After 4,294,967,296 increments the counter could give a new frame the number of an old one. There was a second clock running at the same time. At the end of a session we could discard the values and start giving out their numbers again. A cache of open applications had survived that reset.

Astra put an application into the cache, ended the session and arranged for a literal to receive the old application's number. The literal was 5. Then Astra set the counter to the last number it could hold and entered the next frame. The old cache entry was still there.

Asked for the application, the evaluator gave back 5.

We checked the failure twice. An assertion that the answer had to be an application failed. An assertion that the answer was precisely the recycled literal succeeded. We had a wrong answer from the evaluator under a forced initial condition. We had no export known to take a worker through that many frames, let alone a proof of `False` by this route.

Astra's experimental repair cleared the table just before a frame number was to be reused. Opus chose a way to keep the common operation cheap. At the start of a declaration check whether the count has gone past the halfway mark. If it has, clear the table and begin counting again. The step allowance of a single declaration leaves ample room in the other half. That last bound is part of the argument for the repair. Anybody tempted to change the budget ought to know it is there.

There were two 32-bit words in this chapter. We had put a summary in the first that would be good as long as a particular expression existed. The second gave an entry its authority for as long as a calculation was in progress. Counting bits was enough to settle the first question. For the second we had to count lifetimes.
