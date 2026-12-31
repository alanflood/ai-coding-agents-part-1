"""The three things this agent can do, each an ordinary Python function."""
from __future__ import annotations

import os
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path


def _full_width(divider: re.Match) -> str:
    """Redraw a divider line 80 characters wide: pytest makes it one shorter on Windows."""
    char, title = divider[1], divider[2]
    fill = char * max((80 - len(title) - 2) // 2, 1)
    line = f"{fill} {title} {fill}"
    return line + char if len(line) < 80 else line


class Tools:
    def __init__(self, root: Path, timeout: float = 60):
        self.root = root.resolve()
        self.timeout = timeout  # seconds allowed for one run of the tests
        self.functions: dict[str, Callable[..., str]] = {
            "read_file": self.read_file,
            "write_file": self.write_file,
            "run_tests": self.run_tests,
        }

    def run(self, name: str, args: dict) -> str:
        """Run one tool. A failure becomes text, so the model can read it and try something else."""
        if name not in self.functions:
            return f"Error: no tool called {name!r}. Available: {', '.join(self.functions)}"
        try:
            return self.functions[name](**args)
        except (OSError, TypeError, ValueError) as exc:
            return f"Error: {exc}"

    def _inside(self, path: str) -> Path:
        full = (self.root / path).resolve()
        if not full.is_relative_to(self.root):
            raise ValueError(f"{path} is outside the project")
        if not full.exists():
            raise ValueError(f"{path} does not exist")
        return full

    def read_file(self, path: str) -> str:
        return self._inside(path).read_text(encoding="utf-8")

    def write_file(self, path: str, content: str) -> str:
        self._inside(path).write_text(content, encoding="utf-8", newline="\n")
        return f"Wrote {path}"

    def run_tests(self) -> str:
        return self.pytest()[1]

    def pytest(self) -> tuple[bool, str]:
        """Run the project's tests and return (all passed, output)."""
        # A fixed width and no timings, so the same code always gives the same text.
        env = {k: v for k, v in os.environ.items() if k not in ("CI", "PYTEST_ADDOPTS", "FORCE_COLOR")}
        env |= {"COLUMNS": "80", "PYTHONDONTWRITEBYTECODE": "1"}
        try:
            done = subprocess.run(
                [sys.executable, "-m", "pytest", "-q", "--tb=short", "--color=no", "-p", "no:cacheprovider",
                 "--rootdir=."],
                cwd=self.root, env=env, capture_output=True, text=True, encoding="utf-8",
                timeout=self.timeout, check=False,
            )
        except subprocess.TimeoutExpired:
            return False, f"Error: the tests were stopped after {self.timeout} seconds"
        output = re.sub(r" in \d+\.\d+s", "", done.stdout + done.stderr)
        output = re.sub(r"(?m)^([=_])\1* (.+?) \1+$", _full_width, output)
        return done.returncode == 0, output.strip()
