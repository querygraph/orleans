# orleans_nat

Natural numbers of any size for Rattle: addition, subtraction, multiplication, division, powers,
shifts, bit operations, the greatest common divisor, and reading decimal digits.
[Orleans](https://github.com/querygraph/orleans), a checker for Lean exports, computes with it where
Lean's own kernel uses GMP.

## What is proved, and what isn't

- **Proved**: no function indexes out of bounds and no arithmetic overflows, for every input that
  meets the requirements below.
- **Not proved, only tested**: that the results are right. The tests compare `mul` and `mul_school`
  with the plain product `mul_limbs`, and `divmod` with `divmod_slow`, which divides a bit at a time,
  on generated numbers with many limbs of all zeros and all ones. On the same numbers they check that
  sums, differences, shifts and bit operations agree with each other. `gcd` and `from_decimal` are
  tested on a few examples.

## What the functions require

- `bits(a)` and `divmod_slow(a, b)`: `a` has fewer than 2^58 limbs. The proof of whatever calls them
  has to show it.
- Nothing else is required, but nothing limits the size of a result either. `shl` and `pow` make what
  they are asked for, so limit a count or an exponent that comes from outside.

## Numbers

A number is a `Vec<u32>` of 32-bit limbs, the lowest first, with no zero limb at the top; zero is the
empty vector. The functions return numbers in this form and expect it: call `trim` on one that you
build yourself, or `cmp` will take it for a larger one.

- `sub(a, b)` is zero if `b` is the larger, and `divmod(a, b)` gives zero and `a` if `b` is zero, as
  Lean's `Nat.sub`, `Nat.div` and `Nat.mod` do.
- `from_decimal` doesn't check that its bytes are digits.
- `bitwise(op, a, b)` is "and" for `op` 0, "or" for 1 and "exclusive or" for anything else.

```rust
use orleans_nat::{divmod, from_decimal, from_u64, to_u64};

let (q, r) = divmod(&from_decimal(b"18446744073709551617"), &from_u64(2));
assert!(to_u64(&q) == Some(9223372036854775808) && to_u64(&r) == Some(1));
```

The package builds for x86-64 Linux only. Its licence is Apache 2.0.
