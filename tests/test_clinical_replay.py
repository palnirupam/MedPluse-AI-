import unittest

from eval.clinical.gap_closure_20261201.replay import validate_checkpoint


class ClinicalReplayIntegrityTests(unittest.TestCase):
    def test_replay_rejects_changed_panel_missing_or_reordered_generations(self):
        rows = [{"id": "alpha"}, {"id": "beta"}]
        valid = {"panel_sha256": "frozen", "rows": 2, "cases": [{"id": "alpha"}, {"id": "beta"}]}
        validate_checkpoint(rows, valid, "frozen")
        for checkpoint in (
            {**valid, "panel_sha256": "changed"}, {**valid, "rows": 1},
            {**valid, "cases": valid["cases"][::-1]}, {**valid, "cases": valid["cases"][:1]},
        ):
            with self.subTest(checkpoint=checkpoint), self.assertRaises(ValueError):
                validate_checkpoint(rows, checkpoint, "frozen")
        with self.assertRaises(ValueError):
            validate_checkpoint([{"id": "alpha"}, {"id": "alpha"}], valid, "frozen")
