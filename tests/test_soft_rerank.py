import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from group_memory.soft_rerank import SoftReranker, build_candidates


def message(i, content, **fields):
    return {"msg_node": f"Msg_{i}", "content": content, "author": f"User_{i}", "role": "Software Engineer",
            "_channel": "EmergencyResponseAgent", "phase_name": "Architecture Design", **fields}


class SoftRerankTests(unittest.TestCase):
    def test_overlap_fills_exact_candidate_budget(self):
        a = [(i, 1) for i in range(200)]
        c = build_candidates(a, a, 100)
        self.assertEqual(len(c), 100)
        self.assertEqual(len({r["message_index"] for r in c}), 100)
        self.assertEqual(c[0]["content_score"], 1)

    def test_gold_and_synthesis_fields_cannot_affect_features(self):
        m = [message(1, "Ops owns the fallback behavior.")]
        changed = copy.deepcopy(m)
        changed[0].update(is_noise=True, is_decision_point=True, decision_label="GOLD", decision_change_metadata={"answer":"GOLD"})
        a, b = SoftReranker(m), SoftReranker(changed)
        q = a.targets("Who owns backup behavior?", "User_9")
        c = {"message_index":0,"content_score":1}
        self.assertEqual(a.features(c,q), b.features(c,q))
        self.assertFalse(set(changed[0]) - set(m[0]) & set(b.messages[0]))

    def test_asking_user_is_not_unconditionally_targeted(self):
        r = SoftReranker([message(1, "An update.")])
        self.assertEqual(r.targets("What is the deadline?", "User_1").authors, [])
        self.assertEqual(r.targets("What is my deadline?", "User_1").authors, ["User_1"])

    def test_owner_is_not_the_message_author(self):
        r = SoftReranker([message(1, "Ops owns the fallback behavior.", author="User_7")])
        q = r.targets("Who owns fallback behavior?", "User_7")
        f = r.features({"message_index":0},q)
        self.assertEqual(f["speaker"], 0)
        self.assertGreater(f["relation"], 0)

    def test_speaker_role_question_uses_role_metadata(self):
        r = SoftReranker([message(1, "Lock the feedback schema first.", role="Risk Analyst")])
        q = r.targets("What does the Risk Analyst recommend first?", "User_7")
        self.assertEqual(r.features({"message_index":0},q)["speaker"],1)

    def test_responsible_alias_targets_relation_not_author(self):
        r=SoftReranker([message(1,"Finance Ops owns cutoff and exception approvals.")])
        q=r.targets("What is financial operations responsible for?","User_1")
        f=r.features({"message_index":0},q)
        self.assertEqual(f["speaker"],0)
        self.assertGreater(f["relation"],0)

    def test_longest_phase_without_losing_separate_phase(self):
        r = SoftReranker([message(1,"a",phase_name="Internal Compliance Audit"),
                          message(2,"b",phase_name="Internal Compliance Audit - Findings Review"),
                          message(3,"c",phase_name="Define Requirements")])
        q=r.targets("Internal Compliance Audit - Findings Review and Define Requirements",None)
        self.assertNotIn("Internal Compliance Audit",q.phases)
        self.assertEqual(len(q.phases),2)

    def test_camel_case_group_is_found_in_spaced_question(self):
        r=SoftReranker([message(1,"a")])
        self.assertEqual(r.targets("Emergency Response Agent rollout",None).groups,["EmergencyResponseAgent"])

    def test_soft_scope_keeps_cross_group_candidates(self):
        r=SoftReranker([message(1,"different event",_channel="Other"),message(2,"related event")])
        q=r.targets("Emergency Response Agent",None)
        cs=[{"message_index":0,"content_score":1},{"message_index":1,"content_score":0.9}]
        self.assertEqual({v["message_index"] for v in r.select(cs,q,k=2)},{0,1})

    def test_no_person_removes_both_person_features(self):
        r=SoftReranker([message(1,"unrelated"),message(2,"my update",author="User_7")])
        q=r.targets("What is my update?","User_7")
        cs=[{"message_index":0,"content_score":1},{"message_index":1,"content_score":1}]
        self.assertEqual(r.select(cs,q,"full",1)[0]["message_index"],1)
        self.assertEqual(r.select(cs,q,"no_person",1)[0]["message_index"],0)

    def test_no_active_cues_equals_content_control(self):
        r=SoftReranker([message(1,"an event"),message(2,"another event")])
        q=r.targets("What happened?","User_7")
        cs=[{"message_index":0,"content_score":1},{"message_index":1,"content_score":0.8}]
        self.assertEqual(r.select(cs,q,"fusion"),r.select(cs,q,"full"))


if __name__ == "__main__":
    unittest.main()
