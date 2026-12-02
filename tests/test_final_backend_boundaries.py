"""Backend failure paths and shared-model request isolation; no live model loads."""

import json
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import patch

import app
from clinical_ml import parse_result


class FinalBackendBoundaryTests(unittest.TestCase):
    def test_duplicate_clinical_fields_are_not_a_valid_model_contract(self):
        for raw in (
            '{"status":"needs_review","status":"draft","output":"right eye"}',
            '{"status":"draft","status":"needs_review","output":""}',
            '{"status":"draft","output":"left eye","output":"right eye"}',
        ):
            with self.subTest(raw=raw):
                self.assertEqual(parse_result(raw), {"status": "invalid", "output": ""})

    def test_deep_or_oversized_model_json_is_invalid_without_an_exception(self):
        for raw in ("[" * 1500 + "0" + "]" * 1500,
                    json.dumps({"status": "draft", "output": "x" * 100000})):
            with self.subTest(length=len(raw)):
                self.assertEqual(parse_result(raw), {"status": "invalid", "output": ""})

    def test_both_browser_modes_use_the_same_local_boundary_and_bounded_queue(self):
        from clinical_app import LocalBrowserContent

        for argv in (["demo.py"], ["demo.py", "--otc"]):
            with self.subTest(argv=argv), patch("sys.argv", argv), patch("app.create_app") as otc, \
                    patch("clinical_app.create_clinical_app") as clinical:
                app.main()
                demo = otc.return_value if "--otc" in argv else clinical.return_value
                demo.queue.assert_called_once_with(default_concurrency_limit=1, max_size=16)
                launch = demo.queue.return_value.launch.call_args.kwargs
                self.assertEqual(launch["server_name"], "127.0.0.1")
                self.assertFalse(launch["share"])
                self.assertIs(launch["app_kwargs"]["middleware"][0].cls, LocalBrowserContent)

    def test_otc_mode_switch_cannot_close_another_inflight_model(self):
        first_running, release_first, second_gated, second_selected = (Event() for _ in range(4))
        closed_while_busy = []

        class Generator:
            def __init__(self, **kwargs):
                self.mode = "tuned" if kwargs.get("adapter_path") else "base"
                self.metadata = {"checkpoint": self.mode}
                if self.mode == "tuned":
                    second_selected.set()

            def close(self):
                closed_while_busy.append(first_running.is_set() and not release_first.is_set())

        def respond(query, chunks, ranker=None, generator=None):
            if generator is None:
                if query == "second":
                    second_gated.set()
                return {"action": "answer"}
            if query == "first":
                first_running.set()
                if not release_first.wait(3):
                    raise AssertionError("First fake model request was not released")
            return {"action": "answer", "answer": generator.mode}

        with TemporaryDirectory() as directory:
            adapter = Path(directory)
            (adapter / "adapter_config.json").write_text("{}", encoding="utf-8")
            (adapter / "training_metadata.json").write_text('{"reload_verified":true}', encoding="utf-8")
            with patch("medpulse.respond", side_effect=respond), patch("ml_runtime.DenseRanker"), \
                    patch("ml_runtime.QwenGenerator", Generator), ThreadPoolExecutor(max_workers=2) as pool:
                runner = app.make_runner([], adapter)
                first = pool.submit(runner, "first", "base")
                self.assertTrue(first_running.wait(2))
                second = pool.submit(runner, "second", "tuned")
                try:
                    self.assertTrue(second_gated.wait(2))
                    self.assertFalse(second_selected.wait(0.1), "Mode changed during the first generation")
                finally:
                    release_first.set()
                first_result, second_result = first.result(3), second.result(3)
                self.assertEqual(first_result["runtime"]["checkpoint"], "base")
                self.assertEqual(second_result["runtime"]["checkpoint"], "tuned")
                self.assertFalse(any(closed_while_busy))


if __name__ == "__main__":
    unittest.main()
