"""Tests for utils.modes: the quiz-mode strategies and their factory."""

import random

import pytest

from utils.models import Flashcard
from utils.modes import (
    MODES,
    AdaptiveMode,
    QuizMode,
    RandomMode,
    SequentialMode,
    create_mode,
)
from utils.progress import CardStats


def test_sequential_keeps_file_order(cards: list[Flashcard]) -> None:
    ordered = SequentialMode().order(cards)
    assert ordered == cards
    assert ordered is not cards


def test_random_is_a_permutation_and_seedable(cards: list[Flashcard]) -> None:
    deck = cards * 1 + [Flashcard(str(i), str(i)) for i in range(20)]
    first = RandomMode(random.Random(7)).order(deck)
    second = RandomMode(random.Random(7)).order(deck)
    assert sorted(first, key=lambda c: c.front) == sorted(deck, key=lambda c: c.front)
    assert first == second
    assert first != deck


def test_random_does_not_mutate_input(cards: list[Flashcard]) -> None:
    original = list(cards)
    RandomMode(random.Random(1)).order(cards)
    assert cards == original


def test_non_adaptive_modes_never_retry(cards: list[Flashcard]) -> None:
    for mode in (SequentialMode(), RandomMode()):
        assert mode.should_retry(cards[0], correct=False, attempts=1) is False


def test_adaptive_orders_weakest_first(cards: list[Flashcard]) -> None:
    api, cpu, dns = cards
    history = {
        "API": CardStats(correct=5, incorrect=0),  # mastered
        "DNS": CardStats(correct=1, incorrect=3),  # weak
        # CPU never seen
    }
    assert AdaptiveMode(history).order(cards) == [dns, cpu, api]


def test_adaptive_breaks_rate_ties_by_miss_count() -> None:
    a, b = Flashcard("a", "1"), Flashcard("b", "2")
    history = {"a": CardStats(1, 1), "b": CardStats(3, 3)}
    assert AdaptiveMode(history).order([a, b]) == [b, a]


def test_adaptive_without_history_keeps_file_order(cards: list[Flashcard]) -> None:
    assert AdaptiveMode().order(cards) == cards


def test_adaptive_retries_missed_cards_up_to_limit(cards: list[Flashcard]) -> None:
    mode = AdaptiveMode(max_attempts=2)
    assert mode.should_retry(cards[0], correct=False, attempts=1)
    assert not mode.should_retry(cards[0], correct=False, attempts=2)
    assert not mode.should_retry(cards[0], correct=True, attempts=1)


def test_adaptive_rejects_bad_attempt_limit() -> None:
    with pytest.raises(ValueError):
        AdaptiveMode(max_attempts=0)


@pytest.mark.parametrize("name", ["sequential", "random", "adaptive", " Adaptive "])
def test_factory_builds_each_mode(name: str) -> None:
    mode = create_mode(name)
    assert isinstance(mode, QuizMode)
    assert mode.name == name.strip().lower()


def test_factory_passes_options(cards: list[Flashcard]) -> None:
    history = {"DNS": CardStats(0, 1)}
    adaptive = create_mode("adaptive", history=history)
    assert adaptive.order(cards)[0].front == "DNS"
    seeded = create_mode("random", rng=random.Random(3))
    assert seeded.order(cards) == RandomMode(random.Random(3)).order(cards)


def test_factory_rejects_unknown_mode() -> None:
    with pytest.raises(ValueError, match="Unknown mode 'spaced'"):
        create_mode("spaced")


def test_registry_matches_mode_names() -> None:
    assert all(cls.name == key for key, cls in MODES.items())
