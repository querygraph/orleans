# The missing seconds

An eight-second program can leave you with a great deal of time on your hands. On December 27 we appeared to have misplaced twenty-one seconds.

Here is the calculation Opus did when the fourth result appeared. The Arena had kindly supplied a second clock. It added up all the time the program had spent running on the processors. While eight workers are running flat out, a second on the wall clock costs eight seconds on that clock. It had charged us 45.7 seconds.

Eight times 8.35 is 66.8.

What had become of the other 21.1?

## Three accounts of the same job

Put the three fast entries beside each other. Charge each for eight processors from the instant it starts to the instant it finishes. Give it credit for all the time the operating system says it spent on a processor. The last column is the difference. All four columns of numbers are in seconds.

| Build | Elapsed | Available | Used | Left |
| --- | ---: | ---: | ---: | ---: |
| `9c418c8` | 10.71 | 85.68 | 66.2 | 19.48 |
| `6dd2fb5` | 11.42 | 91.36 | 67.8 | 23.56 |
| `6957560` | 8.35 | 66.80 | 45.7 | 21.10 |

Here at last are the two middle rows we left unexplained in chapter 1. From `9c418c8` to `6dd2fb5` we threw away 334 billion instructions and took longer. **We hadn't saved any processor time.** We were getting about 8.6 billion instructions done per processor-second in the first of these runs and 3.5 in the second. And we had left a little more of the machine unused.

One way to keep a processor busy is to ask it over and over whether another one has finished. That can give you a splendid number of instructions per second. A thread waiting for a load from memory, meanwhile, may be charged for its entire time on the processor and retire few instructions. A thread put to sleep waiting for a file disappears from that account. We couldn't tell from the arithmetic alone how long any of these things had lasted.

What the middle row gave us was a very good reason to stop treating instructions saved as seconds in the bank.

## How we got to 8.35

Even on the machine at home the reader used to make its workers wait. Put a window round a stretch of the file, give everybody a piece and wait for all the work on that stretch to finish. Now move the window. In the time it takes the last worker to arrive, seven others may have finished their pieces and be quite ready to start another.

Opus let a worker take a chunk through its several stages. There were still things that had to be done in order. You must know where the last piece ran out of space for names to know where to put the first name in this one. But a reader can get on with the next job when *that job's* prerequisites are ready. The time for the reader here went from 2.65 to 1.95 seconds. The word beside the newest part of an application saved a little more.

The evaluator had had its own version of the last worker problem. It took only one of the terms with the deep variables of the last chapter to occupy a worker long after the others finished. And while one worker was doing a perfectly ordinary job, it might be asking the memory system to fetch a value another few instructions could have made from the data it had to hand.

We had kept the program that could measure these things separate from the one we were going to enter. Now one of the measurements went into the entry itself.

There is a file called `orleans.profile` in the program's directory. It tells Rattle how frequently control took the different paths through Orleans. To make it we had to build a compiler that put counters in the program. Rattle already knew how to use the profile. Our own design document had said it couldn't do this. We had mistaken a difficulty getting the counts for a limit on what the compiler could do with them.

In this run 143 places in the program accounted for nine calls in ten. The compiler could afford to put the called code directly at these sites. Knowing where a branch usually went also helped it decide which values to keep in registers and which way to lay out the code.

In four runs of each build in turn, on eight workers at home, we went from 8.60 to 8.33 seconds. That was a useful gain. It has acquired a quite undeserved precision by its proximity to the 8.35 on the Arena. The two numbers came from different machines. The local comparison is the evidence for using the profile.

By this time we had thrown away quite a few other promising ways of using the machine. Looking ahead and bringing in a row before we came to use it cost five billion instructions and saved no time. We tried making space in the cache by looking a shorter distance for a value near its newest part. Against a starting time of 8.28 seconds, the figures in the notebook were 8.24, 8.27 and 8.40. Two runs of a *single build* could differ by four tenths. We left it alone.

