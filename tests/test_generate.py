"""bench/generate.py (PLAN.md C), on seed 0 written to a temporary folder: each change is keyed to one claim and
touches no field another claim needs; one seed gives the same bytes twice; claims.json holds ids and texts only
(DECISIONS.md rows 54 c and 58)."""
import json
import tempfile
import unittest
from pathlib import Path

from bench import generate


def files(root):
    """Every file under root, by its path from root."""
    return {path.relative_to(root).as_posix(): path for path in sorted(Path(root).rglob("*")) if path.is_file()}


def fields(path):
    """A written record's fields: its JSON, or one Name=value (job log) or name: value (issue) per line."""
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".json":
        return json.loads(text)
    separator = "=" if path.suffix == ".log" else ": "
    return dict(line.split(separator, 1) for line in text.splitlines())


class Generate(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        generate.generate(0, self.root)
        self.world = self.root / "worlds" / "seed-0"
        self.key = json.loads((self.root / "keys" / "seed-0" / "key.json").read_text(encoding="utf-8"))
        self.claims = json.loads((self.world / "claims.json").read_text(encoding="utf-8"))

    def test_each_change_is_keyed_to_one_claim_and_touches_no_field_another_claim_needs(self):
        consistent, claims = generate.world(0)
        written = {name: fields(path) for name, path in files(self.world / "records").items()}
        # Every difference from the consistent world, by record and field; field None for a whole record.
        differences = {}
        for name in consistent.keys() | written.keys():
            if name not in consistent or name not in written:
                differences[name, None] = (consistent.get(name), written.get(name))
                continue
            for field in consistent[name].keys() | written[name].keys():
                if consistent[name].get(field) != written[name].get(field):
                    differences[name, field] = (consistent[name].get(field), written[name].get(field))
        in_records = [(entry, change) for entry in self.key for change in entry["changes"]
                      if change["where"] != "claim"]
        # (a) Each difference is one change in the key, with what it replaced; so is each changed claim text.
        self.assertCountEqual([(change["where"], change["field"]) for _, change in in_records], differences)
        for _, change in in_records:
            self.assertEqual(differences[change["where"], change["field"]], (change["before"], change["after"]))
        for entry, original, text in zip(self.key, claims, [claim["text"] for claim in self.claims]):
            in_claim = [(change["before"], change["after"]) for change in entry["changes"]
                        if change["where"] == "claim"]
            self.assertEqual(in_claim, [(original["text"], text)] if text != original["text"] else [])
        # (b) No other claim needs a field a change touches; a removed record touches all its fields.
        for owner, change in in_records:
            touched = consistent[change["where"]] if change["field"] is None else [change["field"]]
            for entry in self.key:
                if entry["id"] != owner["id"]:
                    needed = entry["needs"].get(change["where"], [])
                    self.assertFalse(set(touched) & set(needed), (entry["kind"], change["where"]))
        # (c) Every needed field is in the written records, unless the claim's own change removed the record.
        for entry in self.key:
            removed = [change["where"] for change in entry["changes"]
                       if change["where"] != "claim" and change["field"] is None]
            for name, needed in entry["needs"].items():
                if name not in removed:
                    self.assertLessEqual(set(needed), written[name].keys(), (entry["kind"], name))

    def test_same_seed_gives_same_bytes_and_claims_hold_id_and_text_only(self):
        with tempfile.TemporaryDirectory() as again:
            generate.generate(0, again)
            first, second = files(self.root), files(again)
            self.assertEqual(first.keys(), second.keys())
            for name in first:
                if not name.endswith("report.md"):  # no test reads the report (DRIFT.md, check 3)
                    self.assertEqual(first[name].read_bytes(), second[name].read_bytes(), name)
        self.assertEqual([sorted(claim) for claim in self.claims], [["id", "text"]] * 12)
        self.assertEqual([claim["id"] for claim in self.claims], list(range(1, 13)))


if __name__ == "__main__":
    unittest.main()
