"""Shared pytest fixtures for the Flashcard Quizzer tests."""

import json
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

import pytest

from utils.models import Flashcard

STARTER_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = STARTER_DIR / "data"


@pytest.fixture
def cards() -> list[Flashcard]:
    """A small three-card deck."""
    return [
        Flashcard("API", "Application Programming Interface"),
        Flashcard("CPU", "Central Processing Unit"),
        Flashcard("DNS", "Domain Name System"),
    ]


@pytest.fixture
def write_json(tmp_path: Path) -> Callable[[Any, str], Path]:
    """Return a helper that writes ``data`` as JSON into ``tmp_path``."""

    def _write(data: Any, name: str = "deck.json") -> Path:
        path = tmp_path / name
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    return _write


class ScriptedInput:
    """Stand-in for ``input`` that replays a fixed list of answers.

    When the answers run out it raises ``EOFError``, like Ctrl+D.
    """

    def __init__(self, answers: Iterable[str]) -> None:
        """Store the answers to replay."""
        self._answers = list(answers)
        self.prompts: list[str] = []

    def __call__(self, prompt: str) -> str:
        """Return the next answer, recording the prompt."""
        self.prompts.append(prompt)
        if not self._answers:
            raise EOFError
        return self._answers.pop(0)


class Output:
    """Stand-in for ``print`` that collects lines."""

    def __init__(self) -> None:
        """Start with no output."""
        self.lines: list[str] = []

    def __call__(self, text: str) -> None:
        """Record one line of output."""
        self.lines.append(text)

    @property
    def text(self) -> str:
        """All output joined with newlines."""
        return "\n".join(self.lines)


@pytest.fixture
def output() -> Output:
    """A fresh output collector."""
    return Output()
