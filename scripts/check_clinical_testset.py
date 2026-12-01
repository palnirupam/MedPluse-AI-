"""Validate the November clinical draft and audit overlap without scoring a model."""

import argparse
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from clinical_ml import expected_result, number_tokens
from frontend.workspace import ABBREVIATION_EXAMPLES, DISCHARGE_EXAMPLE
from scripts.build_clinical_datasets import clinical_input_key
from scripts.build_clinical_datasets import clinical_words as tokens
from scripts.build_datasets import read_jsonl
from train import file_hash

BUNDLE = ROOT / "eval/clinical/indian_holdout_draft_20261127"
PRIMARY = (
    "data/clinical/train.jsonl", "eval/clinical/dev.jsonl", "eval/clinical/discharge_test.jsonl",
    "eval/clinical/indian_abbreviation_test.jsonl", "eval/clinical/scope_test.jsonl",
    "eval/clinical/care_referral_dev.jsonl", "eval/clinical/practice_20261127/abbreviations.jsonl",
    "data/archive/clinical_kaggle_smoke/indian_abbreviation_test.jsonl",
    "data/clinical/targeted_pilot_20261127/train.jsonl", "data/clinical/targeted_pilot_20261127/dev.jsonl",
    "data/clinical/bengali_focused_pilot_20261127/train.jsonl", "eval/clinical/bengali_rewrite_fix_20261127/dev.jsonl",
    "data/clinical/bengali_medication_labels_20261128/train.jsonl", "data/clinical/bengali_timing_pilot_20261128/train.jsonl",
    "eval/clinical/bengali_timing_pilot_20261128/dev.jsonl", "eval/clinical/bengali_timing_probe_20261128/dev.jsonl",
    "eval/clinical/bn_local_translation_20261128/fresh.jsonl", "eval/clinical/conditional_calls_20261128/fresh.jsonl",
    "eval/clinical/conditional_calls_20261128/second_fresh.jsonl", "eval/clinical/conditional_calls_20261128/third_fresh.jsonl",
    "eval/clinical/named_clinic_calls_20261128/fresh.jsonl", "eval/clinical/named_clinic_calls_20261128/confirmation.jsonl",
    "eval/clinical/named_clinic_followup_20261129/panel.jsonl", "eval/clinical/hard_stress_20261129/cases.jsonl",
    "eval/clinical/hard_stress_20261129/controls.jsonl", "eval/clinical/recommendation_audit_20261130/schedule_dev.jsonl",
)
PROBES = "eval/clinical/bengali_rewrite_fix_20261127/"
MTSAMPLES = "eval/clinical/practice_20261127/mtsamples_reference_probe.json"
LOCAL = ("tmp/hf_medal_clinical_train/train.jsonl",) + tuple(
    f"tmp/{folder}/{split}.jsonl" for folder in ("medal", "medal_data_probe") for split in ("train", "dev", "test")
) + tuple(f"tmp/{folder}/{path}" for folder in ("clinical_data_stage", "clinical_data_final_stage") for path in PRIMARY[:5])


def in_language(value, language):
    bengali = re.search(r"[\u0985-\u09b9\u09ce\u09dc-\u09df]", value)
    return bool(bengali) if language == "bn" else not bengali and bool(re.search("[a-z]", value, re.I))


