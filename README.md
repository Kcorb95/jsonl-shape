# JSONL Shape

See which top-level fields appear in an NDJSON or JSON Lines export. The
tool reads one record at a time and reports field names and type counts.
It distinguishes explicit `null` values from missing fields.

Requires Python 3.10 or newer. Run from a checkout.

```sh
printf '%s\n' '{"id":2,"active":true}' '{"id":3,"active":null}' | python3 jsonl_shape.py
python3 jsonl_shape.py records.jsonl --format json --require id
python3 jsonl_shape.py records.jsonl --consistent
```

Input is UTF-8. Each nonblank line must contain one JSON object. The
summary includes each field's present count, missing count, and counts
by JSON type. Integers and decimals both count as numbers.

Repeat `--require` to check several fields. `--consistent` flags any field
that uses more than one JSON type, including null. A failed check prints
the summary and exits with status 1. Input errors exit with status 2.
Malformed records are identified by line number.

Run the tests with `python3 -m unittest discover -s tests -v`.
