"""Model clients: ask a real model, record what it said, or replay a recording.

A client has one method, `complete(system, messages) -> str`. The rest of the
agent never knows which client it is talking to.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Protocol

Message = dict[str, str]  # {"role": "user" | "assistant" | "tool", "content": "..."}


class ModelClient(Protocol):
    def complete(self, system: str, messages: list[Message]) -> str: ...


def request_key(system: str, messages: list[Message]) -> str:
    """A fingerprint of everything the model was shown."""
    payload = json.dumps([system, messages], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


class ClaudeCLI:
    """A real model, called through the `claude` command with all its own tools turned off."""

    def __init__(self, model: str = "haiku"):
        self.model = model
        self.model_used: str | None = None  # the full model name, known after the first call

    def complete(self, system: str, messages: list[Message]) -> str:
        exe = shutil.which("claude")
        if exe is None:
            raise RuntimeError("the `claude` command is not installed; leave out --record to replay instead")
        # The command takes one prompt, so the history is written out as a transcript.
        transcript = "\n\n".join(f"[{m['role']}]\n{m['content']}" for m in messages)
        with tempfile.TemporaryDirectory() as empty:  # so it can't pick up any project files
            done = subprocess.run(
                [exe, "-p", "--tools", "", "--output-format", "json", "--model", self.model,
                 "--system-prompt", system, "--strict-mcp-config", "--no-session-persistence"],
                input=transcript, capture_output=True, text=True, encoding="utf-8", cwd=empty, timeout=300, check=False,
            )
        try:
            reply = json.loads(done.stdout)
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"no JSON from claude: {done.stderr.strip()[:300]}") from exc
        if reply.get("is_error"):
            raise RuntimeError(f"claude reported an error: {reply.get('result')}")
        self.model_used = next(iter(reply.get("modelUsage") or {}), self.model)
        return reply["result"]


class RecordingClient:
    """Pass each request on to another client and keep the reply in a JSON Lines file."""

    def __init__(self, inner: ModelClient, path: Path):
        self.inner, self.path = inner, path
        self.started = False

    def complete(self, system: str, messages: list[Message]) -> str:
        reply = self.inner.complete(system, messages)
        row = {"key": request_key(system, messages), "model": getattr(self.inner, "model_used", None),
               "reply": reply}
        # Replace an old recording only once a reply has arrived, so a failed first call changes nothing.
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a" if self.started else "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        self.started = True
        return reply


class ReplayClient:
    """Answer from a recording. Needs no account and no network."""

    def __init__(self, path: Path):
        lines = path.read_text(encoding="utf-8").splitlines()
        self.replies = {row["key"]: row["reply"] for row in map(json.loads, lines)}

    def complete(self, system: str, messages: list[Message]) -> str:
        key = request_key(system, messages)
        if key not in self.replies:
            raise LookupError(f"nothing recorded for request {key}: the prompt, the project or a tool "
                              "result differs from the recorded run")
        return self.replies[key]
