import unittest

from clinical_medication import rewrite_medication_course


class MedicationCourseTests(unittest.TestCase):
    def test_explicit_stages_keep_dose_day_and_more_days_in_source_order(self):
        source = "SampleMed 175 mg p.o. on day 1, then 85 mg p.o. daily for 6 more days"
        for language, output in (
            ("en", "SampleMed 175 mg by mouth on day 1. Then 85 mg by mouth daily for 6 more days."),
            ("bn", "SampleMed 175 mg মুখে 1 নম্বর দিনে নিন। তারপর 85 mg মুখে প্রতিদিন আরও 6 দিন ধরে নিন।"),
        ):
            with self.subTest(language=language):
                result = rewrite_medication_course(source, language)
                self.assertIsNotNone(result)
                self.assertEqual(result["output"], output)
                self.assertEqual(result["medicine"], "samplemed")

    def test_dotted_oral_and_daily_frequency_shorthand_is_expanded(self):
        for schedule, english, bengali in (
            ("q.6h.", "every 6 hours", "6 ঘণ্টা অন্তর"),
            ("q.d.", "daily", "প্রতিদিন"),
            ("b.i.d.", "twice daily", "দিনে দুবার"),
            ("t.i.d.", "three times daily", "দিনে তিনবার"),
            ("q.i.d.", "four times daily", "দিনে চারবার"),
        ):
            source = f"TrialMed 325 mg p.o. {schedule} for 7 days"
            with self.subTest(schedule=schedule):
                self.assertIsNotNone(rewrite_medication_course(source, "en"))
                self.assertEqual(rewrite_medication_course(source, "en")["output"],
                                 f"TrialMed 325 mg by mouth {english} for 7 days.")
                self.assertEqual(rewrite_medication_course(source, "bn")["output"],
                                 f"TrialMed 325 mg মুখে {bengali} 7 দিন ধরে নিন।")

    def test_then_as_needed_preserves_symptom_logic_and_does_not_repeat_numbers(self):
        source = "SampleMed 2 puffs every 5 hours for 3 days and then as needed for cough or wheeze"
        self.assertIsNotNone(rewrite_medication_course(source, "en"))
        self.assertEqual(rewrite_medication_course(source, "en")["output"],
                         "SampleMed 2 puffs every 5 hours for 3 days. Then use the same dose as needed for cough or wheeze.")
        self.assertEqual(rewrite_medication_course(source, "bn")["output"],
                         "SampleMed 2 পাফ 5 ঘণ্টা অন্তর 3 দিন ধরে নিন। তারপর কাশি বা শ্বাসে সাঁ সাঁ শব্দ হলে প্রয়োজনে একই ডোজ নিন।")

    def test_explicit_route_is_not_invented_for_an_omitted_route(self):
        source = "SampleMed 12 mg twice daily for 5 days"
        self.assertIsNotNone(rewrite_medication_course(source, "en"))
        self.assertEqual(rewrite_medication_course(source, "en")["output"],
                         "SampleMed 12 mg twice daily for 5 days.")
        self.assertEqual(rewrite_medication_course(source, "bn")["output"],
                         "SampleMed 12 mg দিনে দুবার 5 দিন ধরে নিন।")

    def test_p_r_n_keeps_fixed_interval_and_indication(self):
        source = "TrialMed 1 tablet by mouth q.8h p.r.n. pain"
        self.assertIsNotNone(rewrite_medication_course(source, "en"))
        self.assertEqual(rewrite_medication_course(source, "en")["output"],
                         "TrialMed 1 tablet by mouth every 8 hours as needed for pain.")
        self.assertEqual(rewrite_medication_course(source, "bn")["output"],
                         "TrialMed 1 ট্যাবলেট মুখে 8 ঘণ্টা অন্তর ব্যথা হলে প্রয়োজনে নিন।")

    def test_unknown_tails_zeros_ambiguous_stages_and_units_are_not_accepted(self):
        for source in (
            "SampleMed 0 mg p.o. twice daily for 5 days",
            "SampleMed 5 mg p.o. every 0 hours for 5 days",
            "SampleMed 5 mg p.o. twice daily for 0 days",
            "SampleMed 5 mg p.o. twice daily if dizzy",
            "Do not take SampleMed 5 mg p.o. twice daily",
            "SampleMed 5 mg p.o. twice daily unless the nurse changes it",
            "SampleMed 5 units p.o. twice daily",
            "SampleMed 5 mg p.o. OD",
            "SampleMed 5 mg p.o. twice daily, 10 mg p.o. once daily",
            "SampleMed 5 mg p.o. twice daily then one daily",
            "SampleMed 5 mg p.o. twice daily then stop every medicine",
            "SampleMed 5 mg p.o. twice daily for 2 days then TrialMed 10 mg daily",
            "SampleMed 5 mg p.o. on day 0, then 10 mg p.o. daily for 2 days",
            "SampleMed 5 mg p.o. on day 1 for 3 days",
            "SampleMed 5 mg p.o. on day 2, then 10 mg p.o. on day 1",
            "SampleMed 5 mg p.o. on day 1, then 10 mg p.o. on day 1",
            "SampleMed 2 puffs p.o. daily for 3 days",
            "SampleMed 2 puffs every 5 hours for 3 days then p.o. as needed for cough",
            "SampleMed 1 tablet p.o. daily for 3 days then 5 mg p.o. daily for 2 days",
            "SampleMed 5 mg p.o. daily for 3 days then 2 mL p.o. daily for 2 days",
            "SampleMed 1 to 2 tablets p.o. daily for 3 days",
            "SampleMed 5 mg p.o. daily for 2 more days",
            "the 5 mg twice daily",
            "SampleMed 5 mg IV daily",
        ):
            for language in ("en", "bn"):
                with self.subTest(source=source, language=language):
                    self.assertIsNone(rewrite_medication_course(source, language))


if __name__ == "__main__":
    unittest.main()
