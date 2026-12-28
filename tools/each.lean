import Lean.CoreM
import Lean.Replay
import LeanExport.Parse

/-!
What Lean's own kernel says of each marked declaration of an export, whatever it says of the others: Lean's side of `orleans compare`.

    each MARK EXPORT [THREADS]

A declaration is marked if its name ends with a part that begins with MARK. The others are taken as they are, in the file's order, for this asks
about the marked ones only. Each of these is then a question by itself, over all of the others. Printed are those that Lean accepts, and those
that it can't decide with the heartbeats that it has here or for want of stack, and last how many it was asked about.
`tools/changed-copies.sh` builds this with Lean 4.38.0-rc2, whose reader of exports it uses.
-/

open Lean

/-- What the kernel may allocate for one declaration before it leaves it: about a second of work. -/
def heartbeats : Nat := 4000 * 1000

def isMarked (mark : String) : Name → Bool
  | .str _ last => last.startsWith mark
  | _ => false

/-- What to give to the kernel when it comes to this constant of an export, if anything. -/
def declaration? (all : Std.HashMap Name ConstantInfo) : ConstantInfo → Option Declaration
  | .axiomInfo info => some (.axiomDecl info)
  | .defnInfo info => some (.defnDecl info)
  | .thmInfo info => some (.thmDecl info)
  | .opaqueInfo info => some (.opaqueDecl info)
  | .quotInfo info => if info.name == ``Quot then some .quotDecl else none
  | .inductInfo info =>
    if info.all.head? != some info.name then none else
      some <| .inductDecl info.levelParams info.numParams (isUnsafe := false) <| info.all.map fun name =>
        let type := all[name]!.inductiveVal!
        let ctors := type.ctors.map fun ctor => { name := ctor, type := all[ctor]!.type }
        { name, type := type.type, ctors, isImpredicative := type.isImpredicative, isK := type.isK, hasProjections := type.hasProjections,
          hasEta := type.hasEta, hasLargeElim := type.hasLargeElim }
  | _ => none

/-- Whether the environment has everything of this block of inductive types as the export does, which a replay asks last.
`recursors` are the export's, by the types that they are named after. -/
def isAsStored (env : Kernel.Environment) (all : Std.HashMap Name ConstantInfo) (recursors : Std.HashMap Name (List Name)) (block : InductiveVal) : Bool :=
  block.all.all fun type =>
    (type :: all[type]!.inductiveVal!.ctors ++ recursors.getD type []).all fun name => env.find? name == all[name]?

/-- What Lean says of these, one line for each that it doesn't refuse. -/
def ask (env : Kernel.Environment) (all : Std.HashMap Name ConstantInfo) (recursors : Std.HashMap Name (List Name)) (asked : Array ConstantInfo)
    (part parts : Nat) : IO (Array String) := do
  let mut said := #[]
  for h : i in [0:asked.size] do
    if i % parts != part then continue
    let info := asked[i]
    let some declaration := declaration? all info | continue
    -- A thread's count goes on from one declaration to the next.
    let limit := (← IO.getNumHeartbeats) + heartbeats
    match env.addDeclCore limit.toUSize 0 declaration none with
    | .ok after =>
      if let .inductInfo block := info then
        unless isAsStored after all recursors block do continue
      said := said.push s!"accepted {info.name.toString (escape := false)}"
    | .error .deterministicTimeout | .error .deepRecursion | .error .excessiveMemory | .error .interrupted =>
      said := said.push s!"undecided {info.name.toString (escape := false)}"
    | .error _ => pure ()
  return said

def main (args : List String) : IO UInt32 := do
  let (mark, file, threads) ← match args with
    | [mark, file] => pure (mark, file, 1)
    | [mark, file, threads] => pure (mark, file, threads.toNat!)
    | _ => throw <| .userError "each MARK EXPORT [THREADS]"
  let exported ← IO.FS.withFile file .read fun handle => LeanExport.parseStream (.ofHandle handle)
  let all := exported.constMap
  let mut env := (← mkEmptyEnvironment).toKernelEnv
  let mut asked := #[]
  let mut recursors : Std.HashMap Name (List Name) := {}
  for name in exported.constOrder do
    let info := all[name]!
    if info.isUnsafe || info.isPartial then continue
    if let .recInfo _ := info then recursors := recursors.insert name.getPrefix (name :: recursors.getD name.getPrefix [])
    if isMarked mark name then
      if (declaration? all info).isSome then asked := asked.push info
    else if let some declaration := declaration? all info then
      match env.addDeclWithoutChecking declaration with
      | .ok next => env := next
      | .error _ => throw <| .userError s!"Lean doesn't take {name}, which isn't marked"
  let tasks ← (List.range threads).mapM fun part => IO.asTask (prio := .dedicated) (ask env all recursors asked part threads)
  let mut accepted := 0
  let mut undecided := 0
  for task in tasks do
    for line in ← IO.ofExcept (← IO.wait task) do
      IO.println line
      if line.startsWith "accepted" then accepted := accepted + 1 else undecided := undecided + 1
  IO.println s!"{asked.size} asked: {accepted} accepted, {undecided} undecided by Lean"
  return 0
