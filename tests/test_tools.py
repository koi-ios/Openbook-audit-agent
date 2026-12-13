"""list_records, search_records, open_record (PLAN.md A.1 steps 2 to 4, A.2), on a folder built here."""
import tempfile
import unittest
from pathlib import Path

from agent import tools

RECORDS = {
    "wandb/pre-a.json": '{\n  "name": "pre-a",\n  "job_id": 4101\n}\n',
    "slurm/job-4101.log": "JobName=pre-a\nState=COMPLETED\n",
    "issues/12.md": "# Restart\nPre-b diverged.\n",
    "notes.txt": "".join(f"line {number}\n" for number in range(1, 251)),
}


class Tools(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / "records"
        for name, text in RECORDS.items():
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).write_text(text, encoding="utf-8")

    def test_list_gives_one_level_with_line_counts_and_no_contents(self):
        self.assertEqual(tools.list_records(self.root),
                         {"folders": ["issues", "slurm", "wandb"], "records": {"notes.txt": 250}})
        self.assertEqual(tools.list_records(self.root, "wandb"),
                         {"folders": [], "records": {"wandb/pre-a.json": 4}})

    def test_search_takes_literal_text_in_any_case(self):
        self.assertEqual(tools.search_records(self.root, "PRE-A"), {"total": 2, "hits": [
            {"record": "slurm/job-4101.log", "line": 1, "text": "JobName=pre-a"},
            {"record": "wandb/pre-a.json", "line": 2, "text": '  "name": "pre-a",'}]})
        self.assertEqual(tools.search_records(self.root, "pre.a"), {"total": 0, "hits": []})
        self.assertEqual(tools.search_records(self.root, "pre-a", "wandb")["total"], 1)

    def test_search_with_no_hits_is_a_result_not_an_error(self):
        self.assertEqual(tools.search_records(self.root, "pre-z"), {"total": 0, "hits": []})

    def test_search_gives_up_to_100_hits_and_the_total(self):
        found = tools.search_records(self.root, "line ")
        self.assertEqual((found["total"], len(found["hits"])), (250, 100))

    def test_open_gives_numbered_lines_and_the_length(self):
        self.assertEqual(tools.open_record(self.root, "slurm/job-4101.log"),
                         {"length": 2, "lines": {1: "JobName=pre-a", 2: "State=COMPLETED"}})
        first = tools.open_record(self.root, "notes.txt")["lines"]
        self.assertEqual((len(first), first[1], first[200]), (200, "line 1", "line 200"))
        rest = tools.open_record(self.root, "notes.txt", 201)
        self.assertEqual((rest["length"], len(rest["lines"]), rest["lines"][250]), (250, 50, "line 250"))

    def test_a_record_or_folder_that_does_not_exist_is_refused(self):
        # DECISIONS.md row 55: refused like a path outside the records, and the claim goes on.
        refused = {"refused": [tools.REFUSALS["path"]]}
        self.assertEqual(tools.open_record(self.root, "slurm/job-4103.log"), refused)
        self.assertEqual(tools.list_records(self.root, "evals"), refused)
        self.assertEqual(tools.search_records(self.root, "pre-a", "evals"), refused)

    def test_a_name_that_starts_with_a_dot_is_not_a_record(self):
        # DECISIONS.md row 57: passed by, and refused like a record that does not exist.
        (self.root / ".DS_Store").write_bytes(bytes(range(256)))  # not text, like the file Finder writes
        (self.root / "wandb/.hidden").mkdir()
        (self.root / "wandb/.hidden/pre-a.txt").write_text("pre-a\n", encoding="utf-8")
        self.assertEqual(tools.list_records(self.root),
                         {"folders": ["issues", "slurm", "wandb"], "records": {"notes.txt": 250}})
        self.assertEqual(tools.list_records(self.root, "wandb"),
                         {"folders": [], "records": {"wandb/pre-a.json": 4}})
        self.assertEqual(tools.search_records(self.root, "pre-a")["total"], 2)
        self.assertEqual(tools.open_record(self.root, ".DS_Store"), {"refused": [tools.REFUSALS["path"]]})
        evidence = [{"record": "wandb/.hidden/pre-a.txt", "line": 1, "quote": "pre-a"}]
        self.assertEqual(tools.hand_in_finding(self.root, "confirmed", evidence, not_checked="x"),
                         {"refused": [f"evidence 1: {tools.REFUSALS['quote']}"]})


if __name__ == "__main__":
    unittest.main()
