import Lean
/-!
Small theorems about what Lean 4.37's kernel finds equal, for files of format 3.1: `make.sh` exports them. The kernel accepts
those called `good_` and `partial_k`, and refuses those called `bad_`, `units` and `unit_functions`.

The kernel isn't asked here (`debug.skipKernelTC`): `trust` closes `x = y` by `rfl`, and `field h` is `h.1` as a primitive projection.
-/
open Lean Meta Elab Tactic
set_option debug.skipKernelTC true
set_option linter.unusedVariables false

elab "trust" : tactic => do
  let g ← getMainGoal
  let some (_, a, _) := (← instantiateMVars (← g.getType)).eq? | throwError "no equation"
  g.assign (← mkEqRefl a)
  replaceMainGoal []

namespace Older
structure S where
  a : Bool
  b : Bool
theorem good_field (x y : Bool) : (S.mk x y).a = x := by trust
theorem good_eta (x : S) : S.mk x.a x.b = x := by trust
theorem bad_field (x y : Bool) : (S.mk x y).a = y := by trust
theorem good_and (p q : Prop) (h : p ∧ q) : p := h.1

structure R where
  a : Bool
  next : Nat → R
theorem good_recursive_field (x : Bool) (n : Nat → R) : (R.mk x n).a = x := by trust
theorem bad_recursive_eta (x : R) : R.mk x.a x.next = x := by trust

theorem good_quotient (r : Bool → Bool → Prop) (g : Bool → Bool) (h : ∀ a b, r a b → g a = g b) (a : Bool) :
    @Quot.lift _ r _ g h (Quot.mk r a : Quot r) = g a ∧ (Quot r → True) := ⟨by trust, fun _ => trivial⟩
theorem good_quotient_of_proposition (p : Prop) (r : p → p → Prop) (g : p → Bool) (h : ∀ a b, r a b → g a = g b) (a : p) :
    @Quot.lift _ r _ g h (Quot.mk r a : Quot r) = g a ∧ (Quot r → True) := ⟨by trust, fun _ => trivial⟩
theorem bad_quotient_of_proposition (p : Prop) (r : p → p → Prop) (g : p → Bool) (h : ∀ a b, r a b → g a = g b) (a : p)
    (q : Quot r) : Quot.lift g h q = g a := by trust
theorem bad_quotient (r : Bool → Bool → Prop) (g : Bool → Bool) (h : ∀ a b, r a b → g a = g b) (a : Bool)
    (q : Quot r) : Quot.lift g h q = g a := by trust

inductive Reach (r : Bool → Bool → Prop) : Bool → Prop
  | intro (x : Bool) (h : ∀ y, r y x → Reach r y) : Reach r x
theorem good_reach (r : Bool → Bool → Prop) (x : Bool) (h : ∀ y, r y x → Reach r y) :
    @Reach.rec r (fun _ _ => Bool) (fun _ _ _ => true) x (Reach.intro x h) = true := by trust
theorem bad_reach (r : Bool → Bool → Prop) (x : Bool) (h : Reach r x) :
    @Reach.rec r (fun _ _ => Bool) (fun _ _ _ => true) x h = true := by trust

theorem good_unit (x y : Unit) : x = y := by trust
theorem units (x y : Unit × Unit) : x = y := by trust
theorem unit_functions (x y : Bool → Unit) : x = y := by trust
theorem good_k (x : Bool) (h : x = x) : @Eq.rec Bool x (fun _ _ => Bool) true x h = true := by trust
theorem partial_k (x : Bool) : (fun h : x = x => @Eq.rec Bool x (fun _ _ => Bool) true x h) = fun _ => true := by trust

theorem good_string : "ab" = String.ofList ['a', 'b'] := by trust
theorem string_bytes : "ab".toByteArray = (String.ofList ['a', 'b']).toByteArray := by trust
theorem bad_string : "ab" = String.ofList ['a', 'c'] := by trust
theorem good_number : 3 + 4 = 7 := by trust
theorem bad_number : 3 + 4 = 8 := by trust

inductive Some (p : Bool → Prop) : Prop
  | intro (x : Bool) (h : p x) : Some p

elab "field" e:term : tactic => do
  let g ← getMainGoal
  g.withContext do
    let e ← elabTerm e none
    let I := (← instantiateMVars (← inferType e)).getAppFn.constName!
    g.assign (.proj I 0 e)
  replaceMainGoal []
theorem good_field_of_and (p q : Prop) (h : p ∧ q) : p := by field h
def bad_field_of_some (p : Bool → Prop) (h : Some p) : Bool := by field h
inductive Rank (n : Bool → Prop) : Bool → Type
  | intro (x : Bool) (h : n x) : Rank n x
def field_of_rank (n : Bool → Prop) (x : Bool) (h : Rank n x) : Bool := by field h
end Older
