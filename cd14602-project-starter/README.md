# Flashcard Quizzer

A command-line flashcard app built for Project 4 of Udacity's AI Powered Software Engineer course by directing an AI coding agent (Claude Code), then reviewing and refining its output. It loads decks from JSON and quizzes you in **sequential**, **random** or **adaptive** mode. Adaptive mode remembers the cards you missed in earlier sessions and asks them first.

## What was built

- **Validated deck loading:** both JSON layouts. Bad decks (missing file, broken JSON, malformed or duplicate cards) fail with a one-line message, never a traceback.
- **Quiz loop:** case-insensitive answers, feedback after each card, and a summary table (total, accuracy, missed terms) at the end.
- **Strategy pattern** for the three modes, plus a registry-driven factory.
- **Extra features:** persistent progress with `--stats`, typo tolerance (`--strict` to turn it off), `--export-missed`, `--limit N` and `--reverse`.
- **Tests:** 109 pytest tests at 99% coverage; black, isort, flake8 and mypy all clean.
- **AI collaboration docs:** an XML-prompt [AI edit log](project/starter/docs/ai_edit_log.md) and a [final report](project/starter/docs/report.md).

## Run it

```bash
cd project/starter
python3 -m venv venv && source venv/bin/activate
python -m pip install -r requirements.txt
python main.py -m adaptive -f data/python_basics.json
python -m pytest --cov=.
```

Full documentation: [project/starter/README.md](project/starter/README.md).

## License

[License](LICENSE.txt)
