# AI Edit Log: Flashcard Quizzer

**Author:** Vasilis (vashqu on GitHub)
**AI tool:** Claude Code (Claude Opus 5.5), run in VS Code
**Prompting method:** Every request uses XML-structured prompting. `<context>`, `<task>`, `<requirements>`, `<constraints>` and `<output>` are separate tags, so the agent can't mix up background with instructions and every requirement can be checked off afterwards.

Each entry records the prompt, what the AI produced, what was wrong or missing, and what I changed. Problems were caught by running the tools (black, isort, flake8, mypy, pytest), by running the real CLI, or by reading the code.

---

## Entry 1: 2026-12-01, Scoping the project and design decisions

**Context:** I had just cloned the Udacity starter into my course portfolio repo. The clone included five lesson folders I didn't need and its own nested `.git`, which stopped the parent repo from tracking the files. Before writing code I wanted the agent to read the spec and confirm the plan with me.

**Prompt/Request:**

```xml
<context>
  Portfolio repo with projects 1-3 already committed. New folder
  cd14602-project-starter/ is a fresh clone of the Udacity starter.
  The project spec is in project/starter/README.md.
</context>
<task>
  Clean the folder so only the project remains, read the starter README,
  and plan the Flashcard Quizzer CLI.
</task>
<requirements>
  - JSON ingestion with structure validation; missing file fails gracefully
  - Quiz loop: show front, read input, case-insensitive compare, feedback
  - Modes: sequential, random, adaptive (prioritise previously-wrong cards)
  - Summary: total questions, accuracy %, missed terms
  - Strategy pattern for modes, type hints everywhere, pytest >= 80% coverage
  - At least 3 features beyond the basics
</requirements>
<constraints>
  - Do not modify projects 1-3
  - `pytest` run from the repo root must run THIS project, not project 1
  - If you need my input, ask multiple-choice questions with a recommendation
</constraints>
```

**AI Response:** The agent deleted the lesson folders and the nested `.git`, and noted that the starter's `requirements.txt` listed packages the app would never use. It then asked me four multiple-choice questions with recommendations:

1. Should adaptive history persist across runs or last only one session?
2. Which extra features to build?
3. What name to put on the report?
4. What to do with git at the end?

**Changes Made:**

- Picked **persistent** adaptive history. "Previously got wrong" should include yesterday's session, not just the last five minutes.
- Picked all three recommended feature bundles (five features in total), not the minimum of three.
- Overrode the suggested report name ("vashqu") with my own wording.
- Overrode the recommended git option ("commit, then ask to push") with **leave uncommitted**, so I can review the full diff myself first.

**Reasoning:** The agent's defaults were sensible, but the git and naming choices are mine to make. Being asked made the trade-offs explicit, especially that session-only adaptive mode would be simpler but much less useful.

**Outcome:** A clean folder and a written-down set of decisions that every later prompt could refer to.

**Lessons Learned:** Asking the agent to interview me *before* coding surfaced an ambiguity in the spec ("previously" = this session or ever?) that would otherwise have been decided silently.

---

## Entry 2: 2026-12-01, Tooling config and dependency trimming

**Context:** Setting up the quality gates (black, isort, flake8, mypy, pytest-cov) before any app code existed.

**Prompt/Request:**

```xml
<task>Configure the quality tools for the starter project.</task>
<requirements>
  - pytest finds tests/ and can import utils/ without installing a package
  - coverage fails the run below 80%
  - mypy rejects functions without type hints
  - black and flake8 agree on an 88-character line length
</requirements>
<constraints>
  - Keep requirements.txt to what the project really uses (no phantom deps)
  - Do not lint the virtual environment
</constraints>
```

**AI Response:** Created `pyproject.toml` (pytest, coverage, black, isort, mypy with `disallow_untyped_defs`) and `.flake8`. It cut `requirements.txt` from 14 packages to 6, removing `click`, `pydantic`, `requests`, `sphinx`, `sphinx-rtd-theme`, `pre-commit`, `bandit` and `safety`, none of which the app imports.

**What went wrong:** The first full check run failed:

```text
== black
would reformat utils/summary.py
1 file would be reformatted, 10 files would be left unchanged.
== isort
ERROR: .claude/commands/debug-help Imports are incorrectly sorted and/or formatted.
ERROR: .claude/commands/review-code Imports are incorrectly sorted and/or formatted.
...
```

