"""Replay two distinct failures through the live warm MCP evaluator."""
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

import runner
from warm_daemon import WarmDaemon

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(os.environ.get("VERNAC_TEST_CLASSPATH"), "requires Vernac 1.0.0")
class WarmReplayTest(unittest.TestCase):
    def test_repair_uses_the_same_session_and_its_diagnostics(self):
        argv = [os.environ.get("VERNAC_JAVA", "java"), "-cp", os.environ["VERNAC_TEST_CLASSPATH"],
                "org.vernac.compiler.pipeline.ScenarioCli", "mcp", "{ws}", "domain"]
        records = [json.loads(line) for line in
                   (ROOT / "data/train/exercises-gen5-observed-repair-bare.jsonl").read_text().splitlines()]
        for family in ("query", "event"):
            with self.subTest(family=family):
                row = next(r for r in records if r["family"] == family)
                broken = row["expected"]["start_files"]
                ticket = {"id": row["id"], "kind": "repair", "skill": family,
                          "ticket": row["context"]["user"], "start": {"files": broken}, "expected": row["expected"]}
                with patch.object(runner, "live_answer", return_value=row["response"]["content"]) as model,                         patch.object(runner, "WarmDaemon", wraps=WarmDaemon) as daemon:
                    result = runner.evaluate_answer(ticket, json.dumps({"files": broken}),
                                                    {"warm": True, "daemon": {"mcp_argv": argv}}, "", "", 1)
                self.assertEqual((result["first_grade"], result["grade"], result["attempt_count"]), ("fail", "pass", 2))
                self.assertEqual(daemon.call_count, 1)
                feedback = model.call_args.args[-1][-1]["content"]
                self.assertIn("missing 'for'" if family == "query" else "';' expected", feedback)


if __name__ == "__main__":
    unittest.main()
