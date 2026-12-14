"""Writes the claims of the Apertus 1.0 case in the form the audit agent's loop reads: python3 bench/claims.py.

Reads real/apertus-1.0/report_claims.json, which holds each claim with the report's quote, its place and one
statement that names the part to audit. Writes real/apertus-1.0/claims.json: id and text only, as in a synthetic
world. The text is the statement. A claim that points to a list gets the items of the list after the statement.
"""
import json
from pathlib import Path

CASE = Path(__file__).resolve().parent.parent / "real" / "apertus-1.0"


def text(claim):
    """The text the audit agent gets for one claim."""
    if "list" not in claim:
        return claim["statement"]
    return claim["statement"].rstrip(".") + ": " + "; ".join(claim["list"]) + "."


def claims(source):
    """The claims of report_claims.json as the loop reads them, as the text of claims.json."""
    return json.dumps([{"id": claim["id"], "text": text(claim)} for claim in source["claims"]],
                      indent=2, ensure_ascii=False) + "\n"


def main():
    source = json.loads((CASE / "report_claims.json").read_text(encoding="utf-8"))
    (CASE / "claims.json").write_text(claims(source), encoding="utf-8")
    print(f"{len(source['claims'])} claims in {CASE / 'claims.json'}")


if __name__ == "__main__":
    main()
