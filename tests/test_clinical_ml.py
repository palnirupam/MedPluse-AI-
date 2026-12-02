import json
import random
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock

from clinical import mechanical_confidence
from clinical_ml import (
    PREVIEW_INPUT_TOKENS,
    ClinicalGenerator,
    ClinicalInputTooLong,
    ClinicalPreview,
    clinical_messages,
    encode_inference_prompt,
    encode_training_row,
    number_tokens,
    parse_result,
)
from frontend.workspace import render_clinical_result
from ml_runtime import GENERATION_SETTINGS
from scripts.build_datasets import read_jsonl
from scripts.evaluate_clinical import human_scores, score_answer
from scripts.train_clinical import (
    BENGALI_CYCLE,
    DEFAULT_TEST,
    DEFAULT_TRAIN,
    load_splits,
    pilot_eligible,
    pilot_schedule,
)


class FakeTokenizer:
    eos_token = "<eos>"

    def apply_chat_template(self, messages, **kwargs):
        return json.dumps(messages, ensure_ascii=False)

    def __call__(self, text, **kwargs):
        return {"input_ids": [ord(char) for char in text]}


class ClinicalMlTests(unittest.TestCase):
    def test_evaluation_precision_requires_a_compatible_device(self):
        self.assertEqual(ClinicalGenerator().quantization, "4bit")
        self.assertEqual(ClinicalGenerator(quantization="8bit").quantization, "8bit")
        self.assertEqual(ClinicalGenerator(device="cpu").quantization, "none")
        with self.assertRaises(ValueError):
            ClinicalGenerator(device="cpu", quantization="8bit")

    def test_trainer_rejects_different_excerpts_from_one_medal_abstract_across_splits(self):
        with TemporaryDirectory() as directory:
            paths = {}
            for split, note in [("train", "First window around [PT]."), ("dev", "A different [PT] window.")]:
                row = {"id": split, "family": split, "text": note, "abstract_sha256": "same-abstract",
                       "split": split, "source": "medal", "task": "abbreviation", "abbreviation": "PT"}
                path = Path(directory) / f"{split}.jsonl"
                path.write_text(json.dumps(row) + "\n", encoding="utf-8")
                paths[split] = [path]
            with self.assertRaisesRegex(ValueError, "abstract text leaked"):
                load_splits(paths)

    def test_preview_checks_the_whole_prompt_and_distinguishes_an_input_limit_from_an_outage(self):
        preview = ClinicalPreview("unused")
        self.assertEqual(ClinicalGenerator().max_input_tokens, GENERATION_SETTINGS["max_input_tokens"])
        self.assertEqual(preview.engine.max_input_tokens, PREVIEW_INPUT_TOKENS)
        row = {"task": "abbreviation", "text": "The coagulation lab measured PT alongside INR.", "abbreviation": "PT"}
        tokenizer = Mock()
        for length in (3052, PREVIEW_INPUT_TOKENS, PREVIEW_INPUT_TOKENS + 1):
            tokenizer.return_value = SimpleNamespace(input_ids=SimpleNamespace(shape=(1, length)))
            if length <= PREVIEW_INPUT_TOKENS:
                self.assertIs(encode_inference_prompt(tokenizer, row, PREVIEW_INPUT_TOKENS), tokenizer.return_value)
            else:
                with self.assertRaises(ClinicalInputTooLong) as caught:
                    encode_inference_prompt(tokenizer, row, PREVIEW_INPUT_TOKENS)
                preview.engine = Mock(side_effect=caught.exception)
                result = preview("abbreviation", row["text"], "PT")
                self.assertEqual((result["source"], result["status"], result["output"]), (row["text"], "invalid", ""))
                self.assertIn("Local AI input limit", render_clinical_result(result))
                self.assertIn(str(length), result["issues"][0])

    def test_versioned_bengali_medication_training_labels(self):
        directory = Path(__file__).resolve().parents[1] / "data/clinical"
        expected = read_jsonl(directory / "train.jsonl")
        corrected = read_jsonl(directory / "bengali_medication_labels_20261128/train.jsonl")
        root = directory.parents[1]
        splits = load_splits({"train": [root / DEFAULT_TRAIN], "dev": [root / "eval/clinical/dev.jsonl"],
                              "test": [root / name for name in DEFAULT_TEST]})
        self.assertEqual(splits["train"], corrected)
        self.assertEqual(len(splits["test"]), 100 + 12 + 24 + 100 + 24)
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

    def test_mechanical_confidence_score_only_marks_verified_paths(self):
        exact = mechanical_confidence({"status": "draft", "output": "right eye",
                                       "candidate_status": "draft", "matched_rules": True,
                                       "output_method": "model"})
        template = mechanical_confidence({"status": "draft", "output": "ড্রেসিং শুকনো রাখুন।",
                                           "candidate_status": "draft", "output_method": "source_template"})
        withheld = mechanical_confidence({"status": "needs_review", "output": "",
                                          "candidate_status": "draft", "matched_rules": False})
        invalid = mechanical_confidence({"status": "draft", "output": "reference",
                                         "candidate_status": "invalid", "output_method": "source_template"})
        self.assertEqual((exact["confidence_score"], exact["confidence_band"]), (1.0, "mechanically_verified"))
        self.assertEqual(template["confidence_score"], 1.0)
        self.assertEqual((withheld["confidence_score"], invalid["confidence_score"]), (0.0, 0.0))
        self.assertFalse(exact["confidence_calibrated"])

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
