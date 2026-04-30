from __future__ import annotations
import argparse
from dataclasses import dataclass
from typing import Optional


@dataclass
class CliArgs:
    date: Optional[str]
    days: Optional[int]
    depth: Optional[int]
    show_all: bool
    file: Optional[str]


def parse_args(argv: list[str] | None = None) -> CliArgs:
    parser = argparse.ArgumentParser(
        prog="logwork",
        description="Interactive Jira worklog TUI for .todo files",
    )
    parser.add_argument(
        "date", nargs="?", default=None,
        metavar="YYYY-MM-DD",
        help="Log entries for a specific date only",
    )
    parser.add_argument("--days", type=int, default=None, help="Look back N days")
    parser.add_argument("--depth", type=int, default=None, help="Limit key path depth")
    parser.add_argument("--all", dest="show_all", action="store_true", help="Show all entries")
    parser.add_argument("--file", default=None, help="Override todo file for this run")
    ns = parser.parse_args(argv)
    return CliArgs(date=ns.date, days=ns.days, depth=ns.depth, show_all=ns.show_all, file=ns.file)


def main() -> None:
    args = parse_args()
    from logwork.app import LogworkApp
    app = LogworkApp(cli_args=args)
    app.run()


if __name__ == "__main__":
    main()
