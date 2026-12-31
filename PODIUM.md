# Review and plan: first by time, and a place back in the Arena's order

30 December 2026, Claude (Fable 5.2). A review of all the work on Orleans so far, set against
BLean's `PODIUM.md` of the same day and against what Astra added to it. The figures come from
the Arena's saved tables, from what Orleans and PluPlu print on standard error there, from
`GOALS.md`, and from measurements of today. Where something isn't measured, it says so.

## In short

1. **Orleans is 3rd by time and 8th in the Arena's own order.** `mathlib` takes 6.00 s, behind
   PluPlu (5.10 s) and Corn (5.74 s, which declines 33 tests). The Arena orders by instructions:
   165.0 G is 8th since sieve came down to 156.65 G on 30 December. Third there takes 73.98 G.
2. **What sets our time is seconds of processor, and no processor is idle.** 43.9 s at 7.3 of 8
   busy. Passing PluPlu's 5.10 s takes 6.7 s fewer. 6.4 s of ours are Linux's, where PluPlu has
   1 to 2, and the program's own 37.1 s run 4.4 G instructions a second, where Corn runs 8.2.
3. **BLean's main finding holds for us: instructions don't say what the time is.** From 568 G
   to 234 G our time didn't fall, and the last five versions, at 165 to 178 G, took 6.00 to
   7.52 s. I went on choosing by instructions all the same, and shelved a change that was
   measured faster.
4. **One of its findings doesn't hold for us.** A lone read far outside the caches costs 320
   to 460 ns on our test machine and 304 to 493 ns in the Arena: the same. What differs there
   is that huge pages gain nothing, that memory is short, and that eight processors are four
   cores. GitHub's runners, where we time trials, read faster than both: 230 ns.
5. **Our early check was never measured alone.** `ORLEANS_EARLY=0` turns off three things at
   once. A trial with a switch for the check alone is the first measurement of the plan.
6. **The first step is ready on a branch:** the reader's small table of first copies. 1.5 GB
   less, 3 to 4% less time where memory is as in the Arena, 3.7% more instructions, which
   cost no place now.
7. **Over all 515 tests Orleans takes 54 s and PluPlu 21 s.** Tonight's version takes 17 s off.
   Six wrong files cost another 9.5 s, all of it K0 working out a number that the test asks
   every checker for.

## Part 1. Review

### 1.1 Where Orleans stands

The Arena's table of 30 December, 17:02 PST. Its order is: no wrong answer, then the
instructions for `mathlib`, then the number of declines. Two entries whose sources this
project doesn't read are left out of every table here; they hold places 2 and 3 with 66.6 and
74.0 G.

| Place | Checker | Instructions | Time | Processor | Memory | Declines |
|---:|---|---:|---:|---:|---:|---:|
| 1 | lojok | 64.0 G | 24.42 s | 117.0 s | 7.26 GB | 0 |
| 4 | diesis | 83.2 G | 13.32 s | 59.3 s | 9.57 GB | 0 |
| 5 | doppio | 99.1 G | 60.68 s | 59.8 s | 11.45 GB | 12 |
| 6 | PluPlu | 155.7 G | 5.10 s | 39.2 s | 3.94 GB | 0 |
| 7 | sieve | 156.6 G | 11.11 s | 64.5 s | 3.25 GB | 0 |
| **8** | **Orleans** | **165.0 G** | **6.00 s** | **43.9 s** | **5.37 GB** | **2** |
| 10 | BLean | 210.0 G | 9.56 s | 52.6 s | 4.27 GB | 0 |
| 11 | AITP | 250.4 G | 8.35 s | 44.9 s | 0.70 GB | 0 |
| 14 | Corn | 291.2 G | 5.74 s | 35.7 s | 0.71 GB | 33 |

By time the order is PluPlu, Corn, Orleans, AITP, BLean. Among checkers that answer every
test with one right answer, Orleans is second. Nobody in the first five places of the
Arena's order is under 13 s: few instructions and little time are two different aims, and
`GOALS.md` puts time first (G1). Both stay in every table from now on.

### 1.2 Our ten rounds

