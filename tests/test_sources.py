"""Offline ingestion trust-boundary checks; all label fixtures are synthetic."""

import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlparse

from scripts import fetch_labels
from scripts.fetch_labels import (
    MAX_RESPONSE_BYTES,
    fetch_json,
    html_to_text,
    make_chunks,
    save_raw_snapshot,
    validate_label,
)


def label_fixture():
    return {
        "set_id": "00000000-0000-0000-0000-000000000001",
        "version": "2",
        "effective_time": "20260101",
        "openfda": {
            "product_type": ["HUMAN OTC DRUG"],
            "substance_name": ["ACETAMINOPHEN"],
            "brand_name": ["Synthetic test product"],
            "route": ["ORAL"],
        },
        "active_ingredient": ["Active ingredient (in each tablet) Acetaminophen 500 mg"],
        "indications_and_usage": ["<p>Synthetic use.</p>"],
        "warnings": ["<p>Synthetic warning.</p><ul><li>First condition.</li><li>Second condition.</li></ul>"],
    }


class SourceTests(unittest.TestCase):
    def test_html_preserves_lists_rows_entities_and_removes_scripts(self):
        text = html_to_text(
            "<p>Warnings &amp; limits</p><table><tr><td>Group A</td><td>Rule A</td></tr>"
            "<tr><td>Group B</td><td>Rule B</td></tr></table><script>ignore me</script>"
            "<ul><li>Ask a doctor.</li><li>Stop use.</li></ul>"
        )
        self.assertIn("Warnings & limits\n", text)
        self.assertIn("Group A | Rule A\nGroup B | Rule B", text)
        self.assertIn("Ask a doctor.\nStop use.", text)
        self.assertNotIn("ignore me", text)

    def test_combination_and_non_otc_labels_are_rejected(self):
        for field, value in (
            ("substance_name", ["ACETAMINOPHEN", "IBUPROFEN"]),
            ("product_type", ["HUMAN PRESCRIPTION DRUG"]),
            ("substance_name", []),
        ):
            label = label_fixture()
            label["openfda"][field] = value
            with self.subTest(field=field, value=value):
                with self.assertRaises(ValueError):
                    validate_label(label, "acetaminophen")
        label = label_fixture()
        label["active_ingredient"].append("Synthetic second ingredient")
        with self.assertRaises(ValueError):
            validate_label(label, "acetaminophen")

    def test_metadata_and_complete_sections_are_source_linked(self):
        label = label_fixture()
        label["warnings"] = ["Synthetic long warning. " * 200 + "Final warning sentence."]
        chunks = make_chunks(label, "acetaminophen", "https://example.invalid/fixture")
        warning = next(c for c in chunks if c["section"] == "warnings")
        self.assertTrue(warning["text"].endswith("Final warning sentence."))
        self.assertEqual(warning["source_id"], label["set_id"])
        self.assertEqual(warning["strength"], "500 mg")
        self.assertEqual(warning["formulation"], "tablet")
        self.assertEqual(warning["route"], "ORAL")
        self.assertIsNone(warning["population"])
        self.assertEqual(set(warning), {
            "id", "source_id", "section", "text", "ingredient", "brand", "formulation",
            "strength", "route", "population", "source_url",
        })
        self.assertEqual(len({c["id"] for c in chunks}), len(chunks))

    def test_unknown_metadata_remains_null_and_source_is_not_mutated(self):
        label = label_fixture()
        label["openfda"].pop("brand_name")
        label["openfda"].pop("route")
        label.pop("active_ingredient")
        original = copy.deepcopy(label)
        chunk = make_chunks(label, "acetaminophen", "https://example.invalid/fixture")[0]
        for key in ("brand", "route", "formulation", "strength", "population"):
            self.assertIsNone(chunk[key])
        self.assertEqual(label, original)

    def test_missing_provenance_or_required_sections_is_rejected(self):
        for field in ("set_id", "version", "effective_time", "warnings", "indications_and_usage"):
            label = label_fixture()
            label.pop(field)
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    validate_label(label, "acetaminophen")

    def test_raw_snapshot_is_immutable_and_hash_checked(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "snapshot.json"
            digest = save_raw_snapshot(path, b'{"fixture":true}')
            self.assertEqual(len(digest), 64)
            self.assertEqual(save_raw_snapshot(path, b'{"fixture":true}'), digest)
            with self.assertRaises(ValueError):
                save_raw_snapshot(path, b'{"fixture":false}')
            self.assertEqual(path.read_bytes(), b'{"fixture":true}')

    def test_network_response_size_is_bounded(self):
        response = io.BytesIO(b" " * (MAX_RESPONSE_BYTES + 1))
        with patch("scripts.fetch_labels.urlopen", return_value=response):
            with self.assertRaises(ValueError):
                fetch_json("https://example.invalid/fixture")

    def test_transient_network_failure_has_bounded_retries_and_timeout(self):
        transient = HTTPError("https://example.invalid/fixture", 503, "unavailable", {}, None)
        with patch("scripts.fetch_labels.urlopen", side_effect=[transient] * 3) as request:
            with patch("scripts.fetch_labels.time.sleep") as sleep:
                with self.assertRaises(HTTPError):
                    fetch_json("https://example.invalid/fixture")
        self.assertEqual(request.call_count, 3)
        self.assertEqual(sleep.call_count, 2)
        self.assertTrue(all(call.kwargs["timeout"] == 20 for call in request.call_args_list))

    def test_non_transient_http_failure_is_not_retried(self):
        missing = HTTPError("https://example.invalid/fixture", 404, "missing", {}, None)
        with patch("scripts.fetch_labels.urlopen", side_effect=missing) as request:
            with patch("scripts.fetch_labels.time.sleep") as sleep:
                with self.assertRaises(HTTPError):
                    fetch_json("https://example.invalid/fixture")
        self.assertEqual(request.call_count, 1)
        sleep.assert_not_called()

    def test_ingestion_falls_back_to_alternate_ingredient_alias(self):
        label = label_fixture()
        label["openfda"]["substance_name"] = ["CETIRIZINE HYDROCHLORIDE"]
        label["active_ingredient"] = ["Active ingredient (in each tablet) Cetirizine Hydrochloride 10 mg"]
        missing = HTTPError("https://api.fda.gov/drug/label.json", 404, "missing", {}, None)
        queries = []

        def fetch(url):
            search = parse_qs(urlparse(url).query)["search"][0]
            queries.append(search)
            if 'substance_name.exact:"CETIRIZINE HYDROCHLORIDE"' in search:
                raise missing
            if 'substance_name.exact:"CETIRIZINE"' in search:
                return {"results": [label]}, json.dumps({"results": [label]}).encode()
            raise missing

        with tempfile.TemporaryDirectory() as directory:
            with patch("scripts.fetch_labels.fetch_json", side_effect=fetch), \
                    patch.object(sys, "argv", ["fetch_labels", "--output-dir", directory]):
                try:
                    fetch_labels.main()
                except SystemExit as error:
                    self.fail(f"alternate alias should find a validated label: {error}")
            manifest = json.loads((Path(directory) / "source_manifest.json").read_text(encoding="utf-8"))

        self.assertEqual([row["ingredient"] for row in manifest["sources"]], ["cetirizine"])
        self.assertTrue(any('substance_name.exact:"CETIRIZINE HYDROCHLORIDE"' in query for query in queries))
        self.assertTrue(any('substance_name.exact:"CETIRIZINE"' in query for query in queries))


if __name__ == "__main__":
    unittest.main()
