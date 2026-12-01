import unittest

from clinical import rewrite_discharge


class StrengthFormTests(unittest.TestCase):
    note = "Take Azithromycin 500mg tablet once daily for 3 days."

    def test_product_strength_preserves_the_source_without_inferring_a_count_or_route(self):
        for note, bn in ((self.note, "Azithromycin 500mg-এর ট্যাবলেট দিনে একবার 3 দিন ধরে নিন।"),
                         ("Take Demo-X 0.25 mg capsule orally every 8 hours for 1 week.",
                          "Demo-X 0.25 mg-এর ক্যাপসুল 8 ঘণ্টা অন্তর 1 সপ্তাহ ধরে মুখে নিন।")):
            for language, expected in (("en", note), ("bn", bn)):
                with self.subTest(note=note, language=language):
                    result = rewrite_discharge(note, language)
                    self.assertEqual((result["source"], result["status"], result["output"]), (note, "draft", expected))

    def test_zero_strength_and_unresolved_product_details_withhold_the_whole_note(self):
        for instruction in (self.note.replace("500mg", "0mg"), self.note.replace("3 days", "0 days"),
                            self.note.replace("once daily", "every 0 hours"), self.note.replace("tablet", "tablets"),
                            self.note.replace("500mg", "500mg/5mL"), self.note.replace("500mg", "250-500mg"),
                            self.note.replace("500mg", "500 Mg"), self.note.replace("Azithromycin", "half"),
                            self.note.replace("Azithromycin", "one-half"), self.note.replace("once daily", "as directed")):
            note = "Keep the dressing dry. " + instruction
            for language in ("en", "bn"):
                with self.subTest(note=note, language=language):
                    result = rewrite_discharge(note, language)
                    self.assertEqual((result["source"], result["status"], result["output"]), (note, "needs_review", ""))

    def test_mixed_strength_count_or_schedule_requires_clarification_in_either_order(self):
        for second in (self.note.replace("500mg", "250mg"), self.note.replace("tablet", "capsule"),
                       self.note.replace("once daily", "twice daily"),
                       "Take azithromycin 1 tablet by mouth once daily for 3 days.",
                       "Take azithromycin 500 mg orally once daily for 3 days."):
            for note in (self.note + " " + second, second + " " + self.note):
                for language in ("en", "bn"):
                    with self.subTest(note=note, language=language):
                        result = rewrite_discharge(note, language)
                        self.assertEqual((result["status"], result["output"]), ("needs_review", ""))
                        self.assertIn("azithromycin", result["issues"][0].casefold())

    def test_equivalent_strengths_and_distinct_medicines_remain_supported(self):
        note = (self.note + " Take azithromycin 500.0 mg tablet by mouth every 24 hours for 03 days. "
                "Take OtherMed 1 capsule orally once daily for 3 days.")
        for language in ("en", "bn"):
            with self.subTest(language=language):
                result = rewrite_discharge(note, language)
                self.assertEqual(result["status"], "draft")
                self.assertEqual(len(result["output"].splitlines()), 3)
