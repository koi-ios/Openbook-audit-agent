"""The loop, on a scripted stand-in and a small world built here."""
import hashlib
import itertools
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from agent import loop, tools

CLAIM, VAGUE = "Run pre-a used 32 nodes.", "After the restart, training was stable."
RECORDS = {"wandb/pre-a.json": '{\n  "name": "pre-a",\n  "nodes": 32\n}\n', "slurm/job-4101.log": "JobName=pre-a\n"}
THINKING = {"type": "thinking", "thinking": "The claim names pre-a and a node count.", "signature": "EqQBCkYIBxgC"}
HAND_IN = {"verdict": "confirmed", "evidence": [{"record": "wandb/pre-a.json", "line": 3, "quote": '"nodes": 32'}],
           "not_checked": "the job log"}
SETTINGS = {"model": "claude-opus-5-5", "max_tokens": 16000, "output_config": {"effort": "high"},
            "thinking": {"type": "adaptive", "display": "summarized"}, "cache_control": {"type": "ephemeral"},
            "tool_choice": {"type": "auto", "disable_parallel_tool_use": True}, "tools": tools.DEFINITIONS}
USAGE = {"input_tokens": 100, "cache_creation_input_tokens": 300, "cache_read_input_tokens": 600, "output_tokens": 50}
FIVE = ["list_records", "search_records", "open_record", "calculate", "hand_in_finding"]
IDS = itertools.count(1)


def call(name, **arguments):
    """A tool_use block as the API sends it."""
    return {"type": "tool_use", "id": f"toolu_{next(IDS)}", "name": name, "input": arguments}


def reply(*content, stop_reason="tool_use"):
    """A reply shaped like the SDK's: its content blocks as returned, and to_dict() for a plain copy of it all."""
    data = {"id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
            "content": list(content), "stop_reason": stop_reason, "stop_sequence": None, "usage": USAGE}
    return SimpleNamespace(content=data["content"], to_dict=lambda: json.loads(json.dumps(data)))


class StandIn:
    """The scripted stand-in for the client: gives the replies in order, raises one that is an exception,
    and keeps each request with its messages as they were when sent."""
    def __init__(self, *replies):
        self.replies, self.requests = list(replies), []
        self.messages = SimpleNamespace(create=self.create)

    def create(self, **request):
        self.requests.append({**request, "messages": list(request["messages"])})
        answer = self.replies.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


