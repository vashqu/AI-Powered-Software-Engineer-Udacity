# AI-Powered Software Engineer

This repository holds all of my projects for Udacity's **AI Powered Software Engineer** course. Each project lives in its own folder and has its own README describing what was built.

## Projects

| Folder | Project | Summary |
|---|---|---|
| [cd14599-project-starter](cd14599-project-starter/) | Udatracker | An order-tracking app (Python + Flask) built test-first with TDD. |
| [cd14600-project-starter](cd14600-project-starter/) | Personal Finance Manager | A modular Python finance tracker using Singleton, Adapter, Observer, and Command patterns with Dependency Injection. |
| [3rd-project](3rd-project/) | Real-Time Fraud Detection Architecture | A solution architecture report (PDF) for a cloud-native, event-driven fraud detection system, with Mermaid diagrams covering events, resilience, scaling and observability. |
| [cd14602-project-starter](cd14602-project-starter/) | Flashcard Quizzer | A Python CLI that quizzes you from JSON flashcard decks in sequential, random or adaptive mode (Strategy pattern), built by directing an AI agent; 109 pytest tests at 99% coverage, with an XML-prompt AI log and a final report. |

## Running the tests

Running `pytest` from the repository root runs the **latest project (Project 4)**, configured in the root [pytest.ini](pytest.ini):

```bash
python -m pip install -r requirements.txt   # installs Project 4's test tools
python -m pytest --cov=.
```

Each earlier project still runs its own tests from inside its own folder (see that project's README).
