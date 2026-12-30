import Lean
/-!
Random equations between closed numbers, for tools/slow-numbers.sh. Some of the numbers are found only in many steps, and some terms are too large for Lean
but stand where a function drops them. Both sides are made together, so that most of their arguments fit. Whether an equation is true is known from how it
was made, and its name says it. What Lean's kernel says of it is asked here, and written to the file `NAMES`.
-/
open Lean Meta Elab Command
set_option linter.all false
set_option maxRecDepth 100000

namespace G
def first (x _y : Nat) : Nat := x
def second (_x y : Nat) : Nat := y
def ident (x : Nat) : Nat := x
@[reducible] def rfirst (x _y : Nat) : Nat := x
structure Two where
  l : Nat
  r : Nat
def two (x y : Nat) : Two := ⟨x, y⟩
def choose (b : Bool) (x y : Nat) : Nat := cond b x y
/-- `n`, `n + 1`, `z` and `x + n`, by a step for each unit of `n`. -/
noncomputable def up (n : Nat) : Nat := Nat.rec Nat.zero (fun _ ih => Nat.succ ih) n
noncomputable def up1 (n : Nat) : Nat := Nat.rec (nat_lit 1) (fun _ ih => Nat.succ ih) n
noncomputable def after (z n : Nat) : Nat := Nat.rec z (fun _ ih => ih) n
noncomputable def plus (x n : Nat) : Nat := Nat.rec x (fun _ ih => Nat.succ ih) n
def down : Nat → Nat → Nat | 0, z => z | n + 1, z => down n z
end G

abbrev Rand := StateM StdGen
def below (n : Nat) : Rand Nat := do let g ← get; let (x, g) := randNat g 0 (n - 1); set g; return x
def oneOf {α} [Inhabited α] (xs : Array α) : Rand α := return xs[(← below xs.size)]!
def chance (percent : Nat) : Rand Bool := return (← below 100) < percent
def lit (n : Nat) : Expr := mkRawNatLit n
def f1 (f : Name) (x : Expr) := mkApp (mkConst f) x
def f2 (f : Name) (x y : Expr) := mkApp2 (mkConst f) x y
def nat := mkConst ``Nat

/-- How many steps a number takes: around the 256 and 512 after which K2 and K0 go another way than Lean. -/
def steps : Rand Nat := oneOf #[2, 30, 100, 255, 256, 257, 300, 511, 512, 513, 600, 1500]

