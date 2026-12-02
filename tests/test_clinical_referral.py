import unittest
from unittest.mock import patch

from bengali_translation import BengaliTranslator
from clinical import CARE_GUIDANCE, expand_abbreviation, rewrite_discharge
from clinical_ml import ClinicalPreview
from frontend.workspace import render_clinical_result


class ClinicalReferralTests(unittest.TestCase):
    def test_unsupported_questions_include_care_guidance_without_a_draft(self):
        questions = (
            "Is this dose suitable for me?",
            "My symptoms have changed. Is that normal?",
            "Can you suggest another treatment?",
            "which use medicine for my pain",
        )
        for text in questions:
            for language in ("en", "bn"):
                with self.subTest(text=text, language=language):
                    result = rewrite_discharge(text, language)
                    self.assertEqual((result["status"], result["output"]), ("needs_review", ""))
                    self.assertTrue(any(CARE_GUIDANCE[language] in issue for issue in result["issues"]))
                    self.assertIn(CARE_GUIDANCE[language], render_clinical_result(result))

    def test_ambiguous_expansion_refers_for_help_and_keeps_source(self):
        result = expand_abbreviation("Please check PT.", "PT")
        self.assertEqual((result["status"], result["output"], result["source"]),
                         ("needs_review", "", "Please check PT."))
        self.assertIn(CARE_GUIDANCE["en"], " ".join(result["issues"]))

    def test_existing_refusal_is_not_duplicated_and_drafts_are_unaffected(self):
        result = rewrite_discharge("What should I take for chest pain?", "en")
        self.assertEqual(sum(CARE_GUIDANCE["en"] in issue for issue in result["issues"]), 1)
        result = rewrite_discharge("Rest for 3 days.", "bn")
        self.assertEqual((result["status"], result["output"], result["issues"]),
                         ("draft", "3 দিন বিশ্রাম নিন।", []))

    @patch("clinical_ml.ClinicalGenerator")
    def test_ai_and_translation_keep_referrals_without_running_a_model(self, generator):
        text = "I feel worse. Is that normal?"
        result = ClinicalPreview("unused")("rewrite", text, "en")
        self.assertIsNone(result["candidate_status"])
        self.assertIn(CARE_GUIDANCE["en"], " ".join(result["issues"]))
        generator.return_value.assert_not_called()
        with patch.object(BengaliTranslator, "translate_sentences") as translate:
            result = BengaliTranslator().guarded(text)
            self.assertIn(CARE_GUIDANCE["bn"], " ".join(result["issues"]))
            translate.assert_not_called()
