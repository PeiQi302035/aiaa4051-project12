import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from group_memory.evidence_audit import known_support_coverage


class EvidenceAuditTests(unittest.TestCase):
    def test_equivalent_supports_are_alternatives(self):
        result = known_support_coverage([["original", "confirmation"]], ["confirmation"])
        self.assertEqual(result["hit_groups"], 1)
        self.assertTrue(result["all_known_groups_hit"])

    def test_multiple_known_facets_require_multiple_groups(self):
        result = known_support_coverage([["owner"], ["date"]], ["owner"])
        self.assertTrue(result["any_known_group_hit"])
        self.assertFalse(result["all_known_groups_hit"])

    def test_empty_labels_cannot_count_as_perfect_coverage(self):
        for groups in [[], [[]]]:
            with self.assertRaises(ValueError):
                known_support_coverage(groups, [])
