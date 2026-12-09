import unittest

from paired_results import compare


class PairedComparisonTest(unittest.TestCase):
    def test_paired_ticket_moves(self):
        left = {"a": {"kind": "implementation", "skill": "port", "grade": "fail"},
                "b": {"kind": "implementation", "skill": "event", "grade": "pass"}}
        right = {"a": {**left["a"], "grade": "pass", "first_grade": "fail"},
                 "b": {**left["b"], "grade": "fail", "infrastructure_error": True}}
        result = compare(left, right)
        self.assertEqual(result["first_attempt"]["all"]["won"], [])
        self.assertEqual(result["final"]["all"]["won"], ["a"])
        self.assertEqual(result["right"]["recovered"], ["a"])
        self.assertEqual(result["unscored"], ["b"])

    def test_rejects_mismatched_ticket_sets(self):
        with self.assertRaisesRegex(ValueError, "ticket sets differ"):
            compare({"a": {}}, {"b": {}})


if __name__ == "__main__":
    unittest.main()
