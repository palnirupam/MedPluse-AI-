import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import package_project


class ClinicalPackageTests(unittest.TestCase):
    def test_standard_and_extra_adapter_contents(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            names = ("clinical_kaggle_pilot", "clinical_kaggle_targeted_pilot", "clinical_continuation_20261201")
            for name in names:
                directory = root / "models" / name
                directory.mkdir(parents=True)
                hashes = {}
                for filename in ("adapter_config.json", "adapter_model.safetensors"):
                    data = name.encode()
                    (directory / filename).write_bytes(data)
                    hashes[filename] = hashlib.sha256(data).hexdigest()
                (directory / "training_metadata.json").write_text(json.dumps({"artifact_sha256": hashes}))
            (root / "eval").mkdir()
            (root / "eval" / "summary.json").write_text("{}")
            (root / "tmp").mkdir()
            (root / "tmp" / "local_source.jsonl").write_text("local-only")
            with patch.object(package_project, "ROOT", root), patch.object(package_project, "OUTPUT", root / "artifacts"):
                for extra in (None, names[2]):
                    argv = ["package_project.py", "--clinical"]
                    if extra:
                        argv += ["--clinical-adapter", str(root / "models" / extra)]
                    with patch.object(sys, "argv", argv), patch.object(package_project, "archive") as archive:
                        package_project.main()
                    target, files = archive.call_args.args
                    members = [name for _, name in files]
                    expected = f"medpulse_healthcare_project_{extra}.zip" if extra else "medpulse_healthcare_project.zip"
                    self.assertEqual(target.name, expected)
                    self.assertEqual(len(members), len(set(members)))
                    self.assertIn("eval/summary.json", members)
                    self.assertTrue({"clinical_medication.py", "clinical_narrative.py"}.issubset(members))
                    self.assertIn("eval/clinical/candidate_review_20261202/MedPulse_Manual_Review_Public.xlsx", members)
                    self.assertNotIn("eval/clinical/candidate_review_20261202/MedPulse_Manual_Review_Filled.xlsx", members)
                    self.assertFalse(any(name.startswith("tmp/") for name in members))
                    for name in names:
                        self.assertEqual(f"models/{name}/training_metadata.json" in members, name in names[:2] or bool(extra))

    def test_extra_adapter_requires_clinical_archive(self):
        with patch.object(sys, "argv", ["package_project.py", "--clinical-adapter", "models/extra"]):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                package_project.main()
        self.assertEqual(error.exception.code, 2)
