# The customer downstairs

The first customer was a function with the highly satisfactory name `multiplies_and_divides_as_the_slow_ways_do`.

It had a list of thirteen sizes.

```text
1   2   3   5   39   40   41   79   80   81   97   160   250
```

You can see the programmer's hand in the choice of numbers either side of forty and eighty. We might get entirely different answers to a multiplication the day we made the inputs just long enough to use another algorithm.

The test made a number at each of two sizes. It had a liking for runs of zeros, for limbs with all the bits set, for a limb with just the top bit set. When both sizes were at most 97, it compared fast and slow division. All the quotients had agreed. So had all the remainders.

Here is the size of the first number the slow division was prepared to take. Anything with fewer than 288,230,376,151,711,744 limbs.

We were having trouble showing it could take 97.

## Three commands

To reproduce what we meant by a successful proof of the release, Astra went back to the Orleans workspace at `756a4fb` and made a clean copy. We pinned the tools and kept the attempts separate. In a workspace with Rat the three questions can be put quite briefly.

```sh
rat prove -p orleans_nat
rat test -p orleans_nat
rat test -p orleans_nat --prove
```

The first command proved the library. If we asked again we could get the answer from the cache. The next built and ran the tests. Both passed. The third brought the code of the tests themselves within reach of the prover.

There was an open goal at the function beginning on line 565 of `src/lib.rt`. The name of the goal was `divmod_slow-q2-requires`. Look in the function for `q2`.

```rust
let (q, r) = divmod(&a, &b);
let (q2, r2) = divmod_slow(&a, &b);
```

The name got us all the way to the second line. To use the slow division, the author of the test had to show a bound on the length of `a`. Somewhere between the list of little numbers and this call we had lost the length.

I like this example because there is no room for an argument about how adventurous a theorem we ought to be asking the prover to tackle. We were trying to meet the one condition the author of the function had already imposed on its user.

## Follow the number

The caller gives a generator a count. On each trip round a loop it pushes one limb and increments a counter `k`. At the end, it calls `trim` and returns the vector.

At the first visit to the loop, the length is zero and `k` is zero. After one trip both are one. Supposing they are equal before a trip, they are equal after the trip. Moreover, a trip is allowed only if `k` is less than the requested count. So when we get to the call of `trim`, we have a vector with exactly as many limbs as were ordered.

What could possibly happen in `trim`?

```rust
pub fn trim(v: &mut Vec<u32>) {
    while v.len() > 0 && v[v.len() - 1] == 0 {
        v.truncate(v.len() - 1);
    }
}
```

You and I can see the vector gets shorter if anything happens to it at all. Try hiding the body with your hand. We have given someone a mutable vector. How long is it when we get it back?

This is how a library buys the freedom to change its implementation. A customer reasons from what the library undertakes to do. The original signature left room for a `trim` that appended a million digits. The particular program was perfectly well behaved. Nobody had undertaken to preserve the bound.

## The first repair

We added a line to the public description of `trim`.

```rust
ensures { length v.new ≤ length v.old }
```

To prove it, give the loop a name, `shorten`, and keep the length at the entrance of the function in mind as we go round. Initially the length equals it. If we go round we have a last limb to take off. The resulting length is still no greater than the original length. The fact holds on departure, which is when our customer needs it.

Inside the test module the generator acquired an undertaking of its own.

```rust
ensures { length result ≤ count }
```

Now the argument arrived intact at the call to division. The count was at most 97. The generator returned at most that many limbs. Ninety-seven is less than two to the fifty-eighth. We could leave the condition on division alone.

This was the first private draft of `orleans_nat` 0.1.1. We built the package as somebody getting it from the Den would find it, took the archive to pieces again in another directory and repeated the experiment.

| What we checked | Library | With tests | Ran |
| --- | --- | --- | ---: |
| 0.1.0 in the workspace | Passed | Open goal | 2 passed |
| First draft in the workspace | Passed | Passed | 2 passed |
| First draft out of its archive | Passed | Passed | 2 passed |

There was no change to long division. There was no test at a heroic input size, no check of a length at run time and no extra assumption that the test just happened to have picked a small enough number. We had written down a piece of information long in the possession of the programmer.

You can do a fair amount of useful work on a proving environment simply by locating places where information goes missing like this.

## The smallest bad number

We took another copy and changed one character. In the condition at the head of the loop in `trim`, change the zero at the right to a one. Leave the guard on the length alone.

```rust
while v.len() > 0 && v[v.len() - 1] == 1 {
    v.truncate(v.len() - 1);
}
```

The library proof passed.

Give this program the one-limb number `[1]`. It removes the one. The result is the empty vector, which represents zero.

Was it allowed to do that? Read the line beginning `ensures` again. We had a proof of precisely the inequality we had asked for. Zero limbs is indeed no longer than one. The proof of the bound needed by slow division had earned its keep. For our next customer, it was very poor protection against getting the wrong grocery bill.

We could give `trim` another promise. Index the vector from the low end and say that each digit comes back the way we got it. Where a digit is beyond the end, agree to read zero. Now an empty result from `[1]` is impossible. Digit zero was one. It would have to be one afterwards.

Try another implementation. Take the vector. Give it back. Every digit is just where it used to be. Even our new line will be satisfied.

Give it `[0]` and try comparing the result with the empty vector. Our comparison function first compares lengths. It will tell you that one representation of zero is bigger than the other.

## How to say zero

A useful representation of a number has no surplus zeros at the high end. We call this *canonical form*. We can say it in one line. Either the result is empty, or its last digit is nonzero.

We now had three things to establish about trimming.

1. The vector doesn't grow.
2. At every position, read with zero outside the vector, the digit stays the same.
3. If any digits remain, the last is nonzero.

The middle line has a delightful proof. On a trip round the loop all earlier digits are left alone. The last digit was zero and is now outside the vector, where we have agreed to read a zero. Higher positions were already outside. We can take as many trips as we like without changing the answer to a question about any digit.

For the last line use the very last thing the loop learned. If we have a nonempty vector and the last digit were zero, we would have taken another trip.

Astra put the argument into the invariants and the proof of `trim` in AnTT. We tried the two bad programs again, one at a time, this time taking care to ask which obligation failed. Removing high ones failed the proof about digits. Leaving a high zero behind failed the proof of canonical form.

The total number of functions on the public page would still be eighteen. There was no particular reason for a programmer seeing that page to know that anything had happened.

We needed someone who could tell the difference.
