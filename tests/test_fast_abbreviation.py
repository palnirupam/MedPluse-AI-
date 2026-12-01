import json
import unittest
from importlib.util import find_spec
from types import SimpleNamespace
from unittest.mock import Mock, patch

from clinical_ml import MODELS
from frontend.local_ai import BrowserClinicalGenerator
from ml_runtime import GENERATION_SETTINGS

ROW = {"task": "abbreviation", "text": "The patient has OD pain and blurred vision.", "abbreviation": "OD"}


@unittest.skipUnless(find_spec("torch"), "CPU tensor support required")
class VerifiedAbbreviationTests(unittest.TestCase):
    def setUp(self):
        import torch

        self.torch = torch
        self.reference = json.dumps({"status": "draft", "output": "right eye"})
        self.tokenizer = Mock()
        self.tokenizer.encode.side_effect = lambda text, **opts: [ord(ch) + 2 for ch in text]
        self.tokenizer.decode.side_effect = lambda ids, **opts: "".join(chr(i - 2) for i in ids if i > 1)
        self.tokenizer.pad_token_id = 0
        batch = SimpleNamespace(input_ids=torch.tensor([[0, 201, 202]]), attention_mask=torch.tensor([[0, 1, 1]]))
        batch.to = lambda device: batch
        self.tokenizer.return_value = batch
        self.model = Mock(device=torch.device("cpu"), training=False)
        self.model.config.model_type = "qwen3"
        self.model.generation_config.eos_token_id = [0, 1]
        self.model.generation_config.to_diff_dict.return_value = {"do_sample": True, "top_p": 0.95}
        self.engine = Mock(model=self.model, tokenizer=self.tokenizer, device="cuda", metadata={},
                           max_input_tokens=GENERATION_SETTINGS["max_input_tokens"])
        self.engine.model_id, self.engine.revision = MODELS["base"]
        self.wrapper = BrowserClinicalGenerator(self.engine)
        for name in ("max_memory_allocated", "max_memory_reserved"):
            self.start_patch(patch.object(torch.cuda, name, return_value=0))
        self.start_patch(patch("clinical_ml.render_prompt", return_value="prompt"))

    def start_patch(self, patcher):
        patcher.start()
        self.addCleanup(patcher.stop)

    def predict(self, text, *, eos=1, near_tie=False):
        tokens = self.tokenizer.encode(text) + [eos]

        def forward(*, input_ids, attention_mask, use_cache, logits_to_keep):
            self.assertFalse(use_cache)
            self.assertEqual(attention_mask.tolist(), [[0] + [1] * (input_ids.shape[1] - 1)])
            self.assertEqual(input_ids[0, :3].tolist(), [0, 201, 202])
            logits = self.torch.full((1, logits_to_keep, 256), -3.0)
            for index in range(logits_to_keep):
                token = tokens[min(index, len(tokens) - 1)]
                logits[0, index, token] = 8.0
                if near_tie and index == 2:
                    logits[0, index, (token + 1) % 256] = 7.75
            return SimpleNamespace(logits=logits)

        def resume(*, input_ids, attention_mask, max_new_tokens, do_sample, pad_token_id):
            accepted = input_ids[0, 3:].tolist()
            self.assertTrue(accepted)
            self.assertEqual(accepted, tokens[:len(accepted)])
            self.assertEqual(attention_mask.tolist(), [[0] + [1] * (input_ids.shape[1] - 1)])
            self.assertEqual(max_new_tokens, GENERATION_SETTINGS["max_new_tokens"] - len(accepted))
            self.assertFalse(do_sample)
            self.assertEqual(pad_token_id, 0)
            return self.torch.tensor([[0, 201, 202] + tokens])

        self.model.side_effect = forward
        self.model.generate.side_effect = resume
        self.engine.return_value = text

    def test_matches_and_obeys_either_eos_including_an_early_eos(self):
        for raw, eos in ((self.reference, 0), (self.reference, 1), (self.reference[:4], 1)):
            with self.subTest(raw=raw, eos=eos):
                self.predict(raw, eos=eos)
                self.assertEqual(self.wrapper(ROW), raw)
                self.assertEqual(self.engine.metadata["last_decode_path"], "verified")
                self.assertEqual(self.engine.metadata["last_output_tokens"], len(raw) + 1)
        self.model.generate.assert_not_called()
        self.engine.assert_not_called()

    def test_mismatch_resumes_from_the_target_prediction(self):
        raw = self.reference.replace("right eye", "once daily")
        self.predict(raw)
        self.assertEqual(self.wrapper(ROW), raw)
        self.assertEqual(self.engine.metadata["last_decode_path"], "resumed")
        self.model.generate.assert_called_once()
        self.engine.assert_not_called()

    def test_small_margin_and_modified_generation_settings_use_ordinary_decode(self):
        self.predict(self.reference, near_tie=True)
        self.assertEqual(self.wrapper(ROW), self.reference)
        self.engine.assert_called_once_with(ROW)
        self.model.reset_mock()
        self.model.generation_config.to_diff_dict.return_value = {"repetition_penalty": 1.1}
        self.assertEqual(self.wrapper(ROW), self.reference)
        self.model.assert_not_called()
        self.assertEqual(self.engine.metadata["last_decode_path"], "ordinary")

    def test_verification_oom_retries_ordinary_but_resume_failure_propagates(self):
        raw = self.reference.replace("right eye", "left eye")
        self.predict(raw)
        self.model.side_effect = self.torch.cuda.OutOfMemoryError("verifier")
        with patch.object(self.torch.cuda, "empty_cache") as release:
            self.assertEqual(self.wrapper(ROW), raw)
            release.assert_called_once_with()
        self.engine.assert_called_once_with(ROW)
        self.predict(raw)
        self.model.generate.side_effect = self.torch.cuda.OutOfMemoryError("decoder")
        with self.assertRaisesRegex(self.torch.cuda.OutOfMemoryError, "decoder"):
            self.wrapper(ROW)
        self.engine.assert_called_once_with(ROW)

    def test_rewrites_and_unsupported_notes_delegate_without_loading(self):
        for row in ({"task": "rewrite", "text": "Rest for 3 days.", "language": "bn"},
                    {**ROW, "text": "Review OD at the next visit."}):
            self.assertIs(self.wrapper(row), self.engine.return_value)
        self.engine.load.assert_not_called()
        self.wrapper.close()
        self.engine.close.assert_called_once_with()