isort was scanning the course-provided Claude slash-command scripts in `.claude/commands/`. They're Python files without a `.py` extension and aren't part of the app.

**Changes Made:**

- Added `extend_skip = [".claude"]` to the isort config instead of "fixing" files that belong to the course tooling.
- Applied black's reformat of `utils/summary.py` (a list comprehension black wanted joined onto one line).

**Reasoning:** A lint config should describe *what is my code*. Editing the course's helper scripts to quiet a linter would have changed files I don't own.

**Outcome:** `black --check`, `isort --check-only`, `flake8` and `mypy` all pass on 20 source files.

**Lessons Learned:** Run the gates early. Two of the four tools flagged something on the very first run, and both were cheap to fix while the codebase was small.

---

## Entry 3: 2026-12-01, Strategy pattern and factory for quiz modes

**Context:** The rubric requires the Strategy pattern for quiz modes, and the CLI needs to turn `--mode adaptive` into an object.

**Prompt/Request:**

```xml
<task>Implement the quiz modes in utils/modes.py.</task>
<requirements>
  - Abstract QuizMode with order(cards) -> list and
    should_retry(card, correct, attempts) -> bool (default False)
  - SequentialMode: file order. RandomMode: shuffled, injectable RNG.
  - AdaptiveMode: rank by saved miss rate; unseen cards between weak and
    mastered; re-ask a missed card, capped so a hard card cannot loop forever
  - A factory create_mode(name, history, rng) and a MODES registry the CLI
    uses for --mode choices
</requirements>
<constraints>
  - The quiz loop must not contain any `if mode == ...` branches
  - Strategies must not mutate the input deck
</constraints>
```

**AI Response:** Generated the ABC, three strategies, a `MODES` dict and `create_mode`. The module docstring promised that "adding a mode means adding a class and registering it in `MODES`".

**What went wrong:** Reviewing the code showed that `create_mode` didn't use the registry. It was a hard-coded `if key == "sequential" ... elif "random" ... elif "adaptive"` chain, with `MODES` used only for the error message. Adding a fourth mode to `MODES` would have shown it in `--help` and then failed with "Unknown mode", contradicting the docstring.

**Changes Made:**

- Added a `from_options(history, rng)` classmethod to `QuizMode`. The base version takes no options; `RandomMode` uses `rng` and `AdaptiveMode` uses `history`.
- Rewrote `create_mode` as a registry lookup: `MODES[name].from_options(history=..., rng=...)`.
- Added `test_registry_matches_mode_names` and `test_factory_passes_options`.

**Reasoning:** The "open for extension" benefit of Strategy + Factory only holds if the factory is driven by the registry. An if-chain beside a registry gives two sources of truth that will drift.

**Outcome:** A new mode is now one class plus one dict entry. The CLI choices, the factory and the tests all follow automatically.

**Lessons Learned:** AI-written docstrings can describe the design the code *should* have rather than the one it has. Read the code against its own documentation.

---

## Entry 4: 2026-12-01, Typo tolerance rejected the most common typo

**Context:** One of my extra features: accept a one-character slip in longer answers as "close enough", while short answers like `def` vs `del` stay strict.

**Prompt/Request:**

```xml
<task>Write utils/matcher.py: normalize(), edit_distance(), check_answer().</task>
<requirements>
  - Case-insensitive; collapse repeated whitespace
  - Return CORRECT / CLOSE / INCORRECT (enum)
  - CLOSE = one-character slip, only for answers of 4+ characters
  - allow_typos=False (the --strict flag) disables CLOSE
</requirements>
<output>Pure functions, no I/O, Google-style docstrings.</output>
```

**AI Response:** A clean implementation using **Levenshtein** distance with a `MIN_LENGTH_FOR_TYPOS = 4` constant. Lint and type checks passed.

**What went wrong:** In a manual end-to-end run I typed `dcit` for `dict`, and the quiz said:

```text
  Incorrect. The answer is: dict
```

Swapping two neighbouring letters is the most common typing slip, but Levenshtein counts a transposition as two edits (two substitutions), so it never reached the "distance == 1" threshold. Static checks couldn't catch this; only running the app did.

