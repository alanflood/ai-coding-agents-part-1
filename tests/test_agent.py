"""Tests for the harness. The model here is a stand-in that returns fixed replies."""
import json
import shutil
from pathlib import Path

import pytest

from tiny_agent.loop import TASK, parse_tool_call, run_agent
from tiny_agent.model import RecordingClient, ReplayClient
from tiny_agent.tools import Tools

REPO = Path(__file__).resolve().parents[1]


class Scripted:
    def __init__(self, *replies):
        self.replies = list(replies)

    def complete(self, system, messages):
        return self.replies.pop(0)


def call(tool, **args):
    return json.dumps({"tool": tool, "args": args})


@pytest.fixture
def tools(tmp_path):
    shutil.copytree(REPO / "project", tmp_path / "p", ignore=shutil.ignore_patterns("__pycache__"))
    return Tools(tmp_path / "p")


FIXED = (REPO / "project" / "stats.py").read_text(encoding="utf-8").replace(
    "    return ordered[len(ordered) // 2]\n",
    "    mid = len(ordered) // 2\n"
    "    return ordered[mid] if len(ordered) % 2 else (ordered[mid - 1] + ordered[mid]) / 2\n",
)


def test_project_starts_with_exactly_one_failing_test(tools):
    passed, output = tools.pytest()
    assert not passed
    assert "1 failed, 1 passed" in output


def test_test_output_is_repeatable(tools):
    assert tools.run_tests() == tools.run_tests()


def test_test_output_is_the_same_on_windows(tools):
    """Make pytest draw its dividers as it does on Windows, then compare."""
    expected = tools.run_tests()
    (tools.root / "conftest.py").write_text(
        "from _pytest._io import terminalwriter\n"
        "from types import SimpleNamespace\n"
        "terminalwriter.sys = SimpleNamespace(platform='win32', stdout=terminalwriter.sys.stdout)\n",
        encoding="utf-8")
    assert tools.run_tests() == expected


def test_loop_runs_tools_until_the_model_answers(tools):
    model = Scripted(call("run_tests"), call("write_file", path="stats.py", content=FIXED), "Done.")
    result = run_agent("fix it", model, tools)
    assert (result.stopped, result.turns) == ("answered", 3)
    assert [m["role"] for m in result.messages] == ["user", "assistant", "tool", "assistant", "tool", "assistant"]
    assert tools.pytest()[0]


def test_turn_limit_stops_a_model_that_never_finishes(tools):
    result = run_agent("fix it", Scripted(*[call("run_tests")] * 5), tools, max_turns=3)
    assert (result.stopped, result.turns) == ("turn limit", 3)


def test_mistakes_come_back_as_text(tools):
    assert "no tool called" in tools.run("delete_everything", {})
    assert "outside the project" in tools.run("read_file", {"path": "../secret.txt"})
    assert "does not exist" in tools.run("read_file", {"path": "missing.py"})
    assert tools.run("read_file", {"wrong": 1}).startswith("Error")
    assert "not valid JSON" in parse_tool_call('{"tool": ')["error"]


def test_tests_that_never_finish_come_back_as_text(tools):
    tools.timeout = 2
    (tools.root / "stats.py").write_text("while True:\n    pass\n", encoding="utf-8")
    assert "stopped after 2 seconds" in tools.run("run_tests", {})


@pytest.mark.parametrize("path", sorted((REPO / "recordings").glob("*.jsonl")), ids=lambda p: p.stem)
def test_recorded_runs_replay_and_fix_the_bug(tools, path):
    result = run_agent(TASK, ReplayClient(path), tools)
    assert result.stopped == "answered"
    assert tools.pytest()[0]


def test_parse_tool_call():
    assert parse_tool_call("All tests pass.") is None
    assert parse_tool_call('```json\n{"tool": "run_tests"}\n```') == {"tool": "run_tests", "args": {}}


def test_replay_repeats_a_recording_and_rejects_anything_else(tmp_path):
    path = tmp_path / "r.jsonl"
    messages = [{"role": "user", "content": "hello"}]
    RecordingClient(Scripted("hi"), path).complete("sys", messages)
    assert ReplayClient(path).complete("sys", messages) == "hi"
    with pytest.raises(LookupError):
        ReplayClient(path).complete("sys", [{"role": "user", "content": "something else"}])


def test_recording_is_kept_when_the_first_call_fails(tmp_path):
    class SignedOut:
        def complete(self, system, messages):
            raise RuntimeError("not signed in")

    path = tmp_path / "r.jsonl"
    path.write_text("an earlier recording", encoding="utf-8")
    with pytest.raises(RuntimeError):
        RecordingClient(SignedOut(), path).complete("sys", [])
    assert path.read_text(encoding="utf-8") == "an earlier recording"


def test_new_recording_replaces_the_old_one(tmp_path):
    path = tmp_path / "r.jsonl"
    path.write_text("an earlier recording", encoding="utf-8")
    client = RecordingClient(Scripted("one", "two"), path)
    client.complete("sys", [])
    client.complete("sys", [{"role": "user", "content": "next"}])
    assert list(ReplayClient(path).replies.values()) == ["one", "two"]
