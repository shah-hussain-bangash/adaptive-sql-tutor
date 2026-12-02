from io import StringIO
import unittest

from pilot_summary import summarize

HEADER = "arm,stage,pre_correct,practice_attempts,practice_correct,post_correct\n"


class PilotSummaryTests(unittest.TestCase):
    def test_compares_groups_and_keeps_unfinished_in_assigned_denominator(self):
        report = summarize(StringIO(HEADER +
            "adaptive,done,0,3,1,1\n"
            "adaptive,practice,1,0,0,\n"
            "fixed,done,1,2,1,1\n"
            "fixed,done,0,2,1,0\n"))
        adaptive = report["groups"]["adaptive"]
        self.assertEqual(adaptive["final_pass_percent_completed"], 100)
        self.assertEqual(adaptive["final_pass_percent_assigned"], 50)
        self.assertEqual(adaptive["missing_final"], 1)
        self.assertEqual(adaptive["pre_pass_percent"], 50)
        self.assertEqual(report["adaptive_minus_fixed_final_pass_percentage_points"], 50)

    def test_empty_export_leaves_rates_undefined(self):
        report = summarize(StringIO(HEADER))
        self.assertEqual(report["groups"]["adaptive"]["assigned"], 0)
        self.assertIsNone(report["groups"]["adaptive"]["final_pass_percent_completed"])
        self.assertIsNone(report["adaptive_minus_fixed_final_pass_percentage_points"])

    def test_inconsistent_outcome_is_rejected(self):
        for row in ("adaptive,done,1,2,1,\n", "fixed,pre,,0,0,1\n",
                    "other,done,0,2,1,0\n", "fixed,done,0,2,1\n"):
            with self.subTest(row=row):
                with self.assertRaisesRegex(ValueError, "CSV line 2"):
                    summarize(StringIO(HEADER + row))