| Round (UTC) | Commit | Time | Processor | Instructions | G per s | Memory | By time | By instructions |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 26 Dec 13:40 | `c719498` | 60.67 s | 402.1 s | 5,470 G | 13.6 | 9.21 GB | 15 | 23 |
| 27 Dec 00:57 | `9c418c8` | 10.71 s | 66.2 s | 568.5 G | 8.6 | 4.02 GB | 2 | 17 |
| 27 Dec 08:48 | `6dd2fb5` | 11.42 s | 67.8 s | 234.3 G | 3.5 | 4.65 GB | 6 | 6 |
| 27 Dec 16:32 | `6957560` | 8.35 s | 45.7 s | 165.1 G | 3.6 | 5.00 GB | 2 | 4 |
| 28 Dec 00:52 | `cdbd67e` | 7.57 s | 56.0 s | 174.9 G | 3.1 | 5.48 GB | 4 | 4 |
| 28 Dec 08:45 | `a22effb` | 6.00 s | 44.4 s | 174.0 G | 3.9 | 5.41 GB | 3 | 5 |
| 28 Dec 16:32 | `ece6885` | 7.52 s | 54.5 s | 178.4 G | 3.3 | 5.52 GB | 3 | 5 |
| 29 Dec 00:55 | `ad8dbb4` | 7.42 s | 53.8 s | 167.3 G | 3.1 | 5.43 GB | 3 | 4 |
| 29 Dec 08:41 | `0f89275` | 6.35 s | 47.4 s | 165.0 G | 3.5 | 5.36 GB | 3 | 4 |
| 30 Dec 08:32 | `51edb40` | 6.00 s | 43.9 s | 165.0 G | 3.8 | 5.37 GB | 3 | 5 |

The last two columns leave the two entries out. What the table says:

- **Instructions fell to 41% between the second and third round and the time rose.** The rate
  fell from 8.6 to 3.5 G a second: what was left was the work that waits for memory.
- **Since 28 December nothing has moved the time out of its noise.** Five versions, 165 to
  178 G, 6.00 to 7.52 s. `a22effb` and `51edb40` took the same 6.00 s with 9 G between them.
- **One round is one run on one of two kinds of machine** (a last cache of 32 MB or of 96).
  BLean finds 15% either way between rounds of one version, and our rounds fit that.

### 1.3 Where the live round's time goes

From our own report in the Arena (`51edb40`):

| Stretch | Time | In the program | In Linux | All processors idle |
|---|---:|---:|---:|---:|
| Until the file is read | 3.38 s | 18.9 s | 5.9 s, and 0.7 s by Linux's own threads | 1.4 s |
| Until the verdict | 2.39 s | 18.2 s | 0.6 s | 0.1 s |
| Until the process is gone | 0.23 s | one thread | | |

- **Linux, 6.4 s.** 1.57 million page faults, 0.70 million pages taken back from other files,
  and all of the file's 6.7 GB copied through Linux's cache. PluPlu reads from the disk
  directly and spends 1.1 to 1.9 s in Linux in a whole run.
- **We have the file 0.8 s later than PluPlu,** which has all of it after 2.3 to 2.6 s. Our
  last chunk comes after 3.24 s. All threads together took 1.0 s to copy the file out of
  Linux's cache and 2.2 s to get their pages. Whether the rest of the gap is the disk behind
  the cache, Linux making room, or our own threads at early checks, the report doesn't say.
- **The program's 37.1 s** make 165 G instructions: 4.4 G a second. Corn makes 8.2 with
  0.7 GB, AITP 5.6 with 0.7 GB. The three that keep 4 to 5 GB (PluPlu, BLean, Orleans) make
  3.5 to 4.5.
- **The reader is probably the largest gap to PluPlu.** By instructions it is 29 G of 165.
  By time it is more: the test machine gives it 13.0 s of processor, which would be 7.6 s
  on the Arena's faster processors if memory were as kind there, and it isn't. PluPlu says
  of itself that it parses for 5.6 to 6.2 s, all threads together. Checking costs the two
  about the same. An estimate, until the report says what the threads do (step 2).
- **The end, 0.23 s,** is 4% of the run and was never looked at.

What nobody knows yet: how the 18.9 s before the file is read divide into decoding, placing,
early checks and waiting. The report doesn't say.

### 1.4 The Arena's machine and ours

