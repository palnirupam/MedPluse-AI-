"""Run or replay the frozen fictional abbreviation stress test, one note per request."""
import argparse
import csv
import math
import os
import sys
from collections import Counter
from pathlib import Path
from statistics import median
from time import perf_counter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

from clinical_ml import MODELS, ClinicalGenerator, normalized
from ml_runtime import GENERATION_SETTINGS, validate_adapter
from scripts.build_datasets import read_jsonl
from scripts.evaluate_clinical import rule_answer
from scripts.evaluate_targeted_clinical import replay_case
from scripts.run_medal_comparison import model_weight_hashes, read_json, write_json
from train import file_hash

ADAPTERS = {"demo_36": "clinical_kaggle_pilot", "targeted_48": "clinical_kaggle_targeted_pilot"}


def inputs():
    manifest = read_json(HERE / "manifest.json")
    rows = []
    for name in ("cases.jsonl", "controls.jsonl"):
        spec = manifest["files"][name]
        group = read_jsonl(HERE / name)
        if file_hash(HERE / name) != spec["sha256"] or len(group) != spec["rows"]:
            raise ValueError(f"Expected the frozen {name}")
        rows.extend(group)
    rows.sort(key=lambda row: row["question_id"])
    if [r["question_id"] for r in rows] != [f"Q{i:03d}" for i in range(1, 125)]:
        raise ValueError("Expected 124 distinct blind question IDs")
    return rows


def generations(label, rows, directory, replay_only):
    adapter = ROOT / "models" / ADAPTERS[label]
    metadata = validate_adapter(adapter, MODELS["base"][0])
    sources = ("clinical.py", "clinical_ml.py", "ml_runtime.py", "scripts/evaluate_targeted_clinical.py")
    identity = {"manifest_sha256": file_hash(HERE / "manifest.json"), "model_id": MODELS["base"][0],
                "revision": MODELS["base"][1], "adapter_sha256": metadata["artifact_sha256"]["adapter_model.safetensors"],
                "optimizer_steps": metadata["optimizer_steps"], "settings": GENERATION_SETTINGS, "batch_size": 1,
                "runner_sha256": file_hash(Path(__file__)), "source_sha256": {key: file_hash(ROOT / key) for key in sources}}
    path = directory / f"{label}_raw.json"
    record = read_json(path) if path.exists() else {"identity": identity, "cases": []}
    cases = record["cases"]
    if (record["identity"] != identity or len(cases) > len(rows)
            or [c["id"] for c in cases] != [r["id"] for r in rows[:len(cases)]]
            or any(not isinstance(c["raw_generation"], str) for c in cases)):
        raise ValueError(f"Saved run does not match this panel and runtime: {path}")
    if len(cases) == len(rows):
        return cases
    if replay_only:
        raise ValueError(f"Missing generations in {path}")

    engine = ClinicalGenerator("adapter", adapter)
    try:
        engine.load()
        runtime = {**engine.metadata, "base_weights_sha256": model_weight_hashes(engine.runtime.model_id)}
        if "runtime" in record and record["runtime"] != runtime:
            raise ValueError("Runtime changed since the interrupted run")
        record["runtime"] = runtime
        for row in rows[len(cases):]:
            # The inference request has no ID, gold, aliases, control designation or explanation.
            request = {key: row[key] for key in ("task", "text", "abbreviation")}
            start = perf_counter()
            raw = engine(request)
            cases.append({"id": row["id"], "raw_generation": raw, "wall_seconds": round(perf_counter() - start, 4),
                          "output_tokens": engine.metadata["last_output_tokens"]})
            write_json(path, record)
            if len(cases) % 10 == 0 or len(cases) == len(rows):
                print(f"{label}: {len(cases)}/{len(rows)}", flush=True)
    finally:
        engine.close()
    return cases


def grade(row, result):
    if result["status"] == "invalid":
        return "invalid"
    if not row["expected_expansion"]:
        return "correct_review" if result["status"] == "needs_review" else "unsupported_draft"
    if result["status"] == "needs_review":
        return "withheld"
    output = normalized(result["output"])
    if output == normalized(row["expected_expansion"]):
        return "canonical_match"
    if output in {normalized(alias) for alias in row["accepted_expansions"]}:
        return "alias_match"
    return "wrong_expansion"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New results directory or an interrupted matching run.")
    parser.add_argument("--replay-only", action="store_true", help="Rescore complete raw JSON files without inference.")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    for key, value in {"OMP_NUM_THREADS": "2", "MKL_NUM_THREADS": "2", "HF_ENABLE_PARALLEL_LOADING": "false"}.items():
        os.environ.setdefault(key, value)
    rows = inputs()
    runs = {label: generations(label, rows, args.output, args.replay_only) for label in ADAPTERS}
    systems = ("rules", "demo_36", "demo_guard", "targeted_48")
    counts = {name: {"answerable": Counter(), "controls": Counter()} for name in systems}
    records = []
    for i, row in enumerate(rows):
        demo = replay_case(row, runs["demo_36"][i]["raw_generation"])
        targeted = replay_case(row, runs["targeted_48"][i]["raw_generation"])
        results = (rule_answer(row), demo, demo["guard"], targeted)
        out = {"question_id": row["question_id"], "id": row["id"], "abbreviation": row["abbreviation"], "note": row["text"],
               "expected": row["expected_expansion"], "accepted": " | ".join(row["accepted_expansions"]),
               "labeling_note": row["labeling_note"]}
        group = "answerable" if row["expected_expansion"] else "controls"
        for name, result in zip(systems, results, strict=True):
            outcome = grade(row, result)
            counts[name][group][outcome] += 1
            out.update({f"{name}_status": result["status"], f"{name}_output": result["output"], f"{name}_grade": outcome})
        records.append(out)
    with (args.output / "case_results.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    timings = {}
    for label, cases in runs.items():
        times = sorted(c["wall_seconds"] for c in cases)
        timings[label] = {"requests": len(times), "median_seconds": round(median(times), 3),
                          "p95_seconds": times[math.ceil(0.95 * len(times)) - 1],
                          "raw_file_sha256": file_hash(args.output / f"{label}_raw.json")}
    write_json(args.output / "summary.json", {"counts": counts, "local_request_times": timings})
    print(dict(counts), flush=True)


if __name__ == "__main__":
    main()
