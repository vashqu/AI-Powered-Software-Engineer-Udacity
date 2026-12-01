# AI-Assisted Development Project Report

**Student Name:** Vasilis, AI Engineer at Accenture (vashqu on GitHub)
**Project Title:** Flashcard Quizzer: AI-Assisted CLI Learning Application
**Date:** 2026-12-01

## Executive Summary

I built the Flashcard Quizzer, a Python command-line tool that loads a deck of flashcards from JSON and quizzes the user in sequential, random or adaptive order. It validates decks strictly, compares answers case-insensitively with optional typo tolerance, and ends every session with a summary table and a list of missed terms. Adaptive mode is backed by a small progress file, so the cards I got wrong yesterday are asked first today.

I wrote almost none of the code by hand. I directed Claude Code with XML-structured prompts, reviewed every module, ran the quality gates after each step, and corrected the agent where its output was wrong or inconsistent. The result is 109 tests at 99% coverage, clean black, isort, flake8 and mypy runs, and a five-entry log of where the AI was right first time and where it wasn't.

## Project Overview

### Problem Statement

Flashcards work best with active recall and when practice focuses on what you don't yet know. Most quick study scripts handle the first and ignore the second. I wanted a tool that is strict about its input, forgiving of typing slips, and remembers my weak spots between sessions.

### Solution Approach

Standard library only (argparse, json, dataclasses, pathlib), so the app runs on any Python 3.10+ with nothing to install. Each module has one responsibility: `loader` (ingestion and validation), `matcher` (answer comparison), `modes` (ordering strategies), `progress` (persistence), `quiz` (the loop), `summary` (formatting) and `cli` (argument parsing and wiring). Only `cli` touches standard input and error output. The loop receives `ask` and `show` functions instead of calling `input` and `print` directly, which keeps it fully unit-testable.

### Final Features

- [x] JSON loading for both layouts, with per-card validation and helpful errors
- [x] Quiz loop with case-insensitive comparison and feedback
- [x] Sequential, random and adaptive modes (Strategy pattern)
- [x] Summary table: total questions, accuracy and missed terms
- [x] Extra: persistent progress and a `--stats` report
- [x] Extra: typo tolerance (`--strict` to disable)
- [x] Extra: `--export-missed` to save missed cards as a new deck
- [x] Extra: `--limit N` and `--reverse`

## AI Collaboration Experience

### AI Tools Used

- [x] Claude (Claude Code, Opus 5.5, inside VS Code)

### Collaboration Workflow

Every request followed the same shape: `<context>`, `<task>`, `<requirements>`, `<constraints>`, `<output>`. The separate constraints block mattered most. Lines such as "do not modify projects 1–3", "never write to the real progress file" and "no phantom dependencies" were honoured consistently once they had their own tag. I asked the agent to interview me with multiple-choice questions before coding. That surfaced the biggest ambiguity in the spec: does "cards the user previously got wrong" mean this session or ever? I chose persistence.

After each step I ran black, isort, flake8, mypy and pytest, then used the app by hand. The tools caught style and configuration problems; using the app caught behaviour problems.

### Most Valuable AI Interactions

#### Example 1: Strategy pattern and registry-driven factory

**Context:** Quiz modes had to be swappable without branching in the loop.
**AI Prompt:** Implement an abstract `QuizMode` with `order` and `should_retry`, three strategies, a `MODES` registry and a `create_mode` factory.
**AI Response:** Correct strategies, but `create_mode` was a hard-coded if-chain that ignored the registry its own docstring described.
**Your Changes:** I asked for a `from_options` classmethod on each mode and a factory that is just a registry lookup.
**Outcome:** Adding a mode is now one class and one dict entry.

#### Example 2: Typo tolerance

**Context:** Accept one-character slips in answers of four or more characters.
**AI Prompt:** Write `check_answer` returning CORRECT, CLOSE or INCORRECT, with a `--strict` override.
**AI Response:** A Levenshtein-based matcher that passed every static check.
**Your Changes:** Typing `dcit` for `dict` was marked wrong, because Levenshtein counts a swap as two edits. I had it switch to Damerau (optimal string alignment) distance and add regression tests.
**Outcome:** Transpositions now count as close; `del` vs `def` stays wrong.

#### Example 3: Making the repository root test this project

**Context:** My portfolio repo may be tested automatically from its root.
**AI Prompt:** Root `pytest` and `pytest --cov=.` must run only Project 4; don't change projects 1–3.
**AI Response:** A root `pytest.ini`, a `.coveragerc` that omits the other projects, a root `requirements.txt` and a CI workflow.
**Your Changes:** None needed. I verified that project 2 still runs its own 27 tests from its own folder.
**Outcome:** One command at the root gives 109 passing tests.

