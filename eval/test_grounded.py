import json
import unittest

from grounded import observations, prompt_with_evidence, score
from runner import parse_answer


class ProtocolTest(unittest.TestCase):
    def test_workspace_json_roundtrip(self):
        src = 'namespace example;\nvalue Code(String);\n// C:\\new\\test — "quoted"\n'
        files = {"src/main/vernac/example/model.vernac": src}
        for payload in (json.dumps({"files": files}), "```json\n" + json.dumps({"files": files}) + "\n```"):
            answer, error = parse_answer(payload)
            self.assertIsNone(error)
            self.assertEqual(answer["files"], files)

    def test_invalid_escape_is_rejected(self):
        _, error = parse_answer(r'{"files":{"model.vernac":"bad \q escape"}}')
        self.assertIn("Invalid", error)

    def test_grounded_requires_actual_location(self):
        check = {"diagnostics": [{"location": {"sourceName": "/w/src/main/vernac/example/model.vernac", "line": 2},
                                  "message": "unexpected token", "code": "syntax"}]}
        observed = observations(1, json.dumps(check), None, "")
        prompt = prompt_with_evidence("Inspect.", observed)
        self.assertNotIn('"verdict":', prompt)
        self.assertFalse(score({"verdict": "invalid"}, observed)["location_correct"])
        answer = {"verdict": "invalid", "evidence": {"path": "src/main/vernac/example/model.vernac",
                                                      "line": 2, "code": "syntax"}}
        self.assertTrue(score(answer, observed)["location_correct"])


if __name__ == "__main__":
    unittest.main()
