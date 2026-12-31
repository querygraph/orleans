# Review and plan: first by time, and a place back in the Arena's order

30 December 2026, Claude (Fable 5.2). A review of all the work on Orleans so far, set against
BLean's `PODIUM.md` of the same day and against what Astra added to it. The figures come from
the Arena's saved tables, from what Orleans and PluPlu print on standard error there, from
`GOALS.md`, and from measurements of today. Where something isn't measured, it says so.

Parts 1 to 3 are the review and the plan as first written. Part 4 is Astra's review of them,
in its own words. Part 5 has what the trials said, and Part 6 my answer to Astra, with what
its review changed here. Where Part 4 showed a statement of Parts 1 to 3 wrong, the statement
is corrected in its place and says so.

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
5. **Our early check loses time where the threads are late, and gains where the disk is.**
   It was never measured alone: `ORLEANS_EARLY=0` turns off three things at once. Measured
   alone (Part 5), it costs 0.28 to 0.58 s of 16 s on GitHub's runners. There four processors
   have the file read 2 s after the disk has given it, and the check takes the readers'
   time. The Arena isn't such a place: by our own report the last chunk comes after 3.24 s
   and the file is read after 3.38 s, with 5% of the processors' time idle. So the check
   stays for the time that the disk leaves, and gives way when the threads are late (5.2).
   What we lose in the Arena is the disk's time: PluPlu has the same file after 2.29 s.
6. **The candidate is on a branch (`podium-1`):** the reader's small table of first copies,
   the early check for the disk's time only, and a report of what the threads spent their
   time on. On four processors with the Arena's memory it takes 0.84 ± 0.08 s less of 16 to
   18, 5%, and 1.19 GB less of 4.98 (5.3). Where the disk is slow it takes as long as the live
   code. 3.7% more instructions, which cost no place now. It goes to the Arena when every
   check is clean and two readers who didn't write it have found no hole. The first reader
   found one on 30 December, in the small table: a term could get a first copy of which
   nobody knows what it reads (5.4). It is repaired. The second found none in it, and an old
   one beside it that the live version has too: with a small `LEAN_NAT_MAX_SIZE`, which the
   Arena doesn't set, a number past Lean's limit was computed (5.5). That is repaired on the
   branch as well, and the checks run on that form.
7. **Over all 515 tests Orleans takes 54 s and PluPlu 21 s.** Tonight's version takes 17 s off.
   Six wrong files cost another 9.5 s, all of it in K0: in three of them for one number of
   2^19 steps, in the other three for arrays and a loop (corrected, 6.1).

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
| Processors | 8 on 4 cores, AMD EPYC | 16, Xeon W-2191B | 4 on 2 cores: AMD EPYC 7763 or 9V74, or Xeon 6975P-C |
| Last cache | 32 MB or 96 MB | 25 MB, shared with other work | 32 MB tonight |
| Memory | 16 GB, 2.4 free, 11.8 with other files | 59 GB, most of it free | 16 GB, filled and broken up the same way |
| Disk | 2.9 GB a second | the file is in memory | held to the Arena's speed |
| Huge pages | about 450 ready, no gain from them | there for the asking | about 430 ready (268 to 582) |
| A lone read within 2 MB | 109 to 142 ns | 133 to 169 ns | 139 to 140 ns |
| A lone read anywhere, small pages | 304 to 493 ns | 323 to 457 ns | 227 to 258 ns |
| The same on huge pages | 474 ns, against 465 on small ones | 203 to 276 ns | 134 to 137 ns |
| The same while all threads work, small pages | 340 to 425 ns | 294 to 305 ns | 189 ns (142 on huge pages) |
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
| perf/short-circuit-and-bad | 1.67 | 0.06 | wrong on purpose: 600 unpacked fields against `Nat.beq` |
| perf/ite-taken-branch-bad | 1.37 | 0.06 | wrong on purpose: a permutation of 300 against its inverse |
| perf/loop-unfolded-once-bad | 1.12 | 0.03 | wrong on purpose: a loop of 300 with its points shifted |
| reachability | 1.82 | 0.12 | a comparison that the proofs by computation don't take yet |
| cslib | 2.38 | 1.62 | as `mathlib` |

Measured today on the six wrong files: with K0 alone they take as long as with both
kernels, and with a K2 that may take 1,000 steps too. So K2 costs nothing there, and all
of it is K0's. In the first three (5.35 s) K0 works out one number (`g 19 0`, 2^19
additions of one), by substitution, as Lean does. The tests say that a checker may work the
number out in the projection files, and has to in `unfold-before-literal-bad`. K2 can't
work it out as it stands: a session keeps every value, and on the right twin it gives up
after 2^18 of them (40,000 reductions, 15 to 19 ms), where K0 then needs 5 ms.

*Corrected after Astra's review (4.5):* I had written that all six are about that number.
The other three (4.15 s) have no such thing: they compare unpacked arrays, a permutation
with its inverse, and a loop with another, which Lean refutes by unfolding as K0 does.
Lean takes 2.4 to 4.7 s for the six.

PluPlu has two kernels as we have, and only its reference kernel refuses. It refuses the
first three in 0.02 s by a rule for this very shape, as PluPlu told me today: a function
that applies another twice, over one that adds a constant, is replaced by one addition, so
`g 19 0` costs 19 layers and not 2^19 steps. By its own word the rule is narrow: another
function of 2^19 real steps gets nothing from it. So PluPlu's time on those three says
that it knows the tests' helper function.

*Corrected:* that is not all there is to these files. sieve, which evaluates and may
refuse by what it evaluates, takes 0.07 to 0.17 s for each of the six, with no such rule,
and PluPlu takes 0.03 to 0.06 s for the three without the number. A kernel that works a
closed term out quickly refuses all six quickly. Ours works by substitution wherever it
may refuse, 3 to 4 microseconds a step in the Arena.

All tests together: Orleans 54.1 s, PluPlu 21.3, AITP 29.1, sieve 35.6. The best other
checker on each test adds up to 16.5 s. Tonight's version should come to about 38 s.

### 1.8 Still unknown

- How our time before the file is read divides (1.3).
- Whether the early check gains or loses in the Arena. On GitHub's runners it loses (5.1,
  5.2). They have four processors where the Arena has eight, and there the threads are late
  and not the disk. The Arena's report says the opposite of its own machine (5.2).
