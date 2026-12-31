# AI Coding Agents, Part 1: What Is a Coding Agent?

Companion code for the first post in the *AI Coding Agents* series on [The Confidence Interval](https://theconfidenceinterval.com).

It builds the smallest useful coding agent, a language model with three tools and a loop, and points it at a tiny project with one failing test.

| Path | What it is |
|---|---|
| `src/tiny_agent/loop.py` | the agent loop |
| `src/tiny_agent/tools.py` | the tools: read a file, write a file, run the tests |
| `src/tiny_agent/model.py` | the model clients: real, recording and replay |
| `project/` | the project to fix |
| `recordings/` | real model replies, so you can run the agent without an account |

The five recordings are five runs of the same task, made one after another on 31 December 2026 with `claude-haiku-5-5` through the `claude` command (Claude Code 2.1.358). None were left out. The command adds a little context of its own to each request, so the model saw slightly more than the system prompt and messages in this code.

## Setup

Needs Python 3.11 or later.

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\Activate.ps1
pip install -e .
```

## Run

```bash
python scripts/fix_bug.py                  # replay a recorded run
python scripts/fix_bug.py --max-turns 3    # stop it early
python scripts/fix_bug.py --record --run 6 # ask a real model through the `claude` command
python scripts/compare_runs.py             # one line for each recorded run
python scripts/request_sizes.py            # how much text each model call was sent
pytest                                     # test the harness
```

The agent works on a temporary copy of `project/`. It runs code on your machine and has no sandbox, so don't point it at a project you don't trust.

## Licence

MIT
