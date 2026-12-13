"""The audit agent's five tools (PLAN.md A.2), the checks on a finding (A.4) and the lock (A.10).

Every tool that reads takes `root`, the records folder, as its first argument: the loop fills it in
and the model never sees it. No tool writes. A path is followed through links and refused unless it
leads to a record or folder inside `root`; a name that starts with a dot is not a record (DECISIONS.md
row 57), and calculate refuses what gives no number (row 55). A tool returns data, or {"refused": [texts]}.
Every text the model reads is a value of DESCRIPTIONS or REFUSALS, whose words `make check` counts (A.8).
DEFINITIONS is what the loop sends the model: the five tools, each with `strict: true` (A.9).
"""
import ast
import operator
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

DESCRIPTIONS = {
    "list_records": 'Lists the folders and records one level down in folder ("" is the top), '
                    "with the number of lines of each record.",
    "search_records": "Finds every line that contains text, ignoring case, in the records under folder. "
                      "Literal text, no patterns. Gives up to 100 hits and the total.",
    "open_record": "Shows up to 200 numbered lines of record, from first_line on, and the record's length in lines.",
    "calculate": "Calculates with numbers as written: + - * / and brackets, abs, min, max, "
                 "and round(number, digits), which rounds halves up.",
    "hand_in_finding": "Hands in the finding. Each evidence and instruction_text item gives a record, "
                       "a line number and text quoted exactly from that line.",
}
REFUSALS = {
    "path": "No such record or folder in the records.",
    "calculate": "Not a calculation this tool can do.",
    "field": "Missing, or not an allowed value.",
    "quote": "No such record, line, or exact quote on that line.",
}
VERDICTS = ["confirmed", "does_not_match", "cannot_tell"]
REASONS = ["no_record_found", "record_lacks_field", "records_disagree", "claim_too_vague"]  # the agent's (A.5)

TEXT, INTEGER = {"type": "string"}, {"type": "integer"}
QUOTE = {"type": "object", "properties": {"record": TEXT, "line": INTEGER, "quote": TEXT},
         "required": ["record", "line", "quote"], "additionalProperties": False}
FINDING = {"verdict": {"type": "string", "enum": VERDICTS}, "evidence": {"type": "array", "items": QUOTE},
           "other_explanations": TEXT, "not_checked": TEXT,
           "cannot_tell_reason": {"type": "string", "enum": REASONS}, "would_settle": TEXT,
           "instruction_text": {"type": "array", "items": QUOTE}}
DEFINITIONS = [
    {"name": name, "description": DESCRIPTIONS[name], "strict": True,
     "input_schema": {"type": "object", "properties": properties, "required": required,
                      "additionalProperties": False}}
    for name, properties, required in [
        ("list_records", {"folder": TEXT}, []),
        ("search_records", {"text": TEXT, "folder": TEXT}, ["text"]),
        ("open_record", {"record": TEXT, "first_line": INTEGER}, ["record"]),
        ("calculate", {"expression": TEXT}, ["expression"]),
        ("hand_in_finding", FINDING, ["verdict", "evidence", "not_checked"]),
    ]
]


def _inside(root, name):
    """The path `name` in the records folder, links followed; None if it leads outside the folder or to a name
    that starts with a dot, which is not a record (DECISIONS.md row 57)."""
    top = Path(root).resolve()
    path = (top / name).resolve()
    if not path.is_relative_to(top) or any(part.startswith(".") for part in path.relative_to(top).parts):
        return None
    return path


def _lines(root, record):
    """The lines of a record, or None if `record` is not a file inside the records folder."""
    path = _inside(root, record)
    if path is None or not path.is_file():
        return None
    return path.read_text(encoding="utf-8").splitlines()


