# A twentieth of a second

It took us two days to get within a twentieth of a second of ourselves.

On December 27, 2026, the first two programs to finish checking Mathlib on the Lean Kernel Arena were PluPlu, in 8.30 seconds, and Orleans, in 8.35. We had written both. PluPlu was in C++. Orleans was in Rattle, a language so new that when we entered the competition we had to supply the picture to put in the language column.

If you had gone to the Arena looking for a program in second place you could have missed Orleans altogether. It stood sixth. You had to move the mouse over the number in the column with the little clock.

The number beside Orleans was **27.5 seconds**.

## What the clock meant

The Arena had counted the instructions executed by the program, 165.1 billion, and divided by six billion instructions a second. That is a useful convention. If a program does half as much work tomorrow, the Arena can give it credit even on a day when it gets a slow machine. You can compare programs run days apart. A programmer with a very efficient loop on a single core has a chance.

My question was the one you ask after pressing Return. How long before I can do the next thing?

We wanted to use eight workers. I was quite willing to spend more memory if that would get me an answer sooner. The number I wanted was in the little window that appeared when I moved the mouse. So we took the table apart and sorted it again.

| Checker | Language | Elapsed | Billion instructions |
| --- | --- | ---: | ---: |
| PluPlu | C++ | 8.30 s | 197.3 |
| Orleans | Rattle | 8.35 s | 165.1 |
| AITP | Rust | 8.50 s | 237.6 |
| lojok | Mojo | 10.6 s | 98.5 |
| slean | Rust | 10.8 s | 325.8 |
| BLean | Blood | 11.1 s | 467.8 |
| LeanOx | OCaml | 21.6 s | about 1,100 |
| lean-meat | Rust | 55.0 s | 66.6 |

These are selected rows in the order of elapsed time. We kept the table generated at 18:50:19 UTC on December 27. Of the 38 entries then on the page, 32 accepted Mathlib. Thirteen of the 32 were written in Rust. Orleans finished ahead of all thirteen. The first five in the table above are the first five in our sort.

Each time is **one run**. The machine that ran AITP had finished its work four days before the machine that ran Orleans. If the jobs had traded places, or even run a second time, the three at the top might have traded places too. We have no error bars narrow enough to distinguish first from second by fifty milliseconds. We do have an excellent record of why Orleans had once taken over a minute.

| Orleans revision | Seconds to finish | Billion instructions |
| --- | ---: | ---: |
| `c719498` | 60.7 | 5,470 |
| `9c418c8` | 10.71 | 568.5 |
| `6dd2fb5` | 11.42 | 234.3 |
| `6957560` | 8.35 | 165.1 |

Read the middle two rows again. We found a way to get rid of **334 billion instructions**. The new program finished later.

The explanation of those two rows is the first half of this book.

## The two files we owe you

A proof checker has a spectacularly easy way to win a race on a library of correct mathematics. It can say yes.

The Arena puts a great many smaller files in its way. Some must be accepted. Others contain mistakes, sometimes the kind that would let a mathematician prove anything at all. The checker has to find them. It may also say it cannot decide a file. A refusal to take the job is visible on the board.

For this version of Orleans, the count was as follows.

| Required answer | Gave it | Gave the opposite | Declined |
| --- | ---: | ---: | ---: |
| Accept | 267 | 0 | 1 |
| Reject | 233 | 0 | 1 |

Another twelve files allowed either answer. Orleans decided ten and declined two. That explains why one account of the run says we declined two files and another says four.

The valid file we left undecided was `discarded-argument-chain`. The invalid one was `169_byteArrayNotString`. Give someone working on one of these files the program in the second row of our first table and they will wait in vain for a useful answer. PluPlu and BLean answered all 502 required questions correctly.

There is a worse possibility. We once gave Orleans a file ending in a proof of `False`. It accepted. We had already written a regression test for the mistake and the test was green.

That discovery changed the work. Every time we made a faster way to get an answer, somebody had to find a way to make it give the wrong one. The same habit eventually caught a much quieter error in our account of what we had proved about Orleans itself.

## Who is “we”?

I am Alexy Khrabrov. I wanted implementations of Lean in several languages we were developing or using at First Pair. One reason for choosing a proof checker was the quality of the customer. Here was a program that would actually use the arrays, the compiler, the package manager and the registry we wanted to build. And there was another program, written by the people who made Lean, to which we could take a disputed question.

For Orleans we had two conversations going at once. The Claude session began with Fable 5.2. It wrote the first reader, followed Lean's kernel through its rules and put the program on the Arena. The same session continued with Opus 5.6. The change of hands is visible in the credits of two commits, `97df144` and `f4815cd`, on the morning of December 26.

I called the Codex collaborator in the other conversation Astra. Astra began by reviewing the design. For experiments it took another checkout of Orleans and called it Ordeal. In one directory a new evaluator could be changing almost by the minute. In the other we could still ask yesterday's program a new question. The two sides exchanged small files, patches and measurements. Sometimes a suggestion went straight into the program. Sometimes it sent the other side looking for a better way to do the same job.

We will visit both directories. When it matters who suggested a change, who wrote it or who caught it going wrong, we will say so. It was remarkably easy to confuse these three things by the following morning.

## The other race

At the bottom of Orleans is a small package for doing arithmetic on numbers that do not fit in a machine word. We published it in the Den, our package registry. Rat, our package manager, could ask Rattle to prove its contracts.

The library passed. The tests ran and passed. Then we asked for a fresh proof **of the tests**.

It failed.

Later we built three copies of the Arena program. One used the original arithmetic package. One used a repair. The third used a stronger repair with promises a caller could rely on. We compared the three executables byte by byte. All three were identical.

Suppose you run the service that delivers this program. A new package has arrived. The tests have stayed green. You have delivered precisely these machine instructions before. Does anybody have to do any more work?

A caller of one of the three packages can prove something a caller of another cannot. In the second half of the book we will write that caller, damage the package in several ways and follow the evidence all the way to a registry that has to answer the question again tomorrow. We call that job **continuous proving**.

You do not need Lean or Rattle to begin. You need to know what a function call is, and to have waited for a program you thought ought to have finished by now.
