import json
import random
import unittest
from pathlib import Path

from clinical_ml import clinical_messages, encode_training_row, number_tokens, parse_result
from scripts.build_datasets import read_jsonl
from scripts.evaluate_clinical import human_scores, score_answer
from scripts.train_clinical import BENGALI_CYCLE, pilot_eligible, pilot_schedule


class FakeTokenizer:
    eos_token = "<eos>"

    def apply_chat_template(self, messages, **kwargs):
        return json.dumps(messages, ensure_ascii=False)

    def __call__(self, text, **kwargs):
        return {"input_ids": [ord(char) for char in text]}


class ClinicalMlTests(unittest.TestCase):
    def test_versioned_bengali_medication_training_labels(self):
        directory = Path(__file__).resolve().parents[1] / "data/clinical"
        expected = read_jsonl(directory / "train.jsonl")
        corrected = read_jsonl(directory / "bengali_medication_labels_20261128/train.jsonl")
        self.assertEqual(len(expected), 37)
        replacements = {
            "rewrite-train-demo-a-medication-bn": "DemoMedA-এর 1টি ট্যাবলেট দিনে দুবার মুখে খান, 5 দিন ধরে।",
            "rewrite-train-demo-b-medication-bn": "DemoMedB-এর 2টি ট্যাবলেট দিনে একবার মুখে খান, 3 দিন ধরে।",
        }
        for row in expected:
            if row["id"] in replacements:
                medication = replacements.pop(row["id"])
                self.assertEqual(row["review_status"], "candidate_review_pending")
                row["required_facts"][0]["reference"] = medication
                _, second_instruction = row["expected_output"].split("\n")
                row["expected_output"] = f"{medication}\n{second_instruction}"
                self.assertEqual(number_tokens(row["expected_output"]), number_tokens(row["text"]))
        self.assertFalse(replacements)
        self.assertEqual(corrected, expected)

    def test_label_mask_and_prompt_without_reference(self):
        row = {"task": "abbreviation", "text": "Example SOB sentence", "abbreviation": "SOB",
               "expected_expansion": "shortness of breath"}
        self.assertNotIn(row["expected_expansion"], json.dumps(clinical_messages(row)))
        encoded = encode_training_row(FakeTokenizer(), row)
        labels = encoded["labels"]
        self.assertTrue(all(token == -100 for token in labels[:labels.index(ord("{"))]))
        target = "".join(chr(token) for token in labels if token != -100)
        self.assertTrue(target.endswith("<eos>"))
        self.assertTrue(score_answer(row, parse_result(target.removesuffix("<eos>")))["expansion_exact"])

    def test_invalid_model_output_and_missing_fact_are_not_accepted(self):
        row = {"task": "rewrite", "text": "Return in 3 days. Bring your list.", "language": "en",
               "expected_output": "Come back in 3 days. Bring your list.",
               "required_facts": [{"reference": "Bring your list"}]}
        for raw in ('{"status":"needs_review","output":"Advice"}', '["draft"]', '"draft"'):
            self.assertEqual(parse_result(raw)["status"], "invalid")
        checks = score_answer(row, parse_result('{"status":"draft","output":"Come back in 4 days."}'))
        self.assertFalse(checks["numeric_tokens_exact"])
        self.assertFalse(checks["required_fact_strings_present"])

    def test_fence_compatibility_still_rejects_extra_content(self):
        raw = '```json\n{"status":"draft","output":"right eye"}\n```'
        self.assertEqual(parse_result(raw)["status"], "invalid")
        self.assertEqual(parse_result(raw, allow_fence=True)["output"], "right eye")
        self.assertEqual(parse_result("Explanation\n" + raw, allow_fence=True)["status"], "invalid")

    def test_scores_require_decisions_on_unmodified_draft(self):
        draft = {"id": "case", "text": "Original source", "language": "en", "draft": "Original draft"}
        self.assertIsNone(human_scores([draft], [])["human_omission_rate"]["value"])
        grade = {**draft, "facts_added": False, "important_omission": True}
        self.assertEqual(human_scores([draft], [grade])["human_omission_rate"]["value"], 1)
        with self.assertRaises(ValueError):
            human_scores([draft], [{**grade, "draft": "Changed draft"}])

    def test_partial_review_excludes_blank_drafts_and_still_validates_them(self):
        pending = {"id": "a", "text": "Source A", "language": "en", "draft": "Draft A",
                   "facts_added": None, "important_omission": None}
        graded = {**pending, "id": "b", "facts_added": False, "important_omission": False}
        reviews = [pending, graded]
        scores = human_scores(reviews, reviews)
        self.assertEqual(scores["rewrites_awaiting_human_grading"], 1)
        self.assertEqual(scores["human_factual_consistency"], {"numerator": 1, "denominator": 1, "value": 1.0})
        for invalid in ([pending, pending], [{**pending, "important_omission": False}],
                        [{**pending, "draft": "Changed draft"}]):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                human_scores(reviews, invalid)

    def test_pilot_balances_sources_tasks_and_languages_and_uses_training_only(self):
        rows = [
            {"id": "m1", "source": "medal", "task": "abbreviation", "review_status": "published_label"},
            {"id": "m2", "source": "medal", "task": "abbreviation", "review_status": "published_label"},
            {"id": "s", "source": "synthetic", "task": "abbreviation", "review_status": "candidate_review_pending"},
            {"id": "s-en", "source": "synthetic", "task": "rewrite", "language": "en", "review_status": "candidate_review_pending"},
            {"id": "s-bn", "source": "synthetic", "task": "rewrite", "language": "bn", "review_status": "candidate_reviewed"},
        ]
        self.assertTrue(all(pilot_eligible(row) for row in rows))
        self.assertFalse(pilot_eligible({**rows[0], "review_status": "candidate_review_pending"}))
        self.assertFalse(pilot_eligible({**rows[3], "source": "real_patient_record"}))
        self.assertFalse(pilot_eligible({**rows[3], "language": "de"}))
        pairs = [(row, row["id"]) for row in rows]
        schedule = pilot_schedule(pairs, 8, random.Random(17))
        self.assertEqual(schedule, pilot_schedule(pairs, 8, random.Random(17)))
        self.assertEqual([encoded for _, encoded in schedule[1:4]], ["s-bn", "s", "s-en"])
        self.assertEqual({schedule[0][1], schedule[4][1]}, {"m1", "m2"})
        with self.assertRaisesRegex(ValueError, "encodable training examples"):
            pilot_schedule(pairs[:-1], 4, random.Random(17))

        focused = pilot_schedule(pairs, 60, random.Random(17), BENGALI_CYCLE)
        self.assertEqual([row["language"] for i, (row, _) in enumerate(focused) if i % 3 != 2], ["bn"] * 40)
        rehearsal = [(row["source"], row.get("language")) for row, _ in focused[2::3]]
        self.assertEqual(rehearsal, ([("synthetic", "en"), ("synthetic", None), ("medal", None)] * 7)[:20])


if __name__ == "__main__":
    unittest.main()
