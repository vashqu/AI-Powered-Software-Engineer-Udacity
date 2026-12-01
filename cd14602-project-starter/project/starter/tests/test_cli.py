"""Tests for utils.cli and main.py: the command-line interface end to end."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from tests.conftest import DATA_DIR, STARTER_DIR, Output, ScriptedInput
from utils.cli import EXIT_ERROR, EXIT_OK, build_parser, main, positive_int

GLOSSARY = str(DATA_DIR / "glossary.json")
BASICS = str(DATA_DIR / "python_basics.json")
BASICS_ANSWERS = ["def", "len", "for", "bool", "except", "int", "dict", "import"]


@pytest.fixture
def progress(tmp_path: Path) -> str:
    """A throwaway progress file so tests never touch the real one."""
    return str(tmp_path / "progress.json")


def run_cli(args: list[str], answers: list[str]) -> tuple[int, Output]:
    """Run ``main`` with scripted answers and return (exit code, output)."""
    out = Output()
    code = main(args, ask=ScriptedInput(answers), show=out)
    return code, out


def test_positive_int() -> None:
    assert positive_int("3") == 3
    for bad in ("0", "-2", "two"):
        with pytest.raises(Exception):
            positive_int(bad)


def test_parser_defaults_and_short_flags() -> None:
    args = build_parser().parse_args(["-m", "adaptive", "-f", "x.json", "-n", "2"])
    assert args.mode == "adaptive"
    assert args.file == Path("x.json")
    assert args.limit == 2
    assert build_parser().parse_args(["-f", "x.json"]).mode == "sequential"


@pytest.mark.parametrize(
    "argv",
    [[], ["-f", GLOSSARY, "-m", "spaced"], ["-f", GLOSSARY, "--limit", "0"]],
)
def test_bad_arguments_exit_with_usage_error(argv: list[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        build_parser().parse_args(argv)
    assert exc.value.code == 2


def test_sequential_quiz_prints_summary(progress: str) -> None:
    code, out = run_cli(
        ["--mode", "sequential", "--file", BASICS, "--progress-file", progress],
        BASICS_ANSWERS,
    )
    assert code == EXIT_OK
    assert "Accuracy        | 100.0%" in out.text
    assert "Missed terms: none" in out.text


def test_missing_file_fails_gracefully(
    progress: str, capsys: pytest.CaptureFixture[str]
) -> None:
    code, _ = run_cli(["-f", "data/nope.json", "--progress-file", progress], [])
    assert code == EXIT_ERROR
    assert "Error: Deck file not found" in capsys.readouterr().err


def test_progress_drives_next_adaptive_run(progress: str) -> None:
    answers = ["wrong", "len", "for", "bool", "except", "int", "dict", "import"]
    run_cli(["-f", BASICS, "--progress-file", progress], answers)
    _, out = run_cli(["-m", "adaptive", "-f", BASICS, "--progress-file", progress], [])
    first_question = out.lines[out.lines.index("Question 1 (7 more queued)") + 1]
    assert first_question == "  Which keyword defines a function?"


def test_no_save_leaves_progress_untouched(progress: str) -> None:
    run_cli(["-f", BASICS, "--no-save", "--progress-file", progress], BASICS_ANSWERS)
    assert not Path(progress).exists()


def test_stats_flag(progress: str) -> None:
    _, empty = run_cli(["-f", BASICS, "--stats", "--progress-file", progress], [])
    assert "No saved progress" in empty.text
    run_cli(["-f", BASICS, "--progress-file", progress], BASICS_ANSWERS)
    code, out = run_cli(["-f", BASICS, "--stats", "--progress-file", progress], [])
    assert code == EXIT_OK
    assert "Sessions: 1 | Answers: 8 | Overall accuracy: 100.0%" in out.text


def test_reverse_limit_and_export(tmp_path: Path, progress: str) -> None:
    export = tmp_path / "missed.json"
    code, out = run_cli(
        [
            "-f",
            GLOSSARY,
            "--reverse",
            "--limit",
            "2",
            "--export-missed",
            str(export),
            "--progress-file",
            progress,
        ],
        ["API", "nope"],
    )
    assert code == EXIT_OK
    assert "  Application Programming Interface" in out.lines
    assert "Total questions | 2" in out.text
    saved = json.loads(export.read_text(encoding="utf-8"))
    # Exported in the deck's original direction, not reversed.
    assert saved == {"cards": [{"front": "CDN", "back": "Content Delivery Network"}]}
    stored = json.loads(Path(progress).read_text(encoding="utf-8"))
    assert all(key.endswith("::reverse") for key in stored["decks"])


def test_export_with_nothing_missed(tmp_path: Path, progress: str) -> None:
    export = tmp_path / "missed.json"
    _, out = run_cli(
        ["-f", BASICS, "--export-missed", str(export), "--progress-file", progress],
        BASICS_ANSWERS,
    )
    assert "No missed cards to export." in out.text
    assert not export.exists()


def test_export_failure_is_reported(
    tmp_path: Path, progress: str, capsys: pytest.CaptureFixture[str]
) -> None:
    blocker = tmp_path / "file.txt"
    blocker.write_text("x", encoding="utf-8")
    code, _ = run_cli(
        [
            "-f",
            BASICS,
            "--export-missed",
            str(blocker / "out.json"),
            "--progress-file",
            progress,
        ],
        ["wrong"],
    )
    assert code == EXIT_ERROR
    assert "Could not write" in capsys.readouterr().err


def test_corrupt_progress_warns_but_quiz_runs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    progress = tmp_path / "progress.json"
    progress.write_text("{oops", encoding="utf-8")
    code, _ = run_cli(["-f", BASICS, "--progress-file", str(progress)], BASICS_ANSWERS)
    assert code == EXIT_OK
    assert "Warning: Ignoring unreadable progress file" in capsys.readouterr().err
    assert json.loads(progress.read_text(encoding="utf-8"))["decks"]


def test_unwritable_progress_is_a_warning(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    blocker = tmp_path / "file.txt"
    blocker.write_text("x", encoding="utf-8")
    code, _ = run_cli(
        ["-f", BASICS, "--progress-file", str(blocker / "p.json")], BASICS_ANSWERS
    )
    assert code == EXIT_OK
    assert "could not save progress" in capsys.readouterr().err


def test_seed_makes_random_mode_repeatable(progress: str) -> None:
    argv = ["-m", "random", "--seed", "4", "-f", GLOSSARY, "--no-save"]
    _, first = run_cli(argv + ["--progress-file", progress], [])
    _, second = run_cli(argv + ["--progress-file", progress], [])
    assert first.lines[:4] == second.lines[:4]


def test_main_py_help_runs_as_script() -> None:
    proc = subprocess.run(
        [sys.executable, "main.py", "--help"],
        cwd=STARTER_DIR,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0
    assert "--mode {adaptive,random,sequential}" in proc.stdout


def test_main_py_missing_file_exit_code(tmp_path: Path) -> None:
    proc = subprocess.run(
        [
            sys.executable,
            "main.py",
            "-f",
            "data/missing.json",
            "--progress-file",
            str(tmp_path / "p.json"),
        ],
        cwd=STARTER_DIR,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == EXIT_ERROR
    assert "Deck file not found" in proc.stderr
    assert "Traceback" not in proc.stderr
