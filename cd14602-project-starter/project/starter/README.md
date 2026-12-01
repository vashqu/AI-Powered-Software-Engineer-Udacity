# Flashcard Quizzer

A command-line study tool that loads flashcards from a JSON file and quizzes you in **sequential**, **random** or **adaptive** order. Adaptive mode remembers which cards you got wrong in earlier sessions and asks those first.

Built for Project 4 of Udacity's **AI Powered Software Engineer** course by directing an AI coding agent (Claude Code), then reviewing, testing and refining what it produced. The collaboration is documented in [docs/ai_edit_log.md](docs/ai_edit_log.md) and [docs/report.md](docs/report.md).

## Features

**Core**

- **Deck loading with validation.** Reads both JSON layouts (`[...]` and `{"cards": [...]}`) and rejects bad decks with a one-line message that names the file and the card: missing file, malformed JSON, missing `front`/`back`, empty deck, duplicate fronts. Nothing crashes with a traceback.
- **Quiz loop.** Shows the front, reads your answer, compares it to the back case-insensitively (extra spaces ignored) and says *Correct* or *Incorrect* with the right answer.
- **Three quiz modes (Strategy pattern).**
  - `sequential`: cards 1 to n in file order.
  - `random`: the deck shuffled (`--seed` makes it repeatable).
  - `adaptive`: cards ranked by your past miss rate, weakest first. A card you miss is asked once more at the end of the session.
- **Summary table** at the end: total questions, correct, incorrect, accuracy %, and the list of missed terms.

**Extra features**

| Feature | Flag | What it does |
|---|---|---|
| Persistent progress | *(on by default)*, `--no-save`, `--progress-file` | Saves right/wrong counts per card to `~/.flashcard_quizzer/progress.json`, which is what adaptive mode ranks by. A damaged file is ignored with a warning, never a crash. |
| Progress report | `--stats` | Shows sessions, overall accuracy, last session and a per-card table, weakest first. |
| Typo tolerance | `--strict` to disable | One slip (wrong, missing, extra or swapped letter) in answers of 4+ characters counts as correct, with the exact answer shown. Short answers like `def` must be exact. |
| Export missed cards | `--export-missed PATH` | Writes the cards you missed to a new deck you can drill later. |
| Session length | `-n`, `--limit N` | Ask at most N cards. In adaptive mode, that's your N weakest. |
| Reverse mode | `-r`, `--reverse` | Shows the back and asks for the front. Progress is tracked separately per direction. |
| Quit any time | type `:q`, Ctrl+C or Ctrl+D | Ends the quiz early and still shows the summary. |

## Installation

Requires **Python 3.10+**. The app itself uses only the standard library. `requirements.txt` holds the test and quality tools.

```bash
cd cd14602-project-starter/project/starter
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
python -m pip install -r requirements.txt
```

## Usage

```bash
python main.py --help
python main.py --mode sequential --file data/glossary.json
python main.py -m adaptive -f data/python_basics.json
python main.py -m random -f data/glossary.json --limit 5 --reverse
python main.py -f data/python_basics.json --stats
python main.py -m adaptive -f data/glossary.json --export-missed data/to_review.json
```

Example session:

```text
$ python main.py -m sequential -f data/python_basics.json
Starting sequential quiz: 8 card(s). Type :q to quit.

Question 1 (7 more queued)
  Which keyword defines a function?
Your answer: def
  Correct!

Question 2 (6 more queued)
  Which built-in function returns the length of a list?
Your answer: size
  Incorrect. The answer is: len
...

Quiz summary
+-----------------+-------+
| Metric          | Value |
+-----------------+-------+
| Total questions | 8     |
| Correct         | 6     |
| Incorrect       | 2     |
| Accuracy        | 75.0% |
+-----------------+-------+

Missed terms (2):
  - Which built-in function returns the length of a list? -> len
  - Which mutable built-in type stores key-value pairs? -> dict
```

Exit codes: `0` success, `1` deck could not be loaded or export failed, `2` invalid arguments.

### Deck format

