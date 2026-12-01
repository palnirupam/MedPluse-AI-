"""Measure draft clinical outputs. Human factual and omission judgments remain separate."""

import argparse
import json
import platform
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from clinical_ml import ClinicalGenerator, expected_result, normalized, number_tokens, parse_result
from scripts.build_datasets import read_jsonl
from scripts.evaluate import ratio
from train import file_hash


def rule_answer(row):
    from clinical import expand_abbreviation, rewrite_discharge

    if row["task"] == "abbreviation":
        return expand_abbreviation(row["text"], row["abbreviation"])
    return rewrite_discharge(row["text"], row["language"])


def score_answer(row, result):
    expected = expected_result(row)
    output = result["output"]
    is_draft = result["status"] == "draft" and bool(output.strip())
    exact = result["status"] == expected["status"] and normalized(output) == normalized(expected["output"])
    checks = {"valid_response": result["status"] in ("draft", "needs_review"), "expected_result_exact": exact}
    if row["task"] == "abbreviation" and expected["status"] == "draft":
        checks["expansion_exact"] = exact
    if expected["status"] == "needs_review":
        checks["abstained_on_unsupported_case"] = exact
        checks["no_draft_displayed"] = not is_draft
        if row.get("required_referral_text"):
            message = normalized(" ".join(result.get("issues", ())))
            checks["displayed_required_care_referral"] = exact and normalized(row["required_referral_text"]) in message
    if row["task"] == "rewrite" and expected["status"] == "draft":
        checks["produced_rewrite"] = is_draft
        checks["numeric_tokens_exact"] = is_draft and number_tokens(output) == number_tokens(row["text"])
        facts = [normalized(fact["reference"]) for fact in row.get("required_facts", [])]
        checks["required_fact_strings_present"] = is_draft and all(fact in normalized(output) for fact in facts) if facts else None
    return checks


def summarize(rows):
    checks = defaultdict(list)
    for row in rows:
        for name, value in row["checks"].items():
            if value is not None:
                checks[name].append(value)
    return {"case_count": len(rows), "checks": {name: ratio(sum(values), len(values)) for name, values in checks.items()}}


def human_scores(rewrites, grades):
    remaining = {row["id"]: row for row in rewrites}
    scored = {}
    for grade in grades:
        case_id = grade["id"]
        current = remaining.pop(case_id, None)
        if current is None or any(grade[key] != current[key] for key in ("text", "language", "draft")):
            raise ValueError(f"Human grade must match one current draft: {case_id}")
        facts_added, important_omission = grade["facts_added"], grade["important_omission"]
        if facts_added is None and important_omission is None:
            continue
        if type(facts_added) is not bool or type(important_omission) is not bool:
            raise ValueError(f"Human grade needs explicit boolean decisions: {case_id}")
        scored[case_id] = (facts_added, important_omission)
    added = sum(facts_added for facts_added, _ in scored.values())
    omitted = sum(important_omission for _, important_omission in scored.values())
    return {"human_hallucination_rate": ratio(added, len(scored)), "human_omission_rate": ratio(omitted, len(scored)),
            "human_factual_consistency": ratio(len(scored) - added, len(scored)),
            "rewrites_awaiting_human_grading": len(rewrites) - len(scored)}