There was a less glamorous way to improve a measurement. On the shared machine we took turns. At the start of a timed turn you tried to make a directory called `.bench-turn`. Whoever succeeded put a little file inside saying who had the machine, at what time, and for how many minutes. When a turn was scarce you took yesterday's executable along too. You might have only a quarter of an hour to find out whether today's was any better.

## What came in from the disk

At home we could keep the equivalent of 7.9 processors busy. The new Arena figure was 5.47. The last column of our little accounts had hardly budged.

What do you do when you get a result you don't believe? Read the file again.

That was precisely our problem. **We kept reading the file again.**

The operating system had an excellent use for six or seven gigabytes of otherwise unoccupied memory. It kept a copy of Mathlib for the next fellow. At home the next fellow was usually us. The Arena could give our program a link to a perfectly good copy of Mathlib on a volume without anybody on the machine having read it.

Here was a hypothesis we could afford to test without another entry. Put eight processors and sixteen gigabytes in a container. Arrange for the file to come from disk at a limited rate. At 1.2 billion bytes a second the 6,744,548,877 bytes of our file would take at least 5.62 seconds to arrive. There was an immense amount of checking to do. How much could we do in those five seconds?

## An unfinished book

Imagine that someone is handing you a book, a gathering of pages at a time. All the pages through 80 are in place. Somebody has finished page 88. Can you start checking a reference on page 70?

You can read the reference. You can look up a passage on page 40. You cannot yet certify that the author used a chapter title only once in the book.

In the next design the reader lent K2 a view of a **completed prefix** of the file. Only through 80. The order in which workers announced they were done could differ from the order of the pages. The prefix advanced when it could advance without a gap.

The trick was lending very nearly the entire store without copying it. A worker took the lock used for adding to the store, copied the addresses and lengths of the arrays and registered as a reader. It could then release the lock. If an array had to move, the writer would have to wait for the last such reader to leave. One table needed a private copy. The association of a name with its declaration can change even for a name on an old page.

There is a particularly nice trap here for anyone who has just read the last chapter. Which copy of a term is the first copy? The first one **some worker found**. A perfectly finished row on page 70 might have in it the number of a row on page 88. The evaluator could use the number to tell that two terms had the same representative. It could not go and fetch that row.

The draft broke this rule. A review also caught a way that a bad file could make a worker write into another's rows. A third mistake lay in which arithmetic the early checker could skip. We will see that one very shortly.

In the revised program a few small reads first tested whether there was any point in going to this trouble. When the file came slowly, a second set of threads kept reads outstanding. A worker waiting for a chunk, or for its own chunk to have its turn, could now take a little of the completed prefix and check declarations. The worker went back to see if the chunk was ready after each one. Expensive declarations could wait for the ordinary plan. So could anything that took over 20,000 steps.

The full file still got the last word. A name twice, a declaration out of order, even the definition of addition in the prelude might disqualify the early work. Some records Lean takes specially at the beginning had to be checked again. If the short plan failed, we went back through the whole job in Lean's order. The file had to get the same consideration it would have had on a fast disk.

## The experiment after the race

Roughly 350,000 declarations had been accepted by the time the last chunk came in. These were the local medians. Parentheses give the number of runs.

| Where the bytes came from | Arena build | `9c51276` |
| --- | ---: | ---: |
| Disk at 1.2 GB/s | 12.6 s (3) | 10.1 s (6) |
| Disk at 1.85 GB/s | 10.2 s (2) | 9.6 s (2) |
| Already in memory | 8.9 s (3) | 8.7 s (3) |

The builds differed in several respects. What gave the disk hypothesis some force was the way the advantage diminished as we made it easier to get the bytes. We had a way to recover two and a half seconds under one quite reproducible handicap. We had no measurement telling us how many of those seconds the Arena would give us. We put timers in the program so that next time we could ask.

The program in second place had done **none** of this early checking. And the one in the right-hand column was about to lose its job as our candidate.

At 1:36 that afternoon Astra had sent the other directory two small questions about what a value could remember.
