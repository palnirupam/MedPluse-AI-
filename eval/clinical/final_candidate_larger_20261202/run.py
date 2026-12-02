"""Fresh pinned 7B candidate inference, followed by separate frozen-code scoring."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
LOCAL = ROOT / "tmp/final_candidate_larger_20261202"
PUBLIC = Path(__file__).resolve().parent
BUNDLE = ROOT / "eval/clinical/candidate_indian_test_20261201"
FROZEN = {
    "abbreviations.jsonl": "b44afef5ebe0eb1eab271fb472a3403fa4c1dee2644a9952c4a45e7939079e36",
    "challenges.jsonl": "9b3200ef9680d96ebb46d8ba09fe5393af27d58cdc165ee9cff2f27618721b8f",
}
SOURCE_PATHS = (
    "clinical.py", "clinical_medication.py", "clinical_narrative.py", "clinical_ml.py", "ml_runtime.py",
    "scripts/run_medal_comparison.py", "scripts/evaluate_clinical.py",
    "eval/clinical/final_candidate_larger_20261202/run.py",
)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def sources():
    return {name: digest(ROOT / name) for name in SOURCE_PATHS if (ROOT / name).is_file()}


def gpu_sample():
    proc = subprocess.run(
        ["nvidia-smi", "--query-gpu=name,memory.used,memory.free,utilization.gpu", "--format=csv,noheader"],
        capture_output=True, text=True, check=False,
    )
    return {"returncode": proc.returncode, "device_wide_sample": proc.stdout.strip(),
            "scope": "Single device-wide sample; not a process-only or peak-memory measurement"}


def panel():
    rows, inventory = [], {}
    for name, expected in FROZEN.items():
        path = BUNDLE / name
        assert digest(path) == expected, f"Frozen dataset changed: {name}"
        values = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
        inventory[name] = {"sha256": expected, "rows": len(values)}
        rows.extend(values)
    assert len(rows) == 124 and len({row["id"] for row in rows}) == 124
    assert [row["id"] for row in rows[:100]] == [f"cand-ind-{n:03}" for n in range(1, 101)]
    assert [row["id"] for row in rows[100:]] == [f"cand-ch-{n:03}" for n in range(1, 25)]
    return rows, inventory


def generate():
    os.environ.update(OMP_NUM_THREADS="2", MKL_NUM_THREADS="2", HF_ENABLE_PARALLEL_LOADING="false",
                      HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                      HF_HUB_CACHE=str(ROOT / "tmp/hf_larger_cache"),
                      HUGGINGFACE_HUB_CACHE=str(ROOT / "tmp/hf_larger_cache"))
    import torch

    from clinical_ml import MODELS
    from ml_runtime import GENERATION_SETTINGS
    from scripts.run_medal_comparison import generations, write_json

    torch.set_num_threads(2)
    torch.set_num_interop_threads(2)
    rows, inventory = panel()
    LOCAL.mkdir(parents=True, exist_ok=True)
    combined = LOCAL / "panel.jsonl"
    content = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    if combined.exists():
        assert combined.read_text(encoding="utf-8") == content, "Combined panel changed"
    else:
        combined.write_text(content, encoding="utf-8", newline="\n")
    identity = {
        "system": "larger", "model_id": MODELS["larger"][0], "revision": MODELS["larger"][1],
        "rows": 124, "panel_sha256": digest(combined), "frozen_files": inventory,
        "generation_settings": {**GENERATION_SETTINGS, "padding_side": "left", "num_beams": 1},
        "batch_size": 1, "generation_code_sha256": sources(),
    }
    started = datetime.now(timezone.utc).isoformat()
    before = gpu_sample()
    start = perf_counter()
    try:
        checkpoint = generations(LOCAL / "larger_raw.json", rows, identity, None, online=False)
        assert [case["id"] for case in checkpoint["cases"]] == [row["id"] for row in rows]
    except BaseException as exc:
        write_json(PUBLIC / "completion_runtime.json", {
            "status": "partial", "started_at_utc": started, "error_type": type(exc).__name__,
            "elapsed_this_process_seconds": round(perf_counter() - start, 2),
            "gpu_before": before, "gpu_after_cleanup": gpu_sample(),
            "note": "Inspect the local checkpoint and resume only with matching identity and ordered IDs",
        })
        raise
    write_json(PUBLIC / "completion_runtime.json", {
        "status": "complete", "started_at_utc": started,
        "completed_at_utc": datetime.now(timezone.utc).isoformat(), "completed_cases": 124,
        "elapsed_this_process_seconds": round(perf_counter() - start, 2),
        "timing_scope": "This process: loading, weight hashing, generation, checkpoint I/O and cleanup; no scoring",
        "pure_generation_seconds": None, "torch_peak_memory_bytes": None,
        "runtime": checkpoint["runtime"], "gpu_before": before, "gpu_after_cleanup": gpu_sample(),
        "local_raw_sha256": digest(LOCAL / "larger_raw.json"), "inference_gpu_released": True,
    })
    print("COMPLETE: all 124 ordered generations saved; owned model closed", flush=True)


def score():
    from clinical_ml import ClinicalPreview, expected_result, parse_result
    from scripts.evaluate_clinical import readability_scores, rule_answer, score_answer, summarize
    from scripts.run_medal_comparison import write_json

    rows, inventory = panel()
    before = sources()
    checkpoint = read(LOCAL / "larger_raw.json")
    assert checkpoint["frozen_files"] == inventory
    assert [case["id"] for case in checkpoint["cases"]] == [row["id"] for row in rows]
    assert digest(LOCAL / "panel.jsonl") == checkpoint["panel_sha256"]
    reports = {"larger7b": checkpoint["cases"], "base1_7b": [], "adapter48": []}
    provenance = {}
    for system, names in {
        "base1_7b": ["base_abbreviations.json"],
        "adapter48": ["adapter48_abbreviations.json", "adapter48_challenges.json"],
    }.items():
        for name in names:
            path = BUNDLE / name
            old = read(path)
            filename = "abbreviations.jsonl" if "abbreviations" in name else "challenges.jsonl"
            assert old["dataset_sha256"] == FROZEN[filename]
            reports[system].extend(old["cases"])
            provenance[name] = {"sha256": digest(path), "rows": len(old["cases"]),
                                "measurement": "Existing saved raw generations; no new inference"}
    by_id = {row["id"]: row for row in rows}
    assert len(reports["base1_7b"]) == 100 and len(reports["adapter48"]) == 124
    assert all([case["id"] for case in values] == [row["id"] for row in rows[:len(values)]]
               for values in reports.values())
    records, aggregates, local_outputs = [], {}, {}
    for system, saved in reports.items():
        groups = defaultdict(list)
        drafts = defaultdict(list)
        guard = ClinicalPreview("replayed-local-generation")
        system_records, system_outputs = [], []
        for case in saved:
            row, raw = by_id[case["id"]], case["raw_generation"]
            parsed = parse_result(raw, allow_fence=True)
            checks = score_answer(row, parsed)
            checks["unwrapped_json_contract"] = parse_result(raw)["status"] != "invalid"
            calls = []
            def replay(request):
                calls.append(request["task"])
                return raw
            guard.engine = replay
            selection = row["abbreviation"] if row["task"] == "abbreviation" else row["language"]
            guarded = guard(row["task"], row["text"], selection)
            assert len(calls) <= 1
            quick = rule_answer(row)
            group = "abbreviations100" if row["id"].startswith("cand-ind-") else "challenges24"
            if expected_result(row)["status"] == "needs_review":
                grade = "withheld" if parsed["status"] == "needs_review" else (
                    "unsupported_draft" if parsed["status"] == "draft" else "invalid")
            elif row["task"] == "abbreviation":
                grade = "exact" if checks["expansion_exact"] else (
                    "wrong_expansion" if parsed["status"] == "draft" else parsed["status"])
            else:
                grade = "numeric_tokens_exact" if checks["numeric_tokens_exact"] else (
                    "numeric_tokens_changed" if parsed["status"] == "draft" else parsed["status"])
            item = {
                "id": row["id"], "system": system, "group": group, "task": row["task"],
                "input_text_sha256": hashlib.sha256(row["text"].encode("utf-8")).hexdigest(),
                "raw_status": parsed["status"], "raw_grade": grade, "raw_checks": checks,
                "guarded_status": guarded["status"], "guarded_checks": score_answer(row, guarded),
                "guarded_method": guarded.get("output_method"),
                "guarded_candidate_status": guarded.get("candidate_status"),
                "guarded_inference_called": bool(calls), "rules_status": quick["status"],
                "rules_checks": score_answer(row, quick),
            }
            if row["task"] == "rewrite":
                item["language_requested"] = row["language"]
                if parsed["status"] == "draft" and expected_result(row)["status"] == "draft":
                    drafts[row["language"]].append(parsed["output"])
            if row.get("ambiguous") or row.get("ambiguous_in_isolation"):
                groups[group + "/ambiguous"].append(item)
            groups[group].append(item)
            system_records.append(item)
            system_outputs.append({"id": row["id"], "raw": parsed, "guarded": guarded, "rules": quick})
        aggregates[system] = {}
        for group, values in groups.items():
            aggregates[system][group] = {
                "rows": len(values), "raw": summarize([{"checks": item["raw_checks"]} for item in values]),
                "raw_status_counts": dict(Counter(item["raw_status"] for item in values)),
                "raw_grade_counts": dict(Counter(item["raw_grade"] for item in values)),
                "guarded": summarize([{"checks": item["guarded_checks"]} for item in values]),
                "guarded_status_counts": dict(Counter(item["guarded_status"] for item in values)),
                "guarded_method_counts": dict(Counter(str(item["guarded_method"]) for item in values)),
                "guarded_inference_calls": sum(item["guarded_inference_called"] for item in values),
                "rules": summarize([{"checks": item["rules_checks"]} for item in values]),
            }
        aggregates[system]["raw_rewrite_readability_requested_language"] = readability_scores(drafts)
        records.extend(system_records)
        local_outputs[system] = system_outputs
    assert sources() == before, "Scoring source changed during this fresh process; retry after code freeze"
    write_json(LOCAL / "scored_outputs_current.json", local_outputs)
    write_json(PUBLIC / "cases.json", {"measurement": "Mechanical checks only; passages and drafts omitted", "cases": records})
    reviews = {}
    review_root = ROOT / "eval/clinical/candidate_review_20261202"
    for name in ("review_completed_indian_candidate.csv", "bengali_review_completed.csv",
                 "reference_review_completed.csv", "MedPulse_Manual_Review_Public.xlsx"):
        reviews[name] = {"sha256": digest(review_root / name)}
    summary = {
        "status": "complete", "scored_at_utc": datetime.now(timezone.utc).isoformat(),
        "measurement": "Fresh raw 7B inference on all 124 cases; historical raw base (100) and default 48-step adapter (124); current guarded replay in a fresh Python process",
        "rows": 124, "case_ids": [row["id"] for row in rows], "frozen_files": inventory,
        "combined_panel_sha256": checkpoint["panel_sha256"], "model_id": checkpoint["model_id"],
        "revision": checkpoint["revision"], "generation_settings": checkpoint["generation_settings"],
        "batch_size": checkpoint["batch_size"], "batch_sizes": checkpoint["batch_sizes"],
        "generation_code_sha256": checkpoint["generation_code_sha256"], "final_scoring_code_sha256": before,
        "runtime": read(PUBLIC / "completion_runtime.json"), "comparison": aggregates,
        "existing_raw_reports": provenance, "candidate_review_artifact_hashes": reviews,
        "local_artifacts": {name: {"sha256": digest(LOCAL / name)} for name in
                            ("panel.jsonl", "larger_raw.json", "scored_outputs_current.json")},
        "sanitized_cases_sha256": digest(PUBLIC / "cases.json"),
        "independent_clinician_review": "Unavailable; signed candidate review is separate and original frozen labels remain unchanged",
        "limitations": [
            "Raw generations are not application outputs and are not patient-ready.",
            "Current guarded replay substitutes saved generations; it is not new guarded model inference.",
            "Raw base covers 100 abbreviation cases only; no historical raw base challenge results are available.",
            "Exact labels, numbers, required strings, JSON and readability do not establish clinical fidelity or comprehension.",
            "No independent clinician addition/omission/comprehension grades were created.",
            "Pure generation time and Torch peak memory were not recorded by the reused batched helper.",
            "64 candidate abbreviation cases adapt published papers; only sanitized statuses, hashes and checks are packaged.",
        ],
    }
    write_json(PUBLIC / "summary.json", summary)
    print(json.dumps({"status": "complete", "rows": 124, "comparison": aggregates}, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", required=True, choices=("generate", "score"))
    args = parser.parse_args()
    generate() if args.phase == "generate" else score()
