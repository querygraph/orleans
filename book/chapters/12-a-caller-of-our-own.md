# A caller of our own

A dangerous amount of power resides in the hands of the person who writes the tests. It is particularly easy to overlook when you happen to be that person.

Say I send you a package with three very good tests, including a proof that my two conversion functions undo each other. A month later I want to make a change. I can't get that proof through. I leave out the test, give you two even better tests of something else, and send you the package.

You ask the Den how many tests we passed. Last month three. This month four. We have every appearance of having improved our service.

If you depend on the conversion you need a piece of the program I can't edit.

## First make a promise

The conversion from a machine word that we repaired on Christmas Day works in three moves. Push the low half, push the high half, trim. Here is what that gives us on the four words we picked to run through it.

| Input in decimal | Before trimming | After trimming |
| ---: | --- | --- |
| 0 | `[0, 0]` | `[]` |
| 4,294,967,295 | `[4294967295, 0]` | `[4294967295]` |
| 4,294,967,296 | `[0, 1]` | `[0, 1]` |
| 18,446,744,073,709,551,615 | `[4294967295, 4294967295]` | Same |

It would be pleasant to be sure of the words in between. Consider what a customer needs to know to put the two halves back together again.

First, we came back with at most two limbs. We pushed two and we know something about the length after trimming. Second, the low digit plus the high digit times the base is the original word. We know that about the two digits we pushed, and the new proof about trimming lets us use the fact afterwards. Finally, the result has no surplus zeros at the top.

Those became the three promises of `from_u64`. Give the decoder, `to_u64`, a slice of at most two digits and it promises to return their value. Give it more and it promises to return `None`. In particular if you hand it `[0, 1, 0]` it will turn you down. It is counting the digits you actually handed it.

Together with the three lines about `trim` we had **eight new postconditions on three public functions**. In the second draft we put the following little customer among the tests.

```rust
fn round_trip(x: u64) -> Option<u64>
    ensures { result ≡ Some x }
{
    to_u64(&from_u64(x))
}
```

The test runner tried the four words in our table. The proof considered `x`. This distinction is worth the trouble of wrecking the program once more.

We had the customer send 6 to the encoder whenever somebody gave it 7.

All three runtime tests passed. There are sevens in the arithmetic tests. None of them go through this little function on its four excursions. The proof of the library was untouched. Proving the tests, on the other hand, stopped at `tests-round_trip`.

We also interchanged the two pushes in the encoder and, in another copy, shifted the high limb by 31 instead of 32 in the decoder. The proofs failed where we expected, in `Convert.antt`. We kept a program to make each of the five changes, including the two to `trim`, in a disposable directory. Each trial starts with the good source. A missing compiler is quite capable of making all five builds fail. We required the particular failed obligation or proof file we had come to see.

## Next change the authorship

The author of the package can still take that whole test out.

Astra made a second Rattle package, `orleans_nat_client`. We put it in the care of the person deciding whether to take the next arithmetic release. It depended on the public interface of the candidate. We could build the dependency out of its archive, take the caller out of a separately reviewed directory and prove them in that order.

We asked the second customer to do the round trip, and one thing more.

```rust
pub fn after_padding(x: u64) -> Option<u64>
    ensures { result ≡ Some x }
{
    let mut v = from_u64(x);
    v.push(0);
    trim(&mut v);
    to_u64(&v)
}
```

It looks like an especially pointless piece of work. Append a zero. Take off the zero.

You can do the entire proof in your head. Along the way you find out exactly what it would cost our customer to lose a line of the contract.

## Where did the third digit go?

After encoding, we have at most two digits. We append a zero. After trimming we have at most three. Suppose we have three.

The third digit would be the last digit, hence **nonzero**.

Read the same digit before trimming. If we had two to start with, it was the zero we appended. If we had fewer, that position was already outside the vector, where the answer to a question about a digit is zero. Trimming preserved the digit at this position. It must be **zero**.

So there cannot be three. We are in the domain of the decoder. Read positions zero and one in just the same way, allowing for a zero put in a place where there used to be nothing. They have the values given by the encoder. Put them back together. We have `x`.

The AnTT proof uses the promise about digits at exactly three positions, 0, 1 and 2. It uses the bound on length to rule out four or more and canonical form to rule out three. It doesn't care whether `trim` took the digits off one by one or found the last nonzero digit in a single search.

That freedom is a fine thing for the person who wants to speed up the next release.

## Two sorts of failure

We gave the customer the first draft of the package. Its library proof passed. The customer couldn't prove even the ordinary round trip. In the padded case the proof referred to a promise about digits the library had never made. With the second draft, both went through the final type check.

There is a small precaution worth taking here. How do we know that we gave the two candidates the same examination? We ran the trial again with a copy of the customer kept apart from both archives. We made Rat get the library out of each archive, lock the choice of packages and do the work afresh. Then we compared the records.

| What we compared | First draft | Second draft |
| --- | --- | --- |
| Library proof | Passed | Passed |
| Customer source | `74bf831f218a` | `74bf831f218a` |
| Customer proof | Failed | Passed |

The second line gives the beginning of the digest of the customer's files. A digest lets us recognize the same bytes when we meet them again. For once the interesting entries in the table are the two that are alike.

We had learned something about the *interface* of the first draft. We had no example of it damaging a number.

Now change the customer. Append one.

The prover had a suggestion for us. Try 4,294,967,296.

A model printed in the course of a failed proof may leave out facts about the real program. We took the suggestion back to the machine and ran it.

| Action | The promised caller | The altered caller |
| --- | --- | --- |
| Encode | `[0, 1]` | `[0, 1]` |
| Append | `[0, 1, 0]` | `[0, 1, 1]` |
| Trim | `[0, 1]` | `[0, 1, 1]` |
| Decode | `Some(4294967296)` | `None` |

An assertion that the changed caller returned the original word failed when executed. **Now we had a counterexample.**

A registry that paints the two failures the same color can still do a useful job of stopping a release. If it keeps the evidence, it can also tell the first programmer to strengthen a specification and the second to fix a program.

## Put it back in Orleans

At this point we could answer a question that had been hanging over us since we began to change the proofs. What price would the checker have to pay?

We went back to the exact program entered as `6957560`, with its build script and its measured profile. We built that program, built it with the arithmetic source from the first draft and built it again with the second. The compiler in that recipe does a whole-program release build. No proofs run during it.

The three Linux executables compared equal, byte for byte. Here is their common SHA-256 digest, split for the width of a page.

```text
fe19c6a72524d98d60384cc771f4802e
c01e5d44e0a3cc98728b56062cc4e268
```

This is a result for one pinned build. We could keep the measurement we had already made of this executable. We couldn't turn it into two new observations of 8.35 seconds. And we couldn't give the first release the promises of the third on the strength of the match.

The compiler making the executable and the customer making a proof had looked at the same change and come to entirely different conclusions about whether there was anything new to do.

That, in a nutshell, was the job we were about to give Rat.
