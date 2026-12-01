import unittest

from clinical import rewrite_discharge


class MedicationGapTests(unittest.TestCase):
    def test_different_doses_with_equivalent_durations_require_review(self):
        for days, course in ((7, "1 week"), (14, "2 weeks")):
            first = f"Take DemoMed 1 tablet by mouth once daily for {days} days."
            second = f"Take demomed 2 tablets orally once daily for {course}."
            for language in ("en", "bn"):
                for note in (first + " " + second, second + "\n" + first):
                    with self.subTest(language=language, note=note):
                        result = rewrite_discharge(note, language)
                        self.assertEqual((result["status"], result["output"]), ("needs_review", ""))
                        self.assertIn("demomed", result["issues"][0].casefold())

    def test_different_doses_with_overlapping_daily_schedules_require_review(self):
        for daily, hours in (("once", 24), ("twice", 12), ("three times", 8), ("four times", 6)):
            note = (f"Take DemoMed 1 tablet orally {daily} daily for 1 week. "
                    f"Take DemoMed 2 tablets by mouth every {hours} hours for 7 days.")
            for language in ("en", "bn"):
                with self.subTest(language=language, daily=daily):
                    result = rewrite_discharge(note, language)
                    self.assertEqual((result["status"], result["output"]), ("needs_review", ""))

    def test_zero_quantities_withhold_whole_note(self):
        for instruction in ("Take DemoMed 1 tablet by mouth every 00 hours for 7 days.",
                            "Take DemoMed 0.00 mg orally twice daily for 7 days.",
                            "Take DemoMed 0.5 mL orally once daily for 0 weeks."):
            note = "Keep the dressing dry. " + instruction
            for language in ("en", "bn"):
                with self.subTest(language=language, instruction=instruction):
                    result = rewrite_discharge(note, language)
                    self.assertEqual((result["status"], result["output"]), ("needs_review", ""))
                    self.assertIn("DemoMed", result["issues"][0])

    def test_positive_doses_keep_original_frequency_and_duration_wording(self):
        note = ("Take DemoMed 0.5 mL orally twice daily for 14 days. "
                "Take DemoMed 0.50 mL by mouth every 12 hours for 2 weeks.")
        for language, fragments in (("en", ("twice daily", "14 days", "every 12 hours", "2 weeks")),
                                    ("bn", ("দিনে দুবার", "14 দিন", "12 ঘণ্টা অন্তর", "2 সপ্তাহ"))):
            with self.subTest(language=language):
                result = rewrite_discharge(note, language)
                self.assertEqual(result["status"], "draft")
                self.assertEqual(len(result["output"].splitlines()), 2)
                for fragment in fragments:
                    self.assertIn(fragment, result["output"])
