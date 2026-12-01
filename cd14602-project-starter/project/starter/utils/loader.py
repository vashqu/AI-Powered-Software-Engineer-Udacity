"""Load and save flashcard decks stored as JSON.

Two layouts are accepted:

* a top-level array: ``[{"front": "...", "back": "..."}, ...]``
* an object wrapper: ``{"cards": [{"front": "...", "back": "..."}, ...]}``
"""

import json
from pathlib import Path
from typing import Any

from utils.models import Flashcard


class DeckLoadError(Exception):
    """Raised when a deck file cannot be read or is not a valid deck."""


def load_deck(path: str | Path) -> list[Flashcard]:
    """Load and validate a flashcard deck from a JSON file.

    Args:
        path: Location of the JSON deck file.

    Returns:
        The cards in file order.

    Raises:
        DeckLoadError: If the file is missing, unreadable, not valid JSON,
            or does not match the deck structure.
    """
    deck_path = Path(path)
    if not deck_path.exists():
        raise DeckLoadError(_missing_file_message(deck_path))
    if not deck_path.is_file():
        raise DeckLoadError(f"'{deck_path}' is a directory, not a deck file.")

    try:
        raw = deck_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise DeckLoadError(f"Could not read '{deck_path}': {exc}") from exc

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise DeckLoadError(
            f"'{deck_path}' is not valid JSON "
            f"(line {exc.lineno}, column {exc.colno}): {exc.msg}"
        ) from exc

    return parse_deck(data, source=str(deck_path))


def parse_deck(data: Any, source: str = "deck") -> list[Flashcard]:
    """Validate already-decoded JSON data and turn it into cards.

    Args:
        data: The decoded JSON value.
        source: A name for the deck, used in error messages.

    Returns:
        The validated cards.

    Raises:
        DeckLoadError: If the structure is wrong, a card is malformed,
            the deck is empty, or two cards share the same front.
    """
    if isinstance(data, dict):
        if "cards" not in data:
            raise DeckLoadError(
                f"{source}: a JSON object deck must have a 'cards' key "
                "holding a list of cards."
            )
        entries = data["cards"]
    else:
        entries = data

    if not isinstance(entries, list):
        raise DeckLoadError(
            f"{source}: expected a list of cards, got {type(entries).__name__}."
        )
    if not entries:
        raise DeckLoadError(f"{source}: the deck has no cards.")

    cards: list[Flashcard] = []
    seen_fronts: set[str] = set()
    for index, entry in enumerate(entries, start=1):
        card = _parse_card(entry, index, source)
        key = card.front.casefold()
        if key in seen_fronts:
            raise DeckLoadError(
                f"{source}: card {index} repeats the front '{card.front}'."
            )
        seen_fronts.add(key)
        cards.append(card)
    return cards


def save_deck(cards: list[Flashcard], path: str | Path) -> Path:
    """Write cards to ``path`` in the ``{"cards": [...]}`` layout.

    Args:
        cards: The cards to write.
        path: Destination file. Parent folders are created if needed.

    Returns:
        The path that was written.

    Raises:
        DeckLoadError: If the file cannot be written.
    """
    out_path = Path(path)
    payload = {"cards": [{"front": c.front, "back": c.back} for c in cards]}
    try:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    except OSError as exc:
        raise DeckLoadError(f"Could not write '{out_path}': {exc}") from exc
    return out_path


def _parse_card(entry: Any, index: int, source: str) -> Flashcard:
    """Validate one card entry.

    Args:
        entry: The decoded JSON value for the card.
        index: 1-based position of the card, for error messages.
        source: Deck name, for error messages.

    Returns:
        The validated card with surrounding whitespace removed.

    Raises:
        DeckLoadError: If the entry is not an object with non-empty
            string ``front`` and ``back`` fields.
    """
    if not isinstance(entry, dict):
        raise DeckLoadError(
            f"{source}: card {index} must be an object with 'front' and "
            f"'back', got {type(entry).__name__}."
        )
    values: dict[str, str] = {}
    for key in ("front", "back"):
        value = entry.get(key)
        if not isinstance(value, str) or not value.strip():
            raise DeckLoadError(
                f"{source}: card {index} needs a non-empty text '{key}' field."
            )
        values[key] = value.strip()
    return Flashcard(front=values["front"], back=values["back"])


def _missing_file_message(deck_path: Path) -> str:
    """Build a helpful message for a deck path that does not exist.

    Args:
        deck_path: The path the user asked for.

    Returns:
        A message that names the path and lists nearby JSON decks.
    """
    message = f"Deck file not found: '{deck_path}'."
    folder = deck_path.parent if deck_path.parent.is_dir() else None
    if folder is not None:
        options = sorted(p.name for p in folder.glob("*.json"))
        if options:
            message += f" Decks in '{folder}': {', '.join(options)}."
    return message
