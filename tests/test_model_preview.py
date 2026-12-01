import json
import unittest
from pathlib import Path
from unittest.mock import patch

from clinical_ml import ClinicalPreview
from demo import model_preview
from scripts.evaluate_targeted_clinical import replay_case, summarize


class ClinicalPreviewTests(unittest.TestCase):
    @patch("clinical_ml.ClinicalGenerator")
    def test_english_copied_note_uses_labeled_simplification_only_after_full_source_check(self, generator):
        from frontend.workspace import render_clinical_result

        note = "Maintain the dressing dry. Return for follow-up in 7 days."
        preview = ClinicalPreview("unused")
        engine = generator.return_value
        engine.return_value = json.dumps({"status": "draft", "output": note})
        result = preview("rewrite", note, "en")
        self.assertEqual(result["output"], "Keep the dressing dry.\nCome back for a check-up in 7 days.")
        self.assertEqual((result["status"], result["output_method"], result["matched_rules"]),
                         ("draft", "source_template", False))
        self.assertIn("English draft from source templates", render_clinical_result(result))

        for raw in ({"status": "draft", "output": note.replace("7 days", "2 days")},
                    {"status": "needs_review", "output": ""}):
            engine.return_value = json.dumps(raw)
            self.assertEqual(preview("rewrite", note, "en")["output"], "")
        engine.reset_mock()
        unsupported = note + " Unless the nurse calls you first."
        engine.return_value = json.dumps({"status": "draft", "output": unsupported})
        self.assertEqual(preview("rewrite", unsupported, "en")["output"], "")
        engine.assert_not_called()

    @patch("clinical_ml.ClinicalGenerator")
    def test_english_paragraph_must_match_each_complete_instruction_in_order(self, generator):
        preview = ClinicalPreview("unused")
        first, second = "Keep the dressing dry.", "Bring your appointment letter."
        note = f"{first}\n{second}"
        for output, status in ((f"{first} {second}", "draft"), (f"{first}\r\n{second}", "draft"),
                               (first, "needs_review"), (f"{second} {first}", "needs_review"),
                               (f"{first[:-1]} {second}", "needs_review"), (note.replace("dry", "wet"), "needs_review"),
                               (note.replace("letter", "confirmation letter"), "needs_review")):
            with self.subTest(output=output):
                generator.return_value.return_value = json.dumps({"status": "draft", "output": output})
                result = preview("rewrite", note, "en")
                self.assertEqual(result["status"], status)
                self.assertEqual(result["output"], output if status == "draft" else "")

    @patch("clinical_ml.ClinicalGenerator")
    def test_new_inputs_share_engine_and_send_only_the_note(self, generator):
        preview = ClinicalPreview(Path("pilot"))
        engine = generator.return_value
        for text, meaning in (("Rehabilitation plans include PT for gait training.", "physical therapy"),
                              ("The coagulation lab measured PT for the clotting panel.", "prothrombin time")):
            engine.return_value = json.dumps({"status": "draft", "output": meaning})
            result = preview("abbreviation", text, "PT")
            self.assertEqual(result["output"], meaning)
            self.assertTrue(result["matched_rules"])
            engine.assert_called_with({"task": "abbreviation", "text": text, "abbreviation": "PT"})
        generator.assert_called_once()
        preview.close()
        engine.close.assert_called_once()

    @patch("clinical_ml.ClinicalGenerator")
    def test_withholds_mismatched_malformed_and_unavailable_candidates(self, generator):
        preview = ClinicalPreview(Path("pilot"))
        engine = generator.return_value
        text = "Take DemoMed 2 mL by mouth twice daily for 4 days."
        for output, status in ((json.dumps({"status": "draft", "output": text.replace("mL", "ML")}), "draft"),
                               ("some unchecked text", "invalid"),
                               ('{"status":"needs_review","output":""}', "needs_review")):
            engine.return_value = output
            result = preview("rewrite", text, "en")
            self.assertEqual((result["candidate_status"], result["status"], result["output"]),
                             (status, "needs_review", ""))
        engine.side_effect = OSError("Local weights missing")
        result = preview("rewrite", text, "en")
        self.assertEqual(result["output"], "")
        self.assertEqual(result["candidate_status"], "unavailable")
        self.assertIn("Local weights missing", result["issues"][0])

    @patch("clinical_ml.ClinicalGenerator")
    def test_guard_skips_empty_ambiguous_and_out_of_scope_notes(self, generator):
        preview = ClinicalPreview(Path("pilot"))
        for args in (("abbreviation", "", "PT"), ("abbreviation", "Check PT.", "PT"),
                     ("rewrite", "What should I take for chest pain?", "bn")):
            result = preview(*args)
            self.assertIsNone(result["candidate_status"])
            self.assertEqual(result["output"], "")
            self.assertTrue(result["issues"])
        generator.return_value.assert_not_called()

    @patch("clinical_ml.ClinicalGenerator")
    def test_conflicting_doses_withhold_the_whole_note_before_generation(self, generator):
        preview = ClinicalPreview(Path("pilot"))
        generator.return_value.return_value = '{"status":"draft","output":"unverified dose"}'
        text = ("Keep the dressing dry. Take FictionMed 1 tablet by mouth every 1 hour for 1 day. "
                "Take fictionmed 3 tablets orally every 01 hours for 01 days.")
        for language in ("en", "bn"):
            with self.subTest(language=language):
                result = preview("rewrite", text, language)
                self.assertEqual((result["source"], result["status"], result["output"]), (text, "needs_review", ""))
                self.assertIsNone(result["candidate_status"])
                self.assertTrue(result["issues"])
        generator.return_value.assert_not_called()

    def test_bengali_replay_counts_only_the_author_of_the_visible_draft(self):
        text = "Keep the dressing dry.\nRest for 3 days."
        reference = "ড্রেসিং শুকনো রাখুন।\n3 দিন বিশ্রাম নিন।"
        note = {"task": "rewrite", "text": text, "language": "bn", "expected_output": reference}
        wrong = '{"status":"draft","output":"Unverified candidate"}'
        abstain = '{"status":"needs_review","output":""}'
        cases = []
        for raw, method, candidate_status in (
                (json.dumps({"status": "draft", "output": reference}), "model", "draft"),
                (wrong, "source_template", "draft"), ("unparseable", "source_template", "invalid"),
                (abstain, None, "needs_review"), (f"```json\n{abstain}\n```", None, "invalid")):
            with self.subTest(raw=raw):
                replay = replay_case(note, raw)
                cases.append({"result": replay})
                guard = replay["guard"]
                self.assertEqual((guard["candidate_status"], guard["output_method"]), (candidate_status, method))
                self.assertEqual(guard["output"], reference if method else "")
                self.assertEqual(guard["matched_rules"], method == "model")
        tail = {**note, "text": text + "\nApply the cream where indicated."}
        withheld = replay_case(tail, wrong)
        self.assertIsNone(withheld["guard"]["candidate_status"])
        self.assertEqual(withheld["guard"]["output"], "")
        counts = summarize([*cases, {"result": withheld}], "result")
        self.assertEqual(counts["guarded_shown"]["numerator"], 3)
        self.assertEqual((counts["model_drafts_shown"], counts["source_template_drafts_shown"]), (1, 2))
        self.assertEqual((counts["withheld_before_inference"], counts["withheld_after_inference"]), (1, 2))

    @patch("clinical_ml.ClinicalGenerator")
    def test_cli_accepts_fresh_bengali_rewrite_and_requires_a_task(self, generator):
        generator.return_value.return_value = '{"status":"draft","output":"ড্রেসিং শুকনো রাখুন।"}'
        result = model_preview(Path("pilot"), text="Keep the dressing dry.", language="bn")
        self.assertEqual((result["language"], result["output"]), ("bn", "ড্রেসিং শুকনো রাখুন।"))
        self.assertEqual(result["output_method"], "model")
        self.assertIsNone(result["case_id"])
        with self.assertRaises(ValueError):
            model_preview(Path("pilot"), text="Check PT.")
        generator.return_value.side_effect = RuntimeError("CUDA unavailable")
        with self.assertRaisesRegex(RuntimeError, "CUDA unavailable"):
            model_preview(Path("pilot"), text="Keep the dressing dry.", language="bn")

    @patch("clinical_ml.ClinicalGenerator")
    def test_cli_preserves_full_temperature_note_when_candidate_omits_a_line(self, generator):
        engine = generator.return_value
        source = ("Check your temperature at 8:40 tonight.\n"
                  "Call the on-call nurse immediately if it is above 38.50 degrees Celsius.")
        first = "আজ রাতে 8:40-এ শরীরের তাপমাত্রা মাপুন।"
        engine.return_value = json.dumps({"status": "draft", "output": first})
        result = model_preview(Path("pilot"), text=source, language="bn")
        self.assertEqual((result["original"], result["status"], result["output_method"]),
                         (source, "draft", "source_template"))
        self.assertEqual(result["output"].splitlines(),
                         [first, "তাপমাত্রা 38.50°C-এর বেশি হলে সঙ্গে সঙ্গে অন-কল নার্সকে ফোন করুন।"])
        engine.reset_mock()
        source += "\nCheck your temperature at 11:75 each morning."
        result = model_preview(Path("pilot"), text=source, language="bn")
        self.assertEqual((result["original"], result["status"], result["output"]), (source, "needs_review", ""))
        engine.assert_not_called()
