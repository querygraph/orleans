# The two halves of a word

On Christmas Day we wrote down a compiler bug in our own notebook, `UPSTREAM.md`.

Here is most of the program that persuaded us. The value of `n` when we ran it was one.

```rust
let key = (n << 32) | 13;
let x = key as u32;
let high = key >> 32;
```

We wanted 13 in `x` and 1 in `high`. In an optimized build we got zero for the high half. Take away the optimization and the one came back.

We had been putting natural numbers into the store of the new Lean checker. A row had room for two 32-bit pieces in different fields. The same thing happened again with a key in the code for inductive types. Cut a word in half, and then, most mysteriously, there was no other half.

It was our fault.

## What a cast says in Rattle

A programmer arriving from Rust might read the second line as an instruction to take the low 32 bits. The compiler of plain Rattle reads a claim that the number to be converted **fits** in 32 bits. There is a proof obligation attached to the line. When you ask for optimized code, the compiler is entitled to make use of that claim.

Think like the optimizer for a moment. You have just been told that `key` is less than 4,294,967,296. What is `key` shifted right 32 places?

Exactly zero.

Here is the line we should have written.

```rust
let x = (key & 0xffff_ffff) as u32;
```

Now what we claim fits in 32 bits is the result of masking. We have made no such claim about the word whose other half we want. And there is a straightforward proof of the claim we *have* made.

Orleans is written in plain Rattle. There is also a Rust dialect in which an out-of-bounds index, for example, can give you a panic at run time. We were working in the part of the language where bounds and overflow become questions to be settled before the program runs. Rat would let us build the executable with those questions still open. The compiler could still use the answers we owed it.

This is a fairly urgent reason to want a package manager that can tell you exactly what has been proved about the program you just built.

## The package at the bottom

Take the number 4,294,967,309, the value of our key. Write it in base 4,294,967,296. We get two digits, 13 and 1, starting with the least significant. A digit of a big number that fits in a convenient piece of the machine is called a *limb*. Orleans uses 32-bit limbs. The product of two limbs fits in 64 bits, and there is a useful little bit of space left in a multiplication.

Call the base B. The biggest product is (B − 1)². Add the largest possible digit from the destination and the largest possible incoming carry. You have

```text
(B − 1)² + (B − 1) + (B − 1) = B² − 1
```

Precisely the biggest unsigned 64-bit integer. Give the prover the bound on the carry at the start of an iteration. It has what it needs to show the addition fits and, on taking the top half, that the bound holds at the next iteration. The little argument works however many limbs the input has. This is what we like to get out of a loop invariant.

Lean can call on GMP for large integers. For the checker's natural numbers we wrote `orleans_nat`. Below a certain size the multiplication has the familiar rows of partial products. For larger inputs we split the numbers and use Karatsuba's method. There is the complicated fast division, Knuth's algorithm D, and a much simpler one that takes a bit at a time. We kept the simpler algorithms. A party to a dispute over the hundredth limb of a quotient should be able to come to an opinion by another route.

You can take this package out of Orleans. It knows nothing of a proof of a proposition, of the order of declarations, of a suspicious prelude or even of the word Lean. You can get it from the Den and use it to calculate your grocery bill. It was a good first candidate for a release of our own.

## A little proof you can read

One of its jobs is to say how many bits a natural number takes. An empty vector represents zero. For a nonempty vector of length L we need 32 bits for each of the L − 1 lower limbs, then as many as are really used in the top one. Here is the contract of the function in the release.

```rust
pub fn bits(a: &[u32]) -> u64
    requires { length a.now < 2 ^ 58 }
    ensures { result ≤ length a.now * 32 }
```

The lines in braces are written in AnTT, the language in which we give the prover its mathematics. If you want to *use* this function in a proof, you have a job and you get something in return. Establish the line beginning `requires`. When the call returns, you may use the line beginning `ensures`.

Try the proof. The empty case returns zero. In the other case we can safely subtract one from the length and index the vector at the result. Each time we shift the top limb to the right we count one more bit. The loop stops by 32. So our result is at most

```text
(L − 1) × 32 + 32 = L × 32
```

The entrance condition makes the right side smaller than two to the sixty-third. We have room in our 64-bit result for it. It is a comfortable sufficient bound. No claim of the sharpest possible bound is needed.

There is a limit to what the language knows about the length of a slice from its type alone. And the fact that a vector with that many limbs would be a ridiculous thing to try to allocate on our computer is a particularly difficult lemma to put to use in another person's proof on another computer. We wrote the condition down.

Now try a malicious implementation. Have `bits` return zero on *every* input.

Would that satisfy the two lines?

It would. The guarantee is an upper bound. Someone using the result to size the right-hand side of an inequality can do good work with that bound. Someone wanting the actual number of bits in the grocery bill needs more information.

## The two proof checkers

There are now two quite different acts of checking in our story.

Give **Orleans** a Lean export containing a calculation on natural numbers. Its kernel will ask the package to do some arithmetic. With the answer it may be able to determine that two types are the same and accept a proof.

Give **Rattle and AnTT** the source of the package. They will generate and check obligations about its operations and the contracts the author wrote down. In the library we released, the work established that functions kept within bounds and avoided arithmetic overflow under the stated requirements. There were some useful facts about results, like the bound on `bits`. We had no theorem saying that division always returned the right quotient and remainder.

The proofs of the package were a help with the first job. Their conclusion was a long way from *every proof Orleans accepts is valid*. One simple way to see the distance is to remember the error with the two branches of a recursor. We could have had a magnificent proof of every last limb of every quotient and still have picked the wrong branch.

We tested arithmetic against the slow algorithms. We tested Orleans against Lean, against the Arena's required answers and against its own other kernel. We needed all of those comparisons. The two kernels shared the store, the reader, the compiler, the arithmetic and the code for universe levels. K0 alone checked the inductive blocks. Agreement between the two could tell us very little about a mistake in any of those places.

By the afternoon of December 26 we could point to eighteen public functions in the natural number package, a collection of loop invariants and a successful run of the prover. The two tests of the library passed too. A copy was on the shelf of the Den. It would be hard to ask for a more promising place to start proving the rest of the program.

Astra began with the shortest journey you can make from a library to one of its customers. Scroll down in the very same file until you come to the word `tests`.
