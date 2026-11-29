"""Replay the targeted pilot on its five older Bengali development notes with two prompts."""

import json
import os
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from clinical_ml import ClinicalGenerator, clinical_messages, parse_result
from ml_runtime import GENERATION_SETTINGS
from scripts.build_datasets import read_jsonl
from train import file_hash

SYSTEM = (
    "আপনি একজন বাংলা অনুবাদক। ইংরেজি নোটের প্রতিটি নির্দেশ সহজ, স্বাভাবিক বাংলায় লিখুন। "
    "মূল বাক্যের ক্রম, দিন, সময়, সংখ্যা, শর্ত, নিষেধ, স্থান ও জরুরিতা ঠিক রাখুন। "
    "প্রতি নির্দেশ এক লাইনে লিখুন। অনুমান করে কোনও কথা যোগ করবেন না। "
    'শুধু {"status":"draft","output":"বাংলা অনুবাদ"} দিন। অনুবাদে নিশ্চিত না হলে '
    '{"status":"needs_review","output":""} দিন।'
)
EXAMPLES = (
    ("Keep the blue sheet in your bag.\nBring your glasses to the visit.",
     "নীল কাগজটি আপনার ব্যাগে রাখুন।\nদেখাতে আসার সময় আপনার চশমা সঙ্গে আনুন।"),
    ("Write down the time after lunch.\nIf the alarm does not stop, call the number on the label.",
     "দুপুরের খাবারের পর সময়টি লিখে রাখুন।\nঅ্যালার্ম না থামলে লেবেলে দেওয়া নম্বরে ফোন করুন।"),
)


def bengali_messages(row):
    messages = [{"role": "system", "content": SYSTEM}]
    for source, translation in EXAMPLES:
        messages.append(clinical_messages({**row, "text": source})[1])
        messages.append({"role": "assistant", "content": json.dumps({"status": "draft", "output": translation},
                                                                    ensure_ascii=False)})
    return [*messages, clinical_messages(row)[1]]


def main():
    for key, value in (("OMP_NUM_THREADS", "2"), ("MKL_NUM_THREADS", "2"),
                       ("HF_ENABLE_PARALLEL_LOADING", "false"), ("HF_HUB_OFFLINE", "1")):
        os.environ.setdefault(key, value)
    dataset = ROOT / "data/clinical/targeted_pilot_20261127/dev.jsonl"
    output = Path(__file__).with_name("prompt_probe.json")
    if output.exists():
        raise FileExistsError(output)
    rows = [row for row in read_jsonl(dataset) if row["task"] == "rewrite" and row["language"] == "bn"]
    assert len(rows) == 5 and all(source != row["text"] for source, _ in EXAMPLES for row in rows)
    runtime = ClinicalGenerator("adapter", ROOT / "models/clinical_kaggle_targeted_pilot")
    results = []
    try:
        for variant, messages in (("default", clinical_messages), ("bengali_two_shot", bengali_messages)):
            with patch("clinical_ml.clinical_messages", messages):
                for row in rows:
                    raw = runtime(row)
                    results.append({"id": row["id"], "variant": variant, "source": row["text"],
                                    "raw_generation": raw, "parsed": parse_result(raw),
                                    "output_tokens": runtime.metadata["last_output_tokens"]})
                    print(variant, row["id"], results[-1]["parsed"]["status"], flush=True)
        report = {"dataset": str(dataset.relative_to(ROOT)).replace("\\", "/"), "dataset_sha256": file_hash(dataset),
                  "settings": GENERATION_SETTINGS, "runtime": runtime.metadata,
                  "prompt_prefixes": {"default": clinical_messages(rows[0])[:-1],
                                      "bengali_two_shot": bengali_messages(rows[0])[:-1]},
                  "user_message_format": clinical_messages(rows[0])[-1], "cases": results}
        with output.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
    finally:
        runtime.close()


if __name__ == "__main__":
    main()
