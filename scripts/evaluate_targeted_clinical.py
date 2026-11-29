"""Compare two saved model runs on the same development cases and replay the current demo guard offline."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from clinical_ml import ClinicalPreview, expected_result, normalized, parse_result
from scripts.build_datasets import read_jsonl
from scripts.evaluate import ratio
from scripts.evaluate_clinical import score_answer
from train import file_hash


def saved_generations(path, dataset_hash, ids):
    report = json.loads(path.read_text(encoding="utf-8"))
    if report["dataset_sha256"] != dataset_hash or report["system"] not in ("adapter", "base", "larger"):
        raise ValueError(f"{path}: expected a model report for this exact dataset")
    raw = {case["id"]: case["raw_generation"] for case in report["cases"]}
    if set(raw) != ids or len(raw) != len(report["cases"]) or not all(isinstance(v, str) for v in raw.values()):
        raise ValueError(f"{path}: expected one raw generation per dataset case")
    runtime = report["runtime"]
    provenance = {"report": str(path), "report_sha256": file_hash(path), "system": report["system"],
                  "model_id": runtime["model_id"], "revision": runtime["revision"],
                  "adapter_weights_sha256": runtime.get("adapter_weights_sha256")}
    return raw, provenance


def replay_case(row, raw):
    result = parse_result(raw, allow_fence=True)
    checks = score_answer(row, result)
    # ClinicalPreview loads its model lazily. Substitute the saved string and use the actual guard.
    preview = ClinicalPreview("saved-generations")
    preview.engine = lambda request: raw
    selection = row["abbreviation"] if row["task"] == "abbreviation" else row["language"]
    guarded = preview(row["task"], row["text"], selection)
    outcome = {"status": result["status"], "output": result["output"], "checks": checks,
               "guard": {"status": guarded["status"], "output": guarded["output"],
                         "candidate_status": guarded["candidate_status"], "matched_rules": guarded["matched_rules"],
                         "output_method": guarded["output_method"]}}
    if row["task"] == "rewrite" and result["status"] == "draft":
        output = normalized(result["output"])
        source = normalized(row["text"])
        outcome["instruction_literals"] = [
            {"source": fact["source"], "reference": fact["reference"],
             "source_present": normalized(fact["source"]) in output,
             "reference_present": normalized(fact["reference"]) in output}
            for fact in row.get("required_facts", [])
        ]
        # shortcut: these are literal probes for known development failures. Review other wording manually.
        outcome["observed_error_markers"] = [
            marker for original, marker in (("once daily", "এক দিন পর"), ("once daily", "twice daily"),
                                            ("trouble breathing", "a cough or fever"))
            if original in source and marker not in source and marker in output
        ]
    return outcome


def summarize(cases, side):
    outcomes = [case[side] for case in cases]
    expansions = [outcome["checks"]["expansion_exact"] for outcome in outcomes
                  if "expansion_exact" in outcome["checks"]]
    shown = sum(outcome["guard"]["status"] == "draft" for outcome in outcomes)
    return {"raw_expansion_exact": ratio(sum(expansions), len(expansions)), "guarded_shown": ratio(shown, len(cases)),
            "model_drafts_shown": sum(outcome["guard"]["output_method"] == "model" for outcome in outcomes),
            "source_template_drafts_shown": sum(outcome["guard"]["output_method"] == "source_template"
                                                for outcome in outcomes),
            "withheld_before_inference": sum(outcome["guard"]["candidate_status"] is None for outcome in outcomes),
            "withheld_after_inference": sum(outcome["guard"]["candidate_status"] is not None
                                            and outcome["guard"]["status"] != "draft" for outcome in outcomes)}


def compare(dataset, before, after):
    rows = read_jsonl(dataset)
    ids = {row["id"] for row in rows}
    if not rows or len(ids) != len(rows) or any(row["split"] != "dev" for row in rows):
        raise ValueError("Expected nonempty development data with unique case IDs")
    digest = file_hash(dataset)
    older, older_info = saved_generations(before, digest, ids)
    newer, newer_info = saved_generations(after, digest, ids)
    cases = []
    for row in rows:
        case_id = row["id"]
        old, new = replay_case(row, older[case_id]), replay_case(row, newer[case_id])
        field = "abbreviation" if row["task"] == "abbreviation" else "language"
        cases.append({"id": case_id, "task": row["task"], field: row[field], "text": row["text"],
                      "reference": expected_result(row), "before": old, "after": new,
                      "parsed_response_changed": (old["status"], old["output"]) != (new["status"], new["output"])})
    return {"dataset": str(dataset), "dataset_sha256": digest, "before": older_info, "after": newer_info,
            "summary": {side: summarize(cases, side) for side in ("before", "after")}, "cases": cases,
            "interpretation": "The evaluator accepts a single JSON fence. The current demo guard checks the original "
                              "raw response and identifies Bengali drafts supplied by source templates. "
                              "Rewrite numbers and instruction/marker strings are literal checks only. "
                              "Every emitted rewrite still needs human review for additions and omissions."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("dataset", "before", "after", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = compare(args.dataset, args.before, args.after)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.error(str(exc))
    print(json.dumps(report["summary"], indent=2))


if __name__ == "__main__":
    main()
