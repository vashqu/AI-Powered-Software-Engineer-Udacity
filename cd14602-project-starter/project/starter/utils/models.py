"""Plain data types shared across the Flashcard Quizzer modules."""

from dataclasses import dataclass, field
from enum import Enum


@dataclass(frozen=True)
class Flashcard:
    """A single question/answer pair.

    Attributes:
        front: The prompt shown to the user.
        back: The expected answer.
    """

    front: str
    back: str

    def reversed(self) -> "Flashcard":
        """Return a new card with front and back swapped.

        Returns:
            A ``Flashcard`` whose prompt is this card's answer.
        """
        return Flashcard(front=self.back, back=self.front)


class MatchResult(Enum):
    """How a user's answer compares to the expected answer."""

    CORRECT = "correct"
    CLOSE = "close"
    INCORRECT = "incorrect"

    @property
    def is_correct(self) -> bool:
        """Whether this result counts as a correct answer."""
        return self is not MatchResult.INCORRECT


@dataclass(frozen=True)
class AnswerRecord:
    """The outcome of asking one card once.

    Attributes:
        card: The card that was asked.
        given: The raw text the user typed.
        result: How the answer was judged.
    """

    card: Flashcard
    given: str
    result: MatchResult


@dataclass
class QuizResult:
    """Everything that happened during one quiz session.

    Attributes:
        answers: Every answer in the order it was given.
        quit_early: True if the user stopped before the deck ran out.
    """

    answers: list[AnswerRecord] = field(default_factory=list)
    quit_early: bool = False

    @property
    def total(self) -> int:
        """Number of questions answered."""
        return len(self.answers)

    @property
    def correct(self) -> int:
        """Number of answers judged correct (including close matches)."""
        return sum(1 for a in self.answers if a.result.is_correct)

    @property
    def accuracy(self) -> float:
        """Percentage of correct answers, or 0.0 if nothing was answered."""
        if self.total == 0:
            return 0.0
        return 100.0 * self.correct / self.total

    @property
    def missed_cards(self) -> list[Flashcard]:
        """Unique cards answered wrong at least once, in first-miss order."""
        missed: list[Flashcard] = []
        for answer in self.answers:
            if not answer.result.is_correct and answer.card not in missed:
                missed.append(answer.card)
        return missed
