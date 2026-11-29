"""Evaluate whole-note and sentence-batched QuickMT on fictional English notes.

Install ctranslate2==4.9.1 and sentencepiece==0.2.3 in the project environment.
Use --fetch-model once to download the publisher's pinned files for offline inference.
"""

import argparse
import importlib.metadata
import json
import sys
from pathlib import Path

from qwen_split import sentences

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from bengali_translation import DEFAULT_MODEL_DIR, MODEL_FILES, MODEL_ID, REVISION, BengaliTranslator
from clinical_ml import number_tokens
from scripts.build_datasets import read_jsonl
from train import file_hash


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--dataset", type=Path)
    inputs.add_argument("--text", help="Print a raw whole-note translation of this fictional English note.")
    parser.add_argument("--output", type=Path, help="New JSON report path for --dataset.")
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL_DIR)
    parser.add_argument("--fetch-model", action="store_true")
    args = parser.parse_args()
    if bool(args.dataset) != bool(args.output):
        parser.error("--output is required with --dataset and cannot be combined with --text.")
    if args.text is not None and not args.text.strip():
        parser.error("--text needs a nonempty fictional English note.")
    if args.output is not None and args.output.exists():
        parser.error("Choose a new output path.")
    if args.fetch_model:
        from huggingface_hub import snapshot_download

        snapshot_download(MODEL_ID, revision=REVISION, local_dir=str(args.model_dir),
                          allow_patterns=[*MODEL_FILES, "README.md"])
    translator = BengaliTranslator(args.model_dir)
    if args.text is not None:
        raw, = translator.translate_sentences([args.text])
        print(json.dumps({"method": "Raw machine translation for fictional-note research; clinically unreviewed.",
                          "model_id": MODEL_ID, "revision": REVISION, "source": args.text, "raw_bengali": raw},
                         ensure_ascii=False, indent=2))
        return
    rows = read_jsonl(args.dataset)
    if not rows or any(row.get("task") != "rewrite" or row.get("language") != "bn" for row in rows):
        parser.error("Supply a nonempty dataset of Bengali rewrites.")
    source_notes = [row["text"] for row in rows]
    parts = [sentences(note) for note in source_notes]
    whole_outputs = translator.translate_sentences(source_notes)
    source_sentences = [sentence for note in parts for sentence in note]
    split_outputs = translator.translate_sentences(source_sentences)
    assert len(whole_outputs) == len(source_notes) and len(split_outputs) == len(source_sentences)
    digits = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
    result_iter = iter(split_outputs)
    cases = []
    for row, source, whole in zip(rows, parts, whole_outputs):
        translated = []
        for sentence in source:
            output = next(result_iter)
            translated.append({"source": sentence, "raw": output,
                               "ordered_numbers_match": number_tokens(sentence) == number_tokens(output.translate(digits))})
        cases.append({"id": row["id"], "source": row["text"], "whole_raw": whole,
                      "split_raw": "\n".join(part["raw"] for part in translated), "sentences": translated})
    report = {"dataset_sha256": file_hash(args.dataset), "model_id": MODEL_ID, "revision": REVISION,
              "sha256": MODEL_FILES, "license": "CC BY 4.0", "device": "cpu", "compute_type": "int8",
              "beam_size": 4, "intra_threads": 2, "max_input_length": 512, "max_decoding_length": 256,
              "packages": {p: importlib.metadata.version(p) for p in ("ctranslate2", "sentencepiece")},
              "method": "Both translations used only the source. Ordered numbers normalize Bengali digits. "
                        "A raw translation has no abstention mechanism. No human grades have been entered.",
              "cases": cases}
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
