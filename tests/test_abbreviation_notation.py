import unittest

from clinical import expand_abbreviation


class AbbreviationNotationTests(unittest.TestCase):
    def test_frequency_is_recognized_before_a_compact_duration(self):
        cases = (
            ("Take DemoMed 250 mg TDSx5 days.", "TDS", "three times daily"),
            ("Take DemoMed 250 mg TDSxfive days.", "TDS", "three times daily"),
            ("Take DemoMed 250 mg TDSx5.", "TDS", "three times daily"),
            ("Take DemoMed 250 mg b.d.x7 days.", "BD", "twice daily"),
            ("Take DemoMed 250 mg QID\u00d72 weeks.", "QID", "four times daily"),
        )
        for note, term, expected in cases:
            with self.subTest(note=note):
                result = expand_abbreviation(note, term)
                self.assertEqual((result["status"], result["output"]), ("draft", expected))
                self.assertEqual(result["source"], note)
                self.assertTrue(result["clinician_review_required"])

    def test_compact_notation_still_requires_medication_context(self):
        for note in ("Record TDSx5 days here.", "The label reads TDSxfive days."):
            with self.subTest(note=note):
                self.assertEqual(expand_abbreviation(note, "TDS")["status"], "needs_review")

    def test_target_must_not_be_a_substring_of_another_word(self):
        for note, term in (
            ("Take DemoMed 250 mg TDSxyz.", "TDS"),
            ("Take DemoMed 250 mg TDSx5abc.", "TDS"),
            ("Take DemoMed 250 mg XTDSx5 days.", "TDS"),
            ("The patient has h/ox5 asthma.", "h/o"),
        ):
            with self.subTest(note=note):
                self.assertEqual(expand_abbreviation(note, term)["status"], "invalid")

    def test_compact_notation_keeps_conflicts_and_repeated_targets_in_review(self):
        for note in (
            "Take DemoMed 250 mg TDSx5 days, with two doses per day.",
            "Take DemoMed 250 mg TDSx5 days, not three times daily.",
            "Take DemoMed 250 mg TDSx5 days; take OtherMed TDSx7 days.",
        ):
            with self.subTest(note=note):
                result = expand_abbreviation(note, "TDS")
                self.assertEqual((result["status"], result["output"]), ("needs_review", ""))

    def test_plain_prescription_entries_support_frequency_and_conditional_dosing(self):
        cases = (
            ("Tablet DemoMed OD", "OD", "once daily"),
            ("Capsule DemoMed OD for 7 days.", "OD", "once daily"),
            ("Tablet DemoMed ODx7 days.", "OD", "once daily"),
            ("Gel DemoMed SOS for 7 days.", "SOS", "if needed"),
            ("Cream DemoMed PRN for 2 weeks.", "PRN", "as needed"),
        )
        for note, term, expected in cases:
            with self.subTest(note=note):
                result = expand_abbreviation(note, term)
                self.assertEqual((result["status"], result["output"]), ("draft", expected))

    def test_prescription_context_does_not_resolve_ambiguous_or_disputed_entries(self):
        cases = (
            ("Tablet DemoMed OD, possibly copied from another chart.", "OD"),
            ("Tablet DemoMed OD for the right eye.", "OD"),
            ("The clinician documented a tablet OD.", "OD"),
            ("The eye clinic has OD between the side and frequency columns.", "OD"),
            ("Tablet DemoMed OD, two doses per day.", "OD"),
            ("Eye drops DemoMed ODx5 days.", "OD"),
            ("The gel label contains SOS beside the stock number.", "SOS"),
            ("Tablet DemoMed HS for 5 days.", "HS"),
        )
        for note, term in cases:
            with self.subTest(note=note):
                result = expand_abbreviation(note, term)
                self.assertEqual((result["status"], result["output"]), ("needs_review", ""))

    def test_quoted_sentence_end_does_not_import_the_next_sentences_specialty(self):
        for note, term in (
            ("The stamp reads 'PT awaiting review.' No rehabilitation department is identified.", "PT"),
            ('The transfer note says "OT pending." The surgical department has not been named.', "OT"),
        ):
            with self.subTest(note=note):
                result = expand_abbreviation(note, term)
                self.assertEqual((result["status"], result["output"]), ("needs_review", ""))

    def test_negated_or_absent_specialty_details_cannot_establish_a_meaning(self):
        for note, term in (
            ("PT with no rehabilitation context supplied.", "PT"),
            ("PT, rehabilitation department is not specified.", "PT"),
            ("OT, surgical context is absent.", "OT"),
            ("RA with neither oxygen nor saturation context available.", "RA"),
            ("OD, the eye clinic is not named.", "OD"),
            ("D/C with no ward or hospital named.", "D/C"),
            ("HS, bedtime context is unavailable.", "HS"),
            ("BD with no medication instruction present.", "BD"),
            ("SOS without a prescription or medication chart.", "SOS"),
        ):
            with self.subTest(note=note):
                result = expand_abbreviation(note, term)
                self.assertEqual((result["status"], result["output"]), ("needs_review", ""))

    def test_asserted_context_survives_unrelated_negation_or_a_contrast(self):
        for note, term, expected in (
            ("PT for gait exercises, no pain reported.", "PT", "physical therapy"),
            ("No laboratory details were supplied, but PT is for gait training.", "PT", "physical therapy"),
            ("The oral tablet BD is recorded as twice daily with no nausea.", "BD", "twice daily"),
            ("The ocular examination records OD vision loss, without pain.", "OD", "right eye"),
            ("The operation note records h/o hernia repair with no prior transfusions.", "h/o", "history of"),
        ):
            with self.subTest(note=note):
                result = expand_abbreviation(note, term)
                self.assertEqual((result["status"], result["output"]), ("draft", expected))


if __name__ == "__main__":
    unittest.main()
