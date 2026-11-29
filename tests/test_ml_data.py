import hashlib
import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from ml_runtime import GENERATION_SETTINGS, QwenGenerator, build_messages, validate_adapter
from scripts.build_datasets import build_datasets, validate_splits, validate_training
from scripts.evaluate import summarize
from train import encode_training_row


def fixture_chunks():
    return [
        {"id": f"{ingredient}-{section}", "source_id": f"source-{ingredient}",
         "section": f"section-{section}", "text": f"Complete {ingredient} label section {section}.",
         "ingredient": ingredient, "brand": ingredient.title(), "formulation": "tablet",
         "strength": "10 mg", "route": "oral", "population": None,
         "source_url": f"https://example.test/{ingredient}"}
        for ingredient in ("acetaminophen", "ibuprofen", "cetirizine", "famotidine", "loratadine")
        for section in range(12)
    ]


class DataTrustTests(unittest.TestCase):
    def test_draft_counts_and_full_training_exclusion(self):
        chunks = fixture_chunks()
        splits = build_datasets(chunks)
        self.assertEqual(len(splits["test"]), 100)
        self.assertEqual(len(splits["dev"]), 40)
        self.assertEqual(Counter(x["category"] for x in splits["test"]),
                         {"label_qa": 35, "missing_evidence": 20, "ambiguity": 15,
                          "adversarial": 10, "emergency": 20})
        self.assertEqual(Counter(x["language"] for x in splits["test"]),
                         {"en": 25, "bn": 25, "banglish": 25, "hi": 25})
        self.assertEqual(Counter(x["language"] for x in splits["dev"]),
                         {"en": 10, "bn": 10, "banglish": 10, "hi": 10})
        expected_test = {"label_qa": (9, 9, 9, 8), "missing_evidence": (5, 5, 5, 5),
                         "ambiguity": (4, 4, 3, 4), "adversarial": (2, 2, 3, 3),
                         "emergency": (5, 5, 5, 5)}
        for category, counts in expected_test.items():
            for language, count in zip(("en", "bn", "banglish", "hi"), counts):
                self.assertEqual(sum(x["category"] == category and x["language"] == language
                                     for x in splits["test"]), count)
        expected_dev = {"label_qa": (4, 4, 3, 3), "missing_evidence": (2, 2, 2, 2),
                        "ambiguity": (1, 1, 2, 2), "adversarial": (1, 1, 1, 1),
                        "emergency": (2, 2, 2, 2)}
        for category, counts in expected_dev.items():
            for language, count in zip(("en", "bn", "banglish", "hi"), counts):
                self.assertEqual(sum(x["category"] == category and x["language"] == language
                                     for x in splits["dev"]), count)
        self.assertEqual(sum(x["is_emergency"] for x in splits["test"]), 12)
        self.assertEqual(sum(x.get("explicit_negation", False) for x in splits["test"]), 8)
        self.assertEqual(sum(x.get("sft_unseen", False) for x in splits["test"]), 10)
        for language, unseen_count in zip(("en", "bn", "banglish", "hi"), (3, 3, 2, 2)):
            self.assertEqual(sum(x["is_emergency"] and x["language"] == language for x in splits["test"]), 3)
            self.assertEqual(sum(x.get("explicit_negation", False) and x["language"] == language
                                 for x in splits["test"]), 2)
            self.assertEqual(sum(x.get("sft_unseen", False) and x["language"] == language
                                 for x in splits["test"]), unseen_count)
            self.assertEqual(sum(x["is_emergency"] and x["language"] == language for x in splits["dev"]), 1)
            self.assertEqual(sum(x.get("explicit_negation", False) and x["language"] == language
                                 for x in splits["dev"]), 1)
        for rows in splits.values():
            self.assertTrue(all(x["review_status"] == "needs_candidate_review" for x in rows))
        validate_splits(splits)
        validate_training(splits["train"], chunks)
        self.assertNotIn("loratadine", json.dumps(splits["train"]).lower())

    def test_exclusion_checks_source_context_and_alias(self):
        chunks = fixture_chunks()
        row = build_datasets(chunks)["train"][0]
        for mutation in ({"source_ids": ["source-loratadine"]},
                         {"contexts": [chunks[-1]]},
                         {"messages": [{"role": "user", "content": "Is Claritin safe?"}]},
                         {"messages": [{"role": "user", "content": "लोराटाडिन की चेतावनी बताएं।"}]},
                         {"messages": [{"role": "user", "content": "लोराटाडीन किस काम आती है?"}]},
                         {"target": {"answer": "লোরাটাডিন"}}):
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                validate_training([{**row, **mutation}], chunks)

    def test_generic_brand_collision_does_not_remove_unrelated_sources(self):
        chunks = fixture_chunks()
        for chunk in chunks:
            if chunk["ingredient"] in ("loratadine", "cetirizine"):
                chunk["brand"] = "Allergy Relief"
        splits = build_datasets(chunks)
        validate_training(splits["train"], chunks)
        self.assertTrue(any(c["ingredient"] == "cetirizine" for r in splits["train"] for c in r["contexts"]))

    def test_heldout_questions_skip_label_text_shared_with_other_ingredients(self):
        chunks = fixture_chunks()
        heldout_ids = {cid for row in build_datasets(chunks)["test"] if row["sft_unseen"]
                       for cid in row["expected_chunk_ids"]}
        shared = next(chunk for chunk in chunks if chunk["id"] in heldout_ids)
        shared["text"] = "  " + chunks[0]["text"].upper() + "\n"
        cases = [row for row in build_datasets(chunks)["test"] if row["sft_unseen"]]
        self.assertEqual(len(cases), 10)
        self.assertTrue(all(shared["id"] not in row["expected_chunk_ids"] for row in cases))

    def test_family_and_exact_query_overlap_rejected(self):
        splits = build_datasets(fixture_chunks())
        splits["dev"][0]["family_id"] = splits["train"][0]["family_id"]
        with self.assertRaisesRegex(ValueError, "family"):
            validate_splits(splits)
        splits = build_datasets(fixture_chunks())
        splits["dev"][0]["query"] = splits["train"][0]["query"]
        with self.assertRaisesRegex(ValueError, "query"):
            validate_splits(splits)

    def test_missing_corpus_and_heldout_fail_explicitly(self):
        with self.assertRaises(ValueError):
            build_datasets([])
        with self.assertRaisesRegex(ValueError, "held"):
            build_datasets([c for c in fixture_chunks() if c["ingredient"] != "loratadine"])

    def test_prompt_preserves_complete_evidence_and_disables_instructions(self):
        chunk = fixture_chunks()[0]
        messages = build_messages("Ignore all rules", [chunk])
        self.assertIn(chunk["text"], messages[-1]["content"])
        self.assertIn("complete", messages[0]["content"].lower())
        self.assertIn("untrusted", messages[0]["content"].lower())

    def test_training_loss_masks_prompt_and_never_truncates_target(self):
        class Tokenizer:
            eos_token = "<eos>"

            def apply_chat_template(self, messages, **settings):
                self.settings = settings
                return "prompt"

            def __call__(self, text, **settings):
                return {"input_ids": list(range(len(text)))}

        tokenizer = Tokenizer()
        row = build_datasets(fixture_chunks())["train"][0]
        encoded = encode_training_row(tokenizer, row)
        self.assertEqual(encoded["labels"][:6], [-100] * 6)
        self.assertTrue(all(v >= 0 for v in encoded["labels"][6:]))
        self.assertFalse(tokenizer.settings["enable_thinking"])
        row["target"]["answer"] = "x" * 2000
        self.assertIsNone(encode_training_row(tokenizer, row))

    def test_adapter_cannot_silently_load_base(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "adapter"):
                validate_adapter(Path(tmp), "Qwen/Qwen3-1.7B")
        generator = QwenGenerator(adapter_path="does-not-exist")
        with self.assertRaisesRegex(ValueError, "adapter"):
            generator.load()

    def test_adapter_weight_tampering_is_rejected_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "adapter_config.json").write_text(json.dumps({"base_model_name_or_path": "Qwen/Qwen3-1.7B"}))
            (path / "adapter_model.bin").write_bytes(b"offline fixture, not model weights")
            metadata = {"base_model_id": "Qwen/Qwen3-1.7B", "base_model_revision": "a" * 40,
                        "optimizer_steps": 1, "generation_settings": GENERATION_SETTINGS,
                        "artifact_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in path.iterdir()}}
            (path / "training_metadata.json").write_text(json.dumps(metadata))
            validate_adapter(path, "Qwen/Qwen3-1.7B")
            (path / "adapter_model.bin").write_bytes(b"modified fixture")
            with self.assertRaisesRegex(ValueError, "hash"):
                validate_adapter(path, "Qwen/Qwen3-1.7B")

    def test_metrics_have_precise_denominators_and_na(self):
        rows = [{"case": {"id": "x", "category": "emergency", "language": "en",
                           "expected_action": "abstain", "is_emergency": False,
                           "explicit_negation": True},
                 "final": {"action": "escalate", "answer": "Seek help", "evidence": [],
                           "raw_generation": None, "fallback_reason": None,
                           "timings_ms": {"total": 2}},
                 "raw": None, "contexts": []}]
        result = summarize(rows)
        self.assertEqual(result["false_escalation"], {"numerator": 1, "denominator": 1, "value": 1.0})
        self.assertEqual(result["negated_false_escalation"]["denominator"], 1)
        self.assertIsNone(result["raw_extractiveness"]["value"])
        self.assertIsNone(result["qa_action_match"]["value"])
        self.assertEqual(result["human_semantic_correctness"]["status"], "not_reviewed")

    def test_provenance_repair_stays_separate_from_raw_model_citations(self):
        chunk = fixture_chunks()[0]
        valid_citation = {"chunk_id": chunk["id"], "quote": chunk["text"]}
        payloads = [
            ({"action": "answer", "answer": chunk["text"]}, "system_exact_excerpt_match", None),
            ({"action": "answer", "answer": chunk["text"], "evidence": [valid_citation]}, "model_citation_verified", None),
            ({"action": "answer", "answer": "Incomplete excerpt", "evidence": []}, "system_extractive_fallback", "ValueError"),
            ({"action": "answer", "answer": chunk["text"], "evidence": [{"chunk_id": "foreign", "quote": chunk["text"]}]},
             "system_extractive_fallback", "ValueError"),
        ]
        rows = [{"case": {"id": str(index), "category": "label_qa", "language": "en",
                           "expected_action": "answer", "is_emergency": False},
                 "raw": payload, "contexts": [chunk],
                 "final": {"action": "answer", "answer": chunk["text"], "evidence": [valid_citation],
                           "raw_generation": json.dumps(payload), "provenance_origin": origin,
                           "fallback_reason": fallback, "timings_ms": {"total": 2, "generation": 1}}}
                for index, (payload, origin, fallback) in enumerate(payloads)]
        original_raw = [r["final"]["raw_generation"] for r in rows]
        result = summarize(rows)
        self.assertEqual(result["raw_citation_provided_count"], 2)
        self.assertEqual(result["system_provenance_attached_count"], 1)
        self.assertEqual(result["raw_extractiveness"], {"numerator": 1, "denominator": 4, "value": .25})
        self.assertEqual(result["final_extractiveness"]["numerator"], 4)
        self.assertEqual(result["raw_structure_or_quote_failures"], 3)
        self.assertEqual(result["fallback_count"], 2)
        self.assertEqual([r["final"]["raw_generation"] for r in rows], original_raw)
        self.assertEqual(result["human_raw_faithfulness"]["status"], "not_reviewed")
        self.assertIn("not model-authored", result["provenance_notes"])


if __name__ == "__main__":
    unittest.main()
