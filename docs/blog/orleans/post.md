# Orleans, a Lean proof checker in Rattle, overtakes slean on Mathlib

![On the New Orleans waterfront at sunset, a robot, Alexy and a green alien watch a brown pelican fly past a huge golden sun. A red paddlewheel steamboat passes St. Louis Cathedral.](assets/orleans-headboard-waterfront.png)

*December 26, 2026, with the results of the evening of December 27 · by Alexy Khrabrov*

Orleans checks Lean proofs. It is written in [Rattle](https://rattle.fast/), and it began as a rewrite of [slean](https://github.com/vjeux/slean), which is all of Lean 4 in Rust. Its goals have said from the first day that it has to beat slean.

Now it does. The [Lean Kernel Arena](https://arena.lean-lang.org/) compares programs that check Lean proofs, in public and on the same files. The largest of those files is the whole of Mathlib. Orleans gets through it in **7.57 seconds**. slean took 10.80 on the morning of December 27, and its new version, on the board since that evening, takes 44.51. No checker written in Rust is faster than Orleans there.

These are single runs, and the Arena's machines differ in speed. The next Rust checker, AITP, is less than a second behind, so on another day it could be in front. More telling is how quickly Orleans got there. Its first commit is from 1:27 pm on Christmas Day. Its first entry was merged the next morning and took 60.7 seconds. The one on the board is its fifth, merged on the afternoon of December 27.

## How long does it take?

Mathlib is a file of 6.7 GB there, with 838,926 declarations. Of the 40 checkers on the board, 33 get through it. These are the first twelve to finish, then slean and Lean's own kernel.

| Checker | Written in | Mathlib | Instructions, billions | Right verdicts, of 502 |
| --- | --- | ---: | ---: | ---: |
| Corn | C | 5.74 s | 291 | 469 |
| pluplu | C++ | 6.85 s | 184 | 502 |
| BLean | Blood | 7.09 s | 224 | 502 |
| **Orleans** | **Rattle** | **7.57 s** | **175** | **501** |
| AITP | Rust | 8.50 s | 238 | 502 |
| lojok | Mojo | 10.62 s | 99 | 502 |
| rpylean | RPython | 10.90 s | 371 | 469 |
| Gruszka | Rust | 13.27 s | 412 | 497 |
| Sieve | Rust | 13.44 s | 202 | 502 |
| Diesis | C# | 13.53 s | 86 | 502 |
| hyperlean | Rust | 18.53 s | 290 | 500 |
| soulgem | Lean | 19.51 s | 368 | 502 |
| slean | Rust | 44.51 s | 2,497 | 497 |
| Lean's own kernel | C++ | 649.23 s | 7,245 | 470 |

These are the Arena's own measurements, one run each, as its board showed them on the evening of December 27, 2026. Since that day it runs parallel checkers with [eight workers](https://github.com/leanprover/lean-kernel-arena/pull/620). A checker with fewer than 502 right may have declined a file and not judged it wrongly. Orleans declined one of the 502 and got none wrong. Corn declined 33.

**Thirteen checkers written in Rust get through Mathlib, and Orleans finishes ahead of all thirteen.** Three in other languages are faster. [Corn](https://github.com/intgrah/corn), in C, is new. [pluplu](https://github.com/firstpair/pluplu), in C++, and [BLean](https://github.com/querygraph/blean), in Blood, are our own.

The order changes by the hour. That morning Orleans was second, a twentieth of a second behind pluplu and 2.7 seconds ahead of BLean. By the evening all three were faster, and Orleans was fourth. slean changed more. Its old version accepted one of the Arena's false proofs. [The new one](https://github.com/leanprover/lean-kernel-arena/pull/618) gets it right, and it takes the same steps as Lean's own kernel, in the same order. That is slower.

But instructions are what the Arena ranks by, not seconds. There Orleans is **6th** of the 33, with 175 billion for Mathlib. Two of the five ahead of it are in Rust, lean-meat and bee-lean. They need fewer than half of our instructions, on one thread, and take 55 and 65 seconds.

## The language can prove its programs

Rattle is Anthropic's, and a research preview. It reads like Rust. But a function can also say what it needs and what it promises:

```rust
pub fn bits(a: &[u32]) -> u64
    requires { length a.now < 2 ^ 58 }
    ensures { result ≤ length a.now * 32 }
```

Rattle proves that the code keeps the promise for every input, and it can follow the proof down to the machine code. It also wants a proof for each index, each sum and each cast. So a program that is proved needs no such checks while it runs.

On the first day we saw what happens without the proof. We had to split a 64-bit number in two, and wrote `value as u32` for the low half and `value >> 32` for the high one. The high half came out as zero. In Rust, that cast drops the high half. In Rattle, it claims that there is nothing to drop, and the claim is ours to prove. We hadn't, and the optimizer took our word for it.

The function above comes from Orleans' big-number package, and that package is proved. Nothing in it reads outside its array, and nothing overflows. That its products are the right products is only tested so far.

The other four packages aren't proved yet. The Arena runs a build made without proofs, and for such a build Rattle guarantees nothing. Proving the rest is the reason to write Orleans in Rattle, and most of that work is still ahead.

## It comes from Rust

Rattle follows Rust in its syntax, its types and its library. So Rust programs were the natural ones to learn from.

Orleans' reader and its store of terms follow slean's. Its careful kernel follows Lean's own, in C++, function by function. Its fast kernel takes ideas from slean, [Gruszka](https://github.com/jasisz/gruszka) and [AITP](https://github.com/wogikaze/AITP), and from two that aren't in Rust: [lojok](https://github.com/pmatos/lojok), in Mojo, and our own [LeanOx](https://github.com/querygraph/leanox), in OxCaml. [A table](https://github.com/querygraph/orleans/blob/main/PORTS.md) says which file each module follows. Three of those teachers, slean, Gruszka and AITP, are among the thirteen.

## Only the careful kernel may say no

A checker must never say yes to something false. Orleans' fast kernel can accept a declaration or give it up, and what it gives up goes to the careful one. Of Mathlib's 812,805 definitions and theorems, that was 552. We also had the careful kernel check the other 812,253, and it accepted every one.

## A workshop around rattle.fast

Rattle came without a package registry. We built one, and the tools to go with it, around [rattle.fast](https://rattle.fast/), our independent guide to the language. The guide comes with thirteen books, all free to read.

- **[rat](https://github.com/querygraph/rat)** is the package manager. It builds, tests and proves, on a Mac too.
- **[The den](https://den.rattle.fast/)** is the registry. It proves each Rattle package itself before letting it in, and proves them all again every night. There are 26 today.
- **[Rox](https://github.com/querygraph/rox)** checks Rust with Rattle's prover, and changes Rust crates so that Rattle can read more of them. The den has 290 Rust crates, 192 of them proved.

**rat and the den are now multilingual.** Since December 26 they take packages for [Blood](https://blood.fast/) too, and the first one is in. One signature covers both languages, and a change in either has to pass the checks of the whole den. As far as we know, it is the first registry that proves packages in more than one language.

Tools need a demanding customer, and Orleans is ours. It is 27,000 lines of Rattle in five packages, built and tested with rat. Its big-number package is now in the den as [orleans_nat](https://den.rattle.fast/p/orleans_nat.html). Run `rat add orleans_nat`, and your own Rattle program has it.

Orleans also finds what is missing. `rat run` couldn't hand a file to a program, which is awkward for one whose whole job is to read a file. A day later it can: `rat run --with FILE`. Another gap is still open. slean does its big numbers with a Rust crate, num-bigint. The den has a copy that Rox changed, but Rattle can't compile it yet, so we wrote our own. Such gaps go on [our list](https://github.com/querygraph/orleans/blob/main/UPSTREAM.md), and since rat, Rox and the den are ours too, that is where we fix them.

## What the tests caught

Orleans is written by AI agents, with a human deciding where it goes.

One of its shortcuts passed all 505 of the Arena's tests that we run at home, and all of our own. Then it rejected a correct theorem in Mathlib. Since then, a new rule has to get through Mathlib before we push it.

The repaired shortcut still had a hole: it accepted a proof of `False`. We closed it before that version was merged into the Arena. The embarrassing part is that we already had a test file for just this mistake. Orleans had turned the file away for something else, a gap in its numbering, so the kernel never saw it, and we had counted that as a pass. Now every bad file has to be shown to reach the kernel.

Other people's tests find what ours don't. lojok publishes 3,336 small files with their verdicts. The version on the board that morning crashed on five of them, and all five are correct. It also took 85 that Lean refuses: 31 equations that are true but too large for Lean, and 54 files with mistakes in their JSON. None of them proved anything false. The version there now crashes on none, and of these files it takes none that Lean refuses.

That isn't the end of it. We know of a few more true equations, too large for Lean, that Orleans accepts. [We list them](https://github.com/querygraph/orleans/blob/main/DESIGN.md#178-limits-and-what-may-differ-between-two-runs).

## What it is not

Orleans has no proof of its own correctness, and it is two days old. Use it as a second opinion, and keep Lean's own check.

The cover says "Lean 4 implemented in Rattle". That is where we're going, not where we are. Orleans checks proofs that Lean has already exported. Reading Lean itself is still to come.

## Try it

You need x86-64 Linux with Git, curl and zstd, and Lean 4.37 or 4.38 for the export.

```sh
git clone https://github.com/querygraph/orleans
cd orleans
sh tools/arena-build.sh
"$(lean --print-prefix)/bin/leanexport" Init > Init.ndjson
./orleans check Init.ndjson 8 --lean=format
```

The build downloads the Rattle compiler, 158 MB. `Init` is the first part of Lean's own library, and checking it takes about two seconds on our machine. Orleans is open source, under Apache 2.0.

## What we'll work on

The clock comes first now. Since this version, our threads check proofs while they wait for the file. But 5.3 of the 7.57 seconds still go by before the last of the file is there. Corn reads the whole file before it checks anything, and it is done with both in 5.74. So the disk can go faster than we let it.

Then the instructions, because the Arena ranks by them. lojok gets through Mathlib with 99 billion, and we need 175. Our reader spends almost three times as many as lojok's on a line of the file.

Then come the proofs, one package after another, until `rat prove` accepts all five.

If you know a file that Orleans gets wrong, [we would like to see it](https://github.com/querygraph/orleans/issues).

![The Orleans cover: a brown pelican flies past a golden sun over the Mississippi, with a steamboat, St. Louis Cathedral, a robot, Alexy and a green alien](assets/orleans-cover-waterfront.png)
