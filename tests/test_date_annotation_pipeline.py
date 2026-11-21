import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from group_memory.common import search_query
from prepare_date_annotation_qa import annotate_passage
from prepare_final_eval299 import retrieval_row, with_annotations
from run_final_eval299 import chat_request
from run_qa import make_agent_prompt


def formatted(timestamp, body, identifier="m1"):
    return f"[speaker=User_1 / timestamp={timestamp} / msg_node={identifier}]\n{body}"


class DateAnnotationPipelineTests(unittest.TestCase):
    def test_relative_days_cross_month_and_year(self):
        for stamp, current, following in (("2025-01-31T18:00:00", "2025-01-31", "2025-02-01"),
                                          ("2025-12-31T18:00:00", "2025-12-31", "2026-01-01")):
            with self.subTest(stamp=stamp):
                annotated, marks = annotate_passage(formatted(stamp, "Asked today. Due tomorrow."))
                self.assertEqual(annotated, formatted(stamp, f"Asked today ({current}). Due tomorrow ({following})."))
                self.assertEqual([x["date"] for x in marks], [current, following])

    def test_by_weekday_is_inclusive_and_advances_to_next_week(self):
        stamp = "2025-07-25T10:00:00"
        text, marks = annotate_passage(formatted(stamp, "by Friday; by Thursday; next Monday."))
        self.assertEqual(text, formatted(stamp, "by Friday (2025-07-25); by Thursday (2025-07-31); next Monday."))
        self.assertEqual([x["expression"] for x in marks], ["by Friday", "by Thursday"])

    def test_existing_absolute_dates_and_urls(self):
        stamp = "2025-07-25T10:00:00"
        original = formatted(stamp, "Due 2025-07-26. https://example.test/today")
        self.assertEqual(annotate_passage(original), (original, []))
        # The frozen rule is not idempotent for pre-annotated relative mentions.
        text, _ = annotate_passage(formatted(stamp, "Due today (2025-07-25)."))
        self.assertIn("today (2025-07-25) (2025-07-25)", text)

    def test_timestamp_failures_and_prefix_behavior(self):
        with self.assertRaises(AssertionError):
            annotate_passage("[speaker=User_1]\nDue tomorrow.")
        with self.assertRaises(ValueError):
            annotate_passage(formatted("not-a-date", "Due tomorrow."))
        invalid_without_expression = formatted("not-a-date", "Due 2025-07-26.")
        self.assertEqual(annotate_passage(invalid_without_expression), (invalid_without_expression, []))
        text, _ = annotate_passage(formatted("2025-07-25Tinvalid", "today"))
        self.assertTrue(text.endswith("today (2025-07-25)"))

    def test_ten_ordered_messages_keep_original_text_and_exclude_gold(self):
        question = {
            "uid": "Finance/temporal/fixture", "id": "fixture", "domain": "Finance",
            "question_type": "temporal", "question": "When was the pack due?", "asking_user_id": "User_9",
            "answer": "REFERENCE_SENTINEL", "gold_answer": "REFERENCE_SENTINEL",
        }
        messages = [
            {"msg_node": f"m{i}", "_channel": "Ops", "author": "User_1",
             "text": formatted("2025-07-27T18:00:00", f"m{i} by Tuesday or tomorrow.", f"m{i}")}
            for i in range(10)
        ]
        order = [3, 2, 1, 5, 9, 7, 6, 8, 4, 0]
        raw = retrieval_row(question, order, range(10), messages, lambda m: m["text"])
        trace = []
        annotated = with_annotations(raw, trace, "dense_inline")
        self.assertEqual(len(raw["retrieved"]), len(annotated["retrieved"]))
        self.assertEqual([m["msg_node"] for m in annotated["retrieved"]], [f"m{i}" for i in order])
        self.assertEqual(len(trace), 10)
        self.assertTrue(all(len(item["annotations"]) == 2 for item in trace))
        qa = json.loads((Path(__file__).resolve().parents[1] / "configs/baseline.json").read_text())["qa"]
        self.assertNotIn("REFERENCE_SENTINEL", search_query(question))
        self.assertNotIn("REFERENCE_SENTINEL", str(raw))
        for row in (raw, annotated):
            request = chat_request(qa, .2, "agent", "system", make_agent_prompt(row), question["uid"])
            self.assertNotIn("REFERENCE_SENTINEL", str(request))
        for before, after, entry in zip(raw["retrieved"], annotated["retrieved"], trace, strict=True):
            original = before["formatted_passage"]
            restored = after["formatted_passage"]
            marks = entry["annotations"]
            for index, mark in reversed(list(enumerate(marks))):
                offset = mark["original_insert_offset"] + sum(len(x["inserted_text"]) for x in marks[:index])
                suffix = mark["inserted_text"]
                self.assertEqual(restored[offset:offset + len(suffix)], suffix)
                restored = restored[:offset] + restored[offset + len(suffix):]
            self.assertEqual(restored, original)