class Loop(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.world, self.folder = Path(folder.name) / "seed-0", Path(folder.name) / "runs" / "m1-1"
        self.records, self.claims = self.world / "records", self.world / "claims.json"
        for name, text in RECORDS.items():
            (self.records / name).parent.mkdir(parents=True, exist_ok=True)
            (self.records / name).write_text(text, encoding="utf-8")
        self.claims.write_text(json.dumps([{"id": 1, "text": CLAIM}, {"id": 2, "text": VAGUE}]))

    def audit(self, *replies):
        client = StandIn(*replies)
        return client, list(loop.audit(client, "The instructions.", self.records, CLAIM))

    def test_the_first_message_holds_the_claim_verbatim(self):
        client, _ = self.audit(reply(THINKING, call("hand_in_finding", **HAND_IN)))
        self.assertEqual(client.requests[0]["messages"], [{"role": "user", "content": CLAIM}])

    def test_each_reply_goes_back_exactly_as_received_thinking_included(self):
        first = reply(THINKING, call("list_records", folder="wandb"))
        client, lines = self.audit(first, reply(THINKING, call("hand_in_finding", **HAND_IN)))
        claim, turn, result = client.requests[1]["messages"]
        self.assertEqual((claim, turn["role"]), ({"role": "user", "content": CLAIM}, "assistant"))
        self.assertIs(turn["content"], first.content)  # the blocks the client returned, not a copy
        self.assertEqual(result["content"], [{"type": "tool_result", "tool_use_id": first.content[1]["id"],
                                              "content": json.dumps(tools.list_records(self.records, "wandb"))}])
        self.assertEqual(lines[1], first.to_dict())  # the transcript keeps the reply as received

    def test_one_that_never_hands_in_ends_as_out_of_steps(self):
        client, lines = self.audit(*[reply(THINKING, call("list_records")) for _ in range(20)])
        self.assertEqual((loop.MAX_STEPS, len(client.requests)), (20, 20))
        self.assertEqual(lines[-1]["finding"]["cannot_tell_reason"], "out_of_steps")

    def test_the_loop_ends_a_claim_as_other_with_the_cause(self):
        (self.records / "run.bin").write_bytes(bytes(range(256)))  # not text: open_record raises
        causes = {  # _lines is in agent/tools.py but is not one of the five tools: the loop runs only those
            "no tool call: stop_reason end_turn": reply({"type": "text", "text": "Done."}, stop_reason="end_turn"),
            "no tool call: stop_reason refusal": reply(stop_reason="refusal"),
            "API error: ConnectionError: no network": ConnectionError("no network"),
            "tool error in open_record: UnicodeDecodeError": reply(THINKING, call("open_record", record="run.bin")),
            "tool error in _lines: KeyError": reply(THINKING, call("_lines", record="wandb/pre-a.json")),
        }
        for cause, answer in causes.items():
            with self.subTest(cause=cause):
                finding = self.audit(answer)[1][-1]["finding"]
                self.assertEqual((finding["verdict"], finding["cannot_tell_reason"]), ("cannot_tell", "other"))
                self.assertTrue(finding["cause"].startswith(cause), finding["cause"])

    def test_a_run_saves_each_transcript_and_run_json(self):
        fake = {**HAND_IN, "evidence": [{"record": "wandb/pre-a.json", "line": 3, "quote": '"nodes": 16'}]}
        vague = {"verdict": "cannot_tell", "evidence": [], "not_checked": "every record",
                 "cannot_tell_reason": "claim_too_vague", "would_settle": "none"}
        calls = [("search_records", {"text": "pre-a"}), ("hand_in_finding", fake), ("hand_in_finding", HAND_IN),
                 ("hand_in_finding", vague)]
        replies = [reply(THINKING, call(name, **arguments)) for name, arguments in calls]
        client = StandIn(*replies)
        loop.run(client, self.world, self.folder)
        first, second = ([json.loads(line) for line in (self.folder / f"{n}.jsonl").read_text().splitlines()]
                         for n in (1, 2))
        self.assertEqual([line.get("role", "finding") for line in first],
                         ["user"] + ["assistant", "user"] * 3 + ["finding"])  # three tool calls, then the finding
        self.assertEqual(first[1], replies[0].to_dict())
        refused = {"refused": [f"evidence 1: {tools.REFUSALS['quote']}"]}  # a refused hand-in: the claim goes on
        self.assertEqual(json.loads(first[4]["content"][0]["content"]), refused)
        self.assertEqual(first[-1], {"finding": {"claim": CLAIM, **HAND_IN}})
        self.assertEqual(client.requests[3]["messages"], [{"role": "user", "content": VAGUE}])
        self.assertEqual(second[-1], {"finding": {"claim": VAGUE, **vague}})
        hashed = {"instructions": loop.INSTRUCTIONS, "tools": Path(tools.__file__), "claims": self.claims}
        sha256 = {key: hashlib.sha256(path.read_bytes()).hexdigest() for key, path in hashed.items()}
        self.assertEqual(json.loads((self.folder / "run.json").read_text()), {
            "settings": SETTINGS, "sha256": {**sha256, "records": loop.records_sha256(self.records)},
            "model_served": ["claude-opus-5-5"], "tokens": {kind: 4 * count for kind, count in USAGE.items()}})
        sent = client.requests[0]  # as run.json says: these settings, the five tools each strict, the instructions
        self.assertEqual({key: sent[key] for key in SETTINGS}, SETTINGS)
        self.assertEqual([(tool["name"], tool["strict"]) for tool in sent["tools"]], [(name, True) for name in FIVE])
        self.assertEqual(sent["system"], loop.INSTRUCTIONS.read_text(encoding="utf-8"))

    def test_a_run_is_never_overwritten(self):
        self.folder.mkdir(parents=True)
        (self.folder / "run.json").write_text("{}\n", encoding="utf-8")
        client = StandIn()
        with self.assertRaises(FileExistsError):
            loop.run(client, self.world, self.folder)
        self.assertEqual(client.requests, [])
        self.assertEqual([(path.name, path.read_text()) for path in self.folder.iterdir()], [("run.json", "{}\n")])

    def test_the_records_hash_leaves_out_a_name_that_starts_with_a_dot(self):
        before = loop.records_sha256(self.records)
        (self.records / ".DS_Store").write_bytes(bytes(range(256)))
        (self.records / "wandb/.hidden").mkdir()
        (self.records / "wandb/.hidden/notes.txt").write_text("pre-a\n", encoding="utf-8")
        self.assertEqual(loop.records_sha256(self.records), before)
        (self.records / "slurm/job-4101.log").write_text("JobName=pre-b\n", encoding="utf-8")
        self.assertNotEqual(loop.records_sha256(self.records), before)


if __name__ == "__main__":
    unittest.main()
