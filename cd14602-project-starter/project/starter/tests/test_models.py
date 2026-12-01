"""Tests for utils.models."""

from utils.models import AnswerRecord, Flashcard, MatchResult, QuizResult


def test_reversed_swaps_front_and_back() -> None:
    card = Flashcard("API", "Application Programming Interface")
    assert card.reversed() == Flashcard("Application Programming Interface", "API")


def test_match_result_is_correct() -> None:
    assert MatchResult.CORRECT.is_correct
    assert MatchResult.CLOSE.is_correct
    assert not MatchResult.INCORRECT.is_correct


def test_empty_result_has_zero_accuracy() -> None:
    result = QuizResult()
    assert result.total == 0
    assert result.accuracy == 0.0
    assert result.missed_cards == []


def test_result_counts_and_unique_missed(cards: list[Flashcard]) -> None:
    a, b, _ = cards
    result = QuizResult(
        answers=[
            AnswerRecord(a, "x", MatchResult.INCORRECT),
            AnswerRecord(b, "y", MatchResult.CLOSE),
            AnswerRecord(a, "z", MatchResult.INCORRECT),
            AnswerRecord(a, "ok", MatchResult.CORRECT),
        ]
    )
    assert result.total == 4
    assert result.correct == 2
    assert result.accuracy == 50.0
    assert result.missed_cards == [a]
