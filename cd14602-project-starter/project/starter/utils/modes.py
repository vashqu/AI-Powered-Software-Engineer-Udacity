"""Quiz modes, implemented with the Strategy pattern.

Each mode decides two things:

* the order in which cards are asked (``order``), and
* whether a card just answered should be asked again later in the same
  session (``should_retry``).

The quiz loop only talks to the ``QuizMode`` interface, so adding a mode
means adding a class and registering it in ``MODES``; the loop never changes.
"""

import random
from abc import ABC, abstractmethod
from collections.abc import Mapping

from utils.models import Flashcard
from utils.progress import CardStats


class QuizMode(ABC):
    """Interface every quiz mode implements."""

    #: Name used on the command line.
    name: str = ""

    @classmethod
    def from_options(
        cls,
        history: Mapping[str, CardStats] | None = None,
        rng: random.Random | None = None,
    ) -> "QuizMode":
        """Build the mode from the options the CLI can supply.

        Each mode takes only what it needs; the default takes nothing.

        Args:
            history: Saved per-card stats.
            rng: Random source.

        Returns:
            A new instance of the mode.
        """
        return cls()

    @abstractmethod
    def order(self, cards: list[Flashcard]) -> list[Flashcard]:
        """Return the cards in the order they should be asked.

        Args:
            cards: The deck. Implementations must not mutate it.

        Returns:
            A new list holding the same cards.
        """

    def should_retry(self, card: Flashcard, correct: bool, attempts: int) -> bool:
        """Decide whether to ask ``card`` again at the end of the queue.

        Args:
            card: The card just answered.
            correct: Whether the answer was accepted.
            attempts: How many times the card has been asked so far.

        Returns:
            False by default; adaptive modes override this.
        """
        return False


class SequentialMode(QuizMode):
    """Ask cards in file order, 1 to n."""

    name = "sequential"

    def order(self, cards: list[Flashcard]) -> list[Flashcard]:
        """Return the cards unchanged, in file order.

        Args:
            cards: The deck.

        Returns:
            A copy of ``cards``.
        """
        return list(cards)


class RandomMode(QuizMode):
    """Ask every card once, in shuffled order."""

    name = "random"

    def __init__(self, rng: random.Random | None = None) -> None:
        """Create the mode.

        Args:
            rng: Random source; pass a seeded one for repeatable order.
        """
        self._rng = rng or random.Random()

    @classmethod
    def from_options(
        cls,
        history: Mapping[str, CardStats] | None = None,
        rng: random.Random | None = None,
    ) -> "RandomMode":
        """Build the mode with the given random source.

        Args:
            history: Ignored.
            rng: Random source.

        Returns:
            A new ``RandomMode``.
        """
        return cls(rng)

    def order(self, cards: list[Flashcard]) -> list[Flashcard]:
        """Return a shuffled copy of the deck.

        Args:
            cards: The deck.

        Returns:
            The same cards in random order.
        """
        shuffled = list(cards)
        self._rng.shuffle(shuffled)
        return shuffled


class AdaptiveMode(QuizMode):
    """Ask the cards the user struggles with most, first.

    Cards are ranked by their past miss rate (from saved progress), then
    by raw miss count. Cards never seen before come after known-weak cards
    but before cards the user always gets right. Within the session, a
    missed card is re-queued until it has been asked ``max_attempts`` times.
    """

    name = "adaptive"

    def __init__(
        self,
        history: Mapping[str, CardStats] | None = None,
        max_attempts: int = 2,
    ) -> None:
        """Create the mode.

        Args:
            history: Past results keyed by card front.
            max_attempts: Upper limit on how often one card is asked in a
                session, so a hard card cannot trap the user in a loop.

        Raises:
            ValueError: If ``max_attempts`` is less than 1.
        """
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        self._history = dict(history or {})
        self._max_attempts = max_attempts

    @classmethod
    def from_options(
        cls,
        history: Mapping[str, CardStats] | None = None,
        rng: random.Random | None = None,
    ) -> "AdaptiveMode":
        """Build the mode from saved history.

        Args:
            history: Saved per-card stats.
            rng: Ignored.

        Returns:
            A new ``AdaptiveMode``.
        """
        return cls(history)

    def order(self, cards: list[Flashcard]) -> list[Flashcard]:
        """Return the deck sorted weakest-first.

        Args:
            cards: The deck.

        Returns:
            The cards ranked by miss rate; ties keep file order.
        """
        return sorted(cards, key=self._priority)

    def should_retry(self, card: Flashcard, correct: bool, attempts: int) -> bool:
        """Re-ask a missed card until it hits the attempt limit.

        Args:
            card: The card just answered.
            correct: Whether the answer was accepted.
            attempts: How many times the card has been asked so far.

        Returns:
            True if the card was missed and may be asked again.
        """
        return not correct and attempts < self._max_attempts

    def _priority(self, card: Flashcard) -> tuple[float, int]:
        """Sort key: lower sorts first.

        Args:
            card: The card to rank.

        Returns:
            ``(-miss_rate, -misses)`` for seen cards. Unseen cards get a
            rate of 0.5 so they land between weak and mastered cards.
        """
        stats = self._history.get(card.front)
        if stats is None or stats.attempts == 0:
            return (-0.5, 0)
        return (-stats.miss_rate, -stats.incorrect)


#: Registry used by ``create_mode`` and the CLI ``--mode`` choices.
MODES: dict[str, type[QuizMode]] = {
    SequentialMode.name: SequentialMode,
    RandomMode.name: RandomMode,
    AdaptiveMode.name: AdaptiveMode,
}


def create_mode(
    name: str,
    history: Mapping[str, CardStats] | None = None,
    rng: random.Random | None = None,
) -> QuizMode:
    """Factory: build a quiz mode from its command-line name.

    Args:
        name: One of the keys of ``MODES`` (case-insensitive).
        history: Saved per-card stats, used by adaptive mode.
        rng: Random source, used by random mode.

    Returns:
        A ready-to-use ``QuizMode``.

    Raises:
        ValueError: If ``name`` is not a known mode.
    """
    mode_class = MODES.get(name.strip().lower())
    if mode_class is None:
        raise ValueError(
            f"Unknown mode '{name}'. Choose one of: {', '.join(sorted(MODES))}."
        )
    return mode_class.from_options(history=history, rng=rng)
