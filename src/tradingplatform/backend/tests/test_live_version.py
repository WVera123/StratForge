# Code version of API and worker (research document 6.5.10, RISK-27).
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from modules.live_trading.version import code_version, fingerprint  # noqa: E402


class FingerprintTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.write("main.py", "print('a')\n")
        self.write("modules/orders.py", "x = 1\n")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, relative, content, newline="\n"):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.replace("\n", newline).encode())

    def test_same_code_gives_the_same_version(self):
        self.assertEqual(fingerprint(self.root), fingerprint(self.root))

    def test_a_changed_file_changes_the_version(self):
        before = fingerprint(self.root)
        self.write("modules/orders.py", "x = 2\n")
        self.assertNotEqual(before, fingerprint(self.root))

    def test_a_new_file_changes_the_version(self):
        before = fingerprint(self.root)
        self.write("modules/risk.py", "")
        self.assertNotEqual(before, fingerprint(self.root))

    def test_windows_line_endings_give_the_same_version(self):
        # The API runs on Windows, the worker on Linux.
        before = fingerprint(self.root)
        self.write("modules/orders.py", "x = 1\n", newline="\r\n")
        self.assertEqual(before, fingerprint(self.root))

    def test_tests_and_caches_do_not_count(self):
        before = fingerprint(self.root)
        self.write("tests/test_orders.py", "assert True\n")
        self.write("modules/__pycache__/orders.py", "cached\n")
        self.write("modules/notes.txt", "not code\n")
        self.assertEqual(before, fingerprint(self.root))

    def test_version_of_this_backend(self):
        self.assertRegex(code_version(), r"^[0-9a-f]{12}$")


if __name__ == "__main__":
    unittest.main()