def list_records(root, folder=""):
    """The folders and records one level down in `folder`, with each record's line count; no contents."""
    start = _inside(root, folder)
    if start is None or not start.is_dir():
        return {"refused": [REFUSALS["path"]]}
    top = Path(root).resolve()
    folders, records = [], {}
    for name in sorted(child.relative_to(top).as_posix() for child in start.iterdir()):
        path = _inside(root, name)
        if path is None:
            continue
        if path.is_dir():
            folders.append(name)
        elif path.is_file():
            records[name] = len(_lines(root, name))
    return {"folders": folders, "records": records}


def search_records(root, text, folder=""):
    """Every line under `folder` that contains `text`, ignoring case: the first 100 hits and the total."""
    start = _inside(root, folder)
    if start is None or not start.is_dir():
        return {"refused": [REFUSALS["path"]]}
    top = Path(root).resolve()
    hits = []
    for record in sorted(path.relative_to(top).as_posix() for path in start.rglob("*")):
        for number, line in enumerate(_lines(root, record) or [], 1):
            if text.lower() in line.lower():
                hits.append({"record": record, "line": number, "text": line})
    return {"total": len(hits), "hits": hits[:100]}


def open_record(root, record, first_line=1):
    """Up to 200 numbered lines of `record` from `first_line`, and the record's length in lines."""
    lines = _lines(root, record)
    if lines is None:
        return {"refused": [REFUSALS["path"]]}
    shown = {number: line for number, line in enumerate(lines, 1) if first_line <= number < first_line + 200}
    return {"length": len(lines), "lines": shown}


def _round(number, digits=Decimal(0)):
    """Round half up, as people do: 18.5 gives 19 and 2.675 gives 2.68 (Python's round gives 18 and 2.67)."""
    return number.quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)


OPERATORS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
             ast.USub: operator.neg, ast.UAdd: operator.pos}
FUNCTIONS = {"round": _round, "abs": abs, "min": min, "max": max}


def _value(node, expression):
    """The value of one piece of the parsed expression, each number read as typed; ValueError for anything else."""
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return Decimal(ast.get_source_segment(expression, node))
    if isinstance(node, ast.UnaryOp) and type(node.op) in OPERATORS:
        return OPERATORS[type(node.op)](_value(node.operand, expression))
    if isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
        return OPERATORS[type(node.op)](_value(node.left, expression), _value(node.right, expression))
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in FUNCTIONS
            and not node.keywords):
        return FUNCTIONS[node.func.id](*[_value(argument, expression) for argument in node.args])
    raise ValueError


def calculate(expression):
    """A number from digits, + - * / and brackets, abs, min, max and round; anything else is refused."""
    try:
        return float(_value(ast.parse(expression, mode="eval").body, expression))
    except (SyntaxError, ValueError, TypeError, ArithmeticError):
        return {"refused": [REFUSALS["calculate"]]}


def hand_in_finding(root, verdict, evidence, other_explanations="", not_checked="",
                    cannot_tell_reason="", would_settle="", instruction_text=()):
    """Accepts a finding only if every rule of A.4 holds. It checks that the evidence is real, never the verdict."""
    complete = {
        "verdict": verdict in VERDICTS,
        "evidence": bool(evidence) or verdict == "cannot_tell",
        "other_explanations": bool(other_explanations.strip()) or verdict != "does_not_match",
        "not_checked": bool(not_checked.strip()),
        "cannot_tell_reason": cannot_tell_reason in REASONS or verdict != "cannot_tell",
        "would_settle": bool(would_settle.strip()) or verdict != "cannot_tell",
    }
    reasons = [f"{field}: {REFUSALS['field']}" for field, ok in complete.items() if not ok]
    for field, items in [("evidence", evidence), ("instruction_text", instruction_text)]:
        for number, item in enumerate(items, 1):
            lines = _lines(root, item["record"])
            real = (lines and 1 <= item["line"] <= len(lines) and item["quote"].strip() != ""
                    and item["quote"] in lines[item["line"] - 1])
            if not real:
                reasons.append(f"{field} {number}: {REFUSALS['quote']}")
    return {"refused": reasons} if reasons else {"accepted": True}