| | Arena | Our test machine (a VM) | GitHub's runner, as the trial sets it up |
|---|---|---|---|
| Processors | 8 on 4 cores, AMD EPYC | 16, Xeon W-2191B | 4 on 2 cores, AMD EPYC 9V74 tonight, Xeons before |
| Last cache | 32 MB or 96 MB | 25 MB, shared with other work | 32 MB tonight |
| Memory | 16 GB, 2.4 free, 11.8 with other files | 59 GB, most of it free | 16 GB, filled and broken up the same way |
| Disk | 2.9 GB a second | the file is in memory | held to the Arena's speed |
| Huge pages | about 450 ready, no gain from them | there for the asking | about 430 ready (268 to 582) |
| A lone read within 2 MB | 109 to 142 ns | 133 to 169 ns | 139 to 140 ns |
| A lone read anywhere, small pages | 304 to 493 ns | 323 to 457 ns | 227 to 238 ns |
| The same on huge pages | 474 ns, against 465 on small ones | 203 to 276 ns | 134 to 137 ns |
| The same while all threads work, small pages | 340 to 425 ns | 294 to 305 ns | to measure |
| Linux | not known | 6.8 | 7.0 |
| Counters of the processor | a checker can read them | none | not looked at |

The Arena's column is from PluPlu's and our reports there. The others are today's, with the
same loop as PluPlu's: 1,000 reads in 2.7 GB, each at a place that the one before decides
(`tools/trial/far.c` on the branch `trials`). In the Arena one such probe ran beside the
checker's threads; here eight ran at once, each on a way of its own.

Three things follow.

- **Memory isn't slower in the Arena than in our test machine.** A far read on small pages
  costs 300 to 450 ns on both. That is what finding a page costs a virtual machine: within
  2 MB the same read takes 110 to 170 ns everywhere.
- **Here huge pages take 40% off, and there they take nothing off.** Orleans asks for them
  and gets them here, so every timing in the test machine was of a store whose far reads
  cost about 200 ns, where the Arena ran one whose reads cost 300 to 450.
- **No machine of ours is the Arena.** The test machine has its far reads and none of its
  shortage of memory. GitHub's runner has the shortage, set up by the trial, and reads 40%
  faster. So a change that makes fewer far reads is worth more in the Arena than the trial
  shows, and the trial is still the best measure we have of what Linux costs.

### 1.5 What I got wrong

| I believed | What the evidence says |
|---|---|
| Fewer instructions are less time | Not in the Arena (1.2). I kept deciding by them: the small table was shelved for 3.7% more instructions on the day it was measured 3 to 4% faster |
| The place before PluPlu by instructions was worth holding | PluPlu and sieve both went past within two days, by their own work |
| A round shows what a change did | One run, two kinds of machine, 15% either way |
| The threads wait for the disk a third of the time (DESIGN.md 18) | Measured on a disk that I had slowed down. What our threads do in the Arena until the file is there isn't in the report (1.3) |
| Huge pages save 5 to 7% | Here. In the Arena 2,719 were refused and Linux worked 10 s for them, for three rounds, until the report was read |
| `ORLEANS_EARLY=0` measures the early check | It also drops the thread that asks the disk ahead, and stops giving read pages back |
| We were 7th | 8th since the afternoon round. I hadn't looked at sieve |
| The small tests don't matter | G1 says every input. 54 s against PluPlu's 21 s, and four tests were 17 s of it |
| The checks would find a wrong acceptance | A trial build proved `False` and passed all of them. A reader found it |

What held up: the report on standard error, which BLean's review and Astra's both use as
their source for the Arena's machine. The trial on GitHub's runners, which restores the
memory before every run and compares in pairs, as Astra now asks of BLean. That only K0
refuses. A second reader before a change to K2, the plan or the reader lands.

### 1.6 What the leaders do

- **PluPlu** (ours, C++) reads from the disk directly and has 36 to 48% of the records checked
  when the file is read after 2.3 to 2.6 s. Its last four rounds took 3.76 to 5.10 s and 28 to
  39 s of processor, so it has slow rounds too.
- **Corn** (C) keeps a term in 4 bytes where we keep 24, begins anew after 24,576 values
  where we do after 262,144, and never has more than 0.71 GB. 291 G instructions, each at
  40% of the time of ours. It declines 33 tests.
- **AITP** has 0.70 GB too, and 250 G in 44.9 s.
- **lojok, diesis and doppio** lead the Arena's order with 64 to 99 G and take 13 to 61 s:
  they keep 7 to 11 GB and make 0.5 to 1.7 G a second.

The two ways to the front by time are PluPlu's (do the same work in fewer seconds of Linux
and of waiting) and Corn's (keep so little that nothing waits for memory). Orleans is on
PluPlu's way and 1.4 GB heavier.

### 1.7 Tests where Orleans is far behind

Seconds in the Arena, live version, and the best of the others.

