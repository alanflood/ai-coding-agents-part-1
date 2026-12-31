"""The agent loop."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

from .model import Message, ModelClient
from .tools import Tools

TASK = "One of this project's tests is failing. Find out why and fix the code. Don't change the tests."

SYSTEM = """You are a coding agent working on a small Python project.

You can use these tools:
- read_file(path): return the contents of a file
- write_file(path, content): replace the whole contents of an existing file
- run_tests(): run the project's tests and return the output

To use a tool, reply with one JSON object and nothing else, for example:
{"tool": "read_file", "args": {"path": "example.py"}}

Use one tool per reply. The result comes back in the next message. Never guess a result.
When the task is finished, reply with a short plain-text summary instead of JSON."""


@dataclass
class Result:
    stopped: str            # "answered" or "turn limit"
    turns: int              # how many times the model was called
    messages: list[Message]


def parse_tool_call(reply: str) -> dict | None:
    """Return the tool call in a reply, or None if the reply is a plain-text answer."""
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", reply.strip())
    if not text.startswith("{"):
        return None
    try:
        call = json.loads(text)
    except json.JSONDecodeError as exc:
        return {"error": f"Error: that was not valid JSON ({exc.msg}). Send one JSON object and nothing else."}
    if not isinstance(call.get("tool"), str) or not isinstance(call.get("args", {}), dict):
        return {"error": 'Error: expected {"tool": "<name>", "args": {...}}'}
    return {"tool": call["tool"], "args": call.get("args", {})}


def run_agent(task: str, model: ModelClient, tools: Tools, max_turns: int = 10) -> Result:
    messages: list[Message] = [{"role": "user", "content": task}]
    for turn in range(1, max_turns + 1):
        reply = model.complete(SYSTEM, messages)
        messages.append({"role": "assistant", "content": reply})

        call = parse_tool_call(reply)
        if call is None:
            return Result("answered", turn, messages)

        result = call["error"] if "error" in call else tools.run(call["tool"], call["args"])
        messages.append({"role": "tool", "content": result})
    return Result("turn limit", max_turns, messages)
