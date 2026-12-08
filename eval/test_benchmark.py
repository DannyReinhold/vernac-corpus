"""Frozen ordering and separate recovery-score regressions."""
import json
from pathlib import Path
import tempfile
import unittest

from benchmark import EVAL, frozen_order, summarize


class BenchmarkTest(unittest.TestCase):
    def test_exact_frozen_order(self):
        self.assertEqual(frozen_order(EVAL / "tickets"), [f"ev-acc-{i:03d}" for i in range(1, 51)])

    def test_recovery_and_infrastructure_are_distinct(self):
        rows = [
            {"id": "ev-acc-013", "kind": "implementation", "first_grade": "fail",
             "grade": "pass", "attempt_count": 2},
            {"id": "ev-acc-014", "kind": "implementation", "first_grade": "fail",
             "grade": "fail", "attempt_count": 1, "infrastructure_error": True},
            {"id": "ev-acc-046", "kind": "verification", "first_grade": "fail",
             "grade": "fail", "attempt_count": 1},
        ]
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "results.jsonl"
            path.write_text("".join(json.dumps(row) + "\n" for row in rows))
            ids = [row["id"] for row in rows]
            result, _ = summarize(path, ids)
            self.assertEqual(result["all"]["scored"], 2)
            self.assertEqual(result["all"]["first_pass"], 0)
            self.assertEqual(result["complex_implementation"]["recovered"], 1)
            self.assertEqual(result["verification"]["recovery_candidates"], 0)
            self.assertEqual(result["infrastructure_errors"], [ids[1]])
            with self.assertRaisesRegex(ValueError, "reordered"):
                summarize(path, list(reversed(ids)))


if __name__ == "__main__":
    unittest.main()
