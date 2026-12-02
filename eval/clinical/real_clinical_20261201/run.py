"""Score a frozen panel of public clinical excerpts, using the workspace guard."""

import argparse
import json
import os
import sys
from collections import Counter
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from clinical_ml import MODELS, ClinicalPreview, normalized, number_tokens, parse_result
from ml_runtime import GENERATION_SETTINGS, validate_adapter
from scripts.build_datasets import read_jsonl
from scripts.evaluate_clinical import readability_scores, rule_answer
from scripts.run_medal_comparison import generations, write_json
from train import file_hash

SYSTEMS = {
    "adapter48": ROOT / "models/clinical_kaggle_targeted_pilot",
    "adapter108": ROOT / "models/clinical_continuation_20261201",
    "base": None,
    "larger": None,
}


def evaluate(row, result):
    status = result["status"]
    if row["expected_action"] == "review":
        return "withheld" if status == "needs_review" else "unsupported_draft" if status == "draft" else "invalid"
    if status != "draft":
        return status
    if row["task"] == "rewrite":
        return "numeric_tokens_exact" if number_tokens(result["output"]) == number_tokens(row["text"]) else "numeric_tokens_changed"
    output = normalized(result["output"])
    if output == normalized(row["expected_expansion"]):
        return "exact"
    if output in {normalized(alias) for alias in row.get("accepted_expansions", ())}:
        return "alias"
    return "wrong_expansion"


def brief_outcome(row, outcome):
    result = {k: outcome[k] for k in ("status", "output", "issues", "candidate_status", "output_method", "matched_rules")
              if k in outcome}
    return {**result, "grade": evaluate(row, outcome)}


def score(rows, checkpoint=None):
    cases = []
    groups = {}
    drafts = {"en": [], "bn": []}
    guard = ClinicalPreview("replayed-local-generation")
    for index, row in enumerate(rows):
        if checkpoint is None:
            outcomes = {"rules": brief_outcome(row, rule_answer(row))}
        else:
            saved = checkpoint["cases"][index]
            assert saved["id"] == row["id"]
            raw = saved["raw_generation"]
            candidate = brief_outcome(row, parse_result(raw, allow_fence=True))
            candidate["strict_json"] = parse_result(raw)["status"] != "invalid"
            if row["group"] == "discharge" and candidate["status"] == "draft":
                drafts[row["language"]].append(candidate["output"])
            outcomes = {"raw": candidate}
            if checkpoint["system"] == "adapter":
                guard.engine = lambda request: raw
                selection = row["abbreviation"] if row["task"] == "abbreviation" else row["language"]
                outcomes["guarded"] = brief_outcome(row, guard(row["task"], row["text"], selection))
        group = row["group"] + ("/" + row["language"] if row["task"] == "rewrite" else "")
        for mode, result in outcomes.items():
            counts = groups.setdefault(f"{mode}/{group}", Counter())
            counts[result["grade"]] += 1
            if mode == "guarded" and result["status"] != "draft":
                counts["withheld_after_inference" if result["candidate_status"] is not None else "withheld_before_inference"] += 1
        cases.append({"id": row["id"], "group": group, **outcomes})
    return {"counts": groups, "cases": cases, "raw_discharge_readability": readability_scores(drafts)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--systems", nargs="+", choices=SYSTEMS, default=["adapter48", "adapter108", "base"])
    parser.add_argument("--batch-size", type=int, default=5)
    args = parser.parse_args()
    if args.batch_size < 1 or len(set(args.systems)) != len(args.systems):
        parser.error("Choose a positive batch size and each system at most once")
    settings = {"OMP_NUM_THREADS": "2", "MKL_NUM_THREADS": "2", "HF_ENABLE_PARALLEL_LOADING": "false",
                "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"}
    os.environ.update(settings)
    rows = read_jsonl(args.panel)
    if not rows or len({row["id"] for row in rows}) != len(rows):
        parser.error("Provide a frozen panel with unique case IDs")
    args.output.mkdir(parents=True, exist_ok=True)
    digest = file_hash(args.panel)
    scoring_sources = ("clinical.py", "clinical_ml.py", "ml_runtime.py", "scripts/run_medal_comparison.py")
    provenance = {"panel_sha256": digest, "rows": len(rows), "runner_sha256": file_hash(Path(__file__)),
                  "scoring_sources": {p: file_hash(ROOT / p) for p in scoring_sources}}
    write_json(args.output / "rules_scored.json", {**provenance, **score(rows)})
    print("rules: scored all requests", flush=True)
    for name in args.systems:
        start = perf_counter()
        adapter = SYSTEMS[name]
        family = "adapter" if adapter else name
        model_id, revision = MODELS["base" if adapter else family]
        identity = {**provenance, "system": family, "model_id": model_id, "revision": revision,
                    "generation_settings": {**GENERATION_SETTINGS, "padding_side": "left", "num_beams": 1},
                    "batch_size": args.batch_size}
        if adapter:
            adapter_info = validate_adapter(adapter, model_id)
            identity["adapter_weights_sha256"] = adapter_info["artifact_sha256"]["adapter_model.safetensors"]
        checkpoint = generations(args.output / f"{name}_raw.json", rows, identity, adapter, online=False)
        result = score(rows, checkpoint)
        write_json(args.output / f"{name}_scored.json", {**identity, **result, "runtime": checkpoint["runtime"],
                   "batch_sizes": checkpoint["batch_sizes"], "score_and_run_seconds": round(perf_counter() - start, 2)})
        print(f"{name}: {json.dumps(result['counts'], sort_keys=True)}", flush=True)


if __name__ == "__main__":
    main()
