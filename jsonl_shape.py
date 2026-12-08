"""Summarize field presence and JSON value types in a JSON Lines stream."""

import argparse
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
import json
from pathlib import Path
import sys


JSON_TYPES = {
    type(None): "null",
    bool: "boolean",
    int: "number",
    float: "number",
    str: "string",
    list: "array",
    dict: "object",
}


@dataclass
class Profile:
    records: int = 0
    fields: dict[str, Counter[str]] = field(default_factory=dict)


def reject_constant(_value: str) -> None:
    raise ValueError("expected a finite JSON number")


def profile_lines(lines: Iterable[str]) -> Profile:
    profile = Profile()
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            record = json.loads(line, parse_constant=reject_constant)
        except (ValueError, RecursionError) as error:
            raise ValueError(f"line {number}: invalid JSON object") from error
        if not isinstance(record, dict):
            raise ValueError(f"line {number}: expected a JSON object")
        profile.records += 1
        for key, value in record.items():
            profile.fields.setdefault(key, Counter())[JSON_TYPES[type(value)]] += 1
    return profile


def render_text(profile: Profile) -> str:
    rows = [f"Records: {profile.records}", "Field\tPresent\tMissing\tTypes"]
    for key, counts in sorted(profile.fields.items()):
        present = sum(counts.values())
        types = ", ".join(f"{kind}={count}" for kind, count in sorted(counts.items()))
        rows.append(f"{json.dumps(key)}\t{present}\t{profile.records - present}\t{types}")
    return "\n".join(rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="jsonl-shape", description=__doc__)
    parser.add_argument("file", nargs="?", default="-", help="JSON Lines file or - for standard input")
    args = parser.parse_args(argv)

    try:
        if args.file == "-":
            profile = profile_lines(sys.stdin)
        else:
            with Path(args.file).open(encoding="utf-8") as lines:
                profile = profile_lines(lines)
    except UnicodeError:
        parser.exit(2, "jsonl-shape: expected UTF-8 input\n")
    except (OSError, ValueError) as error:
        parser.exit(2, f"jsonl-shape: {error}\n")
    print(render_text(profile))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