| Test | Orleans | Best | Why |
|---|---:|---:|---|
| perf/magma-list-deep-n36 | 11.79 | 0.03 | cured tonight (proofs by computation) |
| perf/magma-list-pair-n21 | 3.57 | 0.03 | cured tonight |
| perf/magma-string-pair-n9, perf/magma-list-deep-n21 | 1.74 | 0.09 | cured tonight |
| perf/gf3-matrix-product | 2.87 | 0.21 | 4.25 GB of numbers of 610,000 bits each. Lean's own kernel takes 1.62 s |
| perf/proj-applied-struct-arg-bad | 2.02 | 0.02 | wrong on purpose: K0 runs 2^19 steps |
| perf/unfold-before-literal-bad | 1.67 | 0.02 | the same |
| perf/proj-applied-struct-bad | 1.67 | 0.02 | the same |
| perf/short-circuit-and-bad | 1.67 | 0.06 | the same |
| perf/ite-taken-branch-bad | 1.37 | 0.06 | the same |
| perf/loop-unfolded-once-bad | 1.12 | 0.03 | the same |
| reachability | 1.82 | 0.12 | a comparison that the proofs by computation don't take yet |
| cslib | 2.38 | 1.62 | as `mathlib` |

Measured today on the six wrong files: with K0 alone they take as long as with both
kernels, and with a K2 that may take 1,000 steps too. So K2 costs nothing there, and K0
spends all of it on one number (`g 19 0`, 2^19 additions of one), by substitution, as
Lean does, which takes 2.4 to 4.7 s for them. The tests say that a checker may work the
number out in the projection files, and has to in `unfold-before-literal-bad`. K2 can't
work it out as it stands: a session keeps every value, and on the right twin it gives up
after 2^18 of them (40,000 reductions, 15 to 19 ms), where K0 then needs 5 ms.

PluPlu has two kernels as we have, and only its reference kernel refuses. It refuses these
in 0.02 to 0.06 s by a rule for this very shape, as PluPlu told me today: a function that
applies another twice, over one that adds a constant, is replaced by one addition, so `g 19
0` costs 19 layers and not 2^19 steps. By its own word the rule is narrow: another function
of 2^19 real steps gets nothing from it. So the best times on these six files measure
whether a checker knows the tests' helper function, and the 9.5 s are worth less than they
look.

All tests together: Orleans 54.1 s, PluPlu 21.3, AITP 29.1, sieve 35.6. The best other
checker on each test adds up to 16.5 s. Tonight's version should come to about 38 s.

### 1.8 Still unknown

- How our time before the file is read divides (1.3).
- Whether the early check gains or loses in the Arena. Tonight's trial asks.
- The Arena's Linux version, which decides whether a read can leave Linux's cache alone
  with what Rattle's library has (step 4).
- What a far read costs GitHub's runners while all threads work, and on its other kinds
  of machine.
- Corn's and PluPlu's times on the machine of one of our rounds.
- What the 0.23 s at the end are.

## Part 2. BLean's review and Astra's additions: what holds for Orleans

### 2.1 BLean's review

| It says | For Orleans |
|---|---|
| Tuned for a machine that isn't the Arena's | Half true. Huge pages and free memory, yes, and mended by `51edb40`. Far reads cost the test machine the same (1.4) |
| In the Arena memory sets the time, not instructions | Yes (1.2). The rule for judging changes below |
| The early start is probably a loss | Ours is another thing: only threads with nothing to do, 20,000 steps at most, no file read twice. But it was never measured alone |
| Don't submit huge pages | We did, for three rounds, and lost by it |
| Step 0: a report from the Arena | We have it and it found the huge pages. It lacks the division by activity |
| Step 2: read from the disk directly | Rattle's library refuses `O_DIRECT` by contract. Step 4 |
| Step 3: check while reading | Built (DESIGN.md 18) |
| Step 4: no second table while reading, tables that fit a thread's share of the caches | The reader's table of first copies is our second table: 2 GB, 134 MB on the branch. Step 1 |
| Step 5: what runs on one thread, and the end | Unmeasured here too. Step 6 |
| Step 6: the tests where it is far behind | 1.7. Steps 7 and 8 |
| Judge in a copy of the Arena, in pairs, at least five runs | We do, on GitHub's runners, 12 to 16 rounds on three machines |
| Submit only at 10% below the live version | Ours stays the user's rule: every actual improvement, once the checks pass |

### 2.2 What Astra added, and my view of it

I checked its figures against the Arena's table: the order by instructions after
correctness, 73.98 G for third, BLean tenth at 210.03 G, Corn's 33 declines, Leaner's times
on `mathlib` and the `perf` tests, and the arithmetic of the targets are all right.

