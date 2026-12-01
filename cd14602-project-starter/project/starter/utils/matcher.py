"""Compare a typed answer with a card's expected answer."""

from utils.models import MatchResult

#: Answers shorter than this must match exactly; a one-letter slip in
#: "def" vs "del" changes the meaning, so short answers get no tolerance.
MIN_LENGTH_FOR_TYPOS = 4


def normalize(text: str) -> str:
    """Normalise text for comparison.

    Case is folded and runs of whitespace collapse to single spaces.

    Args:
        text: Raw text.

    Returns:
        The normalised text.
    """
    return " ".join(text.split()).casefold()


def edit_distance(a: str, b: str) -> int:
    """Return the optimal-string-alignment (Damerau) distance.

    Like Levenshtein distance, but swapping two adjacent characters
    ("dcit" for "dict") counts as one edit instead of two, because that is
    the most common kind of typing slip.

    Args:
        a: First string.
        b: Second string.

    Returns:
        The minimum number of insertions, deletions, substitutions or
        adjacent transpositions needed to turn ``a`` into ``b``.
    """
    rows, cols = len(a) + 1, len(b) + 1
    dist = [[0] * cols for _ in range(rows)]
    for i in range(rows):
        dist[i][0] = i
    for j in range(cols):
        dist[0][j] = j
    for i in range(1, rows):
        for j in range(1, cols):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            dist[i][j] = min(
                dist[i - 1][j] + 1,
                dist[i][j - 1] + 1,
                dist[i - 1][j - 1] + cost,
            )
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                dist[i][j] = min(dist[i][j], dist[i - 2][j - 2] + 1)
    return dist[-1][-1]


def check_answer(given: str, expected: str, allow_typos: bool = True) -> MatchResult:
    """Judge a user's answer.

    Args:
        given: What the user typed.
        expected: The card's answer.
        allow_typos: If True, a single-character slip in an answer of at
            least ``MIN_LENGTH_FOR_TYPOS`` characters counts as ``CLOSE``.

    Returns:
        ``CORRECT`` for a case-insensitive match, ``CLOSE`` for a tolerated
        typo, otherwise ``INCORRECT``.
    """
    answer = normalize(given)
    target = normalize(expected)
    if not answer:
        return MatchResult.INCORRECT
    if answer == target:
        return MatchResult.CORRECT
    if (
        allow_typos
        and len(target) >= MIN_LENGTH_FOR_TYPOS
        and edit_distance(answer, target) == 1
    ):
        return MatchResult.CLOSE
    return MatchResult.INCORRECT
