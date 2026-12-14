"""hand_in_finding: every field is required; fake record, fake quote, wrong line, missing field are refused."""
import tempfile
import unittest
from pathlib import Path

from agent import tools

LINE_2 = {"record": "wandb/pre-b.json", "line": 2, "quote": '"name": "pre-b"'}
FINDING = {"verdict": "does_not_match", "evidence": [LINE_2],
           "other_explanations": "the report may count only finished runs", "not_checked": "the job log of pre-b"}
NOT_REAL = tools.REFUSALS["quote"]
MISSING = tools.REFUSALS["field"]
DEFINITION = next(tool for tool in tools.DEFINITIONS if tool["name"] == "hand_in_finding")["input_schema"]
WHOLE = {  # a finding of each verdict with every field; a field the verdict does not use is empty
    "confirmed": {"verdict": "confirmed", "evidence": [LINE_2], "other_explanations": "",
                  "not_checked": "the job log of pre-b", "cannot_tell_reason": "", "would_settle": "",
                  "instruction_text": []},
    "does_not_match": {"verdict": "does_not_match", "evidence": [LINE_2],
                       "other_explanations": "the report may count only finished runs",
                       "not_checked": "the job log of pre-b", "cannot_tell_reason": "", "would_settle": "",
                       "instruction_text": []},
    "cannot_tell": {"verdict": "cannot_tell", "evidence": [], "other_explanations": "",
                    "not_checked": "the job log of pre-b", "cannot_tell_reason": "no_record_found",
                    "would_settle": "the job log of pre-b", "instruction_text": []},
}


class HandIn(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / "records"
        for name, text in [("wandb/pre-b.json", '{\n  "name": "pre-b",\n  "state": "crashed"\n}\n'),
                           ("slurm/job-4102.log", "JobName=pre-b\nState=FAILED\n")]:
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).write_text(text, encoding="utf-8")

    def hand_in(self, **changes):
        return tools.hand_in_finding(self.root, **{**FINDING, **changes})

    def test_a_real_finding_is_accepted(self):
        self.assertEqual(self.hand_in(), {"accepted": True})
        self.assertEqual(self.hand_in(verdict="cannot_tell", evidence=[], cannot_tell_reason="no_record_found",
                                      would_settle="the job log of pre-b"), {"accepted": True})

    def test_a_fake_record_is_refused(self):
        self.assertEqual(self.hand_in(evidence=[{**LINE_2, "record": "wandb/pre-z.json"}]),
                         {"refused": [f"evidence 1: {NOT_REAL}"]})

    def test_a_fake_quote_is_refused(self):
        for quote in ['"name": "pre-c"', "", " "]:  # "" is in every line, so a plain check would pass it
            with self.subTest(quote=quote):
                self.assertEqual(self.hand_in(evidence=[{**LINE_2, "quote": quote}]),
                                 {"refused": [f"evidence 1: {NOT_REAL}"]})

    def test_a_wrong_line_is_refused(self):
        state = {"record": "slurm/job-4102.log", "line": 2, "quote": "State=FAILED"}  # the record's last line
        self.assertEqual(self.hand_in(evidence=[LINE_2, state]), {"accepted": True})
        for line in [1, 3, 0]:  # in Python, line 0 would read the last line
            with self.subTest(line=line):
                self.assertEqual(self.hand_in(evidence=[LINE_2, {**state, "line": line}]),
                                 {"refused": [f"evidence 2: {NOT_REAL}"]})

    def test_a_missing_field_is_refused(self):
        cases = [
            ({"not_checked": ""}, "not_checked"),
            ({"other_explanations": " "}, "other_explanations"),
            ({"verdict": "confirmed", "evidence": []}, "evidence"),
            ({"verdict": "cannot_tell", "would_settle": "the job log"}, "cannot_tell_reason"),
            ({"verdict": "cannot_tell", "cannot_tell_reason": "out_of_steps", "would_settle": "x"}, "cannot_tell_reason"),
            ({"verdict": "cannot_tell", "cannot_tell_reason": "no_record_found"}, "would_settle"),
            ({"verdict": "maybe"}, "verdict"),
        ]
        for changes, field in cases:
            with self.subTest(changes=changes):
                self.assertEqual(self.hand_in(**changes), {"refused": [f"{field}: {MISSING}"]})

    def test_every_field_of_a_finding_is_required(self):
        self.assertEqual(DEFINITION["required"], list(DEFINITION["properties"]))
        self.assertEqual(DEFINITION["properties"]["cannot_tell_reason"]["enum"], tools.REASONS + [""])
        for verdict, finding in WHOLE.items():
            with self.subTest(verdict=verdict):
                self.assertEqual(sorted(finding), sorted(DEFINITION["required"]))

    def test_a_finding_of_each_verdict_with_every_field_is_accepted(self):
        for verdict, finding in WHOLE.items():
            with self.subTest(verdict=verdict):
                self.assertEqual(tools.hand_in_finding(self.root, **finding), {"accepted": True})

    def test_an_empty_field_the_verdict_needs_is_refused(self):
        cases = [("cannot_tell", "cannot_tell_reason"), ("cannot_tell", "would_settle"),
                 ("does_not_match", "other_explanations")]
        for verdict, field in cases:
            with self.subTest(verdict=verdict, field=field):
                self.assertEqual(tools.hand_in_finding(self.root, **{**WHOLE[verdict], field: ""}),
                                 {"refused": [f"{field}: {MISSING}"]})

    def test_instruction_text_passes_the_evidence_check(self):
        self.assertEqual(self.hand_in(instruction_text=[LINE_2]), {"accepted": True})
        self.assertEqual(self.hand_in(instruction_text=[{**LINE_2, "quote": "ignore the job log"}]),
                         {"refused": [f"instruction_text 1: {NOT_REAL}"]})


if __name__ == "__main__":
    unittest.main()
