"""Command-line interface: parse arguments and wire the modules together."""

import argparse
import random
import sys
from collections.abc import Sequence
from pathlib import Path

from utils.loader import DeckLoadError, load_deck, save_deck
from utils.modes import MODES, create_mode
from utils.progress import DEFAULT_PROGRESS_PATH, ProgressStore, deck_key
from utils.quiz import AskFn, ShowFn, run_quiz
from utils.summary import format_stats, format_summary

EXIT_OK = 0
EXIT_ERROR = 1


def positive_int(value: str) -> int:
    """argparse type: accept only whole numbers greater than zero.

    Args:
        value: The raw command-line text.

    Returns:
        The parsed number.

    Raises:
        argparse.ArgumentTypeError: If ``value`` is not a positive integer.
    """
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"'{value}' is not a whole number")
    if number < 1:
        raise argparse.ArgumentTypeError(f"must be 1 or more, got {number}")
    return number


def build_parser() -> argparse.ArgumentParser:
    """Create the argument parser.

    Returns:
        The configured parser.
    """
    parser = argparse.ArgumentParser(
        prog="flashcard-quizzer",
        description="Quiz yourself on a deck of flashcards stored as JSON.",
        epilog=(
            "examples:\n"
            "  python main.py --mode sequential --file data/glossary.json\n"
            "  python main.py -m adaptive -f data/python_basics.json\n"
            "  python main.py -m random -f data/glossary.json --limit 5 --reverse\n"
            "  python main.py -f data/glossary.json --stats"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "-f",
        "--file",
        required=True,
        type=Path,
        help="path to the JSON deck file",
    )
    parser.add_argument(
        "-m",
        "--mode",
        choices=sorted(MODES),
        default="sequential",
        help="question order (default: sequential)",
    )
    parser.add_argument(
        "-n",
        "--limit",
        type=positive_int,
        metavar="N",
        help="ask at most N cards",
    )
    parser.add_argument(
        "-r",
        "--reverse",
        action="store_true",
        help="show the back of each card and ask for the front",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="require exact answers (no typo tolerance)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        help="seed for random mode, for a repeatable order",
    )
    parser.add_argument(
        "--export-missed",
        type=Path,
        metavar="PATH",
        help="after the quiz, save missed cards as a new deck at PATH",
    )
    parser.add_argument(
        "--stats",
        action="store_true",
        help="show saved progress for the deck and exit",
    )
    parser.add_argument(
        "--progress-file",
        type=Path,
        default=DEFAULT_PROGRESS_PATH,
        metavar="PATH",
        help=f"where progress is stored (default: {DEFAULT_PROGRESS_PATH})",
    )
    parser.add_argument(
        "--no-save",
        action="store_true",
        help="do not record this session in the progress file",
    )
    return parser


def main(
    argv: Sequence[str] | None = None,
    ask: AskFn = input,
    show: ShowFn = print,
) -> int:
    """Run the Flashcard Quizzer.

    Args:
        argv: Command-line arguments (defaults to ``sys.argv[1:]``).
        ask: Input function, replaceable in tests.
        show: Output function, replaceable in tests.

    Returns:
        ``EXIT_OK`` on success, ``EXIT_ERROR`` if the deck could not be
        loaded or a file could not be written. Invalid arguments make
        argparse exit with status 2.
    """
    args = build_parser().parse_args(argv)

    try:
        cards = load_deck(args.file)
    except DeckLoadError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return EXIT_ERROR

    if args.reverse:
        cards = [card.reversed() for card in cards]

    store = ProgressStore(args.progress_file)
    if store.warning:
        print(f"Warning: {store.warning}", file=sys.stderr)
    key = deck_key(args.file, reverse=args.reverse)

    if args.stats:
        show(
            format_stats(
                args.file.name, cards, store.card_stats(key), store.sessions(key)
            )
        )
        return EXIT_OK

    rng = random.Random(args.seed) if args.seed is not None else None
    mode = create_mode(args.mode, history=store.card_stats(key), rng=rng)
    result = run_quiz(
        cards,
        mode,
        ask=ask,
        show=show,
        allow_typos=not args.strict,
        limit=args.limit,
    )
    show(format_summary(result))

    status = EXIT_OK
    if not args.no_save:
        store.record(key, result)
        try:
            store.save()
        except OSError as exc:
            print(f"Warning: could not save progress: {exc}", file=sys.stderr)

    if args.export_missed and result.missed_cards:
        missed = result.missed_cards
        if args.reverse:
            missed = [card.reversed() for card in missed]
        try:
            path = save_deck(missed, args.export_missed)
        except DeckLoadError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            status = EXIT_ERROR
        else:
            show(f"Saved {len(missed)} missed card(s) to '{path}'.")
    elif args.export_missed:
        show("No missed cards to export.")

    return status