**Changes Made:**

- Replaced Levenshtein with **optimal-string-alignment (Damerau) distance**, which counts an adjacent swap as one edit.
- Added regression cases: `edit_distance("dict", "dcit") == 1`, `check_answer("dcit", "dict") is CLOSE`, plus `del` vs `def` staying INCORRECT.

**Reasoning:** The feature exists to forgive slips of the fingers, and transpositions are the main slip. Without the fix, "typo tolerance" would only half work.

**Outcome:** `dcit` → "Correct (close enough). Exact answer: dict". 18 matcher tests pass.

**Lessons Learned:** "Passes mypy and flake8" says nothing about whether the algorithm matches the intent. Try the feature the way a user would.

---

## Entry 5: 2026-12-01, Test suite and making the repo root run Project 4

**Context:** The rubric needs pytest coverage of at least 80%. My portfolio repo will probably be cloned and tested automatically, and before this change a bare `pytest` at the root had no config pointing at this project.

**Prompt/Request:**

```xml
<task>Write the pytest suite and make the repo root test Project 4.</task>
<requirements>
  - One test module per source module; shared fixtures in conftest.py
  - Drive the interactive loop with scripted input (no real stdin)
  - Cover every failure path: missing file, bad JSON, malformed cards,
    corrupt progress file, unwritable export, Ctrl+C / Ctrl+D, :q
  - Test main.py as a real subprocess (--help, missing-file exit code)
  - Never touch the user's real ~/.flashcard_quizzer/progress.json
</requirements>
<constraints>
  - Root `pytest` and `pytest --cov=.` must run only Project 4
  - Do not modify projects 1-3; they must still run their own tests
</constraints>
```

**AI Response:** Seven test modules (109 tests) using `ScriptedInput` and `Output` fakes and a per-test temporary progress file. At the repo root: `pytest.ini` (`testpaths` and `pythonpath` set to this project), `.coveragerc` (omits the other projects so `--cov=.` measures only this app), a root `requirements.txt` that includes this project's, and a GitHub Actions workflow running all checks on Python 3.10 and 3.12.

**What I checked:** All 109 tests passed on the first run, so I didn't take that at face value. I verified three things:

1. `pytest` from the repo root collects exactly these 109 tests.
2. `pytest --cov=.` from the root reports only `cd14602-.../utils/*`, not project 1's Flask app or its committed `venv`.
3. `cd cd14600-project-starter && pytest` still runs project 2's own 27 tests.

**Changes Made:** None to the generated tests. The review confirmed the isolation constraint held.

**Outcome:** 109 passed, 99% coverage from the project folder (100% of measured code from the root). `main.py` is covered by subprocess tests, which coverage doesn't trace.

**Lessons Learned:** Spelling out *negative* constraints ("must not touch the real progress file", "must not change projects 1-3") produced tests that use `tmp_path` everywhere. Without that line, the CLI tests would have written to my home folder on every run.

---

## Reflection

1. **Where the AI helped most:** Boilerplate-heavy but precise work: argparse wiring, eleven parametrised malformed-deck cases, table formatting, Google-style docstrings on every function.
2. **Where I changed the most:** Places where the code *looked* right: the factory that ignored its own registry (Entry 3) and the distance metric that missed transpositions (Entry 4).
3. **Pattern in strengths and weaknesses:** Static correctness (types, style, structure) was almost always right first time. Behavioural correctness needed a human to run the app.
4. **How my prompting changed:** XML tags with a separate `<constraints>` block got the negative requirements ("don't touch X", "no phantom deps") honoured consistently.
5. **Next time:** Put an example user interaction inside the prompt (`<example>` with "dcit" → CLOSE), so the requirement is testable from the start.

## Summary Statistics

- **Total logged AI interactions:** 5 (plus small follow-ups inside each)
- **Lines of AI-generated code used:** ~1,240 application lines (including docstrings) and ~880 test lines
- **Lines of AI-generated code modified after review:** ~60 (factory refactor, distance algorithm, isort config, black reformat)
- **Most helpful interaction:** Entry 5, the test suite plus root wiring
- **Most challenging interaction:** Entry 4, a bug that passed every static check
- **Biggest lesson learned:** Run the program as a user would. The tools check the code; only usage checks the intent.
