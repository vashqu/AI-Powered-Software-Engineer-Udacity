"""Text formatting for the end-of-quiz summary and the ``--stats`` report."""

from collections.abc import Mapping, Sequence

from utils.models import Flashcard, QuizResult
from utils.progress import CardStats, SessionSummary


def format_table(headers: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    """Render rows as a plain-text table with a header and borders.

    Args:
        headers: Column titles.
        rows: Cell values; every row must have ``len(headers)`` cells.

    Returns:
        The table as a multi-line string.

    Raises:
        ValueError: If a row has the wrong number of cells.
    """
    for row in rows:
        if len(row) != len(headers):
            raise ValueError(
                f"Row {list(row)} has {len(row)} cells, expected {len(headers)}."
            )
    widths = [max(len(str(cell)) for cell in column) for column in zip(headers, *rows)]
    border = "+" + "+".join("-" * (w + 2) for w in widths) + "+"

    def line(cells: Sequence[str]) -> str:
        """Render one table row."""
        padded = (f" {str(c):<{w}} " for c, w in zip(cells, widths))
        return "|" + "|".join(padded) + "|"

    parts = [border, line(headers), border]
    parts.extend(line(row) for row in rows)
    parts.append(border)
    return "\n".join(parts)


def format_summary(result: QuizResult) -> str:
    """Build the end-of-quiz summary.

    Args:
        result: The finished quiz.

    Returns:
        A summary table (total questions, correct, accuracy) followed by
        the list of missed terms.
    """
    rows = [
        ["Total questions", str(result.total)],
        ["Correct", str(result.correct)],
        ["Incorrect", str(result.total - result.correct)],
        ["Accuracy", f"{result.accuracy:.1f}%"],
    ]
    lines = ["", "Quiz summary"]
    if result.quit_early:
        lines[1] += " (quiz ended early)"
    lines.append(format_table(["Metric", "Value"], rows))
    lines.append("")
    lines.append(format_missed(result.missed_cards))
    return "\n".join(lines)


def format_missed(missed: Sequence[Flashcard]) -> str:
    """List the cards the user got wrong.

    Args:
        missed: Cards missed at least once.

    Returns:
        A heading plus one ``front -> back`` line per card, or a short
        congratulation if nothing was missed.
    """
    if not missed:
        return "Missed terms: none. Well done!"
    lines = [f"Missed terms ({len(missed)}):"]
    lines.extend(f"  - {card.front} -> {card.back}" for card in missed)
    return "\n".join(lines)


def format_stats(
    deck_name: str,
    cards: Sequence[Flashcard],
    stats: Mapping[str, CardStats],
    sessions: Sequence[SessionSummary],
) -> str:
    """Build the ``--stats`` report for one deck.

    Args:
        deck_name: Name shown in the heading.
        cards: Cards currently in the deck (stats for removed cards are
            not shown).
        stats: Saved per-card stats keyed by front.
        sessions: Saved sessions, oldest first.

    Returns:
        A history overview and a per-card table, weakest cards first.
    """
    if not sessions:
        return f"No saved progress for '{deck_name}' yet. Take a quiz first!"

    total = sum(s.total for s in sessions)
    correct = sum(s.correct for s in sessions)
    overall = 100.0 * correct / total if total else 0.0
    last = sessions[-1]
    lines = [
        f"Progress for '{deck_name}'",
        f"Sessions: {len(sessions)} | Answers: {total} | "
        f"Overall accuracy: {overall:.1f}%",
        f"Last session: {last.date} ({last.accuracy:.1f}%)",
        "",
    ]

    def weakness(card: Flashcard) -> tuple[float, int]:
        """Sort key: highest miss rate first."""
        s = stats.get(card.front, CardStats())
        return (-s.miss_rate, -s.incorrect)

    rows = []
    for card in sorted(cards, key=weakness):
        s = stats.get(card.front, CardStats())
        rate = f"{100 * (1 - s.miss_rate):.0f}%" if s.attempts else "-"
        rows.append([card.front, str(s.correct), str(s.incorrect), rate])
    lines.append(format_table(["Card", "Right", "Wrong", "Accuracy"], rows))
    return "\n".join(lines)
