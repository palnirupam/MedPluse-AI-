import unittest
from unittest.mock import Mock, patch

from bengali_translation import BengaliTranslator
from clinical import rewrite_discharge
from clinical_ml import ClinicalPreview


class DischargeCoverageTests(unittest.TestCase):
    def test_semicolon_separates_complete_medicine_instructions_in_both_languages(self):
        source = ("Take SampleMed 1 tablet orally twice daily for 3 days; "
                  "Take TrialMed 2 mg by mouth once daily for 5 days.")
        for language, expected in (
            ("en", "Take SampleMed 1 tablet orally twice daily for 3 days.\n"
                   "Take TrialMed 2 mg by mouth once daily for 5 days."),
            ("bn", "SampleMed 1টি ট্যাবলেট দিনে দুবার 3 দিন ধরে মুখে নিন।\n"
                   "TrialMed 2 mg দিনে একবার 5 দিন ধরে মুখে নিন।"),
        ):
            with self.subTest(language=language):
                result = rewrite_discharge(source, language)
                self.assertEqual((result["status"], result["output"]), ("draft", expected))
                self.assertEqual(result["source"], source)

    def test_semicolon_does_not_hide_conflicts_unknown_tails_or_shared_conditions(self):
        medicine = "Take SampleMed 1 tablet orally twice daily for 3 days"
        for source in (
            ";",
            " ; ; ",
            medicine + "; Take SampleMed 2 tablets orally twice daily for 3 days.",
            medicine + "; Take SampleMed 1 tablet orally once daily for 3 days.",
            medicine + "; Increase another medicine if needed.",
            medicine + "; then take half the dose.",
            "If the wound is dry, keep the dressing dry; Rest for 4 days.",
            "Keep the dressing dry; Rest for 4 days unless the nurse says otherwise.",
            "Do not remove the dressing until Monday; Rest for 4 days.",
        ):
            for language in ("en", "bn"):
                with self.subTest(source=source, language=language):
                    result = rewrite_discharge(source, language)
                    self.assertEqual((result["status"], result["output"]), ("needs_review", ""))

    def test_sequential_list_markers_are_structure_not_doses(self):
        source = ("1. Maintain the dressing dry.,2. Take SampleMed 0.75 mg orally every 8 hours for 4 days.,"
                  "3. Return for follow-up in 9 days.")
        expected = {
            "en": ("Keep the dressing dry.\nTake SampleMed 0.75 mg orally every 8 hours for 4 days.\n"
                   "Come back for a check-up in 9 days."),
            "bn": ("ড্রেসিং শুকনো রাখুন।\nSampleMed 0.75 mg 8 ঘণ্টা অন্তর 4 দিন ধরে মুখে নিন।\n"
                   "9 দিন পরে আবার দেখাতে আসুন।"),
        }
        for language, output in expected.items():
            with self.subTest(language=language):
                result = rewrite_discharge(source, language)
                self.assertEqual((result["status"], result["output"]), ("draft", output))
                self.assertEqual(result["source"], source)

    def test_narrative_instruction_prefixes_reuse_supported_instructions(self):
        source = ("The patient was instructed to maintain the dressing dry. "
                  "She needs to rest for 6 days.")
        for language, expected in (
            ("en", "Keep the dressing dry.\nRest for 6 days."),
            ("bn", "ড্রেসিং শুকনো রাখুন।\n6 দিন বিশ্রাম নিন।"),
        ):
            with self.subTest(language=language):
                result = rewrite_discharge(source, language)
                self.assertEqual((result["status"], result["output"]), ("draft", expected))
                self.assertNotEqual(result["output"], source)

    def test_narrative_diet_shower_and_return_note_is_complete_in_both_languages(self):
        source = ("The patient is discharged with instructions to seek medical attention in the event if she develops "
                  "fever, chills, or decreased urine output. "
                  "She is discharged on a low-sodium diet with activity as tolerated. "
                  "She is instructed that she may shower; however, she is to undergo no underwater soaking activities "
                  "for approximately three weeks.")
        expected = {
            "en": ("Get medical help if you develop fever, chills, or decreased urine output.\n"
                   "Follow a low-sodium diet. Be active as much as you can tolerate.\n"
                   "You may shower.\nDo not soak in water for approximately three weeks."),
            "bn": ("জ্বর, কাঁপুনি বা প্রস্রাবের পরিমাণ কমে যাওয়া দেখা দিলে চিকিৎসা নিন।\n"
                   "কম সোডিয়ামযুক্ত খাবার খান। যতটা সহ্য হয় ততটা কাজকর্ম করুন।\n"
                   "আপনি গোসল করতে পারেন।\nপ্রায় তিন সপ্তাহ পানিতে ডুবে থাকবেন না।"),
        }
        for language, output in expected.items():
            with self.subTest(language=language):
                result = rewrite_discharge(source, language)
                self.assertEqual((result["status"], result["output"]), ("draft", output))
                self.assertEqual(result["source"], source)
                self.assertTrue(result["clinician_review_required"])

    def test_independent_prohibition_keeps_numeric_duration_and_approximation(self):
        for duration, expected in (("9 days", "9 দিন"), ("two weeks", "দুই সপ্তাহ")):
            for approximate, qualifier in (("", ""), ("approximately ", "প্রায় ")):
                with self.subTest(duration=duration, approximate=approximate):
                    source = f"You may shower; however, she is to avoid soaking in water for {approximate}{duration}."
                    result = rewrite_discharge(source, "bn")
                    self.assertEqual((result["status"], result["output"]),
                                     ("draft", f"আপনি গোসল করতে পারেন।\n{qualifier}{expected} পানিতে ডুবে থাকবেন না।"))

    def test_cast_care_and_local_warning_preserve_destination_site_and_logic(self):
        source = ("Maintain your cast completely dry for 9 days. "
                  "Go to the emergency department at once if toe numbness and swelling develops.")
        for language, expected in (
            ("en", "Keep your cast completely dry for 9 days.\nGo to the emergency department right away if your toes feel numb and swell."),
            ("bn", "9 দিন আপনার কাস্ট পুরোপুরি শুকনো রাখুন।\nপায়ের আঙুল অবশ লাগলে ও ফুলে গেলে সঙ্গে সঙ্গে জরুরি বিভাগে যান।"),
        ):
            with self.subTest(language=language):
                result = rewrite_discharge(source, language)
                self.assertEqual((result["status"], result["output"]), ("draft", expected))
                self.assertEqual(result["source"], source)

    def test_meal_timing_and_release_descriptor_preserve_explicit_drug_facts(self):
        source = ("Take SampleMed 0.625 mcg orally once daily 45 minutes after lunch. "
                  "Do not crush or chew the extended-release capsule.")
        for language, expected in (
            ("en", "Take SampleMed 0.625 mcg orally one time each day 45 minutes after lunch.\n"
                   "Do not crush (grind up) or chew the extended-release capsule."),
            ("bn", "SampleMed 0.625 mcg মুখে দিনে একবার দুপুরের খাবারের 45 মিনিট পরে নিন।\n"
                   "ওষুধ ধীরে ধীরে ছাড়ে এমন ক্যাপসুলটি গুঁড়ো করবেন না বা চিবোবেন না।"),
        ):
            with self.subTest(language=language):
                result = rewrite_discharge(source, language)
                self.assertEqual((result["status"], result["output"]), ("draft", expected))
                self.assertEqual(result["source"], source)

    def test_testing_is_not_rewritten_as_collection_and_deadlines_stay_distinct(self):
        source = ("Finish urine testing at 14:05 on Monday. "
                  "Hand in the sample container at the laboratory counter by 15:20.")
        for language, expected in (
            ("en", "Finish your urine test at 14:05 on Monday.\nHand in the sample container at the laboratory counter by 15:20."),
            ("bn", "সোমবার 14:05-এ প্রস্রাব পরীক্ষা সম্পন্ন করুন।\n15:20-এর মধ্যে নমুনার পাত্রটি পরীক্ষাগারের কাউন্টারে জমা দিন।"),
        ):
            with self.subTest(language=language):
                result = rewrite_discharge(source, language)
                self.assertEqual((result["status"], result["output"]), ("draft", expected))
                self.assertNotIn("collect", result["output"].lower())

    def test_new_forms_withhold_unknown_qualifiers_zeros_and_conflicting_regimens(self):
        meal = "Take SampleMed 0.625 mcg orally once daily 45 minutes after lunch."
        for source in (
            "Keep the cast completely dry for 0 days.",
            "Keep the cast completely dry for 1.5 days.",
            "Do not keep the plaster cast completely dry for 14 days.",
            "Keep the cast dry for 9 days unless it becomes loose.",
            "Keep the cast dry for 9 days. Visit the orthopaedic casualty room immediately if finger swelling does not develop.",
            "Keep the cast dry for 9 days. Visit the casualty room tomorrow if finger swelling develops.",
            "Visit the orthopaedic casualty room immediately if finger swelling or numbness develops after 2 hours.",
            "Visit the emergency department immediately if toe numbness and unusual discoloration develops.",
            meal.replace("0.625", "0"),
            meal.replace("0.625", "0.0"),
            meal.replace("SampleMed", "the"),
            meal.replace("45 minutes", "0 minutes"),
            meal.replace("once daily", "twice daily"),
            meal + " " + meal.replace("0.625", "1.25"),
            meal + " " + meal.replace("once daily 45 minutes after lunch", "twice daily for 4 days"),
            meal + " " + meal.replace("after", "before"),
            meal + " " + meal.replace("lunch", "dinner"),
            meal + " " + meal.replace("45 minutes", "20 minutes"),
            "Take SampleMed 0.625 mcg orally once daily for 4 days. " + meal,
            "Take SampleMed 0.625 mcg tablet once daily for 4 days. " + meal,
            meal + " Do not crush or chew the extended-release capsule unless the doctor says so.",
            meal + " Do not crush or chew the delayed-release capsule until Tuesday.",
            meal.replace("once daily", "not once daily"),
            meal.replace("once daily", "once daily only"),
            meal.replace("once daily", "once daily with food"),
            meal.replace("once daily", "once daily without food"),
            meal.replace("once daily", "once daily if hungry"),
            "Finish urine testing at 24:05 on Monday.",
            "Finish urine testing at 14:05 on Monday unless you have already collected it.",
            "Hand in the sample container at the laboratory counter after 15:20.",
            "Keep the cast dry for 9 days. Hand in the sample container at an unknown desk before 15:20.",
        ):
            for language in ("en", "bn"):
                with self.subTest(source=source, language=language):
                    result = rewrite_discharge(source, language)
                    self.assertEqual((result["status"], result["output"]), ("needs_review", ""))

    @patch("clinical_ml.ClinicalGenerator")
    def test_new_complete_forms_stay_guarded_against_copied_and_partial_model_prose(self, generator):
        sources = (
            "Take SampleMed 1 tablet orally twice daily for 3 days; Take TrialMed 2 mg by mouth once daily for 5 days.",
            "Maintain your cast completely dry for 9 days. Go to the emergency department at once if toe numbness and swelling develops.",
            "Take SampleMed 0.625 mcg orally once daily 45 minutes after lunch. Do not crush or chew the extended-release capsule.",
            "Finish urine testing at 14:05 on Monday. Hand in the sample container at the laboratory counter by 15:20.",
        )
        preview = ClinicalPreview("unused")
        translator = BengaliTranslator()
        for source in sources:
            for language in ("en", "bn"):
                with self.subTest(source=source, language=language):
                    reference = rewrite_discharge(source, language)
                    self.assertEqual(reference["status"], "draft")
                    self.assertNotEqual(reference["output"], source)
                    generator.return_value.return_value = '{"status":"draft","output":"' + source + '"}'
                    result = preview("rewrite", source, language)
                    self.assertEqual((result["status"], result["output_method"], result["output"]),
                                     ("draft", "source_template", reference["output"]))
            for candidate in (source, "এখন বিশ্রাম নিন।", rewrite_discharge(source, "bn")["output"].splitlines()[0]):
                with self.subTest(source=source, candidate=candidate):
                    translator.translate_sentences = Mock(return_value=[candidate])
                    result = translator.guarded(source)
                    self.assertEqual((result["status"], result["output_method"], result["output"]),
                                     ("draft", "source_template", rewrite_discharge(source, "bn")["output"]))

    def test_unknown_or_scope_sensitive_note_withholds_every_instruction(self):
        for source in (
            "1. Keep the dressing dry.,3. Rest for 4 days.",
            "1. Keep the dressing dry.,2. Take SampleMed 1 tablet orally once daily for 4 days.,"
            "3. Take SampleMed 2 tablets orally once daily for 4 days.",
            "The patient was instructed to keep the dressing dry unless it bleeds.",
            "She may take SampleMed 1 tablet orally once daily for 4 days.",
            "She was not instructed to keep the dressing dry.",
            "Keep the dressing dry. The patient was instructed to ",
            "Keep the dressing dry.\n.",
            "He is discharged on a low-sodium diet with activity as tolerated unless he feels faint.",
            "He is discharged on an unspecified diet with activity as tolerated.",
            "If the dressing is dry, you may shower; however, she needs to rest for 4 days.",
            "You may shower only if the wound is dry; however, she needs to rest for 4 days.",
            "You may shower; however, she is to avoid soaking in water for approximately zero weeks.",
            "You may shower; however, she is to avoid soaking in water for 0 days.",
            "Keep the dressing dry. Seek medical attention if you develop fever or a new unexplained symptom.",
            "Keep the dressing dry. Seek medical attention if you develop fever unless the nurse disagrees.",
        ):
            for language in ("en", "bn"):
                with self.subTest(source=source, language=language):
                    result = rewrite_discharge(source, language)
                    self.assertEqual((result["status"], result["output"]), ("needs_review", ""))

    @patch("clinical_ml.ClinicalGenerator")
    def test_guarded_ai_uses_only_the_complete_verified_source_rendering(self, generator):
        source = "The patient was instructed to maintain the dressing dry. She needs to rest for 6 days."
        preview = ClinicalPreview("unused")
        generator.return_value.return_value = '{"status":"draft","output":"' + source + '"}'
        result = preview("rewrite", source, "en")
        self.assertEqual((result["status"], result["output_method"], result["output"]),
                         ("draft", "source_template", "Keep the dressing dry.\nRest for 6 days."))
        generator.return_value.return_value = '{"status":"draft","output":"Stop every medicine."}'
        result = preview("rewrite", source, "en")
        self.assertEqual((result["status"], result["output"]), ("needs_review", ""))
        result = preview("rewrite", source, "bn")
        self.assertEqual((result["status"], result["output_method"], result["output"]),
                         ("draft", "source_template", "ড্রেসিং শুকনো রাখুন।\n6 দিন বিশ্রাম নিন।"))

    @patch("clinical_ml.ClinicalGenerator")
    def test_both_guarded_callers_withhold_an_unsupported_tail_before_inference(self, generator):
        generator.return_value.side_effect = AssertionError("Unsupported source reached inference")
        preview = ClinicalPreview("unused")
        translator = BengaliTranslator()
        translator.translate_sentences = Mock(side_effect=AssertionError("Unsupported source reached translation"))
        for source in (
            "Take SampleMed 1 tablet orally twice daily for 3 days; Increase another medicine if needed.",
            "The patient was instructed to maintain the dressing dry. She may increase any dose.",
            "Keep the cast dry for 9 days. Visit the casualty room tomorrow if finger swelling develops.",
            "Take SampleMed 0.625 mcg orally once daily 45 minutes after lunch. Do not crush or chew it unless the nurse agrees.",
            "Finish urine testing at 14:05 on Monday. Submit the sample container somewhere else.",
        ):
            for language in ("en", "bn"):
                with self.subTest(source=source, language=language):
                    result = preview("rewrite", source, language)
                    self.assertEqual((result["status"], result["output"]), ("needs_review", ""))
                    self.assertIsNone(result["candidate_status"])
            result = translator.guarded(source)
            self.assertEqual((result["status"], result["output"]), ("needs_review", ""))
            self.assertIsNone(result["candidate_status"])

    def test_quickmt_untranslated_or_partial_prose_cannot_replace_the_new_complete_translation(self):
        source = "She is discharged on a low-fat diet with activity as tolerated. She may shower."
        translator = BengaliTranslator()
        for candidate in (source, "You may shower.", "আপনি গোসল করতে পারেন।"):
            with self.subTest(candidate=candidate):
                translator.translate_sentences = Mock(return_value=[candidate])
                result = translator.guarded(source)
                self.assertEqual((result["status"], result["output_method"], result["output"]),
                                 ("draft", "source_template", "কম চর্বিযুক্ত খাবার খান। যতটা সহ্য হয় ততটা কাজকর্ম করুন।\n"
                                  "আপনি গোসল করতে পারেন।"))


if __name__ == "__main__":
    unittest.main()
