"""Command-line interface for the AS2 fuzz generator."""

import argparse
import sys

from activitypub_fuzz.generator import FuzzGenerator
from activitypub_fuzz.vocabulary import filter_closure

PARENT_TYPES = ("Object", "Link", "Activity", "Collection", "Actor", "Content")


def _positive_int(text: str) -> int:
    value = int(text)
    if value <= 0:
        raise argparse.ArgumentTypeError("count must be a positive integer")
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="activitypub-fuzz",
        description="Generate legal Activity Streams 2.0 fuzz objects.",
    )
    parser.add_argument(
        "--count",
        type=_positive_int,
        required=True,
        help="number of objects to generate",
    )
    parser.add_argument(
        "--directory", required=True, help="output directory (created if missing)"
    )
    parser.add_argument(
        "--parent-type",
        required=True,
        choices=list(PARENT_TYPES),
        help="restrict generated types to this family",
    )
    parser.add_argument(
        "--seed", type=int, default=None, help="RNG seed for reproducible runs"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.count <= 0:
        parser.error("count must be a positive integer")
    if args.parent_type not in PARENT_TYPES or not filter_closure(args.parent_type):
        parser.error(f"unknown parent type: {args.parent_type}")
    written = FuzzGenerator().generate(
        count=args.count,
        parent_type=args.parent_type,
        directory=args.directory,
        seed=args.seed,
    )
    for path in written:
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
