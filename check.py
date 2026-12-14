#!/usr/bin/env python3
"""`make check`: the word and line budgets, and the ROOTS.md quotes.

Usage: python3 check.py [folder]   (default: the folder this file is in)
Prints one PASS, FAIL or SKIP line per check and exits 1 if any check fails.
Words are counted as `wc -w` counts them: anything between spaces.
In a copy without ROOTS.md, PLAN.md and DECISIONS.md, such as a clone, the checks that need them are skipped.
"""
import ast
import hashlib
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parent
PLAN_WORDS, INSTRUCTION_WORDS, INSTRUCTION_STEPS, CODE_LINES = 2150, 400, 7, 150
BUILD_PLAN_WORDS, TOOL_TEXT_WORDS, TOOL_TEXTS = 800, 150, ("DESCRIPTIONS", "REFUSALS")
SKIP_FOLDERS = {".git", ".venv", "prior", "archive", "runs", "worlds", "keys", "real"}
failed = 0


def line(ok, text):
    """Print one result. ok is True, False, or None for a check that cannot run yet."""
    global failed
    print({True: "PASS  ", False: "FAIL  ", None: "SKIP  "}[ok] + text)
    failed += ok is False


def read(name):
    path = ROOT / name
    return path.read_text(encoding="utf-8") if path.is_file() else None


def squeeze(text):
    """One space between words, so a quote may wrap over lines."""
    return " ".join(text.split())


def check_roots(roots):
    digest = hashlib.sha256(roots.encode("utf-8")).hexdigest()
    print(f"      ROOTS.md sha256 {digest[:16]}, {len(roots.split())} words")
    git = ["git", "-C", str(ROOT)]
    tracked = subprocess.run(git + ["cat-file", "-e", "HEAD:ROOTS.md"], capture_output=True).returncode == 0
    if not tracked:
        return line(None, "ROOTS.md unchanged since the last commit (it is not committed yet)")
    same = subprocess.run(git + ["diff", "--quiet", "HEAD", "--", "ROOTS.md"]).returncode == 0
    line(same, "ROOTS.md unchanged since the last commit")


def core_sentences(roots):
    """The first two sentences of the Auditing paragraph of ROOTS.md."""
    text = squeeze(roots)
    start, end = text.find("We develop an AI agent"), text.find("subsequently on real ones.")
    return text[start:end + len("subsequently on real ones.")] if 0 <= start < end else None


def check_plan(plan, roots):
    total = len(plan.split())
    line(total <= PLAN_WORDS, f"PLAN.md words: {total} (limit {PLAN_WORDS})")
    section = re.search(r"^## A\..*?(?=^## B\.)", plan, flags=re.S | re.M)
    in_a = len(section.group(0).split()) if section else 0
    line(2 * in_a >= total, f"PLAN.md section A words: {in_a} (at least half of {total})")
    core = core_sentences(roots)
    opening = squeeze(plan.replace(">", " "))[: len(core or "") + 20]
    line(bool(core) and core in opening, "PLAN.md opens with the two core sentences of ROOTS.md")
    quotes = re.findall(r'\(ROOTS: "([^"]+)"\)', plan)
    missing = [q for q in quotes if squeeze(q) not in squeeze(roots)]
    line(bool(quotes) and not missing, f"PLAN.md quotes marked ROOTS: {len(quotes)}, not found in ROOTS.md: {len(missing)}")
    for quote in missing:
        print(f'      not in ROOTS.md: "{quote}"')


def check_instructions(text):
    total = len(text.split())
    steps = len(re.findall(r"^\d+\. ", text, flags=re.M))
    line(total <= INSTRUCTION_WORDS, f"agent/INSTRUCTIONS.md words: {total} (limit {INSTRUCTION_WORDS})")
    line(1 <= steps <= INSTRUCTION_STEPS, f"agent/INSTRUCTIONS.md numbered steps: {steps} (limit {INSTRUCTION_STEPS})")


def text_words(node):
    """Words in the strings under one piece of parsed code. A dictionary's keys are names, not text."""
    if isinstance(node, ast.Dict):
        return sum(text_words(value) for value in node.values)
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return len(node.value.split())
    return sum(text_words(child) for child in ast.iter_child_nodes(node))


def check_tool_texts(source):
    """What the model reads from agent/tools.py: the values of DESCRIPTIONS and REFUSALS."""
    assigned = {node.targets[0].id: node.value for node in ast.parse(source).body
                if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)}
    missing = [name for name in TOOL_TEXTS if name not in assigned]
    total = sum(text_words(assigned[name]) for name in TOOL_TEXTS if name in assigned)
    line(not missing and total <= TOOL_TEXT_WORDS,
         f"agent/tools.py tool descriptions and refusal texts: {total} words (limit {TOOL_TEXT_WORDS})")
    for name in missing:
        print(f"      not found in agent/tools.py: {name} = {{...}}")


def check_code_length():
    decisions = read("DECISIONS.md") or ""
    files = [p for p in ROOT.rglob("*") if p.is_file() and (p.suffix in {".py", ".sh"} or p.name == "Makefile")
             and not SKIP_FOLDERS & set(p.relative_to(ROOT).parts)
             and not any(part.startswith(".") for part in p.relative_to(ROOT).parts)]
    lengths = {str(p.relative_to(ROOT)): len(p.read_text(encoding="utf-8").splitlines()) for p in files}
    unexplained = [name for name, n in lengths.items() if n > CODE_LINES and name not in decisions]
    longest = max(lengths.items(), key=lambda item: item[1], default=("none", 0))
    line(not unexplained, f"code files: {len(lengths)}, longest {longest[0]} with {longest[1]} lines; "
         f"over {CODE_LINES} lines without a line in DECISIONS.md: {len(unexplained)}")
    for name in unexplained:
        print(f"      needs a line in DECISIONS.md: {name} ({lengths[name]} lines)")


roots, plan, instructions = read("ROOTS.md"), read("PLAN.md"), read("agent/INSTRUCTIONS.md")
planning = roots is not None or plan is not None or read("DECISIONS.md") is not None  # False in a clone
if planning:
    line(roots is not None, "ROOTS.md exists")
    if roots is not None:
        check_roots(roots)
    line(plan is not None, "PLAN.md exists")
    if plan is not None and roots is not None:
        check_plan(plan, roots)
else:
    line(None, "plan budgets, ROOTS.md quotes and code length: the planning files are not in this copy")
line(instructions is not None, "agent/INSTRUCTIONS.md exists")
if instructions is not None:
    check_instructions(instructions)
build_plan, tools = read("IMPLEMENTATION.md"), read("agent/tools.py")
if build_plan is not None:
    line(len(build_plan.split()) <= BUILD_PLAN_WORDS, f"IMPLEMENTATION.md words: {len(build_plan.split())} (limit {BUILD_PLAN_WORDS})")
elif planning:
    line(None, f"IMPLEMENTATION.md words (limit {BUILD_PLAN_WORDS}): the file does not exist")
if tools is None:
    line(None, f"agent/tools.py tool descriptions and refusal texts (limit {TOOL_TEXT_WORDS} words): agent/tools.py does not exist yet")
else:
    check_tool_texts(tools)
if planning:
    check_code_length()
sys.exit(1 if failed else 0)
