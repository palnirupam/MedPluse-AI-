import json
import unittest
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from scripts import run_medal_comparison as medal
from scripts.evaluate import ratio


def case(identifier):
    return {"id": identifier, "task": "abbreviation", "abbreviation": "AB", "text": "marked [AB]",
            "expected_expansion": "held out label"}


class MedalComparisonTests(unittest.TestCase):
    def test_dev_selection_uses_full_denominator_then_declared_tie_order_and_freezes(self):
        with TemporaryDirectory() as directory:
            selection = Path(directory) / "selection.json"
            scores = {name: ratio(count, 150) for name, count in zip(medal.ADAPTERS, (2, 3, 3))}
            self.assertEqual(medal.freeze_selection(selection, scores, "devhash", {}), "targeted")
            original = selection.read_bytes()
            self.assertEqual(medal.freeze_selection(selection, scores, "devhash", {}), "targeted")
            self.assertEqual(selection.read_bytes(), original)
            scores["pilot"] = ratio(3, 150)
            with self.assertRaisesRegex(ValueError, "frozen selection"):
                medal.freeze_selection(selection, scores, "devhash", {})
            with self.assertRaisesRegex(ValueError, "150 dev"):
                medal.freeze_selection(selection, {**scores, "pilot": ratio(3, 149)}, "devhash", {})

    def test_public_scores_count_invalid_and_abstentions_as_misses(self):
        rows = [case(str(index)) for index in range(3)]
        raw = ['```json\n{"status":"draft","output":"Held  Out LABEL"}\n```',
               '{"status":"needs_review","output":""}', "not JSON"]
        cases = medal.score_cases(rows, [{"id": row["id"], "raw_generation": value} for row, value in zip(rows, raw)])
        self.assertEqual([record["status"] for record in cases], ["draft", "needs_review", "invalid"])
        self.assertTrue(all(set(record) == {"id", "status", "checks"} for record in cases))
        checks = medal.summarize(cases)["checks"]
        self.assertEqual(checks["expansion_exact"], ratio(1, 3))
        self.assertEqual(checks["unwrapped_json_contract"], ratio(1, 3))

    def test_run_opens_test_only_after_all_dev_candidates_and_frozen_choice(self):
        with TemporaryDirectory() as directory:
            output = Path(directory)
            args = SimpleNamespace(data=output, output=output, batch_size=8, online=False,
                                   **{name: output / name for name in medal.ADAPTERS})
            stages = []

            def load(data, split, catalog):
                if split == "test":
                    self.assertEqual(stages, ["dev_pilot", "dev_targeted", "dev_bengali"])
                    self.assertEqual(medal.read_json(output / "selection.json")["selected_adapter"], "targeted")
                return [case(f"{split}-{i}") for i in range(150)]

            def stage(label, rows, identity, folder, adapter, online):
                stages.append(label)
                split = identity["split"]
                self.assertEqual([row["id"] for row in rows], [f"{split}-{i}" for i in range(150)])
                if split == "test":
                    self.assertEqual(identity["selection_sha256"], medal.file_hash(output / "selection.json"))
                    if identity["system"] == "adapter":
                        self.assertEqual(adapter, args.targeted)
                medal.write_json(folder / f"{label}.json", identity)
                return {"checks": {"expansion_exact": ratio(int(label == "dev_targeted"), 150)}}

            with (patch.object(medal, "adapter_info", return_value={key: {} for key in medal.ADAPTERS}),
                  patch.object(medal, "load_split", side_effect=load), patch.object(medal, "validate_splits"),
                  patch.object(medal, "stage", side_effect=stage)):
                medal.run(args)
            report = medal.read_json(output / "comparison.json")
            self.assertEqual(report["selected_adapter"], "targeted")
            self.assertEqual(set(report["test"]), {"base", "larger", "adapter", "rules"})

    @unittest.skipUnless(find_spec("torch"), "requires CPU tensor support")
    def test_left_padding_and_decode_slice_keep_labels_and_padded_prompts_out_of_completions(self):
        import torch

        seen = []

        class Tokenizer:
            pad_token_id = 0

            def apply_chat_template(self, messages, **kwargs):
                user_input = json.loads(messages[1]["content"])
                seen.append(user_input)
                return user_input["text"]

            def __call__(self, prompts, **kwargs):
                self_test.assertEqual(self.padding_side, "left")
                self_test.assertTrue(kwargs["padding"])
                self_test.assertFalse(kwargs["add_special_tokens"])
                tokens = [[len(word) for word in p.split()] for p in prompts]
                width = max(map(len, tokens))
                ids = torch.tensor([[0] * (width - len(row)) + row for row in tokens])
                return SimpleNamespace(input_ids=ids, to=lambda device: {"input_ids": ids, "attention_mask": ids.ne(0)})

            def batch_decode(self, ids, **kwargs):
                return [" ".join(map(str, row)) for row in ids.tolist()]

        def generate(input_ids, attention_mask, **kwargs):
            self.assertEqual(input_ids.tolist(), [[0, 1], [2, 1]])
            self.assertEqual(attention_mask.tolist(), [[False, True], [True, True]])
            self.assertEqual(kwargs, {"do_sample": False, "num_beams": 1, "max_new_tokens": 512, "pad_token_id": 0})
            return torch.cat([input_ids, torch.tensor([[91], [92]])], dim=1)

        self_test = self
        engine = SimpleNamespace(tokenizer=Tokenizer(), model=SimpleNamespace(device="cpu", generate=generate))
        rows = [{**case("first"), "text": "a"}, {**case("second"), "text": "bb c"}]
        self.assertEqual(medal.generate_batch(engine, rows), ["91", "92"])
        self.assertTrue(all(set(payload) == {"task", "text", "abbreviation"} for payload in seen))

    @unittest.skipUnless(find_spec("torch"), "requires model runner dependencies")
    def test_interrupted_stage_resumes_at_next_row_and_completed_checkpoint_replays(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "raw.json"
            rows = [case(str(index)) for index in range(4)]
            identity = {"system": "base", "batch_size": 2, "dataset_sha256": "fixture"}
            with patch.object(medal, "ClinicalGenerator") as constructor, patch.object(medal, "generate_batch") as gen:
                engine = constructor.return_value
                engine.model_id = "fixture"
                engine.metadata = {"revision": "pinned"}
                engine.runtime.model_id = directory
                (path.parent / "model.safetensors").write_bytes(b"fixture")
                gen.side_effect = [["a", "b"], RuntimeError("interrupted")]
                with self.assertRaisesRegex(RuntimeError, "interrupted"):
                    medal.generations(path, rows, identity, None, False)
                self.assertEqual(len(medal.read_json(path)["cases"]), 2)
                gen.reset_mock(side_effect=True)
                gen.return_value = ["c", "d"]
                result = medal.generations(path, rows, identity, None, False)
                self.assertEqual(gen.call_args.args[1], rows[2:])
                self.assertEqual([c["raw_generation"] for c in result["cases"]], list("abcd"))
                constructor.reset_mock()
                self.assertEqual(medal.generations(path, rows, identity, None, False), result)
                constructor.assert_not_called()
                with self.assertRaisesRegex(ValueError, "Checkpoint"):
                    medal.generations(path, list(reversed(rows)), identity, None, False)


if __name__ == "__main__":
    unittest.main()
