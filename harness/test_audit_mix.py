import json
import unittest

from audit_mix import quarantined_dev, target_shape


def solution(namespace, value):
    body = f"namespace {namespace};\nvalue {value}(int units);"
    return {"response": {"content": json.dumps({"files": {"model.vernac": body}})}}


class MixAuditTest(unittest.TestCase):
    def test_normalizes_namespace_but_preserves_the_solution(self):
        self.assertEqual(target_shape(solution("example.one", "Units")),
                         target_shape(solution("example.two", "Units")))
        self.assertNotEqual(target_shape(solution("example.one", "Units")),
                            target_shape(solution("example.two", "Amount")))

    def test_quarantines_cross_split_shapes_and_linked_dev_records(self):
        records = {"train": solution("example.one", "Units"),
                   "dev-origin": solution("example.two", "Units"),
                   "dev-repair": {"implementation_id": "dev-origin"},
                   "dev-other": solution("example.three", "Amount")}
        splits = {"train": [{"id": "train"}], "dev": [{"id": key} for key in ("dev-origin", "dev-repair", "dev-other")]}
        self.assertEqual(quarantined_dev(splits, records), ["dev-origin", "dev-repair"])


if __name__ == "__main__":
    unittest.main()
