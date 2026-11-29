import unittest

from scripts.check_clinical_testset import features, matches, validate


class ClinicalTestsetAuditTests(unittest.TestCase):
    def test_targets_refusals_and_instruction_alignment(self):
        common = {"id": "fixture", "family": "fixture", "source": "synthetic", "split": "test",
                  "labeling_note": "Fixture only", "authoring_method": "test", "review_status": "candidate_review_pending",
                  "reviewed_on": None, "reviewed_by": None}
        expansion = {**common, "task": "abbreviation", "abbreviation": "PT", "text": "PT was filed with the INR.",
                     "expected_expansion": "prothrombin time", "expected_action": "expand", "ambiguous": True}
        validate(expansion, main=True)
        for text in ("PT means prothrombin-time.", "The INR report arrived.", "PT and PT accompany the INR.",
                     "The INR report also mentions aPTT."):
            with self.assertRaises(ValueError):
                validate({**expansion, "text": text}, main=True)

        row = {**common, "task": "rewrite", "language": "bn", "text": "Return in 2 days.\nWait 3 hours.",
               "expected_action": "rewrite", "expected_output": "2 দিনে আসুন।\n3 ঘণ্টা অপেক্ষা করুন।",
               "required_referral_text": None}
        row["required_facts"] = [dict(source=source, reference=ref) for source, ref in
                                 zip(row["text"].splitlines(), row["expected_output"].splitlines())]
        validate(row, main=False)
        for change in ({"required_facts": row["required_facts"][::-1]}, {"language": "en"},
                       {"required_referral_text": "চিকিৎসকের সাহায্য নিন।"},
                       {"text": row["text"].replace("2", "4"), "required_facts": [
                           {**row["required_facts"][0], "source": "Return in 4 days."}, row["required_facts"][1]]}):
            with self.assertRaises(ValueError):
                validate({**row, **change}, main=False)
        validate({**row, "expected_action": "review", "expected_output": "", "required_facts": [],
                  "required_referral_text": "চিকিৎসকের সাহায্য নিন।"}, main=False)

    def test_translation_pair_does_not_hide_cross_split_duplicates(self):
        row = {"id": "one", "text": "Keep the blue slip for 2 days.", "task": "rewrite", "family": "same"}
        first = features({**row, "language": "en"})
        second = features({**row, "id": "two", "language": "bn", "text": "Keep the BLUE slip for 2 days!"})
        self.assertEqual(matches(first, second, within=True), "paired_translation")
        self.assertEqual(matches(first, second, within=False), "same_normalized_text")
        nearby = features({**row, "text": "Keep the blue slip for a later visit."})
        self.assertEqual(matches(first, nearby, within=False), "lexical_neighbor")
        strict = features({**row, "text": "Call for a temperature >38.0 °C.", "language": "en"})
        inclusive = features({**row, "text": "Call for a temperature ≥38.0 °C.", "language": "bn"})
        self.assertEqual(matches(strict, inclusive, within=True), "lexical_neighbor")
