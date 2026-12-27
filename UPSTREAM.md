# What Orleans found in Rox, rat, the den and Rattle

Orleans is a customer of these (GOALS.md, G7 and G8). A gap goes here when it is found, with what
shows it, and is struck when it is fixed. Rox, rat and the den are ours and are fixed in their own
repositories; Rattle's entries are reports.

## The den and Rox

- **`num-bigint` 0.5.1 is "for Cargo only".** `rat info rox:num-bigint` says: "Rattle can't
  compile it yet. nothing named `arch` is in scope" (`adc`, `src/biguint/addition.rs:16`, imports
  `core::arch`). The kernel needs big naturals for `Nat` literals and their arithmetic, so this is
  the first roxie Orleans needs. To do in Rox: give `adc` and `sbb` their portable bodies when the
  target has no `core::arch`, then revise the copy in the den.
- **`num-traits` 0.2.19 is "for Cargo only"** too ("types that a generic bound suggests but
  doesn't force aren't supported yet"), and `num-bigint` depends on it.
- `hashbrown` 0.17.2, `smallvec` 1.16.6, `rustc-hash` 2.1.3 and `num-integer` 0.1.46 are in the den
  and usable. Orleans uses none of them yet: the store's one hash table is 60 lines of its own,
  to be compared with `hashbrown` before the kernel adds more.

## rat

- **`rat run` can't give a program a file.** rat's container has no mounts, and a program runs in
  `/tmp` as nobody, so a program that reads an input (here a 0.8 GB export) can only be run by
  copying the executable from `.rat/` into another container. Orleans does that in
  `tools/bench.sh`. To do in rat: `rat run --with FILE` (copy a file in beside the program), or
  `rat build --out PATH`.
- **rat's container has 8 CPUs** (`NanoCpus` 8e9) on a 16-CPU Docker VM, so timings there are not
  comparable with a plain container's. Worth saying in `rat run --help`.
- **No profile for a release build.** There are function names but no line tables (Rattle's own
  limit), and `perf annotate` crashed on the executable; `#[inline(never)]` and `perf report` were
  the only way to see where the reader's time went.

## Rattle

- **No `mmap`, `madvise` or `pread`** in `std::os::linux`. The library's own `map_pages` asks for
  huge pages, but only for a mapping of exactly one (see "huge pages for large arrays" below).
- **No prefetch.** Resolving a term reads its children, which may be far back in the store.
- **`Vec::zeroed` needs `Zeroable`**, which a struct of five `u32` can't derive, so a lazily
  zeroed array of terms has to be a `Vec<u32>`.

## Rattle: a narrowing `as` is a goal, and an optimized build believes it (2026-12-25)

Not a fault of the compiler, and first recorded here as one. Orleans wrote

```rust
self.make(store, levels, NAT, value as u32, (value >> 32) as u32, 0, 0, 0)
```

and the optimized build passed 0 for the high half when `value` was `1 << 32`. `value as u32`
is a proof goal that `value` fits 32 bits (the skill says so: "`+`, `[i]`, `as` and float
operators are goals, and nothing checks them at run time"), and `rat build --release` compiles
as if every goal held, so `value >> 32` is 0 from there on. The same again in `inductive.rt`,
where a 64-bit key was cast to take its low half. A program of five lines shows it:

```rust
let key = (n << 32) | 13;   // n is 1 at run time
let x = key as u32;
let high = key >> 32;       // 0 with --release, 1 without
```

The cast that cuts is `(value & 0xffff_ffff) as u32`. What would have saved two hunts: a
warning from `rat build` when it compiles an unproved narrowing cast whose operand it can't
bound, or a build that traps on a goal that fails. Both are for rat and Rattle to consider.


## Rattle: `Vec::zeroed` and the page of zeros (2026-12-25)

A `Vec::zeroed` above 4 MiB is fresh from Linux and costs nothing until touched. If the first
touch of a page is a read, Linux maps its shared page of zeros there; the first write then
copies the page and flushes it from every CPU that runs a thread of the process
(`do_wp_page`, `ptep_clear_flush`, `smp_call_function_many_cond`). A hash table probes before
it inserts, so each page of a grown table paid a fault and a round of interrupts: on sixteen
threads in the VM, 7 s of system time in a 9 s run of Orleans's kernel, and a third of all
samples under `perf`. Writing one zero to each page first (`orleans_kernel::term::own_u32`)
makes the first touch a write, which only gives the page.

For Rattle's library: a `Vec::zeroed_owned`, or a note beside `Vec::zeroed` that a table read
before it is written should be touched by writes first when the program has threads.

## Rattle: what the prover knows of a slice's length (2026-12-25)

Proving `orleans_nat`, the only fact about `a: &[u32]` is `2 * length a < address_space`. Rust
gives more: the bytes of a slice fit `isize`, so `4 * length a < 2^63` here. Neither is enough
for `a.len() as u64 * 32`, the bit count of a number, so `bits` has `requires { length a.now <
2 ^ 58 }`. A fact by the element's size would save a clause in every function that counts bits
or bytes of a slice.

What worked without help: products of two 32-bit values in 64 bits, `x >> 32` and `x & mask`
bounds, `x % d < d`, and every goal of eighteen functions once each loop had its invariant.
The default tactic proved the whole package in 8 s.

## Rattle: vector and bit instructions that nothing reaches (2026-12-26)

The compiler's own representation has these, and no intrinsic, library function or optimizer rule
leads to them:

- `BitExtract` and `BitDeposit`, for which selection has `PEXT` and `PDEP`. Orleans packs the
  variables of a term by a table of 64 KB in place of one `PEXT`.
- `pmaddubsw` and `pmaddwd`. They come only from some loops that are vectorized. Each step from
  digits to a number is one instruction with them and two without.
- `vpcompressd` and `crc32` don't exist in it at all. lojok gathers the values that a term reads
  with the first and hashes with the second.

An `asm fn` could stand in for each, but it is never inlined, so the call costs more than it saves.

Seen in the same work: 64-bit constants are loaded again with `movabs` at each use inside a loop,
although registers are free; `blsr` isn't used for `x & (x - 1)`.

## Rattle: huge pages for large arrays (2026-12-26)

`map_pages` advises Linux to use huge pages for a mapping of exactly 2 MiB and against them for a
size that isn't a multiple of 512 KiB. So the allocator gets them for its segments, and an array
of a gigabyte never does: `Vec::zeroed` of 1.5 MiB or more even declines them. On Mathlib that was
a million page faults, and a walk through the page tables for nearly every read of a term.

`orleans_term::Pages` gets around it: `map_pages` of 2 MiB, then `remap_pages` to the full length
before the first use. Linux keeps the advice when a mapping grows. Two things would make that
unnecessary or sound:

- `map_pages`, or a `Vec::zeroed_huge`, that asks for huge pages for any multiple of one.
- A rule for `remap_pages` that says that the bytes it adds are zeros. Today they are uninitialized
  (`remapped` in `logic/sep/src/Operations/Allocation.antt`), and Linux gives nothing but zeros for
  an anonymous mapping. `Pages::zeros` relies on Linux there, and says so.
