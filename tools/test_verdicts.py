"""Exercise the release checks with synthetic results, without Docker."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

FIRST = "one.ndjson\t0123456789abcdef\t0\t1\n"
SECOND = "two.ndjson\t70123456789abcde\t1\t0\n"


class Verdicts(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.tools = self.root / "tools"
        self.tools.mkdir()
        for name in ("arena-expected.sh", "cases.sh"):
            shutil.copy(Path(__file__).with_name(name), self.tools)
        mock = self.tools / "docker"
        mock.write_text("""#!/bin/sh
case "$*" in
    *"bash -s "*)
        shift 5
        {
            echo 'date() { echo 0; }'
            echo 'timeout() { return "$VERDICT"; }'
            sed "s|/work/arena/tests|$FIXTURE/tests/arena|g; s|/tmp/arena-expected.tsv|$FIXTURE/tests/arena/expected.tsv|g"
        } | bash -s "$@";;
    *"leanchecker"*) printf '%s' "$RESULTS"; exit "${DOCKER_EXIT:-0}";;
    *"sha256sum"*) echo '# checker'; printf '%s' "$RESULTS";;
esac
""")
        mock.chmod(0o755)
        self.table = self.root / "tests/review2"
        self.table.mkdir(parents=True)
        (self.table / "cases.tar.xz").touch()
        (self.table / "verdicts.tsv").write_text(FIRST + SECOND)
        (self.table / "declines.tsv").touch()
        self.arena = self.root / "tests/arena"
        self.arena.mkdir()
        (self.arena / "one.ndjson").touch()

    def check(self, name, ok, *args, **env):
        env = dict(os.environ, **env, FIXTURE=str(self.root), PATH=f"{self.tools}:{os.environ['PATH']}")
        p = subprocess.run([self.tools / name, *args], capture_output=True, text=True, env=env)
        self.assertEqual(p.returncode, 0 if ok else 1, p.stdout + p.stderr)

    def test_only_record_completed_reference_answers(self):
        known = self.table / "verdicts.tsv"
        for result, exit_code in (("", "0"), (FIRST, "1"), (FIRST + FIRST, "0"),
                                  (SECOND.replace("1\t0", "124\t0"), "0"),
                                  (SECOND.replace("1\t0", "1\t139"), "0")):
            with self.subTest(result=result, exit=exit_code):
                known.write_text(FIRST + SECOND)
                self.check("cases.sh", False, "record", RESULTS=result, DOCKER_EXIT=exit_code)
                self.assertEqual(known.read_text(), FIRST + SECOND)
        self.check("cases.sh", True, "record", RESULTS=SECOND + FIRST)
        self.assertEqual(known.read_text(), SECOND + FIRST)

    def test_both_leans(self):
        self.check("cases.sh", True, RESULTS=FIRST + SECOND)
        self.check("cases.sh", False, RESULTS=FIRST + SECOND.replace("701", "801"))
        self.check("cases.sh", False, RESULTS=FIRST + SECOND + FIRST)
        self.check("cases.sh", False, RESULTS=FIRST)
        self.check("cases.sh", False, RESULTS=FIRST + SECOND.replace("two", "three"))
        self.check("cases.sh", False, RESULTS="")
        (self.table / "verdicts.tsv").write_text("")
        self.check("cases.sh", False, RESULTS="")

    def test_only_listed_declines(self):
        decline = FIRST.replace("0\t1", "2\t1")
        (self.table / "declines.tsv").write_text(decline)
        self.check("cases.sh", True, RESULTS=decline + SECOND)
        self.check("cases.sh", False, RESULTS=decline + SECOND.replace("1\t0", "2\t0"))
        # An exception cannot conceal a wrong verdict from the other Lean.
        wrong = decline.replace("2\t1", "2\t0")
        (self.table / "declines.tsv").write_text(wrong)
        self.check("cases.sh", False, RESULTS=wrong + SECOND)

    def test_arena(self):
        for want, code, ok in (("accept", 0, True), ("reject", 0, False), ("either", 1, True),
                               ("unknown", 2, True), ("either", 2, False), ("accept", 2, False),
                               ("unknown", 124, False), ("reject", 124, False)):
            with self.subTest(expected=want, exit=code):
                (self.arena / "expected.tsv").write_text(f"one\t{want}\n")
                self.check("arena-expected.sh", ok, VERDICT=str(code))

    def test_arena_table(self):
        for table in ("", "one\taccept\none\taccept\n", "two\taccept\n", "one\tother\n"):
            (self.arena / "expected.tsv").write_text(table)
            self.check("arena-expected.sh", False, VERDICT="0")
        (self.arena / "expected.tsv").write_text("one\taccept")
        self.check("arena-expected.sh", True, VERDICT="0")


if __name__ == "__main__":
    unittest.main()