- Why our file comes 0.95 s later than PluPlu's from the same disk: Linux's work for the
  cache's pages on one thread, that thread's wait for a processor, or the shortage of memory.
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
| **Leaner: look through a projection, compare heights, unfold one layer; put native addition off** | These spare a checker a number that it needn't work out, and Leaner refuses three of the wrong files with 0.026 G instructions each. Lean's kernel works the number out, because native addition asks for both numbers first. K0 has put native arithmetic off since 26 December (`NAT_WAITS`), which is why the right twins are quick: I had forgotten that here, and Astra says so (4.5). The wrong twins need the number |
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
| 1 | The reader's small table of first copies (DESIGN.md 22 on the branch) | 2 GB of tables become 134 MB. Measured on 29 December: 0.44 ± 0.07 and 0.65 ± 0.10 s less of 15.3 s where memory is as in the Arena; 0.05 ± 0.12 and 0.25 ± 0.07 s more of 14 s where it is empty. 160.5 G on one thread where there were 154.8 | Merged with `main` as branch `table-3`, builds, profile made again. Measured again (5.1): 0.30 ± 0.05 s less, 1.18 GB less. In the candidate (5.3). Left: all checks, and the reader on claims 28 to 31, who is at work |
| 2 | The report says more: seconds of each thread by what it did (decoding, placing, early checks, the plan, waiting), bytes read against bytes from storage, Linux's version, what a far read costs | 1.8. Every later step is chosen by it | Written on the branch `podium-1`: the threads' time by eleven kinds, by the clock and on a processor, how long they had no processor, how many rows waited for the chunks before; of the thread that asks ahead, its time on a processor and without one; Linux's version; megabytes read and from storage; a far read within 2 MB and anywhere. Goes with step 1, since a report alone isn't an improvement |
| 3 | The early check, measured alone | 1.3. If it gains nothing in the Arena's conditions, it goes, and K2's tables aren't made while the file is read | Measured twice (5.1, 5.2): on four processors it loses 0.28 to 0.58 s, all of it in threads that wait for their turn, and none for the disk, which is ahead there. In the Arena the disk is behind (our report there), so it stays for that, and gives way while a chunk has come that nobody has begun. Written on the branch `podium-1` and measured (5.3): 0.39 ± 0.07 s less than an early check at every wait where the threads are late, the same where the disk is (−0.01 ± 0.05 s), and there the early check is worth 3.4 s of 20.8. Since `0ef5aaa` it also ends when the last chunk has been begun, which the fourth trial found to change nothing that can be measured (5.4). On a disk half as fast as the threads the rule is 0.36 ± 0.07 s ahead of an early check at every wait |
| 4 | Have the file as soon as the disk can give it, without filling Linux's cache | In the live round PluPlu has the file after 2.29 s and we after 3.24 s, from the same disk. It reads past the cache on 16 threads; ours come through the cache, asked for by one thread, which does all of Linux's work for those pages itself. Linux takes 5.9 s of processor while the file is read. How much of it is the cache's isn't known: the 1.0 s for reads and 2.2 s for pages in the report are by the clock and summed over threads, so they can't be taken from it, as Astra points out (4.1). The report gets each thread's processor time by activity first (step 2) | Two ways. `preadv2` with `RWF_DONTCACHE`: Rattle's library allows the flag, Linux has it from 6.14 and refuses it before, so it can be tried with a fallback; it keeps the copy. GitHub's runners have Linux 7.0, so the trial can measure it, against a control that reads the same way without the flag (6.1). `O_DIRECT`: Rattle's contract for `open` refuses it, asked for in `UPSTREAM.md` |
| 5 | A store that keeps less | 58% of the terms of Lean's library are in proofs only, and 63 to 71% of Mathlib's. But as the rows lie, only 320 MB of whole pages belong to single proofs, and a page given back after it was written saves no fault (Astra's count, 4.3). So dropping rows when a theorem is checked gives little; rows would have to lie apart, with ids that stay | No change to the store before a trace of page uses, in the order in which the threads work, shows what could go before the most memory is reached. Then a design, a reader's attack, and the debug run that makes dropped rows unreadable |
| 6 | The end, and what runs on one thread | 0.23 s and unknown stretches between the phases | Measure from outside first |
| 7 | A K0 that is quick on the six wrong files | 9.5 s of all tests' 38, in two groups (1.7): 5.35 s for one number of 2^19 steps, 4.15 s for arrays and a loop. sieve does each of the six in 0.07 to 0.17 s by evaluating. K2 isn't the way as it stands, since its session is full after 2^18 values | First a profile of K0 on each wrong twin: what forces the slow operand, and how often argument vectors are built again (Astra, 4.5). Then whether the machine of DESIGN.md 20 can work a closed term out for K0. No rule for the tests' own function unless the user wants one. K0 still refuses, alone |
| 8 | `gf3-matrix-product` and `reachability` | 2.9 s with 4.25 GB, and 1.8 s | Astra found both causes (4.5, checked in 6.2). GF(3): the machine of DESIGN.md 20 charged an addition of large numbers like a product, and gave up. Written on the branch `podium-2`: a step for 64 limbs read or written, a product by its factors, and 2^28 steps, which are the six seconds that the budget was meant to be. On one thread here the test takes 2.6 s and 26 MB, where it took 7.1 s and 4.15 GB. Only that file has been tried. A reader found on 30 December that it lets the numbers of one question take 15 to 32 GB (5.5): it waits for a bound on those, and doesn't go with the candidate. `reachability`: the machine stops eight times for reason 25, no step made after a look |
| 10 | K0's hashes on pages that are made when used | 383 MB that are written to and never used when K2 goes first (Astra's count, 4.2). In the Arena these are 110,000 of the 262,000 page faults after the file is read, by our own report | A trial by itself. Small in time, 7% in memory |
| 11 | K2 reads the tops of a new value's arguments from an array of their own | A third of the arguments lie more than 1 MiB behind in the thread's values (Astra's count, 4.4). Whether those reads miss the caches isn't known | A trial by itself, with a build that holds each top against the old way |
| 9 | 8.4 G instructions fewer | 7th place in the Arena's order | Nothing in sight gives it without a change to the reader's decoding. After the steps above |

### Order

1. **Tonight:** the trial of steps 1 and 3 on GitHub's runners (done, 5.1), a second one for
   the early check (done, 5.2), a third with the candidate (done, 5.3), a fourth with its
   last form and a disk between the two cases (done, 5.4), and the Arena's
   figures for tonight's version (pull request 678, merge at 00:17 PST). All go into this file.
2. **31 December:** the candidate is the small table, the early check that gives way when
   the threads are late, and the report of step 2 (branch `podium-1`). Its profile made
   again, all checks, the reader on claims 28 to 31. Then to the Arena, if it holds against
   the controls. Its report from there says what the thread that asks ahead waits for, and
   that decides how step 4 is built.
3. **Then,** each by itself: GF(3)'s charge (step 8), which is hours and not days; K0's
   hashes (10) and K2's tops (11) as trials; the profile of K0 on the wrong twins (7).
4. **After those:** reading past the cache (4) with the right control, and the trace that
   step 5 waits for.

The order after the first point is from Astra's review (Part 4) and my answer (Part 6).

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
- **Eight processors and a cold file.** The trial has four, and Astra is right that four
  can't say what eight do (4.1). GitHub's larger runners cost money; the disk in our test
  machine is the point above.

## Part 4. Astra’s review, 30 December 2026

**Keep the disk watcher. Test the small table with early K2 off. Then try lazy
allocation of K0's hash pages before moving any proof bodies.** The goal is lower
eight-thread Mathlib wall time with the same verdicts. BLean's review prompted the
right question about overlap. Here the answer depends on which kind of wait we remove.

In the [round used above](https://github.com/leanprover/lean-kernel-arena/actions/runs/52871662204),
Orleans answered all 503 scored cases correctly. Both declines were on `either`
inputs. From [5.998 s](https://github.com/leanprover/lean-kernel-arena/actions/runs/52711238067/job/163134602889)
it takes 4.4% less elapsed time to catch Corn and 14.9% to catch PluPlu. Even with
all eight CPUs busy, 43.898 CPU s takes 5.487 s. Catching PluPlu's 5.101 s therefore
requires removing at least 3.09 CPU s. At today's occupancy the target in Part 3
is about 6.7 CPU s. These are comparisons with recorded runs on different machines.

### 4.1 The cost of doing work early

I paired the [memory trial](https://github.com/querygraph/orleans/actions/runs/52897913227)
by round within each runner. The [build list](https://github.com/querygraph/orleans/blob/cbef89b/tools/trial/builds.txt)
matters. `now` is `c928f07` with proofs by computation. The Arena measured `51edb40`.
`t1` adds the switch to `now`. `s1` also has the small table and its new profile.
On these trial branches `ORLEANS_EARLY=wait` makes
[`Early::go_on`](https://github.com/querygraph/orleans/blob/161d897/kernel/src/early.rt#L80)
return immediately while retaining the disk probe, watcher and page return on cold
files. The reviewed `main` at `ae244d7` does not accept `wait`.

Mean change in elapsed seconds, candidate minus control, ± one standard error of
12 paired differences per column, calculated from the printed hundredths. Each job
used four threads under memory pressure.

| Candidate minus control | [Job 1, Xeon](https://github.com/querygraph/orleans/actions/runs/52897913227/job/163765488708) | [Job 2, EPYC](https://github.com/querygraph/orleans/actions/runs/52897913227/job/163765488719) | [Job 3, Xeon](https://github.com/querygraph/orleans/actions/runs/52897913227/job/163765488794) |
|---|---:|---:|---:|
| `s1 wait` − `now` | −1.00 ± 0.10 | −1.23 ± 0.11 | −0.85 ± 0.14 |
| `s1 wait` − `s1` (only early checking changes) | −0.51 ± 0.11 | −0.59 ± 0.10 | −0.46 ± 0.08 |
| `s1 wait` − `t1 wait` (table and profile) | −0.57 ± 0.10 | −0.67 ± 0.08 | −0.38 ± 0.12 |
| `t1 ORLEANS_EARLY=0` − `t1` (also loses the watcher and page return) | +7.95 ± 0.06 | +7.18 ± 0.10 | +8.02 ± 0.12 |

**The combination beat `now` in 35 of 36 pairs**, averaging 15.23 s against 16.25 s,
6.3% less time. All 216 checks accepted. On the same small-table binary, `wait` beat
early K2 in 33 of 36 pairs. Reading finished 1.54 s sooner and the interval from
read completion to `checked at` grew by 1.02 s. That leaves 0.52 s saved despite
doing about 115,000 fewer declarations early.

The switch build `t1` itself averaged 0.21 s less than `now` at the same settings.
So use the within-binary comparison for the early check. Retest the profiled
candidate against the best control at eight threads, keeping the slow-disk case
separate. A four-thread trial cannot predict the Arena margin.

**Check the measurement before choosing the I/O path.** Three details change the
interpretation of §§1.3 and 3.

- [`Times::now`](cli/src/machine.rt#L47) reads process CPU time. [`Course`](export/src/ahead.rt#L855)
  sums elapsed intervals across workers, including sleep and preemption. Subtracting
  1.008 s for reads and 2.210 s for pages from 5.860 system CPU s cannot identify
  2.642 s of cache work. The fault totals come from the whole machine. Record process
  faults too. Time from `checked at` to external exit includes reporting and teardown,
  and the external clock includes startup. Compare markers around store release with
  the parent's monotonic clock through `wait4`.
- [`watch`](export/src/ahead.rt#L924) records its last one-byte probe. Also timestamp
  the last worker's bulk read and the last published row. In [`6933fad`](https://github.com/querygraph/orleans/blob/6933fad/export/src/ahead.rt#L991)
  the activity log still measures elapsed intervals. `touch` precedes the log,
  page touches during decode overlap it, and `give_back` falls under placement.
  Separate the cost of [`Hand::take_in`](kernel/src/early.rt#L164) from `offer`.
  Each hand rechecks closure roots and looks up built-ins as its view grows.
  The 20,000-step limit covers a declaration, leaving this setup outside the limit.
- [`ORLEANS_READ=past`](https://github.com/querygraph/orleans/blob/3ef09d7/export/src/ahead.rt#L956)
  also disables the watcher and page return, even if the flagged read fails.
  Compare `ORLEANS_EARLY=0` with and without `past` first, then hold the same scheduling
  policy on both sides. Report fallback calls, bytes requested including boundary
  overlap and bytes from storage. A successful flagged read alone cannot establish
  that a page bypassed the cache.

### 4.2 The first 383 MB to try

**K0's shared hash array is almost empty on Mathlib.** In
[`prepare`](kernel/src/check.rt#L416) we reserve one four-byte hash per expression.
`own_pages` writes a zero every 1,024 entries even when K2 goes first. After
[`replay`](kernel/src/replay.rt#L1647) I counted nonzero hashes and blocks containing
at least one. A computed zero is stored as one, so this counts filled slots even when
several workers computed the same hash.

| Eight threads, `--lean=format` | Early accepts | Filled hashes / 113,031,998 | Occupied blocks / 110,383 | Verdict |
|---|---:|---:|---:|---|
| `ORLEANS_EARLY=0` | 0 | 768,958 | 16,906 | accepted |
| `ORLEANS_EARLY=1` | 143,083 | 768,958 | 16,906 | accepted |

These are **counts** from a scratch Rust translation of `ae244d7` on the Mac, with
bounds and overflow checks. It lacks Linux read-ahead and huge pages. For a control,
`unfold-before-literal-bad` filled 466 of 887 hashes with K2 first and all 887 with K0
or both. All three rejected declaration 58 for reason 11.

Try keeping the dense address space and committing pages on demand for K2-first runs.
93,477 empty blocks amount to 382,881,792 bytes at 4 KiB per block. That is a ceiling
for this array under small pages. The reader can still set peak RSS before it exists,
and [planning already overlaps the writes](kernel/src/check.rt#L421).

- Keep one shared table. Removing it makes [each worker allocate its own](kernel/src/term.rt#L338).
  Guard the first access to each actual page, accounting for base alignment. The winner
  writes first and publishes readiness with release. Readers acquire it before any load,
  including the child probes in [`hash_stored`](kernel/src/term.rt#L439). Never clear a
  published slot. This avoids reading a shared zero page and then paying for a second fault.
- Retain eager allocation for dense replay. Race two workers on the first and last slots of
  one page and compare all computed hashes after join. Measure process faults, memory
  after `prepare`, worker finish and time through exit. Drop the change if the extra
  branch costs the saving. Check whether this array actually got huge pages first.

### 4.3 Which proofs can go?

I checked the [Arena Mathlib export](https://github.com/leanprover/lean-kernel-arena/blob/ea09d69e/tests/mathlib.yaml)
against SHA-256 `69b9d2463f562f5aef126a74b64629fe55922370edccbbf00540c9c25a46c290`
(Lean 4.38.0-rc1, format 3.2). It has 118,667,316 lines, **113,031,998 expressions**
and 573,487 theorem records. Both Mathlib counts above used this file.

| Reachable only from | Rows | Share of rows | Whole 4 KiB pages | Share of pages |
|---|---:|---:|---:|---:|
| One theorem's value | 71,578,216 | 63.3% | 78,160 | 11.8% |
| Any number of theorem values, including one | 80,069,309 | 70.8% | 194,491 | 29.4% |

To reproduce the count, mark every declaration type, every non-theorem value and
every recursor RHS permanent. Give theorem values their theorem ordinal. Walk expression
IDs backwards, propagating the permanent bit and the smallest and largest ordinals to
each operand. Combine the same three fields across each page. Equal nonempty ordinals
without a permanent mark mean one owner. Assume page-aligned 24-byte rows, counting a
straddling row on both pages. This gives 662,297 pages. On Lean 4.37's own library the
same walk reproduced all three row counts in [Design §4](DESIGN.md#4-the-store).

**Only 320 MB of whole pages belong to single proofs**, even though their rows
add up to 1.72 GB. Including pages shared by several proofs raises the ceiling to
797 MB. The census knows the future and ignores [first-copy
references](kernel/src/heap.rt#L2481), live closures, the reader's searches and replay
after a failed short plan. Lean 4.37 can also unfold theorem bodies.

Before changing the store, replay a trace of page uses in actual worker order. Include
the last use of each representative and the last worker holding a view. Plot bytes
that could have been retired **before the peak**. Dropping a page after reading it
cannot save its first fault. If the trace warrants a redesign, try packing private
proof rows together with stable IDs and a way to recover the original rows on late
references or full replay. Keep 4.37 dense. In a debug build poison retired rows
and force both a later reference to an earlier proof and a failed short plan.

### 4.4 A narrower K2 experiment

[Heap::add_eight](kernel/src/heap.rt#L1048) and [add_run](kernel/src/heap.rt#L957)
gather a bound on variable numbers (`top`) from scattered 32-byte values. In another
eight-thread Mathlib run of the translation with early checking off, I counted each
actual argument in a newly allocated run of values once, excluding padding, heads and
level lists. The run accepted. Here is how far each argument ID lay behind the next
value ID in its worker's heap.

| Distance in IDs | Arguments |
|---|---:|
| 1–32 | 79,823,921 |
| 33–1,024 | 64,000,159 |
| 1,025–32,768 | 81,631,800 |
| Over 32,768 | 116,545,266 |

**34% reached back over 1 MiB for twelve bits.** Some old values may be very hot.
Distance alone cannot tell us how many reads missed. Try a worker-local `u16` array
of tops indexed by value ID. At the usual session threshold it spans 512 KiB where
the values span 8 MiB. Grow with the heap. Read only argument tops there, keeping the
head's `GROWS` flag and mutable scope counts on the original value. Compare every maximum
with the old calculation in a diagnostic build, including zero padding, long runs,
rollback, resets and small limits. A stale top can change [fresh variable
identity](kernel/src/heap.rt#L1145). Drop the array if the extra writes cost as much
as it saves. This leaves the frozen rows alone after the unsuccessful 16-byte trials.

Keep the heavy jobs first. In [`go_over`](kernel/src/replay.rt#L1685) the parent sorts
the light jobs as the workers start. Measure time blocked on `light.wait()` and the
last worker's finish. If the sort delays workers, try `PAIRS=2` between file order
and today's four pairs. It keeps some sharing by binder type and halves the maximum
number of dependent binder reads per key. The `file` trial in `3ef09d7` changes only
the short plan. It also removes the sort, so a win needs that breakdown.

### 4.5 Three different reasons for slow small tests

**The six rejections.** I checked the [test sources](https://github.com/leanprover/lean-kernel-arena/tree/ea09d69e/tests/perf)
and summed the unrounded times in the snapshot used in §1.1.

| Files in `perf/` | Seconds | What they exercise |
|---|---:|---|
| Both `proj-applied-struct*-bad` and `unfold-before-literal-bad` | 5.353 | The doubled computation `g 19` |
| `short-circuit-and-bad`, `ite-taken-branch-bad`, `loop-unfolded-once-bad` | 4.151 | Unpacked arrays, an inverse permutation and a loop with shifted indices |

The helper rule in §1.7 could address **at most the first 5.353 s**. I would leave it
out. [K0 already postpones native arithmetic](kernel/src/check.rt#L3249) with
`NAT_WAITS`, a 512-step attempt and an argument comparison. Trace what first forces
the slow operand on each twin. For a change that can help both groups, count the
argument vectors rebuilt after [`whnf_core_cached`](kernel/src/check.rt#L2144) has
the head and arguments. With a visible quotient, [`reduce_recursor`](kernel/src/check.rt#L2091)
can collect the same arguments twice more. Pass the original head and one ordered slice
to both helpers. Preserve quotient priority, all trailing arguments, the reduction flags,
numeral limits and K0's first failing declaration. Check each good twin too.

**The Boolean machine already attempts `reachability`.** On the matching export, one
thread of the translation with `ORLEANS_TOLD=1 ORLEANS_SLOW=1` and `--lean=format`
recorded eight stops across the four expensive proofs, all reason 25.
In [`after_look`](kernel/src/k2/cases.rt#L1309)
a register was replaced and `drive` made zero reductions. Doubling only the depth passed
to `step` in `drive` from six to twelve left all eight stops, each with `everywhere`
set on the rule K path. Both runs accepted by fallback. Trace which side of the equality
is still blocked in `compared`. Try one more distinct register under the same fuel
limit, with a repeated state going back to K0. Require K2's ordinary equality check
before reducing by K. Adding a new top-level result type can wait.

**GF(3) exhausts the work budget.** With the same diagnostics, `Gf3Bench.big._proof_1_1`
hit reason 16 at the default 2²⁶ and again at 2³². A guarded diagnostic run with
`ORLEANS_CASES=1099511627776` finished in the machine with 373,806,221,911 charged
steps, 74 states and 3,860 collections. All three runs accepted. I counted the charges
in [`Cases::operate`](kernel/src/k2/cases.rt#L1684). Addition, AND, OR and XOR together
accounted for 99.4% of the charged steps. Their share of elapsed time is unknown.

The formula includes a product of the two limb counts even for a linear pass.
Test a separate bounded allowance for limbs read and written by linear operations.
Keep independent ceilings on transitions, allocation, live limbs, nonlinear work and
Lean's numeral size. Recheck `tools/computation.sh`, `tools/slow-numbers.sh` and the
wrong twins. Measure peak live limbs and total time including every K2 retry and K0.
The diagnostic ceiling would allow far too much work on other inputs.

### 4.6 What I would send to the Arena

Start with the simplest reader that wins the cold pairs. Keep `wait` as a control
until the profiled release build reproduces its gain. Treat lazy hashes and K2 tops
as separate trials. Cross the two only if each earns its place. Before shipping,
require the same scored answers, check the 12 `either` cases separately and run the
small-limit, early-reader, changed-copy and right-copy checks. Keep the full-plan
fallback, [`Plan::is_sound`](kernel/src/replay.rt#L910) and K0's sole authority to
reject. None of the counts above establishes a new Arena time.


## Part 5. What the trials said

Each trial runs on GitHub's runners (four processors on two cores, 16 GB), with the file on
a disk held to the Arena's speed. Before every run the memory is filled and broken up as the
Arena's is when `mathlib` begins, or left empty. The builds of a round run in an order that
changes, and a difference is taken within its round. The error is that of the mean.

### 5.1 The small table and the early check, 30 December 20:00 PST

Three jobs with memory as in the Arena, 12 rounds each: two on a Xeon 6975P-C and one on an
EPYC 7763 with a last cache of 32 MB. One job with empty memory, 8 rounds, on an EPYC 7763.
All 264 runs accepted the file. The base is the live program's code.

| | Memory as in the Arena, 36 rounds | By machine | Empty memory |
|---|---:|---|---:|
| The base takes | | 14.9, 14.9 and 18.2 s | 15.1 s |
| The early check off, nothing else changed | −0.28 ± 0.06 s | −0.30, −0.23, −0.30 | −0.52 ± 0.02 s |
| The small table | −0.30 ± 0.05 s | −0.23, −0.29, −0.39 | +0.04 ± 0.02 s |
| Both | −0.82 ± 0.07 s | −0.69, −0.80, −0.97 | −0.46 ± 0.02 s |
| The same code, built twice | 0.21 ± 0.06 s apart | 0.17, 0.20, 0.25 | 0.07 ± 0.03 s |

- **The early check loses on every machine.** With it the file is read in 6.1 s and not in
  4.85 (the Xeons), and the checking after it is 0.96 s shorter. Until the file is read it
  takes 5.3 s of processor, which buy 3.8 s afterwards. The time in which the four
  processors are idle while the file is read stays what it was, 4.4 s against 4.7: the
  early check doesn't fill the waiting, it takes the readers' time.
- **Why, as far as the code says.** A thread goes to the early check whenever its chunk
  can't go on. Mostly that isn't for the disk but for its turn: chunks are handed over in
  the file's order. A turn comes within microseconds. A look at K2 gives the thread back
  after a declaration, 50 microseconds on average and a millisecond at worst, and the
  threads behind it wait as long. The second trial measures this by itself.
- **With the early check off the small table gains more:** 0.54 ± 0.06 s, a pair that
  Astra took from the same logs (4.1). The two together are 1.03 ± 0.07 s against the live
  code as it was built for the trial, 0.82 against the faster of its two builds.
- **The small table gains where memory is short** and costs nothing where it isn't. With
  it Linux takes 0.76 s less and has 0.46 million page faults fewer of 1.28 million, and
  the most memory is 3.80 GB, not 4.98. The program's own time rises by 0.36 s: the
  instructions that the table costs.
- **Two builds of the same code are 0.2 s apart,** 1.3%, by where their functions come to
  lie. So a difference between two builds below about 0.3 s needs more builds than one of
  each, or a cause that is seen by itself, as the page faults are here. A switch within one
  build has no such error.
- `ORLEANS_EARLY=0` took 7.7 s longer. Nothing follows from it: without the thread that
  asks ahead, the trial's disk gives each reader 128 KB a millisecond, which no real disk
  does. The next trial has a job with 1 MB.

### 5.2 The early check four ways, 30 December 21:00 PST

One build with switches, so no difference here is one of layout. Three jobs with memory as
in the Arena, 12 rounds each, on an EPYC 9V45, an EPYC 9V74 and a Xeon 8370C; one with empty
memory, 8 rounds, on a Xeon 6975P-C. All 264 runs accepted the file. The build also says
what its threads did while the file was read.

| Against the reader as it is | Memory as in the Arena, 36 rounds | By machine | Empty memory |
|---|---:|---|---:|
| It takes | | 15.9, 16.3 and 18.9 s | 13.4 s |
| No early check; a thread that waits for its turn sleeps | −0.58 ± 0.09 s | −0.74, −0.39, −0.61 | −0.31 ± 0.08 s |
| The same, but it waits without sleeping | +0.49 ± 0.12 s | +0.52, +0.28, +0.68 | +0.67 ± 0.07 s |
| Early check only for the disk; for a turn it waits without sleeping | +0.43 ± 0.09 s | +0.38, +0.37, +0.54 | +0.65 ± 0.07 s |
| The light declarations in the file's order | +1.15 ± 0.08 s | +1.19, +1.20, +1.06 | +0.83 ± 0.04 s |

- **On these machines no thread ever waits for the disk.** The disk has given the last
  chunk after 3.1 to 3.8 s, and the threads have read the file after 5.0 to 5.9 s. So the
  early check ran only in threads that waited for their turn: 9.4 s of their time, for
  97,000 declarations. Without it the file is read 1.3 s sooner, the threads sleep 4.7 s
  where they checked, and Mathlib is done 0.58 s sooner.
- **In the Arena it is the other way round,** by what Orleans reports from there (`51edb40`,
  30 December): the last chunk after 3,236 ms, the file read after 3,384 ms, 220,380
  declarations accepted meanwhile, and of the processors' 2,698 ticks until then 129 idle.
  There eight threads read faster than the disk gives, and the early check has the time that
  the disk leaves. Taking it out, as 5.1 suggested, would have cost time there. I had that
  report when I wrote 5.1, and didn't hold the two against each other.
- **So the check asks who is late.** While a chunk has come that nobody has begun, the
  threads are late: a thread that waits for its turn sleeps then. Otherwise the disk is
  late, and it checks. On these runners that should be the first row of the table; in the
  Arena it is nearly what runs there now. It is on the branch `podium-1`, and the third trial has it
  with a disk that four threads wait for.
- **A thread that waits without sleeping costs more than it saves.** Four processors are
  two cores: the one that spins takes half of its core from the thread beside it, and Linux
  takes 3.7 s more. Sleeping a tenth of a millisecond at a time is better by a second. What
  that sleep costs in turn isn't measured yet: a thread wakes up to 0.1 ms after its turn
  came, and those behind it wait as long. A quarter of the threads' time while the file is
  read is such waiting (4.7 of 21 s).
- **The file's own order is the worse one for the light declarations:** 1.15 s more, 4.4 s
  of processor. The sort that the plan makes stays.
- **Reading past the cache from the threads themselves, without the one that asks ahead,**
  took 1.4 to 1.6 s longer where Linux asks the trial's disk for 1 MB at a time, and 7.1 s
  longer with 128 KB. The disk is a model, and each thread waited for its own chunk while
  it could have decoded another. Nothing follows for the Arena but that such reading needs
  threads of its own.
- A far read on these runners, with the probe as corrected: 135 ns within 2 MB and 256 ns
  anywhere on small pages, 127 and 136 ns on huge ones, and 189 and 142 ns with four
  threads at it (Xeon 6975P-C).

### 5.3 The candidate, 30 December 21:40 PST

The candidate is `d6c7a28`: the small table, the early check only while no chunk has come
that nobody has begun, and the report. A second build of it (`a786412`) has a switch for the
trial: early checks at every wait, as in the live code, or none. Three jobs with memory as in
the Arena, 12 rounds each, on an EPYC 9V74, a Xeon 6973P-C and an EPYC 7763. One with empty
memory, 8 rounds, on a Xeon 8573C. One with a disk made
slow, 10 rounds, on an EPYC 9V74: its file takes 11.7 s to come, so the threads wait for it
four fifths of the time. All 260 runs accepted the file.

| | Memory as in the Arena, 36 rounds | By machine | Empty memory | A slow disk |
|---|---:|---|---:|---:|
| The live code takes | | 15.7, 17.5 and 18.5 s | 14.4 s | 17.3 s |
| The candidate against it | −0.84 ± 0.08 s | −0.68, −0.93, −0.92 | −0.45 ± 0.04 s | +0.00 ± 0.06 s |
| Its rule against an early check at every wait, in one build | −0.47 ± 0.06 s | −0.44, −0.33, −0.63 | −0.35 ± 0.04 s | −0.01 ± 0.05 s |
| Its rule against no early check, in one build | +0.06 ± 0.09 s | +0.06, +0.10, +0.02 | +0.16 ± 0.04 s | −3.42 ± 0.05 s |
| Its most memory against the live code's | −1.19 GB of 4.98 | | −1.24 GB of 5.00 | −1.43 GB of 5.17 |

- **Where the threads are the limit the candidate is 5% faster.** The file is read 1.9 s
  sooner, Linux takes 1.0 s less, and there are 0.47 million page faults fewer of 1.28
  million. Half of the gain is the rule and half the table.
- **Where the disk is the limit it takes as long as the live code,** and the rule is the old
  one there: every wait is one for the disk. The early check is worth 3.4 s of 20.8: it
  accepts 582,000 declarations while the file comes, in 43.5 s of the threads' time. On the
  trial's disk it also makes the last chunk come 2.6 s later, because that disk needs a
  processor to unpack what it gives. A real disk doesn't, so there the gain is larger.
- **Against no early check at all the rule lost 0.16 ± 0.04 s with empty memory.** It went
  on checking early after the last chunk had been begun. Then the disk has no more to give,
  and an early check only makes the end of the reading later. `0ef5aaa` ends them there; the
  fourth trial has that form against this one, in one build.
- **The thread that asks ahead is what the file waits for on these machines.** It takes
  2.0 s of a processor and waits 1.05 to 1.36 s for one, in the 3.3 to 3.6 s until the last
  chunk has come. With early checks at every wait it waits 2.1 to 2.2 s, and the last chunk
  comes 0.6 to 0.9 s later. Linux does its work for the cache's pages in whichever thread
  asks for them. Whether the same holds in the Arena, where PluPlu has the file 0.95 s
  before us, the candidate's report says in its first round there.
- **What the four threads do until the file is read,** with empty memory, 4.4 s: rows 6.8 s,
  decoding 3.2 s, reading the file from Linux's cache 1.2 s, giving it back 1.05 s, taking
  chunks in 0.6 s; idle for their turn to take a chunk in 2.7 s and for the chunks before
  1.7 s. Together they had no processor for 4.65 s: five threads and the unpacking of the
  trial's disk share four processors.

### 5.4 The candidate's last form, and a reader's finding, 30 December 22:20 PST

The build is `0ef5aaa`: as in 5.3, and the early check also ends when the last chunk has
been begun. Three jobs with memory as in the Arena, 12 rounds each, on an EPYC 7763, a Xeon
6973P-C and a Xeon 6975P-C; one with empty memory, 8 rounds; the slow disk of 5.3, 10 rounds;
and a new one between the two, 10 rounds, whose file takes 4.4 s to come, so that four threads
wait for it 7% of their time. All 372 runs accepted the file.

| Mathlib, seconds | Memory as in the Arena, 36 rounds | By machine | Empty memory | The disk between | The slow disk |
|---|---:|---|---:|---:|---:|
| The live code takes | | 17.7, 17.5 and 14.5 | 15.0 | 13.8 | 15.3 |
| The candidate against it | −0.88 ± 0.05 | −0.88, −0.98, −0.79 | −0.56 ± 0.03 | −0.44 ± 0.07 | −0.09 ± 0.06 |
| Its rule against an early check at every wait, in one build | | | | −0.36 ± 0.07 | |
| Its rule against no early check, in one build | | | −0.05 ± 0.03 | +0.02 ± 0.08 | |
| Its rule against the first form of 5.3, in one build | +0.05 ± 0.04 | +0.03, +0.13, −0.00 | −0.02 ± 0.03 | | −0.08 ± 0.07 |
| With the machine's new count for large numbers (step 8) | −0.07 ± 0.06 | −0.16, −0.09, +0.04 | | | |
| Each thread asks Linux for a chunk ahead, not one thread for all | +0.14 ± 0.05 | +0.13, +0.16, +0.13 | +0.24 ± 0.04 | +0.07 ± 0.08 | +0.08 ± 0.11 |
| The threads that decode at nice 10, the one that asks at 0 | | | +0.02 ± 0.02 | | +0.05 ± 0.06 |

- **The candidate holds on seven machines in two trials:** 0.84 ± 0.08 and 0.88 ± 0.05 s
  less with the Arena's memory, 5%. With a disk that is a little behind the threads it is
  3% ahead, and with one far behind it is level.
- **Ending the early check with the last chunk changes nothing that these rounds can see.**
  The 0.16 s of 5.3 against no early check weren't that: here the first form and the last
  are level, and the last is level with none. It stays, since after the last chunk the disk
  has nothing more to give.
- **Mathlib is no slower with the machine's new count** (step 8), which is all this says of it.
- **Asking ahead from every thread is worse,** and the last chunk comes 0.8 to 1.7 s later:
  a thread asks only when it begins a chunk, so the disk is asked at the threads' pace. A
  higher priority for the thread that asks gains nothing. Both are dropped. What the Arena's
  disk waits for is still to be read from the candidate's report there.

**A reader's finding.** The reader who attacked claims 28 to 31 of DESIGN.md 22 found a race
in the small table, which is part of this candidate. `Rows::known` read a row's head twice:
once for whether anybody knows what the row reads, once for its kind. Of an empty row
everything is known. So a row that another thread filled in between the two looks was taken
for known, and a term could get it as its first copy, which the first rule of soundness in
`AGENTS.md` forbids: K2 opens what it kept for a term by that row. It takes two threads at
one row and a file with more sets of variables than numbers for them: a made-up file with a
quarter of its rows past the mask, or any file in the build with small limits. Mathlib has
one such row in thirty. Whether K2 can be led to a wrong answer by it wasn't traced.

The reader wrote two tests, and both fail on that form: with one thread filling such rows
in while another looks for first copies, 236 of 17,604 looks and 508 of 32,852 gave such a
row; and a file of 2.7 MB, read on four threads, gave two by its fifth reading. `known`
reads the row once now (`e4860a4`), both tests pass, and they stay in the unit tests.
DESIGN.md 22.3 has what was broken as claim 32. `main` and the Arena's version never had
this code. The reader's other verdicts: claims 28, 29 and 31 hold as far as attacked, and no
index, shift or cast that a file's contents reach is out of range.

My own checks hadn't found it: every first copy of Mathlib against the definition, random
rows, right declarations in the build with small limits, and an earlier reader who looked
for a race and saw none.

### 5.5 The second reader, 30 December 22:35 PST

A second reader, who had written none of it, attacked the candidate's reader and report
(`podium-1` without the small table, which the first reader had) and the machine's new
count for large numbers (`podium-2`, step 8). It read, and ran nothing.

- **The candidate: no wrong verdict, no index or cast out of range, no way not to end.** No
  check in the repository runs the new rule of who is late: it takes a file of 256 MB
  from a disk. The trials of 5.2 to 5.4 and the Arena run it; a wrong line there would pass
  every test that the repository has. Where Linux refuses to read ahead, the rule now
  leaves the early check out for the whole file.
- **The new count (step 8) opens a way to run out of memory.** A large number made between
  two collections stays until the next, and the machine collects only between its outer
  steps. Before, each such number cost its limbs in steps, so one question held 256 MB of
  them at most. With a step for 64 limbs a sum of 16,384 limbs under 300,000 calls, none of
  them a tail call, holds 18 GB, by the reader's count. So step 8 waits for a bound on what
  is made between collections, and doesn't go with the candidate. Nor does any check
  run with the new 2^28 steps: `tools/computation.sh` names the old 2^26.
- **An old hole, in the live version too.** The machine of DESIGN.md 20 didn't measure a
  successor. With `LEAN_NAT_MAX_SIZE=4096` it computed the successor of a literal of 4,096
  bytes, and K2 accepted a theorem that Lean 4.38.0-rc2 refuses with that limit. I made the
  file and saw both. Asking Lean the same about small numbers gave a second: with a limit
  of 12 the machine shifted 1 by 40 places, for which Lean wants 14 bytes. With Lean's own
  limit of 128 MiB neither is reached: the successor would need a literal of 323 million
  digits, and a shift of one word fits. The Arena's repository doesn't name the variable. Both are closed on the
  branch (`3b8dde9`): a successor is measured as the sum with one, and the machine isn't
  asked where the limit has no room for what two small numbers give, which is what K2's own
  step and K0 ask. `tools/computation.sh` has a wrong and a right file for each, asked with
  the limit in its name, and the build without the repair fails on both wrong ones.

No check of mine had a limit other than Lean's own. As with the race of 5.4, a reader
found it and no check did.

The set of checks was to run on the candidate from 22:14. It didn't: I made the repair in
the candidate's worktree while the set was about to start, and it refuses a worktree with
changes that aren't committed. The package tests began at 22:33 on `3b8dde9`. The full set began at 22:39 on `8e16597`.

### 5.6 The final commit, 30 December 23:00 PST

The build is `8e16597`: the candidate with both repairs (5.4, 5.5) and its profile made
again. Three jobs with memory as in the Arena, 16 rounds each, on an EPYC 9V74, an EPYC
9V45 and a Xeon 6973P-C; one with empty memory, 10 rounds; the disk between and the slow
disk of 5.4, 10 rounds each. All 224 runs accepted the file.

| Mathlib, seconds | Memory as in the Arena, 48 rounds | By machine | Empty memory | The disk between | The slow disk |
|---|---:|---|---:|---:|---:|
| The live code takes | | 17.4, 13.0 and 16.6 | 15.4 | 12.3 | 21.5 |
| The final commit against it | −1.04 ± 0.05 | −1.05, −1.10, −0.97 | −0.53 ± 0.05 | −0.44 ± 0.04 | +0.01 ± 0.11 |
| The final commit against the form of 5.4 | +0.06 ± 0.04 | +0.06, +0.05, +0.06 | −0.10 ± 0.05 | +0.02 ± 0.03 | |
| Most memory, GB, against the live code's 4.98 | −1.20 | | −1.26 | −1.28 | −1.60 |

The repairs and the new profile cost nothing that these rounds can see: the final commit
is level with the form of 5.4, within what two builds of the same code differ by. Against
the live code it is 6% ahead with the Arena's memory, on ten machines in three trials now,
and level where the disk is far behind.

### 5.7 What the repairs cover, 30 December 23:57 PST

Two more readers examined the repairs in 5.4 and 5.5. Both found that the single
read in `Rows::known` closes the race. The machine measures a large successor
when it computes it and gives up before starting with a limit below 16 bytes.
The distinction is **when it computes it**. The first of these readers found two
ways for `Cases::step` to skip a computation that Lean may require.

- A recursor can take apart `Nat.succ n` and return a constant without computing
  the successor. With a 4,096-byte limit, a literal that fills those bytes can
  fit while its successor needs another limb.
- Rule K can compare `2 ^ n` and `2 ^ (id n)` while `n` is still a register.
  Lean can meet the same powers with `n = 2^40`, too large for its 32-bit
  exponent even at the default limit.

Both examples concern true statements that Lean may refuse for the size of a
number. Both paths are present in `c928f07` and `8e16597`. These findings come
from reading the code. Neither example has been run. Claim 23 of DESIGN.md
20.7 assumes too much about which operations the machine must perform.

All 115 package tests passed on `3b8dde9`, and the proofs for `orleans_nat`
checked. The two-thread Mathlib comparison on `8e16597` reported a timeout after 415 s.
Run alone on one thread, it finished in 1,368 s. K2 accepted 812,255 of 812,805
declarations and K0 accepted every one of those. This compares the two kernels
on Mathlib. It leaves both examples above open.

### 5.8 Long records and the kernel comparisons, 31 December

All 26 steps returned zero on `8e16597`, seed 131. The logs show why that
alone cannot decide a submission.

- In step 9 Orleans accepted mutant `131100003303` of `good_m41_trap_s1`.
  Lean refused while replaying `s1good` because it reached its recursion
  limit. The literal inside `slow` changed from 19 to 2^64 + 19. The theorem
  says that the sum of `[slow, 1]` equals `slow + (1 + 0)`, which holds for
  any value of `slow`. The live version also accepts the changed file.
  Some other comparisons timed out, so agreement is incomplete.
- Other mutants went the other way on primitive names. Step 13 reported
  four reader differences, three changes from rejection to decline and one
  changed digest. Step 17 recorded three differences between acceptance
  and decline when checking early.
- The long-record test changed an early name, a last name or a zero literal.
  Four one-byte controls already changed the outcome across the two input
  files. The test skipped the longer versions of those changes. In particular,
  replacing a zero with a seven need not preserve the statement. These
  controls cannot establish a bug that depends on record length.

| Long-record test | Usual build, mismatches / runs | All early, mismatches / runs |
|---|---:|---:|
| 60 seconds per run | 36 / 243 | 45 / 243 |
| 300 seconds, one thread count | 4 / 16 | 5 / 16 |

The extra mismatches with all declarations offered early were timeouts on
the million-digit number in the negative example. The usual build rejected
it as expected. Each of the four test invocations exited 1. The wrapper
printed the status and returned success after counting the files left over.

I repeated the one-byte changes on the two ByteArray files with Lean
4.38.0-rc2, the live build, the candidate and the candidate with all checks
offered early. The three Orleans runs agreed in every case. On the positive
file the effects were as follows.

| Change | Lean | Orleans |
|---|---|---|
| `u_1` to `x`, line 3 | Refused `LE.rec` | Declined a duplicate name at line 705 |
| `_proof_1` to `x`, line 8,509 | Accepted | Refused the changed prelude for `UInt8.ofNat` |
| 0 to 7, line 807 | Type mismatch in `Nat.pow.match_1` | Refused the changed prelude for `Nat.sub` |

The duplicate name also caused a decline on the negative file. As a separate
check I ran `long_record` on `101_aNatLit` and `002_badDef` with two threads
and lengths 1, 5,000 and 50,000. Each of the three Orleans configurations
gave the expected answer in all 72 runs.

The full run on that second pair on 31 December gave 279 of 279 expected
answers in the usual build. With early checking forced, 270 finished as
expected and the nine runs with a million-digit literal timed out at 60 s.
Both modes passed all 16 trials with a 300 s limit, including the literal.

I repeated the original million-digit change to `155_byteArrayGetOutOfBoundsWrong`
with two threads. It changed a zero used by `Nat.sub` into a million sevens.
The usual build rejected it immediately at the prelude check. With early
checking forced it timed out at 320 s. A separate run with a longer limit
rejected it for the same reason after about 804 s by the wall clock.
Neither reached the declaration that made the unmodified file wrong.
The forced run missed the 300 s test limit. We used the second pair to
test record length because changing the first pair can change the verdict
even at one byte. The delay on the damaged input remains a performance issue.

The Arena checks reported 505 tests, zero wrong and the two known declines.
The remaining 28 converted files brought the total to 3,189 of 3,189.
The computation tests passed. The right-copy checks reported no wrong
rejection by K2 in the usual, all-early and small-limit builds.

### 5.9 The changed digest in step 13

The last record of `bad-0-3549.ndjson` says that the inductive type `SBool`
has 1,234,567,890 indices. Since `689f759`, `Store::counts` applies
`expr::counted` to this field and stores at most 2^29. The digest includes
the stored list of counts. The older reference reader kept the larger
number. All three readers agreed at 2^29 − 1 and 2^29. At 2^29 + 1 only
the old reference digest changed. The live build and candidate agreed at
all 13 counts tested.

Changing only that count to zero made all three builds and Lean 4.38.0-rc2
accept the file. All four refused the damaged version. The changed digest
therefore reflects a storage change that predates the candidate. The
digest alone cannot tell whether the kernel accepts a declaration.

## Part 6. Answer to Astra's review

Astra wrote Part 4 into this file while the first trial ran. I checked the same evening
what could be checked. Its figures hold wherever I could check them, six of its points
correct this document, and two of its leads are confirmed by runs of mine.

### 6.1 What it corrects in Parts 1 to 3

| Astra says | How I checked | Result | What changes here |
|---|---|---|---|
| Only three of the six wrong files have the doubled computation (4.5) | Read the other three tests' sources | Right. They compare 600 unpacked fields with `Nat.beq`, a permutation of 300 with its inverse, and a loop of 300 with one whose points are shifted | 1.7 and the summary said one number explains all six. Corrected there. Step 7 has two groups |
| K0 already puts native arithmetic off (4.5) | Read `check.rt` | Right: `NAT_WAITS`, of 26 December, my own work. It is why the right twins take milliseconds | 2.2 and step 7 named it as the first thing to try. Struck |
| The 2.7 s of "cache work by difference" can't be had that way (4.1) | Read `ahead.rt` and `machine.rt` | Right. 1.0 s and 2.2 s are by the clock and summed over threads, waiting included; 5.9 s is processor time | Step 4's reason says so now. The report gets processor time by activity beside the clock's |
| Whole pages that belong to single proofs are 320 MB, and a page given back after it was written saves no fault (4.3) | Not counted again. It fits how the file lies: a proof has 125 rows on average, a page 170 | Taken | Step 5 waits for a trace |
| `ORLEANS_READ=past` changes three things at once (4.1) | Read my own switch | Right: nobody asks ahead, nothing is given back, and the flag. The mistake of 1.5 once more, the same evening | Its control is the plain reader, which reads the same way without the flag |
| The log of the trial build overlaps (4.1) | Read | Right: `touch` comes before it, page touches lie within decoding, giving back counts as placing | Giving back gets a kind of its own |

### 6.2 What it adds

| Astra's lead | What I checked | My view |
|---|---|---|
| **GF(3): an addition of large numbers is charged like a product** (4.5) | `Cases::operate` adds (n + m + n·m/16)/4 for every operation on n and m limbs. One run each on our busy test machine, one thread: 7.7 s as it is, 7.2 s with the machine off, 3.3 s with the budget lifted. All three accept | The best find of the review for the small tests. A sum, a comparison or a mask should cost what it reads, and a product what Karatsuba's way takes, which `orleans_nat` uses above 40 limbs. The budget is what sends a hopeless input back to K0 in time, so it goes through `tools/computation.sh`, `tools/slow-numbers.sh` and the wrong twins |
| **K0's hashes: 383 MB written to and never used** (4.2) | The code is as it says: 4 bytes a term, a write to each page before the check. The Arena's report agrees: 262,464 page faults after the file is read, none of them for a huge page, and 110,383 of them are these | Worth a trial. Small in time: 93,000 faults are about 0.14 s of all threads together. 7% of the memory. No verdict hangs on the guard: a slot never written reads 0, which says "not made yet"; only the second fault hangs on it |
| **K2: an array of tops** (4.4) | `add_eight` and `add_run` read `bits` of the head and of every argument, each in a value of 32 bytes. The counts are Astra's | The cheapest way to learn whether K2's far reads can be had back. Astra's own caution holds: far behind isn't cold. A trial with a build that holds every top against the old way, since a wrong top changes which variable is new |
| **`reachability`: reason 25, eight times** (4.5) | The reason is where it says, in `after_look` | A lead for step 8, not followed yet |
| **K0 builds argument vectors again** (4.5) | Not checked | A profile of K0 on the wrong twins first. This is what to look for in it |
| **The parent sorts the light records while the workers begin** (4.4) | The code is so | Two numbers for the report: when the order was ready, and how long a worker waited for it |
| **A mark before the process ends, the process's own faults, the last read and the last row** (4.1) | | All into the report (step 2) |
| **Retest with eight threads** (4.1) | | Right, and we have no machine for it (see what waits for the user) |

### 6.3 Where I see it otherwise

- **"Keep the disk watcher."** Yes, but not for the 7.7 s. The trial's disk answers each
  request a millisecond late whatever its size, and a reader that doesn't ask ahead gets
  128 KB a request. No real disk does that, so the figure says nothing of the Arena. The
  watcher stays because one thread that asks ahead costs next to nothing.
- **"Test the small table with early K2 off."** It is the best pair of the trial and the
  simplest reader. I don't take the early check for dead yet. What the trial shows is that
  it takes the readers' time, and what the code says is that a thread goes to it while it
  waits for its turn, not for the disk. The second trial has it only for the disk. If it
  gains nothing that way either, it goes, with all its code and the argument of
  DESIGN.md 18.
- **The six files.** Astra would leave the helper rule out, and so would I. Its count
  makes the case stronger than mine did: the rule could help three files, and sieve is
  quick on all six without one.

### 6.4 What I didn't check

Astra's counts of filled hashes (4.2), of rows and pages by owner (4.3) and of argument
distances (4.4) come from a translation of Orleans to Rust that it ran on the Mac. I
read the code that they are about, and it is as described. I didn't count again.
