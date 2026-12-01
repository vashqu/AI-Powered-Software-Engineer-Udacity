"""Tests for utils.matcher: answer comparison and typo tolerance."""

import pytest

from utils.matcher import check_answer, edit_distance, normalize
from utils.models import MatchResult


def test_normalize_folds_case_and_whitespace() -> None:
    assert normalize("  Domain   NAME\tSystem ") == "domain name system"


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        ("", "", 0),
        ("abc", "", 3),
        ("", "abc", 3),
        ("kitten", "sitting", 3),
        ("dict", "dcit", 1),  # adjacent swap counts once
        ("import", "imprt", 1),
        ("bool", "bool", 0),
    ],
)
def test_edit_distance(a: str, b: str, expected: int) -> None:
    assert edit_distance(a, b) == expected


@pytest.mark.parametrize(
    ("given", "expected", "result"),
    [
        ("def", "def", MatchResult.CORRECT),
        ("DEF", "def", MatchResult.CORRECT),
        ("  domain name system ", "Domain Name System", MatchResult.CORRECT),
        ("Domain Name Sytem", "Domain Name System", MatchResult.CLOSE),
        ("dcit", "dict", MatchResult.CLOSE),
        ("del", "def", MatchResult.INCORRECT),  # too short for tolerance
        ("Domain Nme Sytem", "Domain Name System", MatchResult.INCORRECT),
        ("", "def", MatchResult.INCORRECT),
        ("   ", "def", MatchResult.INCORRECT),
    ],
)
def test_check_answer(given: str, expected: str, result: MatchResult) -> None:
    assert check_answer(given, expected) is result


def test_strict_mode_rejects_typos() -> None:
    result = check_answer("Domain Name Sytem", "Domain Name System", allow_typos=False)
    assert result is MatchResult.INCORRECT
