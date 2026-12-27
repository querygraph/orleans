"""Checks for the Arena test runner. Run beside expected.py with python3 -m unittest."""

import contextlib
import io
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import expected


class TestRunner(unittest.TestCase):
    def run_case(self, name, metadata, result, limit):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            key = "renovation" if name.startswith("renovation/") else name
            spec = root / "src" / "tests" / (key + ".yaml")
            source = root / "tests" / (name + ".ndjson")
            spec.parent.mkdir(parents=True)
            spec.write_text(metadata)
            source.parent.mkdir(parents=True)
            source.touch()
            with patch("subprocess.run", side_effect=[result]) as run:
                with contextlib.redirect_stdout(io.StringIO()):
                    passed = expected.check("orleans", [name + "\treject"], root)
                run.assert_called_once_with(["orleans", "check", source, "8", "--lean=format"],
                                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                            timeout=limit)
                return passed

    def test_timeout_fails(self):
        self.assertFalse(self.run_case("bugs/nested-in-nonuniform", "timeout: 30",
                                      subprocess.TimeoutExpired("orleans", 30), 30))

    def test_suite_and_limits_above_120(self):
        self.assertTrue(self.run_case("renovation/example", "timeout: 240",
                                     subprocess.CompletedProcess([], 1), 240))

    def test_no_timeout_and_wrong_verdict(self):
        self.assertFalse(self.run_case("bugs/example", "outcome: reject",
                                      subprocess.CompletedProcess([], 0), 120))


if __name__ == "__main__":
    unittest.main()
