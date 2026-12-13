# An audit agent for claims about a model release

Status on 2026-12-13: a plan, a build plan for milestone 1, a first draft of the agent's instructions, and 29 drafted claims for the real case whose answers no person has checked. Nothing is built or run yet.

## Who did what

### Decided by me

From DECISIONS.md, rows 1 to 14, 29, 30, 33 to 46, 48, 51 to 53 and 55:

- The deliverable: a read-only AI agent that audits claims about a model release, and the test that shows how well it works.
- What is in scope and what is parked.
- The audit agent gives the verdict. Code is its tool, its answer key or its baseline.
- The order: synthetic records first, real ones second, the experiment on logged fields last.
- The budgets for the plan, the instructions and the code.
- Three verdicts, a fixed list of reasons for "cannot tell", and a hand-in that refuses evidence that does not exist.
- The lock and its two tests.
- The six rules for changing the agent's instructions.
- Three repeats of every scored run.
- Public records only for the real test. It started from three cases; row 30 replaces them with one.
- The experiment on logged fields.
- I commit, as the only author.
- The working rules in AGENTS.md.
- The earlier plans are data, not design.
- Row 29: the dollar estimates are withdrawn from the plan until the project starts.
- Row 30: the real test is one case, the Apertus 1.0 report against the public W&B project it links, with 29 claims. No answer enters the key before I have checked it at its source.
- Row 33: the build of milestone 1 is planned in IMPLEMENTATION.md before any code is written, in at most 800 words.
- Rows 34 to 44: my answers to the eleven questions that file asked. The tests of the tools and of the loop read a small folder that each test builds. Tool descriptions and refusal texts get their own budget of 150 words. `agent/tools.py` may import `os` and `pathlib`; the lock test refuses imports that connect or run a program. `agent/loop.py` takes the client as an argument and imports `anthropic` only for a real run. The call uses `max_tokens` 16,000 and effort high. A world lives in `worlds/seed-N/`, its key in `keys/seed-N/`, and I commit `key.sha256`. `bench/score.py` gets a test. `make m1` only scores; a run is started by `python3 -m agent.loop`. The done-test says "passes".
- Rows 45 and 46: the model is `claude-opus-5-5`; I alone choose the held-back seed and hand-pick one planted error in it.
- Row 48: PLAN.md's budget rises to 2,150 words; nothing was cut.

### Checked by me

(empty)

### Written by the coding agent

The coding agent is Claude Code. It wrote every file listed here.

- ROOTS.md: the text I gave it, saved unchanged. The text itself is the posting's.
- AGENTS.md: my rules, copied from my brief, and a short section on git and private material. CLAUDE.md: one line that imports AGENTS.md.
- PLAN.md: the plan.
- IMPLEMENTATION.md: the build plan for milestone 1: the files to write, in order, each with its test and what it needs first.
- agent/INSTRUCTIONS.md: the first draft of the audit agent's instructions.
- DECISIONS.md: the decision log. Rows 15 to 28, 31, 32, 47, 49, 50, 54 and 56 are the coding agent's.
- DRIFT.md: the drift checks, with the sources they checked.
- real/apertus-1.0/claims.json: the 29 claims for the real case, quoted from the report. keys/apertus-1.0/draft.json: the coding agent's draft answers. It is not the key.
- check.py and Makefile: `make check`.
- .claude/settings.json and .gitignore.
- README.md: this file.

## How this repository is run

- ROOTS.md holds the project description from the posting, word for word. Only I edit it. Every task in PLAN.md quotes the words of ROOTS.md it serves, and `make check` verifies that each quote is in ROOTS.md. This keeps the plan tied to what the posting asks for.
- DRIFT.md holds the drift check. At the end of planning and at the start and end of each milestone the coding agent re-reads ROOTS.md and fills in a table: each part of the two core sentences, what serves it now, the command that shows it and what it printed, and what is missing. This catches a plan that slides away from the posting.
- DECISIONS.md is an append-only log: date, decision, reason, and whether the decision was mine or the coding agent's. This gives every choice an owner.
- .claude/settings.json stops the coding agent from running `git commit`, `git push`, `git config` and `gh`, from editing ROOTS.md, and from adding its name to commits. This keeps me the only author of the history. The rules stop the usual forms of these commands; the Claude Code documentation says they are not a security boundary.
- `make check` runs the word and line budgets and the tests that exist. The budgets: PLAN.md at most 2,150 words, at least half of them on the agent's workflow; IMPLEMENTATION.md at most 800 words; the instructions at most 400 words and seven numbered steps; the tool descriptions and refusal texts at most 150 words in total; a code file over 150 lines needs a line in DECISIONS.md.
