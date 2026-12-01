"""Persist per-card results between runs.

The progress file is a small JSON document::

    {
      "decks": {
        "<deck key>": {
          "cards": {"<front>": {"correct": 3, "incorrect": 1}},
          "sessions": [{"date": "2026-12-01T10:00:00", "total": 10,
                        "correct": 8}]
        }
      }
    }

A damaged progress file never stops a quiz: it is ignored with a warning
and replaced on the next save.
"""

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from utils.models import QuizResult

DEFAULT_PROGRESS_PATH = Path.home() / ".flashcard_quizzer" / "progress.json"

#: How many past sessions are kept per deck.
MAX_SESSIONS = 50


@dataclass
class CardStats:
    """Lifetime results for one card.

    Attributes:
        correct: Times answered correctly.
        incorrect: Times answered wrong.
    """

    correct: int = 0
    incorrect: int = 0

    @property
    def attempts(self) -> int:
        """Total times the card was asked."""
        return self.correct + self.incorrect

    @property
    def miss_rate(self) -> float:
        """Share of attempts answered wrong, from 0.0 to 1.0."""
        if self.attempts == 0:
            return 0.0
        return self.incorrect / self.attempts


@dataclass(frozen=True)
class SessionSummary:
    """One finished quiz, as stored in the progress file.

    Attributes:
        date: ISO timestamp of when the session was saved.
        total: Questions answered.
        correct: Correct answers.
    """

    date: str
    total: int
    correct: int

    @property
    def accuracy(self) -> float:
        """Percentage of correct answers."""
        return 100.0 * self.correct / self.total if self.total else 0.0


def deck_key(deck_path: str | Path, reverse: bool = False) -> str:
    """Build the key a deck's progress is stored under.

    Args:
        deck_path: Path to the deck file.
        reverse: Whether the quiz runs back-to-front. Recall differs by
            direction, so each direction keeps its own history.

    Returns:
        The resolved path, with a ``::reverse`` suffix when reversed.
    """
    key = str(Path(deck_path).resolve())
    return f"{key}::reverse" if reverse else key


class ProgressStore:
    """Read and write the progress file."""

    def __init__(self, path: str | Path = DEFAULT_PROGRESS_PATH) -> None:
        """Load progress from ``path`` if it exists.

        Args:
            path: Location of the progress JSON file.
        """
        self.path = Path(path)
        self.warning: str | None = None
        self._data: dict[str, Any] = self._read()

    def card_stats(self, key: str) -> dict[str, CardStats]:
        """Return per-card stats for a deck.

        Args:
            key: Deck key from ``deck_key``.

        Returns:
            Stats keyed by card front; empty if the deck is new.
        """
        cards = self._deck(key).get("cards", {})
        return {
            front: CardStats(
                correct=int(v.get("correct", 0)),
                incorrect=int(v.get("incorrect", 0)),
            )
            for front, v in cards.items()
            if isinstance(v, dict)
        }

    def sessions(self, key: str) -> list[SessionSummary]:
        """Return the saved sessions for a deck, oldest first.

        Args:
            key: Deck key from ``deck_key``.

        Returns:
            The stored session summaries.
        """
        return [
            SessionSummary(
                date=str(s.get("date", "")),
                total=int(s.get("total", 0)),
                correct=int(s.get("correct", 0)),
            )
            for s in self._deck(key).get("sessions", [])
            if isinstance(s, dict)
        ]

    def record(self, key: str, result: QuizResult) -> None:
        """Add a finished quiz to a deck's history (in memory).

        Args:
            key: Deck key from ``deck_key``.
            result: The quiz to record. Empty quizzes are ignored.
        """
        if result.total == 0:
            return
        deck = self._data.setdefault("decks", {}).setdefault(key, {})
        cards = deck.setdefault("cards", {})
        for answer in result.answers:
            stats = cards.setdefault(answer.card.front, {"correct": 0, "incorrect": 0})
            field = "correct" if answer.result.is_correct else "incorrect"
            stats[field] = int(stats.get(field, 0)) + 1
        sessions = deck.setdefault("sessions", [])
        sessions.append(
            {
                "date": datetime.now().isoformat(timespec="seconds"),
                "total": result.total,
                "correct": result.correct,
            }
        )
        del sessions[:-MAX_SESSIONS]

    def save(self) -> None:
        """Write progress to disk, creating the folder if needed.

        Raises:
            OSError: If the file cannot be written.
        """
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(self._data, indent=2), encoding="utf-8")
        tmp_path.replace(self.path)

    def _deck(self, key: str) -> dict[str, Any]:
        """Return the raw stored data for one deck (may be empty)."""
        deck = self._data.get("decks", {}).get(key, {})
        return deck if isinstance(deck, dict) else {}

    def _read(self) -> dict[str, Any]:
        """Load the progress file, falling back to empty data on damage."""
        if not self.path.exists():
            return {"decks": {}}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            self.warning = (
                f"Ignoring unreadable progress file '{self.path}' ({exc}). "
                "It will be replaced when this quiz is saved."
            )
            return {"decks": {}}
        if not isinstance(data, dict) or not isinstance(data.get("decks"), dict):
            self.warning = (
                f"Ignoring progress file '{self.path}': unexpected format. "
                "It will be replaced when this quiz is saved."
            )
            return {"decks": {}}
        return data