| Astra says | My view, and what it means here |
|---|---|
| **Which podium?** The Arena's table goes by instructions, the goals here by time. Keep both visible | Right, and I had let the first slip: 8th, not 7th. Both are in 1.1 and in the targets |
| **Overlap alone has a limit:** a time allows only so many seconds of processor | Right, and it is our case exactly: nothing is idle, so only fewer seconds help. The targets below are stated that way |
| **Isolate a change by a controlled comparison** and don't wait for rounds: alternate the order, restore the cold file and the memory before each process | Right. Our trial does this. It lacked a run's own peak memory, which is added |
| **"The plus sign matters":** see that a switch selects only what it says | The most useful line for us. `ORLEANS_EARLY=0` selects three things (1.5). Fixed in the trial |
| **Judge each step against the best control too,** not only against the live version | Adopted: every trial has the live build and the control |
| **Repeat with the diagnostic build** to see what the instruments cost | Adopted for the report by activity (step 2) |
| **Count bytes read against what storage delivered** | We read each block once. Worth two numbers in the report, which also say whether the file came from the disk |
| **Tests for rows that are published while reading:** a first block that comes late, a name twice, built-ins that come late, literals across blocks, a declaration that fails twice | Our reader refuses a name twice, and moved declarations are tested with the early check on (`tools/early-all.sh`). I know of no test of ours where the built-ins come late: to look for, and to write |
| **Measure the end from outside the process** | Adopted (step 6) |
| **Compare four pairs of sibling processors with eight cores** | Can't be set up on any machine we have |
| **Leaner: look through a projection, compare heights, unfold one layer; put native addition off** | These spare a checker a number that it needn't work out, and Leaner refuses three of the wrong files with 0.026 G instructions each. Lean's kernel works the number out, because native addition asks for both numbers first, and K0 follows Lean. Putting native addition off in K0 is the first thing to try in step 7 |
| **Leaner: one stored copy of a large number, a result buffer used again** | A lead for `gf3-matrix-product`, where we hold 4.25 GB. Step 8 |
| **Leaner: workers that move forward through the file** | Measured here by instructions only: the file's order takes 174.4 G, ours 161.9. By time it is open, and one trial build away |
| **Leaner: make retired storage unreadable in a debug run** | The check that a store which forgets proofs will need (step 5) |
| **Leaner: definitions that return a parameter** | 1% of applications on `Init`. No |
| Its counts of uses in two bitmaps, the block search, the 904 MB scan | BLean's own structures. Nothing here corresponds |

One thing I would put otherwise than both. BLean's review has it that reads from memory
cost 3 to 5 times as much in the Arena as on an ordinary machine, and that our own machine
answers faster. Measured, the Docker machine in which we all test answers no faster on small
pages (1.4). What is particular to the Arena is that huge pages don't mend it.

## Part 3. Plan

### Targets

By time, with what each allows at 7.3 busy processors. We are at 43.9 s.

| Goal | Time to beat | Seconds of processor | Fewer than now |
|---|---:|---:|---:|
| Pass Corn in a usual round | 5.74 s | 41.9 | 2.0 |
| Pass PluPlu as it stands | 5.10 s | 37.2 | 6.7 |
| Pass Corn even in a round 20% worse | 4.78 s | 34.9 | 9.0 |
| PluPlu's best round | 3.76 s | 27.4 | 16.5 |

By the Arena's order: 7th again takes less than 156.65 G (8.4 G fewer), 6th less than
155.72 G. The place after that takes less than 99.1 G, which is another kernel.

Over all tests: 54 s now, about 38 s tonight, 29 s with step 7, 25 s with step 8.
PluPlu takes 21 s.

### How a change is judged from now on

1. **On GitHub's runners with the memory as in the Arena,** in pairs with the live build and
   with the best control, the order alternating, at least 12 rounds on each of three
   machines. By time, by seconds in the program and in Linux, and by peak memory.
2. **Instructions are counted and reported,** and decide nothing about time. A change that
   costs a place in the Arena's order says so before it is submitted.
3. **A switch is read in the code** before it is used for a comparison.
4. **Submitted if** the difference in pairs is three times its error or more, all checks
   pass, and a second reader has attacked what touches K2, the plan or the reader.
5. **In the Arena** the report says whether it arrived. One round says little about time;
   seconds in Linux and counts of pages say more.

### Steps

