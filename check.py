#!/usr/bin/env python3
"""`make check`: the budgets of the audit agent's instructions and tool texts.

Usage: python3 check.py [folder]   (default: the folder this file is in)
Prints one PASS, FAIL or SKIP line per check and exits 1 if any check fails.
Words are counted as `wc -w` counts them: anything between spaces.
"""
import ast
import pathlib
import re
import sys

ROOT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parent
INSTRUCTION_WORDS, INSTRUCTION_STEPS = 400, 7
TOOL_TEXT_WORDS, TOOL_TEXTS = 150, ("DESCRIPTIONS", "REFUSALS")
failed = 0


def line(ok, text):
    """Print one result. ok is True, False, or None for a check that cannot run yet."""
    global failed
    print({True: "PASS  ", False: "FAIL  ", None: "SKIP  "}[ok] + text)
    failed += ok is False


def read(name):
    path = ROOT / name
    return path.read_text(encoding="utf-8") if path.is_file() else None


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


instructions, tools = read("agent/INSTRUCTIONS.md"), read("agent/tools.py")
line(instructions is not None, "agent/INSTRUCTIONS.md exists")
if instructions is not None:
    check_instructions(instructions)
if tools is None:
    line(None, f"agent/tools.py tool descriptions and refusal texts (limit {TOOL_TEXT_WORDS} words): agent/tools.py does not exist yet")
else:
    check_tool_texts(tools)
sys.exit(1 if failed else 0)
