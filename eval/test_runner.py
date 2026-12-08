"""Regression tests for the acceptance prompt, strict outcomes, and recovery."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import runner


def ticket(number):
    return json.loads((Path(__file__).parent / "tickets" / f"ev-acc-{number:03}.json").read_text())


class RunnerTest(unittest.TestCase):
    def test_existing_files_are_visible(self):
        for number in (41, 46, 49):
            row = ticket(number)
            prompt = runner.ticket_prompt(row)
            self.assertEqual(runner.ticket_prompt(row, False), row["ticket"])
            for name, body in row["start"]["files"].items():
                self.assertIn(name, prompt)
                self.assertIn(body.strip(), prompt)
            self.assertEqual(runner.ticket_prompt({**row, "ticket": prompt}), prompt)

    def test_missing_outcome_cannot_pass_via_substring(self):
        row = ticket(1)
        name = "src/main/vernac/gallery/patrons/model.vernac"
        outcomes = {"suite." + item + "Extra": "PASSED" for item in row["expected"]["scenario_ids"]}
        cfg = {"daemon": {"check": "check {ws}", "test": "test {ws}"}}
        with patch.object(runner, "run_cmd", side_effect=[(0, "{}"), (0, json.dumps({"outcomes": outcomes}))]):
            ok, report = runner.grade_ticket(row, {"files": {name: "source"}}, cfg, "")
        self.assertFalse(ok)
        self.assertEqual(set(report["missing"]), set(row["expected"]["scenario_ids"]))

    def test_repair_keeps_previous_other_file(self):
        row = ticket(1)
        model, suite = ["src/" + path for path in (
            "main/vernac/gallery/patrons/model.vernac", "test/vernac/gallery/patrons/model_rules.vernac")]
        outcomes = {item: "PASSED" for item in row["expected"]["scenario_ids"]}
        responses = [(1, '{"diagnostics":[{"message":"broken"}]}'), (0, "{}"), (0, json.dumps({"outcomes": outcomes}))]
        first = json.dumps({"files": {model: "bad", suite: "retained"}})
        with patch.object(runner, "run_cmd", side_effect=responses), patch.object(
            runner, "live_answer", return_value=json.dumps({"files": {model: "fixed"}})
        ) as endpoint, patch.object(runner, "materialize", wraps=runner.materialize) as materialize:
            result = runner.evaluate_answer(row, first, {"daemon": {"check": "check", "test": "test"}}, "", "", 1)
        self.assertIn("broken", endpoint.call_args.args[-1][-1]["content"])
        self.assertEqual(materialize.call_args.args[1], {model: "fixed", suite: "retained"})
        self.assertEqual((result["first_grade"], result["grade"], result["attempt_count"]), ("fail", "pass", 2))

    def test_materialize_rejects_traversal(self):
        with tempfile.TemporaryDirectory() as work, self.assertRaises(ValueError):
            runner.materialize(work, {"../escape.vernac": "invalid"})


if __name__ == "__main__":
    unittest.main()
