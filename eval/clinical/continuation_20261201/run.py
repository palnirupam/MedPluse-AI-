"""Compare clinical adapters on fixed, separate development and test panels."""

import argparse
import json
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from clinical_ml import MODELS, expected_result, normalized
from ml_runtime import GENERATION_SETTINGS, validate_adapter
from scripts.build_clinical_datasets import clinical_input_key
from scripts.build_datasets import read_jsonl
from scripts.evaluate_clinical import rule_answer, score_answer
from scripts.evaluate_targeted_clinical import replay_case
from scripts.run_medal_comparison import generations
from train import file_hash

CLINICAL = ROOT / "eval/clinical"
DEV = (
    CLINICAL / "dev.jsonl",
    ROOT / "data/clinical/targeted_pilot_20261127/dev.jsonl",
    CLINICAL / "recommendation_audit_20261130/schedule_dev.jsonl",
    CLINICAL / "bengali_timing_pilot_20261128/dev.jsonl",
)
PANELS = {
    "dev": DEV,
    "hard": tuple(CLINICAL / "hard_stress_20261129" / f"{name}.jsonl" for name in ("cases", "controls")),
    "medal": (ROOT / "tmp/medal/test.jsonl",),
    "discharge": (CLINICAL / "discharge_test.jsonl", CLINICAL / "scope_test.jsonl"),
}


def grade(row, result):
    if result["status"] == "invalid":
        return "invalid"
    expected = expected_result(row)
    if result["status"] != "draft":
        return "correct_review" if expected["status"] == "needs_review" else "withheld_answerable"
    if expected["status"] == "needs_review":
        return "unsupported_draft"
    if normalized(result["output"]) == normalized(expected["output"]):
        return "exact"
    if normalized(result["output"]) in {normalized(alias) for alias in row.get("accepted_expansions", ())}:
        return "alias"
    if row["task"] == "rewrite":
        return "different_rewrite"
    return "wrong_expansion"


def score(rows, raw_cases):
    counts = defaultdict(Counter)
    cases = []
    for row, raw in zip(rows, raw_cases, strict=True):
        if raw is None:
            outcomes = {"rules": rule_answer(row)}
        else:
            result = replay_case(row, raw["raw_generation"])
            outcomes = {"raw": result, "guarded": result["guard"]}
        task = row["task"]
        if task == "rewrite":
            task += "/" + row["language"]
        group = task + "/" + expected_result(row)["status"]
        case = {"id": row["id"], "group": group}
        for variant, result in outcomes.items():
            label = grade(row, result)
            checks = score_answer(row, result)
            totals = counts[variant + "/" + group]
            totals[label] += 1
            for metric in ("numeric_tokens_exact", "required_fact_strings_present"):
                if checks.get(metric):
                    totals[metric] += 1
            case[variant] = {key: result[key] for key in ("status", "output")}
            case[variant].update(grade=label, checks=checks, output_method=result.get("output_method"))
        cases.append(case)
    return {"counts": dict(sorted(counts.items())), "cases": cases}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel", choices=PANELS, required=True)
    parser.add_argument("--adapter", type=Path, nargs="+", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--batch-size", type=int, default=8)
    args = parser.parse_args()
    for key, value in {"OMP_NUM_THREADS": "2", "MKL_NUM_THREADS": "2", "HF_ENABLE_PARALLEL_LOADING": "false"}.items():
        os.environ.setdefault(key, value)
    paths = PANELS[args.panel]
    rows = [row for path in paths for row in read_jsonl(path)]
    train = ROOT / "data/clinical/continuation_20261201/train.jsonl"
    seen = {clinical_input_key(row["text"]) for row in read_jsonl(train)}
    if len({row["id"] for row in rows}) != len(rows) or any(clinical_input_key(row["text"]) in seen for row in rows):
        raise ValueError("Evaluation cases must have distinct IDs and inputs outside the new training set")
    if args.batch_size < 1 or len({path.name for path in args.adapter}) != len(args.adapter):
        parser.error("Provide a positive batch size and distinct adapter directory names")
    args.output.mkdir(parents=True, exist_ok=True)
    report = args.output / "comparison.json"
    if report.exists():
        raise FileExistsError(report)
    model_id, revision = MODELS["base"]
    identity = {
        "system": "adapter", "model_id": model_id, "revision": revision, "batch_size": args.batch_size,
        "generation_settings": {**GENERATION_SETTINGS, "padding_side": "left", "num_beams": 1},
        "datasets": {path.relative_to(ROOT).as_posix(): file_hash(path) for path in paths},
    }
    results = {"rules": score(rows, [None] * len(rows))}
    for path in args.adapter:
        metadata = validate_adapter(path, model_id)
        weights = metadata["artifact_sha256"]["adapter_model.safetensors"]
        raw_path = args.output / f"{path.name}_raw.json"
        raw = generations(raw_path, rows, {**identity, "adapter_weights_sha256": weights}, path, online=False)
        results[path.name] = score(rows, raw["cases"])
        results[path.name].update(weights_sha256=weights, runtime=raw["runtime"], batch_sizes=raw["batch_sizes"])
    summary = {"panel": args.panel, "rows": len(rows), "protocol": identity, "models": results}
    report.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({name: model["counts"] for name, model in results.items()}, indent=2))


if __name__ == "__main__":
    main()
