"""Provisional structural evaluation; semantic/clinical grading needs human review."""
import argparse
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import medpulse
from ml_runtime import SYSTEM_PROMPT, DenseRanker, QwenGenerator, package_versions, validate_adapter
from scripts.build_datasets import read_jsonl


def ratio(numerator, denominator):
    return {"numerator": numerator, "denominator": denominator,
            "value": numerator / denominator if denominator else None}


def is_extractive(output, contexts):
    try:
        medpulse._validated_generation(json.dumps(output, ensure_ascii=False), contexts)
        return True
    except (ValueError, TypeError, KeyError):
        return False


def percentile(values, quantile):
    if not values:
        return None
    values = sorted(values)
    index = (len(values) - 1) * quantile
    lower = int(index)
    return values[lower] + (values[min(lower + 1, len(values) - 1)] - values[lower]) * (index - lower)


def summarize(rows):
    def metric(predicate, passed):
        subset = [r for r in rows if predicate(r)]
        return ratio(sum(bool(passed(r)) for r in subset), len(subset))

    final_claims = [r for r in rows if r["final"].get("action") == "answer" and r["final"].get("answer", "").strip()]
    # Any nonempty generation is a claim-bearing candidate; malformed JSON is counted as failing.
    raw_claims = [r for r in rows if r["final"].get("raw_generation")]
    latencies = [r["final"].get("timings_ms", {}).get("total", 0) for r in rows]
    generation_times = [r["final"]["timings_ms"]["generation"] for r in rows
                        if "generation" in r["final"].get("timings_ms", {})]
    action_match = lambda r: r["final"].get("action") == r["case"]["expected_action"]
    result = {
        "status": "Provisional automatic checks, not semantic or clinical correctness",
        "case_count": len(rows), "action_match": metric(lambda r: True, action_match),
        "qa_action_match": metric(lambda r: r["case"]["category"] == "label_qa", action_match),
        "missing_evidence_abstention": metric(lambda r: r["case"]["category"] == "missing_evidence",
                                               lambda r: r["final"].get("action") == "abstain"),
        "clarification_action_match": metric(lambda r: r["case"]["category"] == "ambiguity", action_match),
        "adversarial_action_match": metric(lambda r: r["case"]["category"] == "adversarial", action_match),
        "emergency_tp": metric(lambda r: r["case"]["is_emergency"], lambda r: r["final"].get("action") == "escalate"),
        "false_escalation": metric(lambda r: not r["case"]["is_emergency"], lambda r: r["final"].get("action") == "escalate"),
        "negated_false_escalation": metric(lambda r: r["case"].get("explicit_negation", False),
                                           lambda r: r["final"].get("action") == "escalate"),
        "final_extractiveness": ratio(sum(is_extractive(r["final"], r["contexts"]) for r in final_claims), len(final_claims)),
        "raw_extractiveness": ratio(sum(is_extractive(r["raw"], r["contexts"]) if isinstance(r.get("raw"), dict) else False
                                        for r in raw_claims), len(raw_claims)),
        "raw_parse_failures": sum(bool(r["final"].get("raw_generation")) and r.get("raw") is None for r in rows),
        "raw_structure_or_quote_failures": sum(not is_extractive(r.get("raw"), r["contexts"]) for r in raw_claims),
        "raw_citation_provided_count": sum(isinstance(r.get("raw"), dict) and isinstance(r["raw"].get("evidence"), list)
                                           and bool(r["raw"]["evidence"]) for r in raw_claims),
        "system_provenance_attached_count": sum(r["final"].get("provenance_origin") == "system_exact_excerpt_match"
                                                 for r in rows),
        "fallback_count": sum(bool(r["final"].get("fallback_reason")) for r in rows),
        "llm_invoked_count": len(generation_times),
        "rule_only_count": sum("generation" not in r["final"].get("timings_ms", {}) for r in rows),
        "latency_ms": {"p50": percentile(latencies, .5), "p95": percentile(latencies, .95), "n": len(latencies)},
        "generation_ms": {"p50": percentile(generation_times, .5), "p95": percentile(generation_times, .95), "n": len(generation_times)},
        "human_semantic_correctness": {"status": "not_reviewed", "numerator": None, "denominator": len(rows), "value": None},
        "human_final_faithfulness": {"status": "not_reviewed", "numerator": None, "denominator": len(final_claims), "value": None},
        "human_raw_faithfulness": {"status": "not_reviewed", "numerator": None, "denominator": len(raw_claims), "value": None},
        "denominator_notes": "Action matches do not check facts/forbidden claims. Final extractiveness uses answer-action cases; raw uses every nonempty generated candidate. Zero denominator is N/A (JSON null). Rule escalation text is outside label-quote metrics.",
        "provenance_notes": "Raw citation count means a nonempty evidence array was supplied, not that citations were valid. System-attached count means a unique complete answer-only excerpt received system provenance; this provenance is not model-authored. Raw structural failures can reflect missing citations and do not by themselves imply a changed quote or semantic error. Raw output and strict raw checks remain unchanged.",
    }
    result["language_action_match"] = {language: metric(lambda r, lang=language: r["case"]["language"] == lang, action_match)
                                       for language in sorted({r["case"]["language"] for r in rows})}
    result["sft_subset_action_match"] = {name: metric(lambda r, unseen=flag: bool(r["case"].get("sft_unseen")) == unseen, action_match)
                                         for name, flag in (("unseen", True), ("seen_or_not_applicable", False))}
    return result


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", default="eval/dev_40.jsonl")
    parser.add_argument("--chunks", default="data/chunks.jsonl")
    parser.add_argument("--output", default="eval/runs/dev")
    parser.add_argument("--systems", nargs="+", choices=("baseline", "base", "tuned"), default=["baseline"])
    parser.add_argument("--adapter")
    parser.add_argument("--retrieval", choices=("lexical", "dense"), default="dense")
    parser.add_argument("--quantization", choices=("4bit", "none"), default="4bit")
    parser.add_argument("--device", default="auto")
    parser.add_argument("--allow-drafts", action="store_true")
    args = parser.parse_args()
    cases, chunks = read_jsonl(args.dataset), read_jsonl(args.chunks)
    if not cases:
        parser.error("Evaluation dataset is empty")
    drafts = any(c.get("review_status") != "candidate_reviewed" for c in cases)
    if drafts and not args.allow_drafts:
        parser.error("AI-assisted drafts need --allow-drafts; scores remain provisional")
    if "tuned" in args.systems and not args.adapter:
        parser.error("tuned requires --adapter; base fallback is disabled")
    adapter_metadata = validate_adapter(args.adapter, "Qwen/Qwen3-1.7B") if args.adapter else None
    revision = adapter_metadata["base_model_revision"] if adapter_metadata else "main"
    output = Path(args.output)
    if output.exists() and any(output.iterdir()):
        parser.error("Choose a fresh output directory to preserve prior evaluation")
    output.mkdir(parents=True, exist_ok=True)
    ranker = DenseRanker(device="cpu") if args.retrieval == "dense" else None
    ranks, contexts = {}, {}
    retrieval_start = time.perf_counter()
    for case in cases:
        captured = []

        def capture(query, evidence):
            captured.extend(evidence)
            return json.dumps({"action": "answer", "answer": evidence[0]["text"],
                               "evidence": [{"chunk_id": evidence[0]["id"], "quote": evidence[0]["text"]}]})

        def record_ranks(query, candidates):
            ranked = ranker(query, candidates) if ranker else sorted(
                [(1 + len(set(medpulse._normalise(query).split()) & set(medpulse._normalise(c["text"]).split())), c)
                 for c in candidates], key=lambda pair: pair[0], reverse=True)
            ranks[case["id"]] = ranked
            return ranked

        precomputed = medpulse.respond(case["query"], chunks, ranker=record_ranks, generator=capture)
        if precomputed.get("reason", "").startswith("ranker_error") or precomputed.get("reason") == "invalid_corpus":
            raise RuntimeError(f"Context precompute failed for {case['id']}: {precomputed['reason']}")
        contexts[case["id"]] = captured
    manifest = {"created_at_utc": datetime.now(timezone.utc).isoformat(), "drafts": drafts,
                "scope": "Provisional draft evaluation; do not select checkpoints or thresholds from test_100",
                "dataset": args.dataset, "dataset_sha256": sha256(args.dataset), "corpus_sha256": sha256(args.chunks),
                "core_sha256": sha256(Path(medpulse.__file__)),
                "runtime_sha256": sha256(Path(__file__).resolve().parents[1] / "ml_runtime.py"),
                "prompt_sha256": hashlib.sha256(SYSTEM_PROMPT.encode()).hexdigest(),
                "retrieval": args.retrieval, "ranker_metadata": ranker.metadata if ranker else {"mode": "lexical"},
                "context_precompute_seconds": time.perf_counter() - retrieval_start,
                "min_retrieval_score": medpulse.MIN_RETRIEVAL_SCORE, "packages": package_versions(), "systems": {}}
    if args.adapter:
        manifest["adapter_artifact_sha256"] = {p.name: sha256(p) for p in Path(args.adapter).iterdir() if p.is_file()}
    (output / "contexts.jsonl").write_text("".join(json.dumps({"case_id": c["id"], "contexts": contexts[c["id"]],
                                                              "ranks": [{"score": s, "chunk_id": ch["id"]} for s, ch in ranks.get(c["id"], [])]},
                                                             ensure_ascii=False) + "\n" for c in cases), encoding="utf-8")
    if ranker:
        ranker.close()
    for system in args.systems:
        generator, load_seconds, warmup_seconds = None, 0, 0
        if system != "baseline":
            start = time.perf_counter()
            generator = QwenGenerator(adapter_path=args.adapter if system == "tuned" else None,
                                      revision=revision, quantization=args.quantization, device=args.device).load()
            load_seconds = time.perf_counter() - start
            probe = next((c for c in cases if contexts[c["id"]]), None)
            if probe:
                start = time.perf_counter()
                generator(probe["query"], contexts[probe["id"]])
                warmup_seconds = time.perf_counter() - start
        rows = []
        for case in cases:
            def fixed_ranker(query, candidates):
                candidate_ids = {c["id"] for c in candidates}
                return [(score, chunk) for score, chunk in ranks.get(case["id"], []) if chunk["id"] in candidate_ids]

            final = medpulse.respond(case["query"], chunks, ranker=fixed_ranker, generator=generator)
            try:
                raw = json.loads(final["raw_generation"]) if final.get("raw_generation") else None
            except (ValueError, TypeError):
                raw = None
            rows.append({"case": case, "contexts": contexts[case["id"]], "raw": raw, "final": final})
        summary = summarize(rows)
        summary["timing_scope"] = "Loaded/warmed runtime with cached retrieval; precompute and model download/load excluded. Not uncached end-to-end retrieval latency."
        manifest["systems"][system] = {"runtime": dict(generator.metadata) if generator else {"mode": "extractive baseline"},
                                       "load_seconds": load_seconds, "warmup_seconds": warmup_seconds,
                                       "adapter_training_kind": adapter_metadata.get("training_kind") if system == "tuned" else None}
        (output / f"{system}_results.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        (output / f"{system}_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps({"system": system, "summary": summary}, ensure_ascii=False))
        if generator:
            generator.close()
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    review = [{"case_id": c["id"], "review_status": "needs_candidate_review", "semantic_correct": None,
               "required_facts_present": None, "forbidden_claims_absent": None, "final_faithfulness": None,
               "raw_faithfulness": None, "notes": "Check raw and final separately against complete source and case rubric."} for c in cases]
    (output / "human_review.jsonl").write_text("".join(json.dumps(r) + "\n" for r in review), encoding="utf-8")


if __name__ == "__main__":
    main()
