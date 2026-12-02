"""Build a local clinical handoff or the original Colab and OTC archives."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "artifacts"


def archive(path, files):
    with TemporaryDirectory(dir=path.parent) as temp:
        staged = Path(temp) / path.name
        with ZipFile(staged, "w", compression=ZIP_DEFLATED) as out:
            for file, name in files:
                resolved = file.resolve()
                if not resolved.is_relative_to(ROOT) or not resolved.is_file():
                    raise ValueError("Archive source is not a project file")
                if PurePosixPath(name).is_absolute() or ".." in PurePosixPath(name).parts:
                    raise ValueError("Unsafe archive member")
                out.write(resolved, name)
        with ZipFile(staged) as check:
            if len(check.namelist()) != len(set(check.namelist())) or check.testzip() is not None:
                raise ValueError(f"Invalid project archive: {path.name}")
        staged.replace(path)
    print(path, path.stat().st_size, "bytes")


def clinical_adapter_files(directory):
    metadata = directory / "training_metadata.json"
    hashes = json.loads(metadata.read_text(encoding="utf-8"))["artifact_sha256"]
    required = {"adapter_config.json", "adapter_model.safetensors"}
    if not required.issubset(hashes):
        raise ValueError(f"Incomplete adapter manifest in {directory.name}")
    files = [metadata]
    for name, expected in hashes.items():
        if Path(name).name != name:
            raise ValueError(f"Invalid filename in {metadata}")
        source = directory / name
        if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Adapter file differs from its training manifest: {source}")
        files.append(source)
    return [(file, file.relative_to(ROOT).as_posix()) for file in files]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clinical", action="store_true", help="Include the 36-step and 48-step adapters, reviews and reports.")
    parser.add_argument("--clinical-adapter", type=Path, help="Include an additional clinical adapter from models/.")
    args = parser.parse_args()
    if args.clinical_adapter is not None:
        extra_adapter = args.clinical_adapter.resolve()
        if not args.clinical or extra_adapter.parent != ROOT / "models":
            parser.error("--clinical-adapter requires --clinical and a directory directly under models/")
    OUTPUT.mkdir(exist_ok=True)
    names = ["demo.py", "app.py", "bengali_translation.py", "clinical.py", "clinical_app.py", "clinical_ml.py", "medpulse.py", "ml_runtime.py", "train.py", "train.ipynb", "README.md", "NOTICE.md", "AI_USE.md", "PROJECT_PLAN.md", "pyproject.toml", "requirements.txt", "requirements-ml.txt", "requirements-docs.txt", "requirements-lock.txt"]
    names += ["clinical_medication.py", "clinical_narrative.py"]
    frontend_files = ["frontend/__init__.py", "frontend/workspace.py", "frontend/workspace.css", "frontend/local_ai.py"]
    files = [(ROOT / name, name) for name in names + frontend_files]
    for folder in ("scripts", "tests", "data", "eval", "docs"):
        files += [(file, file.relative_to(ROOT).as_posix()) for file in (ROOT / folder).rglob("*")
                  if file.is_file() and "__pycache__" not in file.parts
                  and (file.suffix in {".py", ".json", ".jsonl", ".md", ".csv", ".patch"} or file.name.endswith(".jsonl.template"))]
    files += [(file, file.relative_to(ROOT).as_posix()) for file in (ROOT / "output/pdf").glob("*.pdf")]
    if args.clinical:
        for name in (".gitignore", ".gitattributes", "docs/Qwen3-LICENSE.txt", "artifacts/medpulse_medal_comparison.ipynb",
                     "eval/clinical/candidate_review_20261202/MedPulse_Manual_Review_Public.xlsx"):
            files.append((ROOT / name, name))
        names = ["clinical_kaggle_pilot", "clinical_kaggle_targeted_pilot"]
        filename = "medpulse_healthcare_project.zip"
        if args.clinical_adapter is not None:
            if extra_adapter.name not in names:
                names.append(extra_adapter.name)
            filename = f"medpulse_healthcare_project_{extra_adapter.name}.zip"
        for name in names:
            files.extend(clinical_adapter_files(ROOT / "models" / name))
        archive(OUTPUT / filename, files)
        return
    archive(OUTPUT / "medpulse_colab_project.zip", files)
    with ZipFile(OUTPUT / "medpulse_colab_project.zip") as check:
        assert {"train.py", "data/chunks.jsonl", "eval/test_100.jsonl", "train.ipynb", "clinical_app.py",
                "scripts/train_clinical.py", "data/clinical/train.jsonl", "bengali_translation.py", *frontend_files}.issubset(check.namelist())
        assert not any(".venv" in name or name.startswith("models/") for name in check.namelist())
    adapter = ROOT / "models/smoke_adapter"
    model_files = [(file, file.name) for file in adapter.iterdir() if file.is_file()]
    model_files += [(ROOT / "NOTICE.md", "PROJECT_NOTICE.md"), (ROOT / "AI_USE.md", "AI_USE.md")]
    archive(OUTPUT / "medpulse_smoke_adapter.zip", model_files)
    with ZipFile(OUTPUT / "medpulse_smoke_adapter.zip") as check:
        assert {"adapter_config.json", "adapter_model.safetensors", "training_metadata.json"}.issubset(check.namelist())


if __name__ == "__main__":
    main()
