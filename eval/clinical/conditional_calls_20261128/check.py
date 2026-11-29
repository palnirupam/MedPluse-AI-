"""Record the actual visible output of the offline Bengali CLI's guard for each frozen note."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DATASET_DIGESTS = {
    "fresh.jsonl": "03e65c1197bb2fef266d12f01f286a6d3acdff5f6f149b97b6b73a021961e518",
    "second_fresh.jsonl": "e5c11fa09b8c04616bdf00ad4b3b2fb261d563f1fb8816521761bc0ae16fceb9",
    "third_fresh.jsonl": "e6f909d074fa95562d89544bb4b2f5f475df3ae5e8aa0cf9a757c40f53ae764d",
    "../named_clinic_calls_20261128/fresh.jsonl": "3b0f5c6dda456643af33553be133ecad93a32e569f954ec77040509e1d85fac0",
    "../named_clinic_calls_20261128/confirmation.jsonl": "057ab28ec2eb3f1c8dea2a4acef869809fea1033232a9fe1a27497a90d4c7bb3",
    "../named_clinic_followup_20261129/panel.jsonl": "6114df675ea9b8e0989446650e8b108fea577963ba485aab4f5b48469e509910",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=DATASET_DIGESTS, default="fresh.jsonl")
    parser.add_argument("--include-raw", action="store_true", help="Also save unguarded translations for offline grading")
    parser.add_argument("--guard-dir", type=Path, default=ROOT, help="Directory containing the two guard modules")
    parser.add_argument("--output", type=Path, required=True, help="Choose a new JSON file")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a fresh output path")
    payload = (Path(__file__).parent / args.dataset).read_bytes()
    digest = hashlib.sha256(payload).hexdigest()
    if digest != DATASET_DIGESTS[args.dataset]:
        parser.error("The independent dataset digest has changed")
    sys.path.insert(0, str(args.guard_dir.resolve()))
    from bengali_translation import MODEL_ID, REVISION, BengaliTranslator

    translator = BengaliTranslator(ROOT / "models/quickmt-en-bn")
    rows = [json.loads(line) for line in payload.decode("utf-8").splitlines()]
    assert len({r["id"] for r in rows}) == len(rows) == 12
    assert sum(r["expected_action"] == "rewrite" for r in rows) == 8
    assert all(r["expected_action"] in {"review", "rewrite"} and
               bool(r["expected_output"]) == (r["expected_action"] == "rewrite") for r in rows)
    cases = []
    for row in rows:
        result = translator.guarded(row["text"])
        if result["candidate_status"] == "unavailable":
            raise RuntimeError(result["issues"])
        assert result["source"] == row["text"] and result["clinician_review_required"]
        assert bool(result["output"]) == (result["status"] == "draft")
        cases.append({"id": row["id"], "source": row["text"], "expected_action": row["expected_action"],
                      "reference": row["expected_output"], "result": result})
        if args.include_raw:
            cases[-1]["raw_quickmt"], = translator.translate_sentences([row["text"]])
    guard_hashes = {name: hashlib.sha256((args.guard_dir / name).read_bytes()).hexdigest()
                    for name in ("clinical.py", "bengali_translation.py")}
    report = {"dataset_sha256": digest, "guard_sha256": guard_hashes,
              "model": MODEL_ID, "revision": REVISION, "cases": cases}
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(f"{len(cases)} notes; {sum(bool(c['result']['output']) for c in cases)} displayed")


if __name__ == "__main__":
    main()
