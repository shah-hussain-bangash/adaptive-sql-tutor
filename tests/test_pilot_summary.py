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
        self.assertEqual(adaptive["completion_percent"], 50)
        self.assertEqual(adaptive["pre_pass_percent"], 50)
        self.assertEqual(report["adaptive_minus_fixed_final_pass_percentage_points"], 50)
        self.assertEqual(report["final_comparison"]["assigned_difference_missing_outcome_bounds_pp"],
                         {"lower": 0, "upper": 50})
        interval = report["final_comparison"]["complete_case_95_percent_interval_pp"]
        self.assertLess(interval["lower"], 0)
        self.assertGreater(interval["upper"], 50)

    def test_empty_export_leaves_rates_undefined(self):
        report = summarize(StringIO(HEADER))
        self.assertEqual(report["groups"]["adaptive"]["assigned"], 0)
        self.assertIsNone(report["groups"]["adaptive"]["final_pass_percent_completed"])
        self.assertIsNone(report["adaptive_minus_fixed_final_pass_percentage_points"])
        self.assertEqual(report["final_comparison"], {
            "complete_case_95_percent_interval_pp": None,
            "assigned_difference_missing_outcome_bounds_pp": None,
        })

    def test_all_missing_finals_have_bounds_but_no_complete_case_interval(self):
        report = summarize(StringIO(HEADER + "adaptive,pre,,0,0,\nfixed,pre,,0,0,\n"))
        self.assertEqual(report["final_comparison"]["assigned_difference_missing_outcome_bounds_pp"],
                         {"lower": -100, "upper": 100})
        self.assertIsNone(report["final_comparison"]["complete_case_95_percent_interval_pp"])

    def test_complete_groups_match_reference_interval_and_have_no_missing_range(self):
        report = summarize(StringIO(HEADER +
            "adaptive,done,0,1,1,1\n" * 20 + "adaptive,done,0,1,1,0\n" * 20 +
            "fixed,done,0,1,1,1\n" * 10 + "fixed,done,0,1,1,0\n" * 30))
        self.assertEqual(report["adaptive_minus_fixed_final_pass_percentage_points"], 25)
        self.assertEqual(report["final_comparison"]["assigned_difference_missing_outcome_bounds_pp"],
                         {"lower": 25, "upper": 25})
        self.assertEqual(report["final_comparison"]["complete_case_95_percent_interval_pp"],
                         {"lower": 3.79, "upper": 43.33})

    def test_inconsistent_outcome_is_rejected(self):
        for row in ("adaptive,done,1,2,1,\n", "fixed,pre,,0,0,1\n",
                    "other,done,0,2,1,0\n", "fixed,done,0,2,1\n"):
            with self.subTest(row=row):
                with self.assertRaisesRegex(ValueError, "CSV line 2"):
                    summarize(StringIO(HEADER + row))