def validate(row, main):
    for key in ("id", "text", "family", "authoring_method", "labeling_note"):
        if not isinstance(row.get(key), str) or not tokens(row[key]):
            raise ValueError(f"missing {key}")
    if row.get("source") != "synthetic" or row.get("split") != "test":
        raise ValueError("expected a synthetic test row")
    status = row.get("review_status")
    if "reviewed_by" not in row or "reviewed_on" not in row:
        raise ValueError("missing reviewer fields")
    if status == "candidate_review_pending":
        if row["reviewed_by"] is not None or row["reviewed_on"] is not None:
            raise ValueError("pending review has a reviewer or date")
    elif status == "candidate_reviewed":
        if not isinstance(row["reviewed_by"], str) or not row["reviewed_by"].strip():
            raise ValueError("reviewed row needs a reviewer")
        date.fromisoformat(row["reviewed_on"])
    else:
        raise ValueError("unrecognized review status")

    gold = expected_result(row)["output"]
    task, action = row["task"], row.get("expected_action")
    expected_action = {"abbreviation": "expand", "rewrite": "rewrite"}[task] if gold else "review"
    if gold != gold.strip() or action != expected_action:
        raise ValueError("gold and expected_action disagree")
    if main and (task != "abbreviation" or action != "expand" or type(row.get("ambiguous")) is not bool):
        raise ValueError("expected a labelled expansion with ambiguity recorded")
    language = row.get("language", "en")
    referral = row.get("required_referral_text")
    if referral is not None and (action != "review" or not isinstance(referral, str) or not in_language(referral, language)):
        raise ValueError("care referral must be wording in the review response language")
    if task == "abbreviation":
        term = row.get("abbreviation")
        if not isinstance(term, str) or not tokens(term):
            raise ValueError("missing target abbreviation")
        words = " " + " ".join(tokens(row["text"])) + " "
        if gold and len(re.findall(rf"(?<!\w){re.escape(term)}(?!\w)", row["text"], re.I)) != 1:
            raise ValueError("expansion prompt needs exactly one standalone target")
        if main and " " + " ".join(tokens(gold)) + " " in words:
            raise ValueError("prompt contains the literal expansion")
        return

    if (row.get("language") not in ("en", "bn") or not isinstance(row.get("required_facts"), list)
            or "required_referral_text" not in row):
        raise ValueError("rewrite needs language, required_facts and a referral field")
    if not gold:
        if row["required_facts"]:
            raise ValueError("withheld rewrite contains gold instructions")
        return
    pairs = [(fact["source"], fact["reference"]) for fact in row["required_facts"]]
    if (row["text"].splitlines() != [source for source, _ in pairs] or
            gold.splitlines() != [reference for _, reference in pairs]):
        raise ValueError("instruction pairs must account for every source and reference line, in order")
    for source, reference in pairs:
        if not source.strip() or not in_language(reference, language) or number_tokens(source) != number_tokens(reference):
            raise ValueError("instruction pair has missing text, wrong script, or changed ordered numbers")


def corpus_rows(path):
    if path.suffix == ".jsonl":
        return read_jsonl(path)
    if path.name == "workspace.py":
        texts = [text for _, text, _ in ABBREVIATION_EXAMPLES] + [DISCHARGE_EXAMPLE]
    else:
        data = json.loads(path.read_text(encoding="utf-8"))
        if path.name == "prompt_probe.json":
            texts = [json.loads(message["content"])["text"] for message in data["prompt_prefixes"]["bengali_two_shot"]
                     if message["role"] == "user"]
        else:
            texts = [case["source"] for case in data["cases"]]
    return [{"id": f"{path.stem}-{i}", "text": text} for i, text in enumerate(texts, 1)]


def features(row):
    words = tokens(row["text"])
    return {"id": row["id"], "family": tokens(row.get("family", "")), "sequence": clinical_input_key(row["text"]),
            "vocabulary": set(words), "phrases": set(zip(words, words[1:], words[2:], words[3:], words[4:])),
            "sense": (tokens(row.get("abbreviation", "")), tokens(row.get("expected_expansion", ""))),
            "language": row.get("language") if row.get("task") == "rewrite" else None, "action": row.get("expected_action")}


def matches(case, other, within):
    if case["sequence"] == other["sequence"]:
        bilingual = (within and case["family"] == other["family"] and case["action"] == other["action"] and
                     {case["language"], other["language"]} == {"bn", "en"})
        return "paired_translation" if bilingual else "same_normalized_text"
    common = case["vocabulary"] & other["vocabulary"]
    similarity = len(common) / len(case["vocabulary"] | other["vocabulary"])
    if (len(common) >= 4 and similarity >= 0.25) or case["phrases"] & other["phrases"]:
        return "lexical_neighbor"
    return None


