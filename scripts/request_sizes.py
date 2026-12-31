"""Show how much text the model is sent on each call of a recorded run.

    python scripts/request_sizes.py
"""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from tiny_agent.loop import SYSTEM, TASK, run_agent
from tiny_agent.model import ReplayClient
from tiny_agent.tools import Tools

REPO = Path(__file__).resolve().parents[1]


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        workspace = Path(tmp) / "project"
        shutil.copytree(REPO / "project", workspace, ignore=shutil.ignore_patterns("__pycache__"))
        result = run_agent(TASK, ReplayClient(REPO / "recordings" / "fix_bug_1.jsonl"), Tools(workspace))
    print("call  messages sent  characters sent")
    calls = [i for i, m in enumerate(result.messages) if m["role"] == "assistant"]
    for number, before in enumerate(calls, 1):
        sent = len(SYSTEM) + sum(len(m["content"]) for m in result.messages[:before])
        print(f"{number:>4}  {before:>13}  {sent:>15,}")


if __name__ == "__main__":
    main()
