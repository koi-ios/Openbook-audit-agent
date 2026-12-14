"""Freezes the real records of the Apertus 1.0 case: python3 bench/freeze.py.

Reads, without a login, the three public W&B projects named below and the branch names of the model
on the Hugging Face Hub, and writes them to real/apertus-1.0/records/ as text that is read by line. The source of
each file, the time of the reading and its sha256 go to real/apertus-1.0/SOURCES.md, outside records/.
A run list has one line per run, oldest first. A summary holds the keys and values that the API returns for a run,
written again one key to a line, each number as Python writes it; a run with an empty summary gets no file.
A config.yaml is kept byte for byte.
A path holds the project and the run id, never a W&B user name. Everything is read before anything is written.
Refuses if records/ exists, or if the API answers with errors.
"""
import csv
import datetime
import hashlib
import io
import json
import sys
import urllib.request
from pathlib import Path

API = "https://api.wandb.ai/graphql"
HUB = "https://huggingface.co/api/models/swiss-ai/Apertus-8B-2509/refs"
CLIENT = {"User-Agent": "research-client"}
# A project is (W&B user or team, project name).
MAIN = ("ischlag", "main-runs-v1")  # the pretraining runs of the 8B and the 70B model; the report links it
COOLDOWN = ("epflmlo-epfl", "main-runs-v1-cooldown")  # the report does not link this project
ABLATION = ("ischlag", "apertus2_baselines")  # the report links it in Table 3, beside the Apertus 3B model
SUMMARIES_70B = ["mm9f2fq6", "gmvqfxqs", "7eysyfam"]  # every 8B summary is kept, and these three of the 70B
CONFIGS = [(MAIN, "gysy6vhy"), (MAIN, "sw53h9jx"), (MAIN, "jislms58"), (MAIN, "s13dqzs0"), (MAIN, "9xla5jlr"),
           (ABLATION, "9i4hktf1")]  # the runs whose config.yaml is kept
RUNS = ('query($e:String!,$p:String!,$c:String){ project(name:$p, entityName:$e){ runs(first:250, after:$c, '
        'order:"+created_at"){ pageInfo{ endCursor hasNextPage } edges{ node{ name displayName state createdAt '
        'heartbeatAt historyLineCount summaryMetrics } } } } }')
RUN = ('query($e:String!,$p:String!,$r:String!){ project(name:$p, entityName:$e){ run(name:$r){ summaryMetrics '
       'files(names:["config.yaml"]){ edges{ node{ directUrl } } } } } }')
# A column of a run list, and the field of the API it holds.
COLUMNS = {"created": "createdAt", "last_update": "heartbeatAt", "id": "name", "name": "displayName",
           "state": "state", "history_lines": "historyLineCount"}
HEAD = """# Sources of the frozen records

Read from public sources, without a login, in one run of `python3 bench/freeze.py` that began at the time given
(UTC). A run list is what the W&B API listed for the project. A summary holds the keys and values that the W&B API
returned for the run, written again one key to a line: a number keeps its value but not always its notation (the
API's 0.0000141 is written 1.41e-05). A `config.yaml` is the file as W&B stores it. The W&B API showed no revision
of a run, so a later reading can differ. State: not verified.

| File in records/ | Source | Read (UTC) | sha256 |
|---|---|---|---|"""


def answer(reply):
    """The data in one answer of the W&B API. An answer that reports errors may lack a part, so it is refused."""
    got = json.loads(reply)
    if got.get("errors"):
        sys.exit(f"Refused: the W&B API answered with errors: {got['errors']}. Nothing written.")
    return got["data"]


def ask(query, variables):
    """What the W&B API answers to one question."""
    body = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    request = urllib.request.Request(API, data=body, headers={"Content-Type": "application/json", **CLIENT})
    with urllib.request.urlopen(request, timeout=120) as reply:
        return answer(reply.read())