Either layout works. Each card needs non-empty text `front` and `back`. Other keys are ignored.

```json
[{"front": "API", "back": "Application Programming Interface"}]
```

```json
{"cards": [{"front": "Which keyword defines a function?", "back": "def"}]}
```

Sample decks live in [data/](data/): `glossary.json` (10 tech acronyms, array layout) and `python_basics.json` (8 Python questions, object layout).

## Architecture

```text
starter/
├── main.py              # Entry point: calls utils.cli.main()
├── utils/
│   ├── models.py        # Flashcard, MatchResult, AnswerRecord, QuizResult (pure data)
│   ├── loader.py        # load_deck / parse_deck / save_deck + DeckLoadError
│   ├── matcher.py       # normalize, edit_distance, check_answer (typo tolerance)
│   ├── modes.py         # Strategy: QuizMode → Sequential/Random/Adaptive; Factory: create_mode
│   ├── progress.py      # ProgressStore: per-card stats + session history in JSON
│   ├── quiz.py          # run_quiz: the loop, with injected input/output functions
│   ├── summary.py       # Summary table, missed list, --stats report
│   └── cli.py           # argparse + wiring; the only module that touches stdin/stderr
├── tests/               # pytest suite, one file per module
├── data/                # Sample decks
└── docs/                # AI edit log, final report, pattern reference
```

Each module has one job. `quiz.py` never reads files, `loader.py` never prints, and only `cli.py` knows about argparse.

- **Strategy pattern:** `QuizMode` defines `order(cards)` and `should_retry(...)`. The quiz loop only talks to that interface, so it has no `if mode == ...` branches.
- **Factory + registry:** `create_mode(name)` looks the name up in `MODES` and calls the class's `from_options()`. A new mode is one class plus one registry line, and the `--mode` choices update automatically.
- **Dependency injection:** `run_quiz` and `cli.main` take `ask`/`show` functions, and `RandomMode` takes an `rng`. That's what makes the interactive parts unit-testable.

## Testing and quality checks

From `cd14602-project-starter/project/starter`:

```bash
python -m pytest --cov=. --cov-report=html   # 109 tests, ~99% coverage (fails below 80%)
python -m black --check .
python -m isort --check-only .
python -m flake8 .
python -m mypy .                              # untyped defs are disallowed
```

Running `pytest` from the **repository root** also runs this suite (see the root `pytest.ini`), and GitHub Actions runs all five checks on Python 3.10 and 3.12.

| Test file | What it covers |
|---|---|
| `test_loader.py` | Both JSON layouts, whitespace trimming, missing file (with deck suggestions), directory, bad JSON with line/column, non-UTF-8, 11 malformed structures, save/load round-trip, unwritable export |
| `test_matcher.py` | Case and whitespace folding, edit distance incl. adjacent swaps, close vs. incorrect, short-answer rule, `--strict` |
| `test_modes.py` | Each strategy's ordering, seeded shuffle, adaptive ranking and tie-breaks, retry limit, factory and registry |
| `test_quiz.py` | Scoring and feedback, `--limit`, `:q`/EOF/Ctrl+C exits, adaptive re-queue and its cap |
| `test_progress.py` | Save/reload, history cap, per-direction keys, corrupt or odd-shaped progress files |
| `test_summary.py` | Table layout, summary numbers, missed list, stats ordering |
| `test_cli.py` | Real CLI flows: progress feeding the next adaptive run, `--stats`, `--reverse` + `--limit` + export, warnings, and `main.py` run as a subprocess |

## Built with

- Python 3 standard library (`argparse`, `json`, `dataclasses`, `pathlib`)
- [pytest](https://docs.pytest.org/) and [pytest-cov](https://pytest-cov.readthedocs.io/) for tests and coverage
- [black](https://black.readthedocs.io/), [isort](https://pycqa.github.io/isort/), [flake8](https://flake8.pycqa.org/), [mypy](https://mypy-lang.org/) for quality checks
- [Claude Code](https://claude.com/claude-code) as the AI pair programmer

## License

[License](../../LICENSE.txt)
