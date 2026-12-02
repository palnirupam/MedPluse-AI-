import re
import unittest

from clinical import _discharge_instructions, rewrite_discharge


class ComplexDischargeTests(unittest.TestCase):
    def test_driving_duration_and_clearance_stay_linked(self):
        source = ("No driving for 2 to 3 weeks. She must be able to stop in an emergency "
                  "and be off narcotic pain medicine. Keep the dressing dry.")
        for language in ("en", "bn"):
            result = rewrite_discharge(source, language)
            self.assertEqual(result["status"], "draft", result["issues"])
            self.assertEqual(re.findall(r"\d+", result["output"]), ["2", "3"])
            for invalid in (source.replace("and be off", "or be off"),
                            source.replace("She must be able to stop in an emergency and be off narcotic pain medicine. ", ""),
                            source.replace("and be off narcotic pain medicine", "and take narcotic pain medicine")):
                self.assertEqual(rewrite_discharge(invalid, language)["output"], "")
        self.assertIn("Before driving, you must be able to stop in an emergency and not be taking narcotic pain medicine.",
                      rewrite_discharge(source, "en")["output"])

    def test_dotted_medication_words_stay_in_their_instruction(self):
        source = "TrialMed 2 mg p.o. q.6h. for 4 days. Keep the dressing dry."
        for language in ("en", "bn"):
            self.assertEqual(_discharge_instructions(source, language),
                             ["TrialMed 2 mg p.o. q.6h. for 4 days", "Keep the dressing dry"])
            self.assertEqual(_discharge_instructions("TrialMed 2 mg b.i.d. Keep the dressing dry.", language),
                             ["TrialMed 2 mg b.i.d", "Keep the dressing dry"])

    def test_explicit_sequential_courses_preserve_doses_and_order(self):
        source = ("TrialMed 120 mg p.o. on day 1, then 60 mg p.o. daily for 3 more days. "
                  "Keep the dressing dry.")
        for language in ("en", "bn"):
            result = rewrite_discharge(source, language)
            self.assertEqual(result["status"], "draft", result["issues"])
            self.assertEqual(re.findall(r"\d+", result["output"]), ["120", "1", "60", "3"])
        self.assertEqual(rewrite_discharge(source, "en")["output"],
                         "TrialMed 120 mg by mouth on day 1. Then 60 mg by mouth daily for 3 more days.\n"
                         "Keep the dressing dry.")

    def test_mixed_narrative_note_is_complete_in_both_languages(self):
        source = ("She will maintain clear liquids at home, goal 72 ounces per day, "
                  "maintain activity at home, but no heavy lifting or straining. "
                  "Can shower starting tomorrow, drain site care and wound care reviewed.")
        for language in ("en", "bn"):
            result = rewrite_discharge(source, language)
            self.assertEqual(result["status"], "draft", result["issues"])
            self.assertEqual(re.findall(r"\d+", result["output"]), ["72"])
            self.assertEqual(len(result["output"].splitlines()), 4)
        english = rewrite_discharge(source, "en")["output"]
        self.assertIn("do not lift heavy things or strain", english)
        self.assertIn("has been reviewed", english)

    def test_courses_cannot_bypass_same_medicine_conflict_checks(self):
        course = "TrialMed 20 mg p.o. twice daily for 2 days, then 10 mg daily for 3 days."
        other = "Take trialmed 5 mg by mouth once daily for 6 days."
        second = "TrialMed 30 mg p.o. daily for 2 days, then 10 mg daily for 3 days."
        for language in ("en", "bn"):
            for source in (course + " " + other, other + " " + course, course + " " + second):
                result = rewrite_discharge(source, language)
                self.assertEqual((result["status"], result["output"]), ("needs_review", ""))

    def test_new_grammar_withholds_ambiguous_or_partially_supported_notes(self):
        sources = (
            "TrialMed 20 mg daily for 2 days, then one daily.",
            "TrialMed 20 mg OD for 2 days.",
            "TrialMed 20 mg daily for 2 days, then 10 mg daily if pain persists.",
            "TrialMed 20 mg daily for 2 days. Unless the nurse calls first.",
            "She will maintain clear liquids at home, goal 72 ounces per day, unless advised otherwise.",
            "Can shower starting tomorrow, wound care reviewed except the drain.",
            "TrialMed 20 mg p.o. daily for 2 days; stop if a rash develops.",
            "TrialMed 20 mg p.o. q.0h. for 2 days.",
        )
        for language in ("en", "bn"):
            for source in sources:
                with self.subTest(source=source, language=language):
                    result = rewrite_discharge(source, language)
                    self.assertEqual((result["status"], result["output"]), ("needs_review", ""))