def read(address):
    """The bytes at a web address."""
    with urllib.request.urlopen(urllib.request.Request(address, headers=CLIENT), timeout=120) as reply:
        return reply.read()


def runs(ask, project):
    """Every run of a project as the API lists it, oldest first, page by page."""
    found, cursor = [], None
    while True:
        page = ask(RUNS, {"e": project[0], "p": project[1], "c": cursor})["project"]["runs"]
        found += [edge["node"] for edge in page["edges"]]
        if not page["pageInfo"]["hasNextPage"]:
            return found
        cursor = page["pageInfo"]["endCursor"]


def run_list(found):
    """A run list as text: the column names, then one line per run."""
    text = io.StringIO()
    rows = csv.writer(text, lineterminator="\n")
    rows.writerow(COLUMNS)
    rows.writerows([run[field] for field in COLUMNS.values()] for run in found)
    return text.getvalue()


def summary(text):
    """A summary as text, one key to a line, in the order of the keys' names. None if the summary is empty."""
    fields = json.loads(text or "{}")
    if not fields:
        return None
    return "{\n" + ",\n".join(f"  {json.dumps(key)}: {json.dumps(fields[key])}" for key in sorted(fields)) + "\n}\n"


def records(ask, read):
    """Every record, by its path in records/: its content, and where it was read."""
    page = "https://wandb.ai/{}/{}".format
    listed = runs(ask, MAIN)
    out = {"wandb/main-runs-v1/runs.csv": (run_list(listed), page(*MAIN) + ", the run list"),
           "wandb/main-runs-v1-cooldown/runs.csv": (run_list(runs(ask, COOLDOWN)), page(*COOLDOWN) + ", the run list")}
    for run in listed:
        text = summary(run["summaryMetrics"])
        if text and ("apertus3-8b" in run["displayName"] or run["name"] in SUMMARIES_70B):
            source = f"{page(*MAIN)}/runs/{run['name']}, the summary"
            out[f"wandb/main-runs-v1/{run['name']}/summary.json"] = (text, source)
    for project, run in CONFIGS:
        found = ask(RUN, {"e": project[0], "p": project[1], "r": run})["project"]["run"]
        folder, source = f"wandb/{project[1]}/{run}", f"{page(*project)}/runs/{run}"
        file = read(found["files"]["edges"][0]["node"]["directUrl"])
        out[f"{folder}/config.yaml"] = (file, source + ", the file config.yaml")
        if project == ABLATION:  # the one run kept from this project: its summary is not in a list read above
            out[f"{folder}/summary.json"] = (summary(found["summaryMetrics"]), source + ", the summary")
    names = sorted(branch["name"] for branch in json.loads(read(HUB))["branches"])
    out["hub/Apertus-8B-2509/branches.txt"] = ("\n".join(names) + "\n", HUB + ", the branch names")
    return out


def freeze(ask, read, folder, when):
    """Writes records/ and SOURCES.md under folder and says what it wrote, in one line. Refuses if records/ exists."""
    target = Path(folder, "records")
    if target.exists():
        sys.exit(f"Refused: {target} exists. Nothing written.")
    found = [(name, content if isinstance(content, bytes) else content.encode("utf-8"), source)
             for name, (content, source) in sorted(records(ask, read).items())]  # all are read before one is written
    rows = []
    for name, content, source in found:
        path = target / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        rows.append(f"| `{name}` | {source} | {when} | {hashlib.sha256(content).hexdigest()} |")
    Path(folder, "SOURCES.md").write_text("\n".join([HEAD] + rows) + "\n", encoding="utf-8")
    size = sum(len(content) for _, content, _ in found)
    return f"{len(rows)} files, {size} bytes, in {target}; their sources in {Path(folder, 'SOURCES.md')}"


def main():
    case = Path(__file__).resolve().parent.parent / "real" / "apertus-1.0"
    print(freeze(ask, read, case, datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M")))


if __name__ == "__main__":
    main()
