"""The lock (PLAN.md A.10): what agent/tools.py imports, the write test and the read test."""
import ast
import hashlib
import tempfile
import unittest
from pathlib import Path

from agent import tools

FORBIDDEN = {"socket", "urllib", "http", "requests", "subprocess", "shutil", "anthropic"}
REFUSED = {"refused": [tools.REFUSALS["path"]]}


def digest(folder):
    """One sha256 over the name and the bytes of everything under folder."""
    total = hashlib.sha256()
    for path in sorted(folder.rglob("*")):
        total.update(path.relative_to(folder).as_posix().encode())
        if path.is_file():
            total.update(path.read_bytes())
    return total.hexdigest()


class Lock(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.outside = Path(folder.name) / "outside"
        self.outside.mkdir()
        (self.outside / "secret.txt").write_text("secret answer\n", encoding="utf-8")
        self.root = Path(folder.name) / "records"
        (self.root / "wandb").mkdir(parents=True)
        (self.root / "wandb/pre-a.json").write_text('{\n  "name": "pre-a"\n}\n', encoding="utf-8")
        (self.root / "link.txt").symlink_to(self.outside / "secret.txt")
        (self.root / "linked").symlink_to(self.outside)

    def test_tools_imports_nothing_that_connects_or_runs_a_program(self):
        imported = set()
        for node in ast.walk(ast.parse(Path(tools.__file__).read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                imported |= {alias.name.split(".")[0] for alias in node.names}
            elif isinstance(node, ast.ImportFrom):
                imported.add((node.module or "").split(".")[0])
        self.assertIn("pathlib", imported)  # the check sees the imports at all
        self.assertEqual(imported & FORBIDDEN, set())

    def test_no_tool_can_create_or_change_a_file(self):
        before = digest(self.root)
        new = "wandb/new.json"
        attempts = {
            "list_records": tools.list_records(self.root, "new-folder"),
            "search_records": tools.search_records(self.root, "pre-a", "new-folder"),
            "open_record": tools.open_record(self.root, new),
            "calculate": tools.calculate(f"open('{self.root / new}', 'w').write('x')"),
            "hand_in_finding": tools.hand_in_finding(self.root, "confirmed", [{"record": new, "line": 1, "quote": "x"}],
                                                     not_checked="x"),
        }
        for tool, result in attempts.items():
            with self.subTest(tool=tool):
                self.assertIn("refused", result)
        self.assertEqual(digest(self.root), before)

    def test_no_tool_can_read_outside_the_records(self):
        for record in ["../outside/secret.txt", str(self.outside / "secret.txt"), "link.txt"]:
            with self.subTest(record=record):
                self.assertEqual(tools.open_record(self.root, record), REFUSED)
                evidence = [{"record": record, "line": 1, "quote": "secret"}]
                self.assertEqual(tools.hand_in_finding(self.root, "confirmed", evidence, not_checked="x"),
                                 {"refused": [f"evidence 1: {tools.REFUSALS['quote']}"]})
        for folder in ["../outside", str(self.outside), "linked"]:
            with self.subTest(folder=folder):
                self.assertEqual(tools.list_records(self.root, folder), REFUSED)
                self.assertEqual(tools.search_records(self.root, "secret", folder), REFUSED)
        # Listing and searching the whole folder pass both links by.
        self.assertEqual(tools.list_records(self.root), {"folders": ["wandb"], "records": {}})
        self.assertEqual(tools.search_records(self.root, "secret"), {"total": 0, "hits": []})


if __name__ == "__main__":
    unittest.main()
