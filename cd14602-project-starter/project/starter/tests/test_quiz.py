"""Tests for utils.quiz: the interactive quiz loop."""

import pytest

from tests.conftest import Output, ScriptedInput
from utils.models import Flashcard, MatchResult
from utils.modes import AdaptiveMode, SequentialMode
from utils.quiz import feedback, run_quiz


def test_presents_fronts_and_scores_answers(
    cards: list[Flashcard], output: Output
) -> None:
    answers = ScriptedInput(
        ["application programming interface", "wrong", "Domain Name Sytem"]
    )
    result = run_quiz(cards, SequentialMode(), ask=answers, show=output)

    assert [a.result for a in result.answers] == [
        MatchResult.CORRECT,
        MatchResult.INCORRECT,
        MatchResult.CLOSE,
    ]
    assert result.missed_cards == [cards[1]]
    assert not result.quit_early
    assert "  API" in output.lines
    assert "  Incorrect. The answer is: Central Processing Unit" in output.lines
    assert answers.prompts == ["Your answer: "] * 3


def test_strict_mode_marks_typos_wrong(cards: list[Flashcard], output: Output) -> None:
    answers = ScriptedInput(["Aplication Programming Interface"])
    result = run_quiz(
        cards[:1], SequentialMode(), ask=answers, show=output, allow_typos=False
    )
    assert result.answers[0].result is MatchResult.INCORRECT


def test_limit_caps_cards(cards: list[Flashcard], output: Output) -> None:
    answers = ScriptedInput(["x", "y", "z"])
    result = run_quiz(cards, SequentialMode(), ask=answers, show=output, limit=2)
    assert result.total == 2
    assert [a.card for a in result.answers] == cards[:2]


def test_invalid_limit_is_rejected(cards: list[Flashcard], output: Output) -> None:
    with pytest.raises(ValueError):
        run_quiz(cards, SequentialMode(), ask=ScriptedInput([]), show=output, limit=0)


@pytest.mark.parametrize("command", [":q", ":QUIT", "  :q  "])
def test_quit_command_ends_early(
    cards: list[Flashcard], output: Output, command: str
) -> None:
    answers = ScriptedInput(["Application Programming Interface", command])
    result = run_quiz(cards, SequentialMode(), ask=answers, show=output)
    assert result.quit_early
    assert result.total == 1


def test_end_of_input_ends_early(cards: list[Flashcard], output: Output) -> None:
    result = run_quiz(cards, SequentialMode(), ask=ScriptedInput([]), show=output)
    assert result.quit_early
    assert result.total == 0


def test_ctrl_c_ends_early(cards: list[Flashcard], output: Output) -> None:
    def interrupt(prompt: str) -> str:
        raise KeyboardInterrupt

    result = run_quiz(cards, SequentialMode(), ask=interrupt, show=output)
    assert result.quit_early


def test_adaptive_requeues_missed_card(cards: list[Flashcard], output: Output) -> None:
    answers = ScriptedInput(
        [
            "wrong",  # API, missed -> requeued
            "Central Processing Unit",
            "Domain Name System",
            "Application Programming Interface",  # API again
        ]
    )
    result = run_quiz(cards, AdaptiveMode(), ask=answers, show=output)
    assert [a.card.front for a in result.answers] == ["API", "CPU", "DNS", "API"]
    assert result.total == 4
    assert result.correct == 3
    assert result.missed_cards == [cards[0]]
    assert "  (This card will come back later.)" in output.lines


def test_adaptive_stops_retrying_after_limit(output: Output) -> None:
    card = Flashcard("Q", "answer")
    answers = ScriptedInput(["no", "no", "no"])
    result = run_quiz([card], AdaptiveMode(max_attempts=2), ask=answers, show=output)
    assert result.total == 2
    assert not result.quit_early


def test_feedback_messages() -> None:
    assert feedback(MatchResult.CORRECT, "x") == "  Correct!"
    assert "close enough" in feedback(MatchResult.CLOSE, "x")
    assert feedback(MatchResult.INCORRECT, "x").endswith("The answer is: x")
