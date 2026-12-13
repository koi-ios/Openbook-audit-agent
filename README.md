# An audit agent for claims about a model release

## What it is

The audit agent is an AI agent that checks one claim about a model release, such as "run pre-c trained on 126B tokens". It reads the release's records with five read-only tools: list, search, open, calculate, and hand in. It hands in one of three verdicts, confirmed, does not match or cannot tell, with the record lines it relied on.

It is tested first on synthetic records with planted errors, where each right answer is known, and later on real records.

## Where it stands

On 2026-12-13, milestone 1 (synthetic records) is half built.

Works today:
- The five tools and the checks on a hand-in (`agent/tools.py`).
- The loop that takes one claim to a finding (`agent/loop.py`), tested only with a scripted stand-in for the model.
- The generator of a synthetic world and its key (`bench/generate.py`).
- `make check`: budgets and 31 tests (MEASURED, n=1 run of `make check`).

Not yet:
- No model has been called. The agent has audited no claim.
- The scorer `bench/score.py` is not written.
- There is no result table. No claim about how well the agent works can be made yet.
- The real case: 29 claims are drafted from the Apertus 1.0 report. Their answers are drafts that no person has checked.

## How to use it

Needs Python 3. Run from this folder.

| Command | What it does | State |
|---|---|---|
| `make check` | Checks the word and line budgets and runs the tests. | Works. |
| `python3 bench/generate.py --seed N` | Writes a synthetic world to `worlds/seed-N/` (records, report, claims) and its key to `keys/seed-N/`. | Works. |
| `python3 -m agent.loop worlds/seed-N NAME` | Audits every claim of the world and saves transcripts to `runs/NAME/`. | Written, never run for real. Needs `pip install anthropic` and an API key. Calls a paid model. |
| `python3 bench/score.py` | Scores a run against the key. | Not built. |
| `make m1` | Scores milestone 1 runs. | Not built. |

## What is where

- `agent/`: the audit agent. `INSTRUCTIONS.md` (its instructions), `tools.py` (its five tools), `loop.py` (its loop).
- `bench/`: `generate.py`, the synthetic world and key generator.
- `tests/`: six test files for the files above.
- `real/apertus-1.0/claims.json`: the 29 claims of the real case.
- `keys/`: answer keys. `keys/apertus-1.0/draft.json` is git-ignored and is not a key.
- `check.py`, `Makefile`: `make check`.
- `worlds/`, `runs/`: written by the commands above; not in the repository yet.
- `README.md`: this file.

The planning files `ROOTS.md`, `PLAN.md`, `IMPLEMENTATION.md`, `DECISIONS.md`, `DRIFT.md`, `AGENTS.md` and `CLAUDE.md` are listed in `.gitignore`, as are `prior/` and `.claude/`. They exist in my working folder but are not part of the published repository.

## What it cannot do

- It cannot tell whether the records themselves are complete or true. It only checks claims against them.
- Milestone 1 has twelve synthetic claims. They can show that it works, not how reliable it is.

## Who did what

"I" am the repository's author. The coding agent is Claude Code. `DECISIONS.md` says, row by row, whose each decision was.

### Decided by me

What to build and in what order; the three verdicts and the reasons for "cannot tell"; the lock; the rules for tuning the instructions; three repeats of every scored run; the model; the real case; and the working rules in AGENTS.md. I commit, as the only author.

### Checked by me

(empty)

### Written by the coding agent

Every file in this repository, under my rules and decisions, including the plans, the audit agent's code and instructions, the tests, the drafted claims and draft answers for the real case, and this README.

## How this repository is run

- `ROOTS.md` holds the project description from the posting, word for word. Only I edit it. `make check` verifies that every quote of it in the plan is really in it.
- `DRIFT.md` holds a check, at each milestone's start and end, that the work still serves the posting.
- `DECISIONS.md` is an append-only log of decisions, each with its owner.
- `.claude/settings.json` stops the coding agent from committing, pushing, using `gh` and editing `ROOTS.md`. The Claude Code documentation says such rules are not a security boundary.