### Challenges with AI Collaboration

The agent was reliable on structure, typing and style, and weaker on intent. Its errors looked plausible: a docstring describing a design the code didn't implement, and an algorithm correct in general but wrong for this job.

## Software Engineering Practices

### Code Quality Measures

- [x] Code formatting (black, isort)
- [x] Linting (flake8, mypy with untyped definitions disallowed)
- [x] Type hints on every function, including tests
- [x] Google-style docstrings on every application function and class
- [x] Error handling: custom `DeckLoadError`, exit codes 0/1/2, no tracebacks for user errors

### Testing Strategy

There is one test module per source module, plus `test_cli.py`, which runs complete flows and launches `main.py` as a subprocess. Interactive behaviour is tested with a `ScriptedInput` fake that also simulates Ctrl+D. Every test that saves progress uses a temporary file. Coverage is 99% (the remaining lines are `main.py`'s four lines, exercised by subprocess tests), and pytest is configured to fail below 80%. I didn't write tests first, but each bug I found became a regression test.

### Design Patterns Used

- **Strategy:** `QuizMode` with `SequentialMode`, `RandomMode` and `AdaptiveMode`; the loop calls only `order` and `should_retry`.
- **Factory with registry:** `create_mode` maps the `--mode` string to a strategy through `MODES`.
- **Dependency injection:** input and output functions, the random generator and the progress file path are all passed in.

### Code Structure and Organization

Data types live in `models.py`. Persistence writes atomically through a temporary file, and a corrupt progress file produces a warning, not a crash.

## Technical Challenges and Solutions

### Challenge 1: Reverse mode and saved progress

**Problem:** In reverse mode the card's front is the original back, so progress would be stored under the wrong key, and exported decks would come out reversed.
**Solution:** Progress keys carry a `::reverse` suffix, so each direction keeps its own history, and exported cards are flipped back before saving.
**AI Involvement:** The agent proposed the per-direction key; a test asserts the export comes out in the original direction.
**Lessons Learned:** A small flag can quietly change data semantics everywhere downstream.

### Challenge 2: Endless retries in adaptive mode

**Problem:** Re-queuing every missed card could trap a user on a card they can't recall.
**Solution:** `max_attempts` (default 2) caps how often one card is asked in a session.
**AI Involvement:** I put the cap in the prompt's constraints; the agent implemented and tested it.
**Lessons Learned:** State the failure mode you fear as a constraint, not as a hope.

## Code Quality Analysis

### Metrics

- Lines of code: about 1,240 in the application (including docstrings) and 880 in tests
- Test coverage: 99% (109 tests)
- Number of functions/classes: 61 in the application
- Linting score: 0 flake8 warnings, 0 mypy errors, black- and isort-clean

### Self-Assessment

- **Code Readability:** 5. Small single-purpose modules, descriptive names and docstrings throughout.
- **Code Maintainability:** 5. A new mode or output format touches one module.
- **Test Quality:** 4. Thorough, but there are no property-based tests for the distance function.
- **Documentation:** 5. README, AI log, this report and inline docstrings.

## Learning Outcomes

Technically: Damerau vs. Levenshtein distance, testable interactive loops through injection, and how pytest and coverage find their configuration in a monorepo. On collaboration: XML prompts with explicit constraints give predictable output, and AI mistakes cluster where intent matters more than syntax. On engineering: patterns only pay off when the surrounding code actually uses them.

## Reflection

### What Worked Well

Interviewing before coding, running the gates after every step, and treating each bug as a new test. I'm most proud of the error handling: no user mistake produces a traceback.

### What Could Be Improved

I would include concrete input/output examples in prompts from the start; the "dcit" case would have been caught at generation time.

### Future Enhancements

Spaced-repetition scheduling (SM-2), multiple accepted answers per card, and coloured terminal output.

## Conclusion

AI let me build a well-tested application in one focused session, but the quality came from the review loop, not the generation. Going forward, the AI writes the first draft and I own the correctness.

## Appendices

### Appendix A: AI Interaction Log

See [ai_edit_log.md](ai_edit_log.md). Key entries: 3 (factory refactor), 4 (typo tolerance bug) and 5 (root test wiring).

### Appendix B: Code Statistics

`python -m pytest --cov=.` → 109 passed, total coverage 99%.
