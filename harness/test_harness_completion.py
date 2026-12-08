#!/usr/bin/env python3
"""Check the shape and rendering of exported Axiomant terminal turns."""
import argparse
import json
from pathlib import Path
import unittest

from jsonschema import ValidationError

from sft_converter import ROOT, convert_verdict_decision, load_jsonl, with_terminal_verdict


TOOL = json.loads((ROOT / "schema" / "axiomant" / "submit-verdict.json").read_text())


class VerdictPolicyTest(unittest.TestCase):
    def test_examples_are_tool_only(self):
        for record in load_jsonl(ROOT / "data/train/axiomant-verdict-decisions.jsonl"):
            with self.subTest(id=record["id"]):
                sample = convert_verdict_decision(record, TOOL)
                self.assertEqual(sample["loss_mask"], [False, False, True])
                final = sample["messages"][-1]
                self.assertEqual(final["role"], "assistant")
                self.assertEqual(final["content"], "")
                [call] = final["tool_calls"]
                self.assertEqual(call["function"]["name"], "submit-verdict")
                self.assertEqual(call["function"]["arguments"], record["arguments"])

    def test_rejects_invalid_verdicts(self):
        cases = [
            ("CODER", {"verdict": "SUCCESS", "summary": "Done"}, ValidationError),
            ("CODER", {"verdict": "PASS", "summary": "x" * 8001}, ValueError),
            ("REVIEWER", {"verdict": "FAIL", "summary": "A defect"}, ValueError),
            ("CODER", {"verdict": "FAIL", "summary": "A defect", "rework": "HEALABLE"}, ValueError),
            ("TEST_REVIEWER", {"verdict": "PASS", "summary": "Done", "rework": "FUNDAMENTAL"}, ValueError),
        ]
        for role, arguments, error in cases:
            with self.subTest(role=role, verdict=arguments["verdict"]), self.assertRaises(error):
                convert_verdict_decision({
                    "id": "test", "role": role, "situation": "Close the step.", "arguments": arguments,
                }, TOOL)

    def test_terminal_call_replaces_final_prose(self):
        sample = {"id": "test", "messages": [
            {"role": "system", "content": "Review"},
            {"role": "user", "content": "Check the patch"},
            {"role": "assistant", "content": "Done"},
        ], "loss_mask": [False, False, True], "tools": []}
        converted = with_terminal_verdict(sample, {"verdict": "PASS", "summary": "Done"},
                                          "REVIEWER", TOOL)
        self.assertEqual(len(converted["messages"]), 3)
        self.assertEqual(converted["messages"][-1]["content"], "")
        self.assertEqual(sample["messages"][-1]["content"], "Done")


def verify_rendered(directory, tokenizer):
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(tokenizer)
    samples = load_jsonl(directory / "worker-harness-completion.jsonl")
    ordinary_ids = {sample["id"] for sample in load_jsonl(directory / "worker-multiturn.jsonl")}
    assert samples
    for sample in samples:
        assert sample["id"] not in ordinary_ids, sample["id"]
        assert sample["loss_mask"][-1] is True, sample["id"]
        messages = sample["messages"]
        terminal = messages[-1]
        assert terminal["role"] == "assistant" and terminal["content"] == "", sample["id"]
        [call] = terminal["tool_calls"]
        assert call["function"]["name"] == "submit-verdict", sample["id"]
        assert sum(c["function"]["name"] == "submit-verdict"
                   for message in messages for c in message.get("tool_calls", [])) == 1, sample["id"]
        rendered = tokenizer.apply_chat_template(
            messages, tools=sample["tools"], tokenize=False,
            enable_thinking=False, add_generation_prompt=False,
        )
        final = rendered.rsplit("<|im_start|>assistant", 1)[-1]
        assert final.count("<tool_call>") == 1, sample["id"]
        payload = final.split("<tool_call>", 1)[1].split("</tool_call>", 1)[0].strip()
        if payload.startswith("{"):
            assert json.loads(payload) == call["function"], sample["id"]
        else:
            assert "<function=submit-verdict>" in payload, sample["id"]
            for key, value in call["function"]["arguments"].items():
                assert f"<parameter={key}>\n{value}\n</parameter>" in payload, sample["id"]
    print(f"{len(samples)} terminal verdicts rendered successfully")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--sft-chat", type=Path)
    parser.add_argument("--tokenizer")
    args = parser.parse_args()
    if bool(args.sft_chat) != bool(args.tokenizer):
        parser.error("--sft-chat and --tokenizer must be supplied together")
    unittest.main(argv=[__file__], exit=False).result.wasSuccessful() or exit(1)
    if args.sft_chat:
        verify_rendered(args.sft_chat, args.tokenizer)