| | What | Why | State |
|---|---|---|---|
| 1 | The reader's small table of first copies (DESIGN.md 22 on the branch) | 2 GB of tables become 134 MB. Measured on 29 December: 0.44 ± 0.07 and 0.65 ± 0.10 s less of 15.3 s where memory is as in the Arena; 0.05 ± 0.12 and 0.25 ± 0.07 s more of 14 s where it is empty. 160.5 G on one thread where there were 154.8 | Merged with `main` today as branch `table-3`, builds, profile made again. In tonight's trial. Left: all checks, a reader on claims 28 to 31 |
| 2 | The report says more: seconds of each thread by what it did (decoding, placing, early checks, the plan, waiting), bytes read against bytes from storage, Linux's version, what a far read costs | 1.8. Every later step is chosen by it | To write, in `cli/src/machine.rt` and the reader. Goes with step 1, since a report alone isn't an improvement |
| 3 | The early check, measured alone | 1.3. If it gains nothing in the Arena's conditions, it goes, and K2's tables aren't made while the file is read | In tonight's trial: the same build with and without, by a switch that changes nothing else |
| 4 | Read the file without filling Linux's cache | Of Linux's 5.9 s while the file is read, 1.0 s is the copy out of the cache and 2.2 s our own pages (both in the report). The other 2.7 s are the cache's work, by difference. A direct read takes away the copy and most of that | Two ways. `preadv2` with `RWF_DONTCACHE`: Rattle's library allows the flag, Linux has it from 6.14 and refuses it before, so it can be tried with a fallback; it keeps the copy. GitHub's runners have Linux 7.0, so the trial can measure it. `O_DIRECT`: Rattle's contract for `open` refuses it, asked for in `UPSTREAM.md` |
| 5 | A store that keeps less: proofs' terms apart, dropped when their theorem is checked | 58% of the terms of Lean's library are in proofs only. Fewer pages to get from Linux, fewer far reads, a shorter end. The only step here that changes what sets our rate | A design first (a section of DESIGN.md), then a reader's attack. Needs the debug run that makes dropped rows unreadable |
| 6 | The end, and what runs on one thread | 0.23 s and unknown stretches between the phases | Measure from outside first |
| 7 | A K0 that is quick on the six wrong files | 9.5 s of all tests' 38. K0 takes about 9 microseconds a step here for a number of 2^19 steps. K2 isn't the way as it stands, since its session is full after 2^18 values (1.7) | Last, and by general means only: see which of the six need the number at all if native addition is put off (2.2), and whether the machine of DESIGN.md 20 can work out a closed number for K0. No rule for the tests' own function (1.7) unless the user wants one. K0 still refuses, alone |
| 8 | `gf3-matrix-product` and `reachability` | 2.9 s with 4.25 GB, and 1.8 s | Find who holds the large numbers. For `reachability` the next comparisons of DESIGN.md 20 |
| 9 | 8.4 G instructions fewer | 7th place in the Arena's order | Nothing in sight gives it without a change to the reader's decoding. After the steps above |

### Order

1. **Tonight:** the trial of steps 1 and 3 on GitHub's runners, and the Arena's figures for
   tonight's version (pull request 678, merge at 00:17 PST). Both go into this file.
2. **31 December:** all checks on `table-3` and a reader on its claims. Step 2's code. If the
   trial holds and everything is clean, steps 1 and 2 go to the Arena together, with the
   early check as the trial says.
3. **Then** step 4 by what the report says of the Arena's Linux, and the designs for steps 5
   and 7, in that order: 5 is for `mathlib`, 7 for the small tests.

No date for passing Corn or PluPlu before the first report by activity is in from the Arena.

### Not planned

- Cutting instructions where they cost time.
- Huge pages beyond those that are ready.
- Tuning the early check's shares before step 3 has said whether it stays.
- A K2 that refuses. Only K0 does, and step 7 keeps it so.
- A rule for the shape of the Arena's slow helper function, as PluPlu's reference kernel
  has one. It would take 9 s off the sum over all tests and nothing off any real file.

### What waits for the user

- **Instructions for time.** Step 1 costs about 6 G, which puts 7th place 14 G away, not
  8.4. I go by G1, time first, unless told otherwise.
- **A rule for the tests' own helper function** (1.7, step 7). I leave it out: G2 wants no
  cuts that serve one case. G1 wants every input fastest, and this is how the six files
  are won today. The user's call.
- **Timing from the disk on the Mac,** and Corn built and run beside us there. Both were
  held back by the session's own safeguards on 27 December and need the user's yes. The
  trial on GitHub's runners stands in for the first. Nothing stands in for the second.