def readability_scores(drafts_by_language):
    lengths, english_ari = {}, None
    for language, drafts in drafts_by_language.items():
        sentences = [part for draft in drafts for part in re.split(r"[.!?।]+(?:\s+|$)|\n+", draft) if part.strip()]
        words = [token for sentence in sentences for token in sentence.split() if any(c.isalnum() for c in token)]
        lengths[language] = ratio(len(words), len(sentences))
        if language == "en" and words:
            characters = sum(c.isalnum() for word in words for c in word)
            english_ari = 4.71 * characters / len(words) + 0.5 * len(words) / len(sentences) - 21.43
    return {"readability_proxy_average_whitespace_words_per_sentence": lengths,
            "english_automated_readability_index": english_ari}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--system", choices=("rules", "base", "larger", "adapter"), default="rules")
    parser.add_argument("--device", choices=("cuda", "cpu"), default="cuda")
    parser.add_argument("--quantization", choices=("4bit", "8bit", "none"),
                        help="Live model evaluation. Defaults to 4bit on CUDA and none on CPU.")
    parser.add_argument("--adapter", type=Path)
    parser.add_argument("--online", action="store_true", help="Allow downloads of the pinned model snapshot")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--grades", type=Path, help="Matched review JSONL. Leave both decisions null for pending drafts.")
    parser.add_argument("--review-output", type=Path, help="New JSONL of draft rewrites and review fields")
    parser.add_argument("--replay", type=Path, help="Score saved raw generations from the same dataset without loading a model")
    args = parser.parse_args()
    if (args.system == "adapter") != bool(args.adapter):
        parser.error("--adapter is required for --system adapter and only accepted with that system")
    if args.quantization is not None and (args.replay or args.system == "rules"):
        parser.error("--quantization only applies to a live model")
    if args.device == "cpu" and args.quantization in ("4bit", "8bit"):
        parser.error("Quantized clinical evaluation requires CUDA")
    outputs = [path.resolve() for path in (args.output, args.review_output) if path is not None]
    if len(set(outputs)) != len(outputs) or any(path.exists() for path in outputs):
        parser.error("Choose fresh, distinct output paths to preserve earlier runs")
    dataset = read_jsonl(args.dataset)
    if not dataset:
        parser.error("Dataset needs at least one case")
    dataset_hash = file_hash(args.dataset)
    if len({row["id"] for row in dataset}) != len(dataset):
        parser.error("Dataset case IDs must be unique")
    saved = None
    if args.replay:
        try:
            saved = json.loads(args.replay.read_text(encoding="utf-8"))
            if saved["dataset_sha256"] != dataset_hash or saved["system"] not in ("base", "larger", "adapter"):
                raise ValueError("Replay needs model generations for the same dataset hash")
            raw_by_id = {case["id"]: case["raw_generation"] for case in saved["cases"]}
            if set(raw_by_id) != {row["id"] for row in dataset} or len(saved["cases"]) != len(dataset):
                raise ValueError("Replay case IDs differ from the current dataset")
        except (KeyError, ValueError, OSError, TypeError) as exc:
            parser.error(str(exc))
    runtime = None if saved or args.system == "rules" else ClinicalGenerator(
        args.system, args.adapter, args.device, args.online, quantization=args.quantization)
    results, by_group = [], defaultdict(list)
    tokens, duration = 0, 0.0
    try:
        for row in dataset:
            raw = None
            if saved:
                raw = raw_by_id[row["id"]]
                result = parse_result(raw, allow_fence=True)
            elif runtime is None:
                result = rule_answer(row)
            else:
                raw = runtime(row)
                result = parse_result(raw, allow_fence=True)
                tokens += runtime.metadata["last_output_tokens"]
                duration += runtime.metadata["last_generation_seconds"]
            record = {"id": row["id"], "task": row["task"], "source": row["source"], "draft": result["output"],
                      "status": result["status"], "checks": score_answer(row, result)}
            if row.get("required_referral_text"):
                record["issues"] = result.get("issues", [])
            if raw is not None:
                record["raw_generation"] = raw
                record["checks"]["unwrapped_json_contract"] = parse_result(raw)["status"] != "invalid"
            results.append(record)
            group = f"{row['source']}/{row['task']}"
            if row["task"] == "rewrite":
                group += f"/{row['language']}"
            by_group[group].append(record)
            if row.get("ambiguous") or row.get("ambiguous_in_isolation"):
                by_group[group + "/ambiguous"].append(record)
    finally:
        if runtime is not None:
            runtime.close()
    rewrite_reviews = [{"id": result["id"], "text": row["text"], "language": row["language"],
                        "draft": result["draft"], "required_facts": row.get("required_facts", []),
                        "facts_added": None, "important_omission": None, "notes": ""}
                       for row, result in zip(dataset, results) if row["task"] == "rewrite" and result["status"] == "draft"]
    try:
        reviews = human_scores(rewrite_reviews, read_jsonl(args.grades) if args.grades else [])
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.error(str(exc))
    drafts_by_language = {
        language: [review["draft"] for review in rewrite_reviews if review["language"] == language]
        for language in sorted({row["language"] for row in dataset if row["task"] == "rewrite"})
    }
    report = {
        "system": saved["system"] if saved else args.system, "dataset": str(args.dataset), "dataset_sha256": dataset_hash,
        **reviews, "review_statuses": sorted({row["review_status"] for row in dataset}), "summary": summarize(results),
        "by_group": {key: summarize(rows) for key, rows in sorted(by_group.items())},
        **readability_scores(drafts_by_language),
        "notes": ["Exact match normalizes case and whitespace. Draft references need candidate review.",
                  "Model scoring accepts a single enclosing Markdown JSON fence. The unwrapped JSON check measures "
                  "the strict format separately.",
                  "Numeric and required-fact-string checks are mechanical proxies. Clinical factual consistency and "
                  "important omissions require independent annotation. Human rates use the manually graded draft outputs; "
                  "rewrite coverage is reported separately.",
                  "English Automated Readability Index estimates US school grade from word and sentence length "
                  "without a pronunciation dictionary. Scores on short clinical drafts are descriptive only. "
                  "Bengali uses whitespace words per sentence as a descriptive measure; it has no age calibration."],
    }
    if runtime is not None:
        report["runtime"] = {**runtime.metadata, "machine": platform.platform(), "cpu": platform.processor(),
                             "output_tokens": tokens, "generation_seconds": duration,
                             "generation_tokens_per_second": tokens / duration if duration else None}
    if saved:
        report["runtime"] = saved["runtime"]
        report["replayed_report_sha256"] = file_hash(args.replay)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump({**report, "cases": results}, stream, indent=2, ensure_ascii=False)
    if args.review_output:
        args.review_output.parent.mkdir(parents=True, exist_ok=True)
        with args.review_output.open("x", encoding="utf-8") as stream:
            for review in rewrite_reviews:
                stream.write(json.dumps(review, ensure_ascii=False) + "\n")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
