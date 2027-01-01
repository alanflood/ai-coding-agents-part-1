"""Run the agent on a fresh copy of `project/`, whose tests don't all pass.

    python scripts/fix_bug.py                  # replay the recorded run
    python scripts/fix_bug.py --max-turns 3    # stop it early
    python scripts/fix_bug.py --record --run 6 # ask a real model (needs the `claude` command)
"""
from __future__ import annotations

import argparse
import shutil
import tempfile
from pathlib import Path

from tiny_agent.loop import TASK, run_agent
from tiny_agent.model import ClaudeCLI, RecordingClient, ReplayClient
from tiny_agent.tools import Tools

REPO = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", type=int, default=1, help="which recording to use")
    parser.add_argument("--max-turns", type=int, default=10)
    parser.add_argument("--record", action="store_true", help="call a real model and save its replies")
    parser.add_argument("--model", default="haiku", help="model for --record")
    args = parser.parse_args()

    recording = REPO / "recordings" / f"fix_bug_{args.run}.jsonl"
    client = RecordingClient(ClaudeCLI(args.model), recording) if args.record else ReplayClient(recording)

    with tempfile.TemporaryDirectory() as tmp:
        workspace = Path(tmp) / "project"
        shutil.copytree(REPO / "project", workspace, ignore=shutil.ignore_patterns("__pycache__"))
        tools = Tools(workspace)
        result = run_agent(TASK, client, tools, args.max_turns)
        for number, message in enumerate(result.messages, 1):
            print(f"--- {number}. {message['role']} ---\n{message['content']}\n")
        passed, _ = tools.pytest()
    print(f"stopped: {result.stopped} after {result.turns} model calls")
    print(f"tests pass: {passed}")


if __name__ == "__main__":
    main()