def audit(bundle):
    files, errors, rows = {}, [], []
    for name, count in (("abbreviations.jsonl", 100), ("challenges.jsonl", 24)):
        path = bundle / name
        batch = read_jsonl(path)
        files[name] = {"rows": len(batch), "sha256": file_hash(path)}
        if len(batch) != count:
            errors.append(f"{name}: expected {count} rows, found {len(batch)}")
        for i, row in enumerate(batch, 1):
            try:
                validate(row, main=name == "abbreviations.jsonl")
                rows.append((name, row))
            except (KeyError, TypeError, ValueError) as exc:
                errors.append(f"{name}:{i} ({row.get('id', '?')}): {exc}")
    abbreviations = [row for name, row in rows if name == "abbreviations.jsonl"]
    terms = Counter(row["abbreviation"] for row in abbreviations)
    missing_terms = {"OD", "BD", "TDS", "QID", "HS", "SOS", "PRN"} - {term.upper() for term in terms}
    if missing_terms:
        errors.append(f"missing required abbreviations: {', '.join(sorted(missing_terms))}")
    referrals = Counter(row.get("language", "en") for _, row in rows if row.get("required_referral_text"))

    inventory, previous, passage_hashes = {}, {}, {}
    for rel in (*PRIMARY, "frontend/workspace.py", PROBES + "entry_points.json", PROBES + "prompt_probe.json",
                MTSAMPLES, *LOCAL):
        path = ROOT / rel
        if not path.is_file():
            inventory[rel] = {"status": "missing locally"}
            if rel not in LOCAL:
                errors.append(f"missing versioned source: {rel}")
            continue
        if rel == MTSAMPLES:
            cases = json.loads(path.read_text(encoding="utf-8"))["cases"]
            passage_hashes = {case["passage_sha256"]: case["publisher_id"] for case in cases}
            inventory[rel] = {"rows": len(cases), "sha256": file_hash(path), "coverage": "passage hashes only"}
            continue
        batch = corpus_rows(path)
        inventory[rel] = {"rows": len(batch), "sha256": file_hash(path)}
        for row in batch:
            item = features(row)
            key = (item["id"], item["sequence"], item["family"], item["sense"], item["language"])
            previous.setdefault(key, (rel, item))

    findings = {"within_bundle": defaultdict(list), "against_prior": defaultdict(list)}
    groups, source_senses = defaultdict(list), {item["sense"] for _, item in previous.values()}
    known_senses = Counter()
    seen = []
    for name, row in rows:
        item = features(row)
        groups[item["family"]].append(item["id"])
        if name == "abbreviations.jsonl":
            known_senses["seen_in_prior" if item["sense"] in source_senses else "unseen_in_prior"] += 1
        for line in (row["text"], *row["text"].splitlines()):
            digest = hashlib.sha256(" ".join(line.split()).encode()).hexdigest()
            if digest in passage_hashes:
                findings["against_prior"]["published_passage_hash"].append([item["id"], passage_hashes[digest]])
                break
        for within, others in ((False, previous.values()), (True, seen)):
            result = findings["within_bundle" if within else "against_prior"]
            for rel, other in others:
                pair = [item["id"], other["id"], rel]
                if item["id"] == other["id"]:
                    result["same_id"].append(pair)
                if not within and item["family"] == other["family"]:
                    result["same_family_id"].append(pair)
                match = matches(item, other, within)
                if match:
                    result[match].append(pair)
        seen.append((name, item))
    for direction, result in findings.items():
        for flag in ("same_id", "same_normalized_text", "published_passage_hash"):
            if result.get(flag):
                errors.append(f"{direction}: {len(result[flag])} {flag} match(es)")

    return {
        "checker_sha256": file_hash(__file__), "normalization_sha256": file_hash(ROOT / "scripts/build_clinical_datasets.py"),
        "bundle_files": files,
        "validation_errors": errors, "comparison_files": inventory,
        "distinct_prior_records": len(previous), "abbreviation_counts": dict(sorted(terms.items())),
        "abbreviation_items_by_prior_sense": dict(known_senses),
        "care_referral_counts_by_language": dict(referrals),
        "review_status_counts": dict(Counter(row["review_status"] for _, row in rows)),
        "repeated_families_within_bundle": [ids for ids in groups.values() if len(ids) > 1],
        "matches": findings,
        "method": [
            "Normalize NFKC, casefold, compare word sequences and separately retain ordered numeric tokens "
            "and the positions of threshold, unit and arithmetic symbols (< > ≤ ≥ = % ° + − / and negative signs) for full-input equality. "
            "Compare every validated row against earlier bundle rows and each distinct prior record. "
            "A matching source text across languages is an intentional pair only within the same rewrite family.",
            "List lexical neighbors sharing five consecutive words or at least four distinct words with word-set "
            "Jaccard similarity >= 0.25. List shared prior family IDs separately. Shared abbreviation/expansion pairs "
            "count familiar senses; lexical and family flags need a reader to distinguish scenario reuse from copying.",
            "Coverage is limited to the finite local corpus listed in comparison_files. Other archives, unrecorded "
            "prompts and the full public corpus are outside this scan. Staged duplicates are counted once per ID, normalized text, "
            "family, sense and rewrite language; matches point to the first listed copy. MeDAL coverage is limited "
            "to available extracts. MTSamples uses case-sensitive whitespace-collapsed full-note and line hashes only.",
            "Script presence and per-instruction ordered number checks are mechanical. Semantic paraphrases, "
            "medical meaning, authorship and human review require separate verification.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, default=BUNDLE)
    parser.add_argument("--output", type=Path, help="Fresh audit JSON path; defaults to stdout")
    args = parser.parse_args()
    try:
        report = audit(args.bundle)
        result = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            with args.output.open("x", encoding="utf-8", newline="\n") as output:
                output.write(result)
        else:
            print(result, end="")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    return int(bool(report["validation_errors"]))


if __name__ == "__main__":
    sys.exit(main())
