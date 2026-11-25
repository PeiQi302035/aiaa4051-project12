import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from group_memory.event_memory import EventMemory, phase_family, timestamp_value, version_cues


def message(i, content="General release progress.", **changes):
    return {"msg_node": f"m{i}", "content": content, "author": "User_1", "role": "Engineer",
            "_channel": "Release", "phase_name": "Release Review", "timestamp": "2025-07-20T08:00:00",
            **changes}


class EventMemoryTests(unittest.TestCase):
    def setUp(self):
        self.config = json.loads((ROOT / "configs/event_memory_v1.json").read_text())
        self.messages = [message(i) for i in range(100)]
        self.messages += [message(100, "Agreed. Change to decision: export cutoff now applies at 15:00.",
                                  timestamp="2025-07-20T10:00:00", phase_name="Release Review - Revision"),
                          message(101, "Maybe we should change the export cutoff to 16:00?",
                                  timestamp="2025-07-21T18:00:00")]
        self.query = "What is the current export cutoff for Release Review?"

    def test_phase_family_preserves_event_identity(self):
        self.assertEqual(phase_family("Release Review - Revision"), phase_family("Release Review"))
        self.assertNotEqual(phase_family("Release Review"), phase_family("Security Review"))

    def test_timestamps_keep_order_within_same_calendar_day(self):
        self.assertLess(timestamp_value("2025-07-20T08:00:00"), timestamp_value("2025-07-20T10:00:00"))
        self.assertEqual(timestamp_value("missing"), 0)

    def test_proposal_is_not_treated_as_confirmed(self):
        features = version_cues(self.messages[101]["content"])
        self.assertTrue(features["proposal"])
        self.assertFalse(features["commitment"])

    def test_duplicate_ids_are_rejected(self):
        with self.assertRaises(ValueError):
            EventMemory([message(1), message(1)], self.config)

    def test_invalid_budget_cannot_drop_the_original_context(self):
        bad = {**self.config, "expansion_slots": 95}
        with self.assertRaises(ValueError):
            EventMemory(self.messages, bad)

    def test_new_confirmed_revision_beats_later_generic_progress(self):
        event = EventMemory(self.messages, self.config)
        query = event.query(self.query, None)
        pool = list(range(98)) + [100, 101]
        content = {i: 1.0 for i in pool}
        chosen, trace = event.select(query, list(range(100)), pool, content, use_versions=True)
        self.assertEqual(chosen[:5], list(range(5)))
        self.assertEqual(chosen[5], 100)
        self.assertEqual(len(chosen), 10)
        self.assertEqual(len(set(chosen)), 10)
        self.assertGreater(trace[0]["version_bonus"], 0)

    def test_non_update_questions_keep_original_e5_order(self):
        event = EventMemory(self.messages, self.config)
        query = event.query("Who described export cutoff in Release Review?", None)
        chosen, trace = event.select(query, list(range(100)), list(range(100)),
                                     {i: float(i) for i in range(100)}, use_versions=True)
        self.assertEqual(chosen, list(range(10)))
        self.assertEqual(trace, [])

    def test_candidate_expansion_is_bounded_and_controls_share_the_pool(self):
        event = EventMemory(self.messages, self.config)
        query = event.query(self.query, None)
        scores = [0.1] * 100 + [2, 1]
        hits = [(100, 2), (101, 1)] + [(i, .1) for i in range(98)]
        pool, content, trace = event.candidates(query, list(range(100)), hits, scores)
        self.assertEqual(len(pool), 100)
        self.assertEqual(len(set(pool)), 100)
        self.assertEqual(pool[:10], list(range(10)))
        self.assertIn(100, pool)
        original = copy.deepcopy((pool, content, trace))
        event.select(query, list(range(100)), pool, content, use_versions=False)
        event.select(query, list(range(100)), pool, content, use_versions=True)
        self.assertEqual((pool, content, trace), original)

    def test_synthetic_flags_do_not_enter_features_or_selection(self):
        changed = copy.deepcopy(self.messages)
        for m in changed:
            m.update(is_noise=True, is_decision_point=True, decision_label="SECRET_REFERENCE",
                     gold_answer="SECRET_REFERENCE", question_type="knowledge_update")
        a, b = (EventMemory(messages, self.config) for messages in (self.messages, changed))
        qa, qb = a.query(self.query, None), b.query(self.query, None)
        for i in range(len(changed)):
            self.assertEqual(a.features(i, qa), b.features(i, qb))
            self.assertNotIn("SECRET_REFERENCE", str(b.messages[i]))

    def test_unrelated_revision_does_not_receive_status_bonus(self):
        self.messages[100]["content"] = "Agreed. Change to decision: catering bookings are now paused."
        event = EventMemory(self.messages, self.config)
        query = event.query(self.query, None)
        self.assertFalse(event.features(100, query)["status_eligible"])

    def test_explicit_topic_excludes_other_projects_from_version_bonus(self):
        self.messages[0]["topic"] = "Transaction Monitoring Framework"
        self.messages[100].update(topic="Treasury Interfaces", content="Agreed, export cutoff now applies at 15:00.")
        event = EventMemory(self.messages, self.config)
        query = event.query("What is the current export cutoff in the Transaction Monitoring Framework?", None)
        self.assertTrue(query.topics)
        self.assertFalse(event.features(100, query)["status_eligible"])

    def test_inferred_event_requires_agreement_between_anchors(self):
        self.messages[100].update(phase_name="Unrelated Review", content="Agreed, export cutoff now applies at 15:00.")
        event = EventMemory(self.messages, self.config)
        query = event.query("What is the current export cutoff?", None, anchors=[0, 1, 2, 3, 4])
        self.assertTrue(query.anchor_events)
        self.assertFalse(event.features(100, query)["status_eligible"])

    def test_ambiguous_event_does_not_receive_a_version_bonus(self):
        event = EventMemory(self.messages, self.config)
        query = event.query("What is the current export cutoff?", None)
        self.assertFalse(event.features(100, query)["status_eligible"])

    def test_explicit_group_blocks_other_group_with_same_phase_name(self):
        self.messages[100]["_channel"] = "Other Team"
        event = EventMemory(self.messages, self.config)
        query = event.query("What is the current export cutoff for Release Review?", None)
        query.groups = {"Release"}
        self.assertFalse(event.features(100, query)["status_eligible"])


if __name__ == "__main__":
    unittest.main()
