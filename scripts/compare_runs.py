"""Replay every recorded run and print one line for each: the tools used, model calls and outcome.

    python scripts/compare_runs.py
"""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from tiny_agent.loop import TASK, parse_tool_call, run_agent
from tiny_agent.model import ReplayClient
from tiny_agent.tools import Tools

REPO = Path(__file__).resolve().parents[1]


def main() -> None:
    print("run  calls  tests pass  tools used")
    for path in sorted((REPO / "recordings").glob("fix_bug_*.jsonl")):
        number = path.stem.removeprefix("fix_bug_")
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "project"
            shutil.copytree(REPO / "project", workspace, ignore=shutil.ignore_patterns("__pycache__"))
            tools = Tools(workspace)
            try:
                result = run_agent(TASK, ReplayClient(path), tools)
            except LookupError:  # for example, a recording that was cut off
                print(f"{number:>3}  can't be replayed to the end")
                continue
            passed, _ = tools.pytest()
        calls = [parse_tool_call(m["content"]) for m in result.messages if m["role"] == "assistant"]
        names = [c.get("tool", "invalid call") for c in calls if c]
        print(f"{number:>3}  {result.turns:>5}  {passed!s:>10}  {', '.join(names)}")


if __name__ == "__main__":
    main()
