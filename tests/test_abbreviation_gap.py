import unittest
from unittest.mock import patch

from clinical import expand_abbreviation
from clinical_ml import ClinicalPreview


class AbbreviationFieldTests(unittest.TestCase):
    def test_discharge_text_in_the_abbreviation_tab_points_to_the_rewrite_task(self):
        result = expand_abbreviation("Keep the dressing dry. Return to the clinic on Friday.", "OD")
        self.assertEqual(result["status"], "invalid")
        self.assertIn("Simplify discharge instructions", result["issues"][0])

    def test_field_role_takes_precedence_over_nearby_topic(self):
        cases = (
            ("OD", "The eye clinic wrote OD in the frequency field, with one tick on each date. "
             "Both eyes are listed in a separate field.", "once daily"),
            ("OD", "The ophthalmology chart reads frequency column: O.D.", "once daily"),
            ("OD", "The eye clinic wrote OD in the laterality field.", "right eye"),
            ("PT", "On the exercise sheet PT is printed in the signature field, followed by the "
             "physiotherapist registration number.", "physical therapist"),
        )
        for term, note, expected in cases:
            with self.subTest(note=note):
                self.assertEqual(expand_abbreviation(note, term)["output"], expected)

    def test_unbound_disputed_or_contradicted_fields_are_withheld(self):
        cases = (
            ("OD", "In the eye clinic OD is centred over the boundary between the side and frequency columns. "
             "Neither copy identifies which column it belongs to."),
            ("OD", "At the eye clinic OD was probably copied from the adjacent frequency column."),
            ("OD", "At the eye clinic OD is written in the frequency field. The entry is marked incorrect."),
            ("OD", "The eye clinic wrote OD in the frequency field, with two marks per day."),
            ("OD", "The eye clinic wrote OD in the frequency field. The log shows four ticks per date."),
            ("OD", "The eye clinic wrote OD in the frequency field. The prescriber changed it to twice daily."),
            ("OD", "The toxicology team recorded an intentional OD in the frequency field."),
            ("OD", "In the eye clinic OD was wedged between side and frequency."),
            ("OD", "In the ocular chart the side field reads OD for the left eye."),
            ("PT", "The exercise sheet has PT in the signature field beside the patient's name."),
        )
        for term, note in cases:
            with self.subTest(note=note):
                self.assertEqual(expand_abbreviation(note, term)["status"], "needs_review")

    def test_only_explicit_references_use_the_immediate_next_clause(self):
        cases = (
            ("OD: see the next line. The ophthalmology diagram records a finding in the right eye only.", "right eye"),
            ("OD: refer to the following entry.\nDocumented in the right eye only.", "right eye"),
            ("OD: see the next line. The drops are given once daily.", "once daily"),
            ("OD: see the next line. The chart mentions both eyes.", ""),
            ("OD: see the next line. The medication for the right eye only was given once daily.", ""),
            ("Eye laterality field: OD: see the next line. The chart says once daily.", ""),
            ("OD: see the next line. The diagram states a finding in the right eye only? The query was unanswered.", ""),
            ("OD: see the next line. The header is blank. There was a finding in the right eye only.", ""),
            ("Unknown term OD. The diagram records a finding in the right eye only.", ""),
        )
        for note, expected in cases:
            with self.subTest(note=note):
                self.assertEqual(expand_abbreviation(note, "OD")["output"], expected)

    @patch("clinical_ml.ClinicalGenerator")
    def test_local_ai_withholds_an_independently_wrong_field_expansion(self, generator):
        preview = ClinicalPreview("unused")
        generator.return_value.return_value = '{"status":"draft","output":"right eye"}'
        result = preview("abbreviation", "The eye clinic wrote OD in the frequency field.", "OD")
        self.assertEqual((result["status"], result["output"]), ("needs_review", ""))
        result = preview("abbreviation", "The eye clinic has OD between the side and frequency columns.", "OD")
        self.assertIsNone(result["candidate_status"])
        self.assertEqual(result["output"], "")
        self.assertEqual(generator.return_value.call_count, 1)
