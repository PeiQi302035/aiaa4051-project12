"""Regression checks for the one-variable development experiment."""
import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from run_dev_date_binding import (DATE_BINDING, answer_request, check_ids, judge_request,
                                  read_json, request_hash, TRANSFORM)
from rejudge_qa32_outer_brackets import drop_outer_brackets
from run_final_eval299 import chat_request
from run_qa import make_agent_prompt


class DateBindingProtocolTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = read_json(ROOT / "configs/baseline.json")["qa"]
        prompts = ROOT / "vendor/GroupMemBench/prompts"
        cls.agent = (prompts / "hipporag_agent_system.txt").read_text().strip()
        cls.judge = (prompts / "hipporag_judge_system.txt").read_text().strip()

    def test_switch_changes_only_system_text_for_five_scenarios(self):
        examples = (
            ("When was the export requested?", "Posted July 27. Export due tomorrow (2025-07-28)."),
            ("When does the revised rule start?", "Replace the old rule as of tomorrow (2025-07-28)."),
            ("When is deployment due?", "The old deadline was Friday. Monday is only a suggestion."),
            ("When does approval take effect?", "The effective date has not been confirmed."),
            ("Which team owns the export?", "The Platform team owns the export."),
        )
        for question, passage in examples:
            with self.subTest(question=question):
                row = {"uid": "Finance/temporal/test_synthetic", "question": question,
                       "asking_user_id": "User_1", "retrieved": [{"formatted_passage": passage}],
                       "gold_answer": "PRIVATE_REFERENCE", "question_type": "PRIVATE_TYPE"}
                before = copy.deepcopy(row)
                original = chat_request(self.config, 0.2, "agent", self.agent, make_agent_prompt(row), row["uid"])
                a = answer_request(self.config, 0.2, self.agent, row)
                b = answer_request(self.config, 0.2, self.agent, row, date_binding=True)
                self.assertEqual(a, original)
                self.assertNotEqual(request_hash(a, "rev"), request_hash(b, "rev"))
                self.assertNotIn("PRIVATE_", str(b))
                self.assertEqual(b["messages"][0]["content"], self.agent + "\n\n" + DATE_BINDING)
                b["messages"][0]["content"] = self.agent
                self.assertEqual(a, b)
                self.assertEqual(row, before)

    def test_judge_reuses_only_same_sent_answer_and_reference(self):
        row = {"uid": "Finance/temporal/test_synthetic", "question": "When?"}
        self.assertEqual(TRANSFORM, "one_outer_angle_bracket_pair")
        a = judge_request(self.config, 0.2, self.judge, row, "2025-07-28",
                          drop_outer_brackets("<2025-07-28>"))
        b = judge_request(self.config, 0.2, self.judge, row, "2025-07-28",
                          drop_outer_brackets("2025-07-28"))
        changed = judge_request(self.config, 0.2, self.judge, row, "2025-07-27", "2025-07-28")
        self.assertEqual(request_hash(a, "rev"), request_hash(b, "rev"))
        self.assertNotEqual(request_hash(a, "rev"), request_hash(changed, "rev"))

    def test_execution_rejects_non_dev_and_duplicate_ids(self):
        with patch("run_dev_date_binding.development_ids", return_value=["dev-a", "dev-b"]):
            check_ids(["dev-a", "dev-b"])
            for rows in (["dev-a", "held-out"], ["dev-a", "dev-a"], []):
                with self.subTest(rows=rows), self.assertRaises(ValueError):
                    check_ids(rows)
