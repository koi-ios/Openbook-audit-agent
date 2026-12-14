# An audit agent for claims about a model release

The audit agent takes one claim about a model release, such as "Run pre-a used 32 nodes", and checks it against the release's records. It can only read. It has five tools: list, search and open records, calculate, and hand in a finding. A finding is confirmed, does not match or cannot tell, with the record lines it rests on.

It is tested first on synthetic records with planted errors, then on real ones. Its instructions are one page: `agent/INSTRUCTIONS.md`.

## Quick start

Use Python 3.10 or later (3.13 is tested). Nothing needs to be installed.

```bash
make check
```

This runs the tests and checks the word limits of the agent's instructions and tool texts. It needs no API key and calls no model.

## Run an audit

From the top of the repository, with a new seed `N` and a new run name `NAME`:

```bash
python3 bench/generate.py --seed N
shasum -a 256 keys/seed-N/key.json > keys/seed-N/key.sha256
pip install anthropic
python3 -m agent.loop worlds/seed-N NAME
python3 bench/score.py worlds/seed-N NAME
```

`generate.py` writes a synthetic world to `worlds/seed-N/` (records, a short report and twelve claims, with planted errors) and its answer key to `keys/seed-N/`. The same seed gives the same world. `shasum` records the key's hash before the first run. The scorer refuses a key that has changed.

`agent.loop` audits each claim and saves the transcripts in `runs/NAME/`. Only this step calls a model (`claude-opus-5-5`), so it costs money. It needs the `anthropic` package (2.20.0 is tested) and an API key in `ANTHROPIC_API_KEY`.

`score.py` compares the findings with the key and prints the score. Give it several run names to see the spread between runs.

## Status

On 14 December 2026:

- Synthetic records: the worlds, keys and saved runs of seeds 0 and 1 are in the repository. `make m1` scores the three runs of the twelve seed 1 claims. MEASURED, in each of the 3 runs: the agent caught 4 of 4 planted errors and accused none of the 4 claims that the records confirm. Two of the 12 claims failed in every run: it called one true claim false, where the run log contradicts the decision record, and on a vague claim it gave the key's verdict with another reason.
- Real records: the agent ran three times on 29 claims from the Apertus 1.0 technical report (`real/apertus-1.0/claims.json`), against a frozen copy of public W&B logs (`real/apertus-1.0/SOURCES.md`). The answer key is a draft and not verified, so the score shows agreement with it, not right answers: `runs/m2-score.txt`. The records and the three runs are not in the repository, so `make m2` works only where they are.

## Limits

- The agent cannot tell whether the records themselves are complete or true. It only checks claims against them.
- A world has twelve claims. That can show that the agent works, not how reliable it is.
