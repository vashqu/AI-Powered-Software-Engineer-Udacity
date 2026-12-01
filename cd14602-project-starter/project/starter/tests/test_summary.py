"""Tests for utils.summary: the summary table and stats report."""

import pytest

from utils.models import AnswerRecord, Flashcard, MatchResult, QuizResult
from utils.progress import CardStats, SessionSummary
from utils.summary import format_missed, format_stats, format_summary, format_table


def test_format_table_aligns_columns() -> None:
    table = format_table(["A", "Longer"], [["xyz", "1"]])
    lines = table.splitlines()
    assert lines[0] == "+-----+--------+"
    assert lines[1] == "| A   | Longer |"
    assert lines[3] == "| xyz | 1      |"
    assert len({len(line) for line in lines}) == 1


def test_format_table_rejects_ragged_rows() -> None:
    with pytest.raises(ValueError, match="expected 2"):
        format_table(["A", "B"], [["only one"]])


def test_summary_shows_totals_accuracy_and_missed(cards: list[Flashcard]) -> None:
    result = QuizResult(
        answers=[
            AnswerRecord(cards[0], "x", MatchResult.CORRECT),
            AnswerRecord(cards[1], "x", MatchResult.INCORRECT),
            AnswerRecord(cards[2], "x", MatchResult.CORRECT),
        ]
    )
    text = format_summary(result)
    assert "| Total questions | 3     |" in text
    assert "| Accuracy        | 66.7% |" in text
    assert "Missed terms (1):" in text
    assert "  - CPU -> Central Processing Unit" in text
    assert "ended early" not in text


def test_summary_flags_early_exit() -> None:
    text = format_summary(QuizResult(quit_early=True))
    assert "Quiz summary (quiz ended early)" in text
    assert "0.0%" in text


def test_format_missed_when_nothing_missed() -> None:
    assert format_missed([]) == "Missed terms: none. Well done!"


def test_stats_without_history() -> None:
    assert "No saved progress for 'deck.json'" in format_stats("deck.json", [], {}, [])


def test_stats_report(cards: list[Flashcard]) -> None:
    stats = {"CPU": CardStats(1, 3), "API": CardStats(4, 0)}
    sessions = [SessionSummary("2026-11-30T10:00:00", 4, 2)]
    sessions.append(SessionSummary("2026-12-01T10:00:00", 4, 3))
    text = format_stats("glossary.json", cards, stats, sessions)

    assert "Sessions: 2 | Answers: 8 | Overall accuracy: 62.5%" in text
    assert "Last session: 2026-12-01T10:00:00 (75.0%)" in text
    rows = [line for line in text.splitlines() if line.startswith("| ")][1:]
    assert [row.split("|")[1].strip() for row in rows] == ["CPU", "API", "DNS"]
    assert rows[0].split("|")[4].strip() == "25%"
    assert rows[2].split("|")[4].strip() == "-"


def test_stats_with_zero_answer_sessions() -> None:
    text = format_stats("d", [], {}, [SessionSummary("now", 0, 0)])
    assert "Overall accuracy: 0.0%" in text
