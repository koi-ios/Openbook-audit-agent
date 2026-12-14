"""bench/freeze.py, with made-up answers in place of the network, written to a temporary folder: the files it
writes, a run list, a summary, a config.yaml, the paths, SOURCES.md, and what it refuses. No test connects."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from bench import freeze

WHEN = "2026-12-14 11:00"
MAIN, ABLATION, HUB = "wandb/main-runs-v1/", "wandb/apertus2_baselines/9i4hktf1/", "hub/Apertus-8B-2509/branches.txt"
SUMMARY = {"lm loss": 2.5, "consumed-tokens": 4096, "_wandb": {"runtime": 60}, "note": "two\nlines"}


def run(run_id, name, summary):
    """One run as the API lists it; its summary is JSON in a string."""
    return {"name": run_id, "displayName": name, "state": "finished", "createdAt": "2025-03-01T19:07:02Z",
            "heartbeatAt": "2025-03-01T20:16:42Z", "historyLineCount": 2, "summaryMetrics": json.dumps(summary)}


LISTS = {  # the runs of each project, in the order the API lists them
    "main-runs-v1": [run("aaaaaaaa", "apertus3-8b-128-nodes-1", SUMMARY),
                     run("bbbbbbbb", "apertus3-8b-128-nodes-2", {}),
                     run("mm9f2fq6", "apertus3-70b-512-nodes-3", {"lm loss": 3.0}),
                     run("cccccccc", "apertus3-70b-512-nodes-4", {"lm loss": 3.1})],
    "main-runs-v1-cooldown": [run("dddddddd", "cooldown, linear", {"lm loss": 2.0})]}
CONFIG = b"wandb_version: 1\r\n\xff not text\n"  # kept as bytes, whatever they are
BRANCHES = json.dumps({"branches": [{"name": "main"}, {"name": "iter_0002"}], "tags": []}).encode()


class Freeze(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.case, self.asked = Path(folder.name), []
        self.said = freeze.freeze(self.ask, self.read, self.case, WHEN)
        self.records = self.case / "records"
        self.names = sorted(name[len("records/"):] for name in self.saved() if name != "SOURCES.md")

    def ask(self, query, variables):
        """Stands in for the W&B API: a run list, two runs to a page, or one run with its summary and its file."""
        self.asked.append(variables)
        if query == freeze.RUNS:
            found, start = LISTS[variables["p"]], int(variables["c"] or 0)
            page = {"endCursor": str(start + 2), "hasNextPage": start + 2 < len(found)}
            edges = [{"node": node} for node in found[start:start + 2]]
            return {"project": {"runs": {"pageInfo": page, "edges": edges}}}
        return {"project": {"run": {"summaryMetrics": json.dumps({"lm loss": 2.037, "_step": 48000}),
                                    "files": {"edges": [{"node": {"directUrl": "signed/" + variables["r"]}}]}}}}

    def read(self, address):
        """Stands in for the web: the Hub's branches, or a file whose bytes end with the address it was read at."""
        return BRANCHES if address == freeze.HUB else CONFIG + address.encode()

    def saved(self):
        """Every file under the case folder, by its path: its bytes."""
        return {path.relative_to(self.case).as_posix(): path.read_bytes()
                for path in self.case.rglob("*") if path.is_file()}

    def text(self, name):
        return (self.records / name).read_text(encoding="utf-8")

    def test_the_files_written(self):
        # No summary for the 8B run whose summary is empty, and none for the 70B run that is not named.
        expected = [MAIN + "runs.csv", MAIN + "aaaaaaaa/summary.json", MAIN + "mm9f2fq6/summary.json", HUB,
                    "wandb/main-runs-v1-cooldown/runs.csv", ABLATION + "config.yaml", ABLATION + "summary.json"]
        expected += [f"{MAIN}{run_id}/config.yaml" for run_id in "gysy6vhy sw53h9jx jislms58 s13dqzs0 9xla5jlr".split()]
        self.assertEqual(self.names, sorted(expected))
        self.assertEqual(self.text(HUB), "iter_0002\nmain\n")
        size = sum(len(content) for name, content in self.saved().items() if name != "SOURCES.md")
        self.assertEqual(self.said,
                         f"12 files, {size} bytes, in {self.records}; their sources in {self.case / 'SOURCES.md'}")

    def test_a_run_list_has_one_line_per_run_in_the_order_of_the_api_across_pages(self):
        lines = self.text(MAIN + "runs.csv").splitlines()
        self.assertEqual(lines[0], "created,last_update,id,name,state,history_lines")
        self.assertEqual(lines[1],
                         "2025-03-01T19:07:02Z,2025-03-01T20:16:42Z,aaaaaaaa,apertus3-8b-128-nodes-1,finished,2")
        self.assertEqual([line.split(",")[2] for line in lines[1:]], ["aaaaaaaa", "bbbbbbbb", "mm9f2fq6", "cccccccc"])
        self.assertEqual([asked["c"] for asked in self.asked[:3]], [None, "2", None])  # two pages, then the next list
        self.assertEqual(self.text("wandb/main-runs-v1-cooldown/runs.csv").splitlines()[1:],  # a comma in a name
                         ['2025-03-01T19:07:02Z,2025-03-01T20:16:42Z,dddddddd,"cooldown, linear",finished,2'])

    def test_a_summary_has_one_key_to_a_line_and_reads_back_equal(self):
        text = self.text(MAIN + "aaaaaaaa/summary.json")
        self.assertEqual(text.splitlines(), ["{", '  "_wandb": {"runtime": 60},', '  "consumed-tokens": 4096,',
                                             '  "lm loss": 2.5,', '  "note": "two\\nlines"', "}"])
        self.assertEqual(json.loads(text), SUMMARY)
        self.assertEqual(json.loads(self.text(ABLATION + "summary.json")), {"lm loss": 2.037, "_step": 48000})

    def test_a_config_yaml_is_kept_byte_for_byte(self):
        self.assertEqual(self.saved()["records/" + MAIN + "gysy6vhy/config.yaml"], CONFIG + b"signed/gysy6vhy")
        self.assertEqual(self.saved()["records/" + ABLATION + "config.yaml"], CONFIG + b"signed/9i4hktf1")

    def test_no_path_holds_a_wandb_user_name(self):
        users = {project[0] for project in (freeze.MAIN, freeze.COOLDOWN, freeze.ABLATION)}
        self.assertEqual([name for name in self.names if any(user in name for user in users)], [])

    def test_sources_md_gives_each_file_its_source_the_time_and_its_sha256(self):
        sources = self.saved()["SOURCES.md"].decode("utf-8")
        rows = [line for line in sources.splitlines() if line.startswith("| `")]
        sha256 = {name: hashlib.sha256((self.records / name).read_bytes()).hexdigest() for name in self.names}
        self.assertEqual(rows[0], f"| `{HUB}` | {freeze.HUB}, the branch names | {WHEN} | {sha256[HUB]} |")
        self.assertEqual(len(rows), len(self.names))
        for name, row in zip(self.names, rows):
            self.assertTrue(row.startswith(f"| `{name}` | https://"), row)
            self.assertTrue(row.endswith(f" | {WHEN} | {sha256[name]} |"), row)
        page = "https://wandb.ai/{}/{}/runs/gysy6vhy".format(*freeze.MAIN)
        self.assertIn(f"| `{MAIN}gysy6vhy/config.yaml` | {page}, the file config.yaml | {WHEN} |", sources)
        self.assertNotIn("signed/", sources)  # the address a file is read at is short-lived: the source is the run

    def test_a_second_run_is_refused_asks_nothing_and_writes_nothing(self):
        before, asked = self.saved(), len(self.asked)
        with self.assertRaises(SystemExit) as refused:
            freeze.freeze(self.ask, self.read, self.case, "later")
        self.assertEqual(refused.exception.code, f"Refused: {self.records} exists. Nothing written.")
        self.assertEqual((self.saved(), len(self.asked)), (before, asked))

    def test_nothing_is_written_if_the_last_reading_fails(self):
        def read(address):
            if address == freeze.HUB:  # read last, after every list, summary and config.yaml
                raise OSError("no answer")
            return CONFIG

        with tempfile.TemporaryDirectory() as empty:
            with self.assertRaises(OSError):
                freeze.freeze(self.ask, read, empty, WHEN)
            self.assertEqual(list(Path(empty).iterdir()), [])

    def test_an_answer_of_the_api_that_reports_errors_is_refused(self):
        self.assertEqual(freeze.answer(b'{"data": {"project": {"runCount": 26}}}'), {"project": {"runCount": 26}})
        with self.assertRaises(SystemExit) as refused:
            freeze.answer(b'{"errors": [{"message": "timeout"}], "data": {"project": null}}')
        self.assertEqual(refused.exception.code,
                         "Refused: the W&B API answered with errors: [{'message': 'timeout'}]. Nothing written.")


if __name__ == "__main__":
    unittest.main()
