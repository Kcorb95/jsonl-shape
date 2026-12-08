"""Summarize field presence and JSON value types in a JSON Lines stream."""

import argparse
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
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
    fields: defaultdict[str, Counter[str]] = field(default_factory=lambda: defaultdict(Counter))


@dataclass(frozen=True)
class FieldSummary:
    name: str
    present: int
    missing: int
    types: dict[str, int]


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
            profile.fields[key][JSON_TYPES[type(value)]] += 1
    return profile


def summarize(profile: Profile) -> list[FieldSummary]:
    summaries = []
    for key, counts in sorted(profile.fields.items()):
        present = sum(counts.values())
        summaries.append(FieldSummary(key, present, profile.records - present, dict(sorted(counts.items()))))
    return summaries


def render_text(records: int, fields: list[FieldSummary]) -> str:
    rows = [f"Records: {records}", "Field\tPresent\tMissing\tTypes"]
    for entry in fields:
        types = ", ".join(f"{kind}={count}" for kind, count in entry.types.items())
        rows.append(f"{json.dumps(entry.name)}\t{entry.present}\t{entry.missing}\t{types}")
    return "\n".join(rows)


def check_fields(fields: list[FieldSummary], required: set[str], consistent: bool) -> list[str]:
    by_name = {entry.name: entry for entry in fields}
    problems = []
    for name in sorted(required):
        entry = by_name.get(name)
        if entry is None:
            problems.append(f"required field {json.dumps(name)} is absent")
        elif entry.missing:
            problems.append(f"required field {json.dumps(name)} is missing from {entry.missing} record(s)")
    if consistent:
        for entry in fields:
            if len(entry.types) > 1:
                kinds = ", ".join(entry.types)
                problems.append(f"field {json.dumps(entry.name)} has mixed types ({kinds})")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="jsonl-shape", description=__doc__)
    parser.add_argument("file", nargs="?", default="-", help="JSON Lines file or - for standard input")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--require", action="append", default=[], metavar="FIELD", help="require a field in every record")
    parser.add_argument("--consistent", action="store_true", help="fail when a field has more than one value type")
    args = parser.parse_args(argv)

    try:
        if args.file == "-":
            profile = profile_lines(line.decode("utf-8") for line in sys.stdin.buffer)
        else:
            with Path(args.file).open(encoding="utf-8") as lines:
                profile = profile_lines(lines)
    except UnicodeError:
        parser.exit(2, "jsonl-shape: expected UTF-8 input\n")
    except (OSError, ValueError) as error:
        parser.exit(2, f"jsonl-shape: {error}\n")
    fields = summarize(profile)
    if args.format == "json":
        print(json.dumps({"records": profile.records, "fields": [asdict(entry) for entry in fields]}, indent=2))
    else:
        print(render_text(profile.records, fields))
    problems = check_fields(fields, set(args.require), args.consistent)
    for problem in problems:
        print(f"jsonl-shape: {problem}", file=sys.stderr)
    return int(bool(problems))


if __name__ == "__main__":
    raise SystemExit(main())