/-- What is too large for Lean, or only looks so. -/
def huge : Rand Expr := do
  let e ← oneOf #[2^40, 2^41, 2^32, 2^32 + 1, 2^31, 2^33, 2^64]
  let e' ← if ← chance 30 then pure (f2 ``G.after (lit e) (lit (← steps))) else if ← chance 20 then pure (f2 ``Nat.add (lit (e - 1)) (lit 1)) else pure (lit e)
  match ← below 8 with
  | 0 => return f2 ``Nat.shiftLeft (lit 1) e'
  | 1 => return f2 ``Nat.mul (f2 ``Nat.pow (lit 2) (lit (2^29))) (f2 ``Nat.pow (lit 2) (lit (2^29 + (← below 3))))
  | 2 => return f2 ``Nat.pow (lit 1) e'
  | 3 => return f2 ``Nat.shiftRight (lit 5) e'
  | 4 => return f2 ``Nat.pow (lit 2) (f2 ``G.first (lit 40) e')
  | _ => return f2 ``Nat.pow (lit 2) e'

/-- The number `v` as it is, or by a way that takes a step for each unit. -/
def plain (v : Nat) : Rand Expr := do
  match ← below 7 with
  | 0 => if v ≤ 3000 then return f1 ``G.up (lit v) else return lit v
  | 1 => if 1 ≤ v && v ≤ 3000 then return f1 ``G.up1 (lit (v - 1)) else return lit v
  | 2 => return f2 ``G.after (lit v) (lit (← steps))
  | 3 => let n ← steps; if n ≤ v then return f2 ``G.plus (lit (v - n)) (lit n) else return lit v
  | 4 => return f2 ``G.down (lit (← steps)) (lit v)
  | _ => return lit v

/-- Two terms of the values `v` and `w`, made in the same way as far as that goes, with at most `d` functions around a number. -/
partial def two (v w d : Nat) : Rand (Expr × Expr) := do
  if d == 0 then return (← plain v, ← plain w)
  if v == w then if ← chance 12 then let (a, _) ← two v v (d - 1); return (a, a)
  if ← chance 6 then return ((← two v v (d - 1)).1, (← two w w (d - 1)).2)
  let both (f : Name) (p : Expr × Expr) (q : Expr × Expr) := (f2 f p.1 q.1, f2 f p.2 q.2)
  -- What a function drops: the same on both sides, or not, or small.
  let junk : Rand (Expr × Expr) := do
    if ← chance 25 then let h ← huge; return (h, h)
    if ← chance 70 then return (← huge, ← huge)
    two (← below 900) (← below 900) (d - 1)
  let same (y : Nat) (most : Nat) : Rand Nat := do if ← chance 50 then return y else below most
  match ← below 21 with
  | 0 | 1 | 2 | 3 =>
    let most := min (min v w) 1200 + 1
    let y ← below most; let y' ← same y most
    return both ``Nat.add (← two (v - y) (w - y') (d - 1)) (← two y y' (d - 1))
  | 4 | 5 => let y ← below 900; let y' ← same y 900; return both ``Nat.sub (← two (v + y) (w + y') (d - 1)) (← two y y' (d - 1))
  | 6 => let y := 1 + (← below 9); return both ``Nat.div (← two (v * y + (← below y)) (w * y + (← below y)) (d - 1)) (← two y y (d - 1))
  | 7 => let y := max v w + 1 + (← below 9); return both ``Nat.mod (← two (v + y * (← below 4)) (w + y * (← below 4)) (d - 1)) (← two y y (d - 1))
  | 8 | 9 => return both ``G.first (← two v w (d - 1)) (← junk)
  | 10 => return both ``G.second (← junk) (← two v w (d - 1))
  | 11 => return both ``G.rfirst (← two v w (d - 1)) (← junk)
  | 12 => let p ← two v w (d - 1); return (f1 ``G.ident p.1, f1 ``G.ident p.2)
  | 13 => let p ← both ``G.two <$> two v w (d - 1) <*> junk; return (.proj ``G.Two 0 p.1, .proj ``G.Two 0 p.2)
  | 14 => let p ← two v w (d - 1); let q ← junk
          let choose (x y : Expr) := mkApp3 (mkConst ``G.choose) (mkConst ``true) x y
          return (choose p.1 q.1, choose p.2 q.2)
  | 15 => if v == 0 || w == 0 then return (← plain v, ← plain w)
          let p ← two (v - 1) (w - 1) (d - 1); return (f1 ``Nat.succ p.1, f1 ``Nat.succ p.2)
  | 16 => let k ← below 5; let q ← two k k (d - 1); return both ``Nat.shiftRight (← two (v * 2^k) (w * 2^k) (d - 1)) q
  | 17 => let p ← two v w (d - 1); let q ← two 0 0 (d - 1); return both (← oneOf #[``Nat.lor, ``Nat.xor, ``Nat.add]) p q
  | 18 => let p ← two v w (d - 1); return both ``Nat.gcd p p
  | 19 => let p ← two v w (d - 1); let q ← junk
          let drop (x y : Expr) := mkApp2 (.lam `x nat (.lam `y nat (.bvar 1) .default) .default) x y
          return (drop p.1 q.1, drop p.2 q.2)
  | _ => let p ← two v w (d - 1); let q ← junk
         let drop (x y : Expr) := Expr.letE `x nat y (f2 ``G.first (x.liftLooseBVars 0 1) (.bvar 0)) false
         return (drop p.1 q.1, drop p.2 q.2)

/-- The equation number `k`, by reflexivity at one of its sides. Its name ends with 1 if it is true. -/
def equation (k : Nat) : Rand Declaration := do
  let v ← oneOf #[← below 4, ← below 700, ← below 3000, 2^32 + (← below 3), 600]
  let w ← if ← chance 65 then pure v else oneOf #[v + 1, v - 1, v + 512]
  let (a, b) ← two v w (← oneOf #[1, 2, 2, 3, 3, 4, 5])
  return .thmDecl { name := .str `P s!"orleansCopy{k}k{if v == w then 1 else 0}", levelParams := [], type := mkApp3 (mkConst ``Eq [1]) nat a b
                    value := mkApp2 (mkConst ``Eq.refl [1]) nat (if ← chance 50 then a else b) }

elab "equations" : command => liftTermElabM do
  let given (name : String) (else_ : Nat) : IO Nat := return ((← IO.getEnv name).bind (·.toNat?)).getD else_
  let some names ← IO.getEnv "NAMES" | throwError "no NAMES"
  let file ← IO.FS.Handle.mk names .write
  let mut g := mkStdGen (← given "SEED" 1)
  for k in [0:← given "COUNT" 100] do
    let (decl, g') := (equation k).run g
    g := g'
    let said := match (← getEnv).toKernelEnv.addDeclCore (4000 * 1000 * 5) 0 decl none with
      | .ok _ => "accepted"
      | .error .deterministicTimeout | .error .deepRecursion | .error .excessiveMemory | .error .interrupted => "undecided"
      | .error _ => "refused"
    file.putStrLn s!"{said} {(decl.getTopLevelNames)[0]!}"
    withOptions (fun o => o.setBool `debug.skipKernelTC true) do addDecl decl

set_option debug.skipKernelTC true
equations
