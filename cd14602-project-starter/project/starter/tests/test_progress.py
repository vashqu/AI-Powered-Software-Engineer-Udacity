"""Tests for utils.progress: persistence used by adaptive mode and --stats."""

import json
from pathlib import Path

from utils.models import AnswerRecord, Flashcard, MatchResult, QuizResult
from utils.progress import (
    MAX_SESSIONS,
    CardStats,
    ProgressStore,
    SessionSummary,
    deck_key,
)


def make_result(cards: list[Flashcard], outcomes: list[MatchResult]) -> QuizResult:
    """Build a QuizResult pairing each card with an outcome."""
    return QuizResult(
        answers=[AnswerRecord(c, "x", o) for c, o in zip(cards, outcomes)]
    )


def test_card_stats_rates() -> None:
    assert CardStats().miss_rate == 0.0
    stats = CardStats(correct=3, incorrect=1)
    assert stats.attempts == 4
    assert stats.miss_rate == 0.25


def test_session_accuracy() -> None:
    assert SessionSummary("d", 0, 0).accuracy == 0.0
    assert SessionSummary("d", 4, 3).accuracy == 75.0


def test_deck_key_separates_directions(tmp_path: Path) -> None:
    path = tmp_path / "deck.json"
    assert deck_key(path) == str(path.resolve())
    assert deck_key(path, reverse=True).endswith("::reverse")


def test_new_store_is_empty(tmp_path: Path) -> None:
    store = ProgressStore(tmp_path / "progress.json")
    assert store.warning is None
    assert store.card_stats("k") == {}
    assert store.sessions("k") == []


def test_record_save_and_reload(tmp_path: Path, cards: list[Flashcard]) -> None:
    path = tmp_path / "sub" / "progress.json"
    store = ProgressStore(path)
    result = make_result(
        cards, [MatchResult.CORRECT, MatchResult.INCORRECT, MatchResult.CLOSE]
    )
    store.record("deck", result)
    store.record("deck", make_result(cards[1:2], [MatchResult.INCORRECT]))
    store.save()

    reloaded = ProgressStore(path)
    stats = reloaded.card_stats("deck")
    assert stats["API"] == CardStats(1, 0)
    assert stats["CPU"] == CardStats(0, 2)
    assert stats["DNS"] == CardStats(1, 0)
    sessions = reloaded.sessions("deck")
    assert [(s.total, s.correct) for s in sessions] == [(3, 2), (1, 0)]
    assert not path.with_suffix(".tmp").exists()


def test_empty_quiz_is_not_recorded(tmp_path: Path) -> None:
    store = ProgressStore(tmp_path / "p.json")
    store.record("deck", QuizResult())
    assert store.sessions("deck") == []


def test_session_history_is_capped(tmp_path: Path, cards: list[Flashcard]) -> None:
    store = ProgressStore(tmp_path / "p.json")
    for _ in range(MAX_SESSIONS + 5):
        store.record("deck", make_result(cards[:1], [MatchResult.CORRECT]))
    assert len(store.sessions("deck")) == MAX_SESSIONS
    assert store.card_stats("deck")["API"].correct == MAX_SESSIONS + 5


def test_corrupt_file_warns_and_starts_fresh(tmp_path: Path) -> None:
    path = tmp_path / "p.json"
    path.write_text("{not json", encoding="utf-8")
    store = ProgressStore(path)
    assert store.warning is not None
    assert "unreadable" in store.warning
    assert store.card_stats("deck") == {}


def test_wrong_shape_file_warns(tmp_path: Path) -> None:
    path = tmp_path / "p.json"
    path.write_text(json.dumps([1, 2, 3]), encoding="utf-8")
    store = ProgressStore(path)
    assert store.warning is not None
    assert "unexpected format" in store.warning


def test_bad_entries_inside_valid_file_are_skipped(tmp_path: Path) -> None:
    path = tmp_path / "p.json"
    data = {
        "decks": {
            "ok": {
                "cards": {"Q": {"correct": 1}, "bad": 5},
                "sessions": [{"total": 2, "correct": 1}, "junk"],
            },
            "broken": "not a dict",
        }
    }
    path.write_text(json.dumps(data), encoding="utf-8")
    store = ProgressStore(path)
    assert store.card_stats("ok") == {"Q": CardStats(1, 0)}
    assert len(store.sessions("ok")) == 1
    assert store.card_stats("broken") == {}
