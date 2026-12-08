import json
from pathlib import Path
import subprocess
import sys
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "jsonl_shape.py"


class JsonlShapeTests(unittest.TestCase):
    def run_cli(self, content, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *args], input=content, capture_output=True)

    def test_type_counts_distinguish_null_missing_and_boolean(self):
        result = self.run_cli(b'{"score":1,"active":true}\n\n{"score":null}\n', "--format", "json")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {
            "records": 2,
            "fields": [
                {"name": "active", "present": 1, "missing": 1, "types": {"boolean": 1}},
                {"name": "score", "present": 2, "missing": 0, "types": {"null": 1, "number": 1}},
            ],
        })

    def test_schema_checks_keep_the_summary_and_report_problems(self):
        result = self.run_cli(
            b'{"id":2,"state":true}\n{"state":"ready"}\n',
            "--format", "json", "--require", "id", "--consistent",
        )

        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["records"], 2)
        self.assertIn(b'required field "id" is missing from 1 record(s)', result.stderr)
        self.assertIn(b'field "state" has mixed types', result.stderr)
        self.assertNotIn(b"ready", result.stderr)

    def test_bad_records_are_reported_by_line(self):
        for invalid in [b'["a"]', b'{"amount": NaN}', b'{"identifier":']:
            with self.subTest(invalid=invalid):
                result = self.run_cli(b'{"id":1}\n' + invalid + b"\n")
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, b"")
                self.assertIn(b"line 2", result.stderr)

    def test_invalid_utf8_is_rejected(self):
        result = self.run_cli(b'{"key":"\xff"}\n')

        self.assertEqual(result.returncode, 2)
        self.assertIn(b"expected UTF-8", result.stderr)

    def test_empty_stream_fails_when_a_field_is_required(self):
        result = self.run_cli(b"", "--require", "id", "--format", "json")

        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout), {"records": 0, "fields": []})
