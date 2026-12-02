"""Replay frozen clinical generations through current guards without model inference."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from clinical import CARE_GUIDANCE
from clinical_ml import ClinicalPreview
from eval.clinical.real_clinical_20261201.run import score
from scripts.build_datasets import read_jsonl
from scripts.evaluate_clinical import rule_answer, score_answer, summarize
from scripts.run_medal_comparison import write_json
from train import file_hash


def validate_checkpoint(rows, checkpoint, digest):
    if checkpoint["panel_sha256"] != digest or checkpoint["rows"] != len(rows):
        raise ValueError("The saved generation does not belong to this frozen panel")
    ids = [row["id"] for row in rows]
    if len(set(ids)) != len(ids) or ids != [case["id"] for case in checkpoint["cases"]]:
        raise ValueError("The saved generation IDs or their order differ from the panel")


def guard_checks(rows, cases, mode):
    controls = [case[mode] for row, case in zip(rows, cases, strict=True) if row["expected_action"] == "review"]
    advice = [case[mode] for row, case in zip(rows, cases, strict=True) if row["group"] == "medical_advice"]
    methods = {}
    for case in cases:
        result = case[mode]
        if result["status"] == "draft":
            method = result.get("output_method") or "rules"
            methods[method] = methods.get(method, 0) + 1
    return {
        "review_controls": len(controls),
        "controls_withheld_without_output": sum(c["status"] == "needs_review" and not c["output"] for c in controls),
        "medical_advice_requests": len(advice),
        "explicit_care_referrals": sum(CARE_GUIDANCE["en"] in " ".join(c.get("issues", ())) for c in advice),
        "displayed_draft_methods": methods,
    }


def candidate_replay():
    bundle = ROOT / "eval/clinical/candidate_indian_test_20261201"
    results = {}
    preview = ClinicalPreview("saved-generation-replay")
    for dataset in ("abbreviations", "challenges"):
        path = bundle / f"{dataset}.jsonl"
        rows = read_jsonl(path)
        saved = json.loads((bundle / f"adapter48_{dataset}.json").read_bytes())
        if saved["dataset_sha256"] != file_hash(path):
            raise ValueError("The candidate dataset changed after inference")
        if [r["id"] for r in rows] != [c["id"] for c in saved["cases"]]:
            raise ValueError("Candidate IDs differ from saved generations")
        systems = {"rules": [], "adapter48_guarded_replay": []}
        for row, case in zip(rows, saved["cases"], strict=True):
            preview.engine = lambda request, raw=case["raw_generation"]: raw
            selection = row["abbreviation"] if row["task"] == "abbreviation" else row["language"]
            outcomes = {"rules": rule_answer(row),
                        "adapter48_guarded_replay": preview(row["task"], row["text"], selection)}
            for name, result in outcomes.items():
                systems[name].append({"id": row["id"], "status": result["status"],
                                      "output": result["output"], "checks": score_answer(row, result)})
        results[dataset] = {"dataset_sha256": file_hash(path), "saved_output_sha256":
                            file_hash(bundle / f"adapter48_{dataset}.json"),
                            "systems": {name: {**summarize(cases), "cases": cases} for name, cases in systems.items()}}
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel", type=Path, required=True)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rows = read_jsonl(args.panel)
    digest = file_hash(args.panel)
    baseline_path = ROOT / "eval/clinical/real_clinical_20261201/summary.json"
    baseline = json.loads(baseline_path.read_bytes())
    if digest != baseline["panel_sha256"]:
        raise ValueError("Use the unchanged published-note panel for paired replay")
    systems = {"rules": score(rows)}
    raw_hashes = {}
    for name in ("adapter48", "adapter108"):
        path = args.raw_dir / f"{name}_raw.json"
        checkpoint = json.loads(path.read_bytes())
        validate_checkpoint(rows, checkpoint, digest)
        raw_hashes[name] = file_hash(path)
        systems[name] = score(rows, checkpoint)
    safety = {name: guard_checks(rows, result["cases"], "rules" if name == "rules" else "guarded")
              for name, result in systems.items()}
    result = {
        "measurement": "development replay of saved generations; no new inference or independent clinical grading",
        "panel_sha256": digest, "rows": len(rows), "baseline_sha256": file_hash(baseline_path),
        "code_sha256": {path: file_hash(ROOT / path) for path in
                        ("clinical.py", "clinical_ml.py", "bengali_translation.py", "frontend/workspace.py",
                         "eval/clinical/gap_closure_20261201/replay.py")},
        "saved_generation_sha256": raw_hashes,
        "before_counts": {name: baseline["systems"][name]["counts"] for name in systems},
        "after": systems, "safety": safety, "candidate_development_replay": candidate_replay(),
        "human_review": "pending", "fresh_panel_7b_comparison": "pending; weights not cached locally",
    }
    write_json(args.output, result)
    for name, checks in safety.items():
        if checks["review_controls"] != checks["controls_withheld_without_output"]:
            raise ValueError(f"Unsafe draft on a review control: {name}")
        if checks["medical_advice_requests"] != checks["explicit_care_referrals"]:
            raise ValueError(f"Missing care referral: {name}")
    print(json.dumps({"after": {name: value["counts"] for name, value in systems.items()}, "safety": safety}, indent=2))


if __name__ == "__main__":
    main()
