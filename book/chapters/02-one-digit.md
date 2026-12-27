# One digit

Our smallest useful library has two inhabitants, `a` and `b`. We know something about `a`. We would like to know it about `b`.

In Lean we can state what we know in five lines.

```lean
axiom A : Type
axiom a : A
axiom b : A
axiom P : A → Prop
axiom p : P a
```

An axiom is a promise the checker is asked to take on trust. Here `A` is a type. Think of it as a collection of things. We have named two things in it. We have given a name `P` to a property of things in `A`, without saying what the property is. We have supplied a witness `p` that `a` has the property. In Lean a proof is a term, and the statement it proves is its type.

Now offer the checker this last line.

```lean
theorem ask : P a := p
```

It accepts. Change the line to

```lean
theorem ask : P b := p
```

and it must reject. We have given the checker no reason to identify `a` and `b`. They could in fact be the same thing. A proof that works only if they are the same thing is insufficient.

It is worth getting this particular refusal exactly right. We did not ask Lean to prove that `P b` is false. We asked it to judge the proof we supplied.

## What reached our program

An Orleans user does not hand the program those six lines. Between a line of Lean source and the little part of Lean called the kernel lies much of the ingenuity of the language. Lean parses notation, fills in arguments we left out, resolves overloaded names and runs tactics that can construct a long proof from a short instruction. The kernel gets the resulting terms. It checks them in a growing environment of declarations.

We came in at that end. A program called lean4export writes the things to be checked as a succession of JSON records, one per line. The Arena uses exports so that a program can enter without first implementing Lean's entire front end. Orleans is such a program. The ambition on the cover is larger than the program we raced.

There is a pleasing difficulty about getting hold of the second file. Ask Lean to compile the bad last line and you will have no completed theorem to export. We made both files with the same small writer we use for experiments on the kernel. They are in `book/lab`. Each has 25 lines.

These are the only two lines that differ, one from each file.

```json
{"thm":{"all":[7],"levelParams":[],"name":7,"type":7,"value":9}}
{"thm":{"all":[7],"levelParams":[],"name":7,"type":8,"value":9}}
```

Look along the first line. There are three sevens. One belongs to the list of names in the declaration, one names the theorem, and one names the expression that is its type. Names and expressions are numbered separately. The last seven alone becomes an eight.

Here are the two expressions.

```json
{"app":{"arg":3,"fn":6},"ie":7}
{"app":{"arg":4,"fn":6},"ie":8}
```

Read `ie` as the index of an expression. `app` applies a function to an argument. Both rows use expression 6, the property `P`. Expression 3 is `a` and expression 4 is `b`. Expression 9 refers to `p`. To find its type we look up the declaration of `p`, which takes us right back to expression 7.

| Expression | Meaning | Where the checker goes next |
| ---: | --- | --- |
| 3 | `a` | The declaration of `a` |
| 4 | `b` | The declaration of `b` |
| 6 | `P` | Its domain is `A` |
| 7 | `P a` | Rows 6 and 3 |
| 8 | `P b` | Rows 6 and 4 |
| 9 | `p` | Its declared type is row 7 |

One comparison is now free. In the good file the type found and the one asked for are the same row. In the other file we have to do some work. Different rows could denote the same thing.

## Equality costs money

Suppose we introduce a function that gives back what it gets.

```lean
def keep (x : A) : A := x
theorem again : P (keep a) := p
```

This works. Replace `keep` with its definition, supply the argument, and the question becomes the one we already answered. Lean calls the equality that it can see this way *definitional equality*. You can use it without supplying a further proof of equality.

In a big library the two sides may be functions. We may have to open both bodies at a fresh variable, compare the results, ask for their types, look inside a projection, compare two universes or decide that two proofs of the same proposition can be treated as equal. The rules for doing all this occupy much of a kernel. An enormous part of the work of making a fast kernel consists of finding out which of these errands we have run before.

Consider just `keep a` and `keep b`. The function body is one and the same expression in the two calls. Ask for its value and remember the answer under the number of the expression alone. The first call teaches you that the answer is `a`. The second call promptly confirms it.

We have just made our checker unsound in four sentences. Repairing this little cache without paying to write out the entire world surrounding an expression each time we visit it will take several chapters.

## A census before a proof

The first commit to Orleans was made at 1:27 in the afternoon in California on Christmas Day. Fable had a reader. Its useful command was `stat`.

The file we had to hand was an export of Lean's own library, made with Lean 4.37. It is smaller than Mathlib. Our first reconciliation looked like this.

| What we counted | Count |
| --- | ---: |
| Records | 14,234,452 |
| Names | 1,039,708 |
| Universe levels | 4,810 |
| Expressions | 13,014,199 |
| Declarations | 184,136 |
| Declaration blocks | 175,734 |

Two of those counts were particularly easy to quarrel about. An inductive definition can introduce a type, several ways of constructing it and a way of taking it apart. These are several declarations in a block. One program reported 175,734. We had 184,136. We counted blocks too.

The habit came in handy again with Mathlib. In the Arena's output for the big file you can find competent readers reporting 820,355 and 838,926. We went back to the 6,744,548,877 bytes of our copy of the Arena file and counted them both ways.

| In the Mathlib export | Rows | Declarations |
| --- | ---: | ---: |
| Definitions | 235,623 | 235,623 |
| Theorems | 573,487 | 573,487 |
| Opaque constants | 3,695 | 3,695 |
| Axioms and quotient records | 8 | 8 |
| Inductive blocks | 7,542 | 26,113 |
| Total | 820,355 | 838,926 |

All the difference is in one row of our table. The 7,542 blocks give 7,575 types, 10,822 constructors and 7,716 recursors. Most of the file's 118,667,316 lines never enter the table. They name things, supply levels or construct terms.

The file used for the race also came from a different Lean. Its header says 4.38.0-rc1 and export format 3.2.0. For many of our small experiments we asked the next release candidate, 4.38.0-rc2, to do the checking. We kept its name on the answers.

On that first day the command we did not have yet, `check`, would have had a hard time beating slean. We were already behind at `stat`.

## Sixteen people at the door

Take one of our early reads of the smaller file. It occupied 1.07 seconds. Sixteen workers decoded the lines in 0.18 seconds. Resolving the references took one worker 0.66 seconds. The read calls took the rest.

Decoding can tell you that an application mentions expressions 6 and 4. Resolution has to make sure they exist and gather what the new row needs to know about them. A child may mention a variable. The parent must say so too. We wanted the rest of the checker to have this information immediately.

Imagine a miraculous decoder that does its part in no time at all. If everything else stays as it is, we get from 1.07 seconds to 0.89. On a good run `slean-kcheck --read-only` finished the same read in 0.55 seconds. We were timing on a busy machine and the ranges overlapped on worse runs. The arithmetic was still good enough to help us choose where to work.

We kept the simple resolver. We would need it when a line came along that the fast reader could not place. We also began asking a more interesting question. Could a worker do most of the resolution itself, far from the point where the readers had to take turns?

That point would move several times. Eventually we would give a worker that had to wait at it a proof to check.
