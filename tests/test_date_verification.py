import unittest

from group_memory.date_verification import paired_counts, parse_single_date, reference_eligibility


class DateVerificationTests(unittest.TestCase):
    def test_equivalent_unambiguous_formats(self):
        for answer in ("2025-07-29", "<2025/7/29>", "July 29, 2025", "29th Jul. 2025",
                       "29/07/2025", "07/29/2025", "**2025.7.29**"):
            with self.subTest(answer=answer):
                self.assertEqual(parse_single_date(answer), ("2025-07-29", "explicit_date"))

    def test_abstains_on_ambiguous_or_qualified_answers(self):
        examples = {
            "07/08/2025": "ambiguous_numeric_order",
            "2025-02-29": "invalid_calendar_date",
            "July 29": "missing_four_digit_year",
            "by Tuesday EOD": "relative_date_without_anchor",
            "2025-07-27 or 2025-07-29": "multiple_date_expressions",
            "2025-07-29 if Procurement confirms": "free_text_time_or_qualified_answer",
            "2025-07-29 12:00": "free_text_time_or_qualified_answer",
            "Reporting owns July 29, 2025": "free_text_time_or_qualified_answer",
        }
        for answer, reason in examples.items():
            with self.subTest(answer=answer):
                self.assertEqual(parse_single_date(answer), (None, reason))

    def test_eligibility_uses_the_reference_and_question(self):
        self.assertEqual(reference_eligibility("By what date is the pack due?", "2025-07-29"),
                         ("2025-07-29", "eligible"))
        self.assertEqual(reference_eligibility("When is it due and who signs?", "2025-07-29")[1],
                         "compound_or_time_specific_question")
        self.assertEqual(reference_eligibility("What time is the exact deadline?", "2025-07-29")[1],
                         "compound_or_time_specific_question")
        self.assertNotEqual(reference_eligibility("When is the gate cleared?",
                                                 "2025-07-29 after Security signs")[1], "eligible")
        self.assertEqual(reference_eligibility("When is it due?", "2025-07-29", "conflicting guidance")[1],
                         "known_reference_or_scope_dispute")

    def test_pair_counts_keep_regressions_and_gains_separate(self):
        stats = paired_counts([(True, True), (False, True), (False, True), (True, False), (False, False)])
        self.assertEqual((stats["n"], stats["raw"], stats["annotation"], stats["delta_pp"]), (5, 2, 3, 20))
