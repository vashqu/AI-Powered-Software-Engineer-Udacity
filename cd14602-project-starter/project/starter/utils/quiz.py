"""The interactive quiz loop.

Input and output are passed in as functions, so the loop can be driven by
the real terminal (``input``/``print``) or by scripted answers in tests.
"""

from collections import deque
from collections.abc import Callable

from utils.matcher import check_answer
from utils.models import AnswerRecord, Flashcard, MatchResult, QuizResult
from utils.modes import QuizMode

#: Typing any of these instead of an answer ends the quiz early.
QUIT_COMMANDS = frozenset({":q", ":quit"})

AskFn = Callable[[str], str]
ShowFn = Callable[[str], None]


def run_quiz(
    cards: list[Flashcard],
    mode: QuizMode,
    ask: AskFn = input,
    show: ShowFn = print,
    allow_typos: bool = True,
    limit: int | None = None,
) -> QuizResult:
    """Quiz the user on ``cards`` and return what happened.

    Args:
        cards: The deck to quiz on.
        mode: Strategy that orders the cards and decides on retries.
        ask: Function that shows a prompt and returns the user's reply.
        show: Function that displays a line of text.
        allow_typos: Accept a one-character slip as a close match.
        limit: Ask at most this many distinct cards (``None`` = all).

    Returns:
        Every answer given. ``quit_early`` is set if the user typed a quit
        command, pressed Ctrl+C, or closed input (Ctrl+D).

    Raises:
        ValueError: If ``limit`` is given and is less than 1.
    """
    if limit is not None and limit < 1:
        raise ValueError("limit must be at least 1")

    ordered = mode.order(cards)
    if limit is not None:
        ordered = ordered[:limit]

    queue: deque[Flashcard] = deque(ordered)
    attempts: dict[Flashcard, int] = {}
    result = QuizResult()

    show(f"Starting {mode.name} quiz: {len(ordered)} card(s). Type :q to quit.")
    while queue:
        card = queue.popleft()
        show("")
        show(f"Question {result.total + 1} ({len(queue)} more queued)")
        show(f"  {card.front}")
        try:
            given = ask("Your answer: ")
        except (EOFError, KeyboardInterrupt):
            show("")
            result.quit_early = True
            break
        if given.strip().lower() in QUIT_COMMANDS:
            result.quit_early = True
            break

        outcome = check_answer(given, card.back, allow_typos=allow_typos)
        result.answers.append(AnswerRecord(card=card, given=given, result=outcome))
        attempts[card] = attempts.get(card, 0) + 1
        show(feedback(outcome, card.back))

        if mode.should_retry(card, outcome.is_correct, attempts[card]):
            queue.append(card)
            show("  (This card will come back later.)")

    return result


def feedback(outcome: MatchResult, expected: str) -> str:
    """Build the feedback line shown after an answer.

    Args:
        outcome: How the answer was judged.
        expected: The correct answer.

    Returns:
        A one-line message.
    """
    if outcome is MatchResult.CORRECT:
        return "  Correct!"
    if outcome is MatchResult.CLOSE:
        return f"  Correct (close enough). Exact answer: {expected}"
    return f"  Incorrect. The answer is: {expected}"
