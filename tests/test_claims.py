"""bench/claims.py: the text of a claim, and that real/apertus-1.0/claims.json is what it gives."""
import json
import unittest

from bench import claims

SOURCE = json.loads((claims.CASE / "report_claims.json").read_text(encoding="utf-8"))


class Claims(unittest.TestCase):
    def test_the_text_is_the_statement(self):
        claim = {"id": 1, "quote": "Weight Decay | 0.1", "statement": "The model was trained with weight decay 0.1."}
        self.assertEqual(claims.text(claim), "The model was trained with weight decay 0.1.")

    def test_a_claim_that_points_to_a_list_carries_its_items(self):
        claim = {"id": 2, "statement": "The experiments were the two in the list.", "list": ["Regular", "30 % DCLM"]}
        self.assertEqual(claims.text(claim), "The experiments were the two in the list: Regular; 30 % DCLM.")

    def test_claims_json_is_what_the_script_gives_with_id_and_text_only(self):
        written = (claims.CASE / "claims.json").read_text(encoding="utf-8")
        self.assertEqual(written, claims.claims(SOURCE))
        loaded = json.loads(written)
        self.assertEqual([sorted(claim) for claim in loaded], [["id", "text"]] * 29)
        self.assertEqual([claim["id"] for claim in loaded], list(range(1, 30)))
        self.assertEqual(sum("list" in claim for claim in SOURCE["claims"]), 1)


if __name__ == "__main__":
    unittest.main()
