import unittest

from focused_mix import select


def sample(identity, group, content):
    return {"id": identity, "group": group,
            "messages": [{"role": "assistant", "content": content}], "loss_mask": [True]}


class FocusedMixTest(unittest.TestCase):
    def test_removes_only_equivalent_standalone_with_feedback(self):
        target = "exercise-bench-v4-service-different-binding"
        first = sample(target, "one-shot-eval-protocol-bare", '{"files":{"a":"b"}}')
        feedback = sample(target + "-feedback", "diagnostic-recovery", '{"files": {"a": "b"}}')
        unique = sample("exercise-bench-v4-service-different-result", "one-shot-eval-protocol-bare",
                        '{"files":{"a":"c"}}')
        retained, removed = select([first, feedback, unique])
        self.assertEqual(retained, [feedback, unique])
        self.assertEqual(removed, [{"removed": target, "retained": feedback["id"]}])

    def test_retains_recent_compound_result_variants(self):
        target = "exercise-bench-v4-service-case-v6-result-arity"
        first = sample(target, "one-shot-eval-protocol-bare", '{"files":{"a":"b"}}')
        feedback = sample(target + "-feedback", "diagnostic-recovery", '{"files":{"a":"b"}}')
        self.assertEqual(select([first, feedback]), ([first, feedback], []))


if __name__ == "__main__":
    unittest.main()
