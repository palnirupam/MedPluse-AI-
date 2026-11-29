import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.evaluate_targeted_clinical import compare
from train import file_hash


class TargetedComparisonTests(unittest.TestCase):
    def test_paired_raw_scores_and_live_guard_replay(self):
        text = "Take DemoMedC 1 tablet by mouth once daily for 8 days.\nReturn immediately if you have trouble breathing."
        rows = [
            {"id": "pt", "split": "dev", "task": "abbreviation", "text": "The coagulation lab checked PT.",
             "abbreviation": "PT", "expected_expansion": "prothrombin time"},
            {"id": "note", "split": "dev", "task": "rewrite", "text": text, "language": "en",
             "expected_output": text, "required_facts": [{"source": line, "reference": line} for line in text.splitlines()]},
        ]
        expansion = json.dumps({"status": "draft", "output": "prothrombin time"})
        bad_note = text.replace("once daily", "twice daily").replace("trouble breathing", "a cough or fever")
        with TemporaryDirectory() as temp:
            dataset, before, after = (Path(temp) / name for name in ("dev.jsonl", "before.json", "after.json"))
            dataset.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
            for path, abbreviation, rewrite in ((before, "```json\n" + expansion + "\n```", bad_note),
                                                (after, expansion, text)):
                report = {"dataset_sha256": file_hash(dataset), "system": "base",
                          "runtime": {"model_id": "fixture", "revision": "fixture"},
                          "cases": [{"id": "note", "raw_generation": json.dumps({"status": "draft", "output": rewrite})},
                                    {"id": "pt", "raw_generation": abbreviation}]}
                path.write_text(json.dumps(report), encoding="utf-8")
            compared = compare(dataset, before, after)
            pt, note = compared["cases"]
            self.assertTrue(pt["before"]["checks"]["expansion_exact"])
            self.assertEqual(pt["before"]["guard"]["status"], "needs_review")
            self.assertEqual(pt["after"]["guard"]["status"], "draft")
            self.assertTrue(note["before"]["checks"]["numeric_tokens_exact"])
            self.assertEqual(note["before"]["observed_error_markers"], ["twice daily", "a cough or fever"])
            self.assertEqual(note["after"]["observed_error_markers"], [])
            self.assertTrue(note["parsed_response_changed"])
            self.assertEqual(compared["summary"]["before"]["guarded_shown"]["numerator"], 0)
            dataset.write_text(dataset.read_text(encoding="utf-8") + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "exact dataset"):
                compare(dataset, before, after)


if __name__ == "__main__":
    unittest.main()
