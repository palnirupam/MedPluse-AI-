"""Exercise the offline Show meaning callback on the schedule and frozen stress panels."""
import argparse
import json
import os
import runpy
import sys
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

from frontend.workspace import create_clinical_app
from scripts.build_datasets import read_jsonl
from train import file_hash


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a fresh output path")
    os.environ.update(HF_HUB_OFFLINE="1", GRADIO_ANALYTICS_ENABLED="False")
    from importlib import import_module

    import_module("pydantic.v1")
    frozen = runpy.run_path(str(HERE.parent / "hard_stress_20261129/run.py"))
    demo = create_clinical_app()
    index, = (i for i, fn in demo.fns.items() for component, event in fn.targets
              if event == "click" and demo.blocks[component].value == "Show meaning")
    rows = read_jsonl(HERE / "schedule_dev.jsonl") + frozen["inputs"]()
    records, counts = [], {}
    try:
        for row in rows:
            html = demo(row["text"], row["abbreviation"], "ai", fn_index=index)
            card = ElementTree.fromstring(html)
            if card.findtext(".//details/p") != row["text"] or "unavailable" in card.findtext("small", "").lower():
                raise ValueError(f"Missing original note or unavailable model for {row['id']}")
            result = {"status": card.attrib["data-state"], "output": card.findtext("p[@class='result-text']", "")}
            grade = frozen["grade"]({**row, "accepted_expansions": row.get("accepted_expansions", [])}, result)
            panel = "stress" if "question_id" in row else "schedule"
            group = "answerable" if row["expected_expansion"] else "controls"
            counts.setdefault(panel, {}).setdefault(group, Counter())[grade] += 1
            records.append({"id": row["id"], **result, "method": card.findtext("small"), "grade": grade})
    finally:
        demo.close()
    report = {"method": "Local AI through the Gradio Show meaning callback, one request per note.",
              "schedule_sha256": file_hash(HERE / "schedule_dev.jsonl"),
              "stress_manifest_sha256": file_hash(HERE.parent / "hard_stress_20261129/manifest.json"),
              "adapter_sha256": file_hash(ROOT / "models/clinical_kaggle_pilot/adapter_model.safetensors"),
              "source_sha256": {s: file_hash(ROOT / s) for s in
                                ("clinical.py", "clinical_ml.py", "frontend/local_ai.py", "frontend/workspace.py")},
              "counts": counts, "cases": records}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="\n") as out:
        json.dump(report, out, indent=2, ensure_ascii=False)
        out.write("\n")
    print(json.dumps(counts))


if __name__ == "__main__":
    main()
