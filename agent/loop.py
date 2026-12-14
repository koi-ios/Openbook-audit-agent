"""The audit agent's loop.

audit() takes one claim to a finding or a stop. The model gets the instructions, the five tools of agent/tools.py
and nothing else, and the claim verbatim as the first message. Each reply goes back into the conversation exactly
as the client returned it, thinking blocks included; the loop runs the one tool it calls and sends the result back
as JSON. The claim ends when a hand-in is accepted, or the loop ends it as cannot_tell: out_of_steps after
MAX_STEPS tool calls, or other when a reply has no tool call (a refusal included), the API call fails or the tool
fails, with the cause in the transcript.

run() audits every claim of a world and saves the run: `python3 -m agent.loop WORLD NAME`, where WORLD is a
folder with records/ and claims.json, such as worlds/seed-1. It writes runs/NAME/<claim id>.jsonl, one JSON line
per message and the finding last, then runs/NAME/run.json, and refuses a NAME that exists. `anthropic` is imported
only for such a run; the tests pass a stand-in client. A real run costs money. Each request sends the whole
conversation again, so it asks for prompt caching: the part that the request before held costs less, and the model
gets the same text. run.json counts the tokens written to the cache and read from it beside the other two counts.
"""
import hashlib
import json
import sys
from functools import partial
from pathlib import Path

from agent import tools

MAX_STEPS = 20  # tool calls per claim
SETTINGS = {  # every setting of the call but the instructions and the messages; fixed, and written to run.json
    "model": "claude-opus-5-5",
    "max_tokens": 16000,
    "thinking": {"type": "adaptive", "display": "summarized"},
    "output_config": {"effort": "high"},
    "tool_choice": {"type": "auto", "disable_parallel_tool_use": True},
    "tools": tools.DEFINITIONS,
    "cache_control": {"type": "ephemeral"},  # what the request before held is cached: same text, lower price
}
INSTRUCTIONS = Path(__file__).with_name("INSTRUCTIONS.md")


def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def records_sha256(records):
    """One sha256 for the records: of the lines `<sha256 of the file>  <name>`, in name order, as `shasum -a 256`
    prints them. A name that starts with a dot is not a record and is left out."""
    records, listing = Path(records), ""
    for name in sorted(path.relative_to(records).as_posix() for path in records.rglob("*") if path.is_file()):
        if not any(part.startswith(".") for part in name.split("/")):
            listing += f"{_sha256((records / name).read_bytes())}  {name}\n"
    return _sha256(listing.encode())


def _stop(claim, reason, cause):
    """The finding when the loop ends a claim: cannot_tell, with the loop's reason and the cause."""
    return {"finding": {"claim": claim, "verdict": "cannot_tell", "cannot_tell_reason": reason, "cause": cause}}


def audit(client, instructions, records, claim):
    """Takes one claim to a finding or a stop, and yields each line of its transcript as it happens: the claim,
    each reply as received, each tool result as sent, and last the finding, to which the loop adds the claim."""
    five_tools = {  # the records folder filled in: the model never sees it
        "list_records": partial(tools.list_records, records),
        "search_records": partial(tools.search_records, records),
        "open_record": partial(tools.open_record, records),
        "calculate": tools.calculate,
        "hand_in_finding": partial(tools.hand_in_finding, records),
    }
    messages = [{"role": "user", "content": claim}]
    yield messages[0]
    for _ in range(MAX_STEPS):
        try:
            reply = client.messages.create(**SETTINGS, system=instructions, messages=messages)
        except Exception as error:
            yield _stop(claim, "other", f"API error: {type(error).__name__}: {error}")
            return
        received = reply.to_dict()
        yield received
        if received["stop_reason"] != "tool_use":
            yield _stop(claim, "other", f"no tool call: stop_reason {received['stop_reason']}")
            return
        messages.append({"role": "assistant", "content": reply.content})  # exactly as received, never a copy
        call = [block for block in received["content"] if block["type"] == "tool_use"][0]
        try:
            result = five_tools[call["name"]](**call["input"])
        except Exception as error:
            yield _stop(claim, "other", f"tool error in {call['name']}: {type(error).__name__}: {error}")
            return
        messages.append({"role": "user", "content": [{"type": "tool_result", "tool_use_id": call["id"],
                                                      "content": json.dumps(result, ensure_ascii=False)}]})
        yield messages[-1]
        if call["name"] == "hand_in_finding" and result == {"accepted": True}:
            yield {"finding": {"claim": claim, **call["input"]}}
            return
    yield _stop(claim, "out_of_steps", f"{MAX_STEPS} tool calls and no accepted finding")


def run(client, world, folder):
    """Audits every claim of `world` in order and saves the run in `folder`, which must not exist yet."""
    world, folder = Path(world), Path(folder)
    claims = json.loads((world / "claims.json").read_text(encoding="utf-8"))
    instructions = INSTRUCTIONS.read_text(encoding="utf-8")
    sha256 = {"instructions": _sha256(INSTRUCTIONS.read_bytes()), "tools": _sha256(Path(tools.__file__).read_bytes()),
              "records": records_sha256(world / "records"), "claims": _sha256((world / "claims.json").read_bytes())}
    folder.mkdir(parents=True)  # FileExistsError if the run exists: nothing is overwritten
    served, tokens = set(), {"input_tokens": 0, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0,
                             "output_tokens": 0}  # input_tokens counts only what was neither written nor read
    for claim in claims:
        with (folder / f"{claim['id']}.jsonl").open("w", encoding="utf-8") as transcript:
            for line in audit(client, instructions, world / "records", claim["text"]):
                transcript.write(json.dumps(line, ensure_ascii=False) + "\n")
                if line.get("role") == "assistant":  # a reply: the model that served it and its tokens
                    served.add(line["model"])
                    for kind in tokens:
                        tokens[kind] += line["usage"][kind]
    summary = {"settings": SETTINGS, "model_served": sorted(served), "sha256": sha256, "tokens": tokens}
    (folder / "run.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


def main():
    world, name = sys.argv[1:]
    import anthropic  # only for a real run
    run(anthropic.Anthropic(), world, Path("runs") / name)


if __name__ == "__main__":
    main()
