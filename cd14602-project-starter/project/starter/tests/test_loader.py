"""Tests for utils.loader: data ingestion and validation."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from tests.conftest import DATA_DIR
from utils.loader import DeckLoadError, load_deck, parse_deck, save_deck
from utils.models import Flashcard

WriteJson = Callable[[Any, str], Path]


def test_loads_array_format_sample_deck() -> None:
    cards = load_deck(DATA_DIR / "glossary.json")
    assert len(cards) == 10
    assert cards[0] == Flashcard("API", "Application Programming Interface")


def test_loads_object_format_sample_deck() -> None:
    cards = load_deck(DATA_DIR / "python_basics.json")
    assert len(cards) == 8
    assert cards[0].back == "def"


def test_strips_whitespace(write_json: WriteJson) -> None:
    path = write_json([{"front": "  Q ", "back": " A\n"}], "deck.json")
    assert load_deck(path) == [Flashcard("Q", "A")]


def test_extra_keys_are_ignored(write_json: WriteJson) -> None:
    path = write_json([{"front": "Q", "back": "A", "hint": "x"}], "deck.json")
    assert load_deck(path) == [Flashcard("Q", "A")]


def test_missing_file_lists_available_decks(tmp_path: Path) -> None:
    (tmp_path / "real.json").write_text("[]", encoding="utf-8")
    with pytest.raises(DeckLoadError) as exc:
        load_deck(tmp_path / "missing.json")
    message = str(exc.value)
    assert "Deck file not found" in message
    assert "real.json" in message


def test_missing_file_in_missing_folder(tmp_path: Path) -> None:
    with pytest.raises(DeckLoadError, match="Deck file not found"):
        load_deck(tmp_path / "nowhere" / "deck.json")


def test_directory_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(DeckLoadError, match="directory"):
        load_deck(tmp_path)


def test_malformed_json_reports_position(tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_text('[{"front": "Q", "back": }]', encoding="utf-8")
    with pytest.raises(DeckLoadError, match=r"not valid JSON \(line 1"):
        load_deck(path)


def test_non_utf8_file_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "latin1.json"
    path.write_bytes(b"\xff\xfe\x00bad")
    with pytest.raises(DeckLoadError, match="Could not read"):
        load_deck(path)


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ({"deck": []}, "must have a 'cards' key"),
        ({"cards": "nope"}, "expected a list of cards, got str"),
        ("just text", "expected a list of cards, got str"),
        ([], "no cards"),
        ({"cards": []}, "no cards"),
        (["front/back"], "card 1 must be an object"),
        ([{"front": "Q"}], "card 1 needs a non-empty text 'back'"),
        ([{"back": "A"}], "card 1 needs a non-empty text 'front'"),
        ([{"front": "Q", "back": "   "}], "'back'"),
        ([{"front": 42, "back": "A"}], "'front'"),
        (
            [{"front": "Q", "back": "A"}, {"front": "q", "back": "B"}],
            "card 2 repeats the front 'q'",
        ),
    ],
)
def test_invalid_structures_are_rejected(data: Any, message: str) -> None:
    with pytest.raises(DeckLoadError, match=message):
        parse_deck(data)


def test_error_message_names_the_file(write_json: WriteJson) -> None:
    path = write_json([{"front": "Q"}], "broken.json")
    with pytest.raises(DeckLoadError, match="broken.json: card 1"):
        load_deck(path)


def test_save_then_load_round_trip(tmp_path: Path, cards: list[Flashcard]) -> None:
    path = save_deck(cards, tmp_path / "out" / "missed.json")
    assert json.loads(path.read_text(encoding="utf-8"))["cards"][0]["front"] == "API"
    assert load_deck(path) == cards


def test_save_to_unwritable_location(tmp_path: Path, cards: list[Flashcard]) -> None:
    blocker = tmp_path / "file.txt"
    blocker.write_text("x", encoding="utf-8")
    with pytest.raises(DeckLoadError, match="Could not write"):
        save_deck(cards, blocker / "deck.json")
