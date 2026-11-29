"""Compare offline Qwen generation on whole notes and their source sentences."""

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from clinical_ml import ClinicalGenerator, number_tokens, parse_result
from scripts.build_datasets import read_jsonl
from scripts.evaluate_targeted_clinical import replay_case, saved_generations
from train import file_hash


def sentences(text):
    # shortcut: fictional notes contain no abbreviated sentence endings; review segmentation on other corpora.
    return re.split(r"(?<=[.?!])\s+|\r?\n+", text.strip())


def split_note(text, model):
    calls = []
    complete = []
    pieces = sentences(text)
    for piece in pieces:
        raw = model({"text": piece, "task": "rewrite", "language": "bn"})
        parsed = parse_result(raw, allow_fence=True)
        numbers_match = number_tokens(parsed["output"]) == number_tokens(piece)
        calls.append({"source": piece, "raw": raw, "parsed": parsed, "numbers_match": numbers_match})
        if parsed["status"] != "draft" or not numbers_match:
            return {"status": "needs_review", "output": ""}, calls
        complete.append(parsed["output"])
    return {"status": "draft", "output": "\n".join(complete)}, calls


def main():
    data = ROOT / "eval/clinical/bengali_timing_pilot_20261128"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a fresh output file")
    example = "Come at 2:10. If the reading is above 38.3°C, call now."
    assert sentences(example) == ["Come at 2:10.", "If the reading is above 38.3°C, call now."]
    sequence = iter(['{"status":"draft","output":"2:10"}', '{"status":"draft","output":"39.3°C"}'])
    assert split_note(example, lambda _: next(sequence))[0] == {"status": "needs_review", "output": ""}
    rows = read_jsonl(data / "dev.jsonl")
    digest = file_hash(data / "dev.jsonl")
    whole, provenance = saved_generations(data / "continued.json", digest, {r["id"] for r in rows})
    adapter = ROOT / "models/clinical_bengali_timing_pilot_20261128"
    assert provenance["adapter_weights_sha256"] == file_hash(adapter / "adapter_model.safetensors")
    model = ClinicalGenerator("adapter", adapter)
    cases = []
    try:
        for row in rows:
            result, parts = split_note(row["text"], model)
            replay = replay_case(row, json.dumps(result, ensure_ascii=False))
            cases.append({"id": row["id"], "source": row["text"], "whole": parse_result(whole[row["id"]], allow_fence=True),
                          "split": result, "sentences": parts, "guard": replay["guard"]})
            print(row["id"], result["status"], flush=True)
    finally:
        model.close()
    report = {"dataset_sha256": digest, "whole_report": provenance, "runtime": model.metadata,
              "method": "Greedy source-sentence calls. Stop on the first malformed, withheld or numerically changed sentence. "
                        "Withholding in this diagnostic includes parser and numeric failures as well as model abstentions. "
                        "A complete candidate is also replayed through the production guard on the original whole note.",
              "cases": cases}
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
