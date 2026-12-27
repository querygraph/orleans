# Replay under the Arena deadlines

The [nested-in-nonuniform case](https://github.com/leanprover/lean-kernel-arena/blob/master/tests/bugs/nested-in-nonuniform.yaml)
requires rejection in 30 seconds. Checking the later type `Rose` before the
erroneous `Box` can generate more auxiliary types indefinitely. A local 120 s
timeout let a late rejection look like a pass.

The original file has too few declarations for the scheduler to start
eight workers. [check.py](check.py) places 2,048 fresh axioms before,
between and after the two inductive declarations. This allows parallel
scheduling in every variant. A fourth export with just the axioms checks
that the added names and declarations are valid. The script asks Lean
4.38.0-rc2 for each verdict, checks Orleans at one and eight threads, and
requires each rejection to identify `Box`.

After taking the shared VM turn, run from a checkout of this branch.
Set `bin` to the executable in `orleans-bench`.

```sh
docker exec -i orleans-bench python3 - "$bin" < experiments/replay614/check.py
tools/arena-expected.sh "$bin"
```

The second command uses the per-test YAML copied by `tools/arena.sh sync`
and the existing 505 small exports in the VM. For a generated tutorial or
renovation case it uses the suite's YAML. Tests without a published limit
keep the local 120 s cutoff. The harness runs with eight threads and fails on
a timeout. Its unit tests run in `tools/arena` with
`python3 -m unittest test_expected` and PyYAML.
