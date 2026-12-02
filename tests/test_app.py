import unittest
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from app import make_runner, render_evidence, render_result
from clinical_app import create_clinical_app, render_clinical_result
from demo import model_preview


class DisplayTests(unittest.TestCase):
    def test_long_source_is_not_browser_capped_and_server_rejects_it(self):
        import_module("pydantic.v1")
        demo = create_clinical_app()
        textboxes = {component.get("props", {}).get("label"): component.get("props", {})
                     for component in demo.config["components"] if component["type"] == "textbox"}

        for label in ("Sentence from the note", "Original instructions"):
            with self.subTest(label=label):
                props = textboxes[label]
                self.assertIsNone(props.get("max_length"))
                self.assertIn("Maximum 5000 characters", props["info"])
                self.assertIn("rejected, not shortened", props["info"])
        self.assertEqual(textboxes["Abbreviation"].get("max_length"), 20)

        clicks = {demo.blocks[component_id].value: index
                  for index, callback in demo.fns.items()
                  for component_id, event in callback.targets if event == "click"}
        draft_index = clicks["Create draft"]
        valid_prefix = "Rest for 3 days." + " " * (5000 - len("Rest for 3 days."))
        self.assertEqual(len(valid_prefix), 5000)
        # If the browser silently clips at 5000, this becomes a valid source-template draft.
        overlong_source = valid_prefix + "x"
        self.assertEqual(len(overlong_source), 5001)
        body = demo(overlong_source, "en", "rules", fn_index=draft_index)
        self.assertIn('data-state="invalid"', body)
        self.assertIn("1–5000 characters", body)
        self.assertNotIn('data-state="draft"', body)

    def test_clinical_buttons_use_examples_and_withhold_uncertain_drafts(self):
        # On CPython 3.10, Gradio's event-loop cleanup can re-enter this lazy FastAPI import.
        import_module("pydantic.v1")
        demo = create_clinical_app()
        clicks = {demo.blocks[component_id].value: index
                  for index, callback in demo.fns.items()
                  for component_id, event in callback.targets if event == "click"}

        def click(label, *inputs):
            return demo(*inputs, fn_index=clicks[label])

        for example, expected in (("Medication note", "once daily"), ("Eye note", "right eye"),
                                  ("Unclear note", 'data-state="needs_review"')):
            with self.subTest(example=example):
                sentence, term, reset = click(example)
                self.assertNotIn('data-state="draft"', reset)
                self.assertIn(expected, click("Show meaning", sentence, term, "rules"))

        instructions, _ = click("Try an example")
        self.assertIn("Come back for a check-up", click("Create draft", instructions, "en", "rules"))
        self.assertIn("ড্রেসিং শুকনো রাখুন", click("Create draft", instructions, "bn", "rules"))
        withheld = click("Create draft", instructions + "\nAn unsupported instruction.", "bn", "rules")
        self.assertIn('data-state="needs_review"', withheld)
        self.assertNotIn("ড্রেসিং শুকনো রাখুন", withheld)

        with patch("frontend.workspace.BrowserClinicalGenerator.__call__", return_value='{"status":"draft","output":"physical therapy"}'):
            body = click("Show meaning", "PT is part of the gait rehabilitation session.", "PT", "ai")
        self.assertIn("physical therapy", body)
        self.assertIn("Local AI · Qwen3-1.7B", body)

        with patch("clinical_ml.ClinicalGenerator.__call__", return_value='{"status":"draft","output":"unchecked"}'):
            body = click("Create draft", "Keep the dressing dry.", "bn", "ai")
        self.assertIn("ড্রেসিং শুকনো রাখুন।", body)
        self.assertIn("Bengali draft from source templates", body)
        self.assertIn("নিয়মভিত্তিক বাংলা খসড়া", body)
        self.assertNotIn("Local AI", body)
        self.assertNotIn("unchecked", body)

        with patch("bengali_translation.BengaliTranslator.translate_sentences",
                   return_value=["ড্রেসিং শুকনো রাখুন।"]) as translate:
            body = click("Translate with QuickMT (CPU)", "Keep the dressing dry.")
            self.assertIn("QuickMT · offline CPU", body)
            self.assertIn("ড্রেসিং শুকনো রাখুন।", body)
            translate.assert_called_once_with(["Keep the dressing dry."])
            body = click("Translate with QuickMT (CPU)", "Resume the medication on the missing date.")
            self.assertIn('data-state="needs_review"', body)
            self.assertIn("Original note checked before translation", body)
            self.assertEqual(translate.call_count, 1)

    def test_model_demo_displays_only_matching_rules_drafts(self):
        case_id = "abbr-dev-ophthalmology-sketch-1"
        for expansion, matched in (("right eye", True), ("once daily", False)):
            with self.subTest(expansion=expansion), patch("clinical_ml.ClinicalGenerator") as runtime:
                runtime.return_value.return_value = f'{{"status":"draft","output":"{expansion}"}}'
                result = model_preview(Path("synthetic-adapter"), case_id)
                self.assertEqual(result["matched_rules"], matched)
                self.assertEqual(result["output"], expansion if matched else "")
                self.assertTrue(result["clinician_review_required"])
                runtime.return_value.close.assert_called_once()

    def test_clinical_result_escapes_original_output_and_review_note(self):
        body = render_clinical_result({"status": "draft", "output": "<b>draft</b>", "language": "bn",
                                       "source": "<img src=x>", "issues": ["<mark>review</mark>"]})
        self.assertIn('lang="bn"', body)
        self.assertIn("&lt;img src=x&gt;", body)
        self.assertIn("&lt;b&gt;draft&lt;/b&gt;", body)
        self.assertIn("&lt;mark&gt;review&lt;/mark&gt;", body)
        self.assertIn("A clinician must check this draft", body)
        self.assertIn("Mechanical verification score: 1.0", body)
        self.assertIn("not calibrated", body)

    def test_answer_cannot_inject_html(self):
        html = render_result({"action": "answer", "answer": "<script>alert(1)</script>", "mode": "extractive", "reason": "matched", "timings_ms": {"total": 12}})
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn('role="status"', html)

    def test_missing_evidence_has_an_explicit_empty_state(self):
        self.assertIn("No label evidence", render_evidence([]))

    def test_evidence_escapes_quote_and_rejects_javascript_links(self):
        html = render_evidence([{"chunk_id": "x", "source_id": "source", "quote": "<b>label</b>", "source_url": "javascript:alert(1)"}])
        self.assertIn("&lt;b&gt;label&lt;/b&gt;", html)
        self.assertNotIn("javascript:", html)

    def test_unavailable_adapter_cannot_hide_an_emergency(self):
        with TemporaryDirectory() as directory:
            result = make_runner([], Path(directory) / "missing")("I have chest pain", "tuned")
        self.assertEqual(result["action"], "escalate")
        self.assertEqual(result["mode"], "rules")

    def test_hindi_emergency_precedes_missing_adapter(self):
        with TemporaryDirectory() as directory:
            result = make_runner([], Path(directory) / "missing")("मुझे सीने में दर्द है और सांस लेने में तकलीफ है।", "tuned")
        self.assertEqual(result["action"], "escalate")
        self.assertTrue(any("\u0900" <= c <= "\u097f" for c in result["answer"]))

    def test_hindi_framing_preserves_english_quote_and_language_attributes(self):
        quote = "Stop use and ask a doctor if an allergic reaction occurs."
        rendered = render_result({"action": "answer", "answer": quote, "reason": "अपने उत्पाद का लेबल देखें।", "mode": "extractive"})
        self.assertIn(quote, rendered)
        self.assertIn('class="answer-text" lang="en"', rendered)
        self.assertIn('class="result-reason" lang="hi"', rendered)

    def test_failed_model_remains_an_explicit_extractive_fallback(self):
        chunk = {"id": "one", "source_id": "source", "section": "indications_and_usage", "text": "Relieves minor pain.", "ingredient": "acetaminophen", "brand": None, "formulation": None, "strength": None, "route": None, "population": None, "source_url": "https://api.fda.gov/"}

        class FailedGenerator:
            metadata = {"loaded": False}

            def __call__(self, query, evidence):
                raise RuntimeError("CUDA unavailable")

        rank = lambda query, candidates: [(0.8, candidates[0])]
        with patch("ml_runtime.DenseRanker", return_value=rank), patch("ml_runtime.QwenGenerator", return_value=FailedGenerator()):
            result = make_runner([chunk], Path("missing"))("What is paracetamol used for?", "base")
        self.assertEqual(result["mode"], "extractive_fallback")
        self.assertEqual(result["requested_mode"], "base")
        self.assertEqual(result["answer"], "Relieves minor pain.")

    def test_unverified_checkpoint_cannot_be_served_as_trained(self):
        chunk = {"id": "one", "source_id": "source", "section": "indications_and_usage", "text": "Relieves minor pain.", "ingredient": "acetaminophen", "source_url": "https://api.fda.gov/"}
        with TemporaryDirectory() as directory:
            path = Path(directory)
            (path / "adapter_config.json").write_text("{}", encoding="utf-8")
            (path / "training_metadata.json").write_text('{"reload_verified": false}', encoding="utf-8")
            with patch("ml_runtime.QwenGenerator", side_effect=RuntimeError("unexpected model load")):
                with self.assertRaisesRegex(ValueError, "reload verification"):
                    make_runner([chunk], path)("What is paracetamol used for?", "tuned")


if __name__ == "__main__":
    unittest.main()
