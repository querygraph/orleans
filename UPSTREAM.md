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

- **No `mmap`, `madvise` or `pread`** in `std::os::linux`. With `madvise(MADV_HUGEPAGE)` the
  store's 260 MB of terms would not take 65,000 page faults (measured: 13 million pushes take
  180 ms cold and 55 ms into touched memory). slean's allocator asks for huge pages.
- **No prefetch.** Resolving a term reads its children, which may be far back in the store.
- **`Vec::zeroed` needs `Zeroable`**, which a struct of five `u32` can't derive, so a lazily
  zeroed array of terms has to be a `Vec<u32>`.

## Rattle: a shifted 64-bit value cast in an argument loses its high half (2026-12-25)

Found in `kernel/src/term.rt`, `Terms::nat`. In a `rat build --release` program,

```rust
self.make(store, levels, NAT, value as u32, (value >> 32) as u32, 0, 0, 0)
```

passed 0 for `(value >> 32) as u32` when `value` was `1 << 32` at run time (`make` takes nine
arguments with `self`, so this one goes on the stack). The same expression in a `println!` beside
the call printed 1, and `rat test` (not optimized) passed with a value the compiler couldn't
fold. Computing `let high = (value >> 32) as u32;` first and passing `high` is right. Not yet
reduced to a file of its own, and not yet looked for in the compiler.

