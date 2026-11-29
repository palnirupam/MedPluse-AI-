"""Offline browser entry point for the Healthcare assignment."""

import argparse
import json
import sys
from pathlib import Path

from app import main
from clinical_ml import ClinicalPreview


def model_preview(adapter, case_id=None, *, text=None, abbreviation=None, language=None):
    if text is None:
        if abbreviation is not None or language is not None:
            raise ValueError("Supply --text with --abbreviation or --language.")
        from scripts.build_datasets import read_jsonl

        dataset = Path(__file__).resolve().parent / "eval/clinical/dev.jsonl"
        case_id = case_id or "abbr-dev-ophthalmology-sketch-1"
        case = next((row for row in read_jsonl(dataset) if row["id"] == case_id and row["source"] == "synthetic"), None)
        if case is None:
            raise ValueError("Choose a synthetic case ID from eval/clinical/dev.jsonl.")
        task, text = case["task"], case["text"]
        selection = case["abbreviation"] if task == "abbreviation" else case["language"]
    else:
        if case_id is not None or (abbreviation is None) == (language is None):
            raise ValueError("For a new note, use --text and exactly one of --abbreviation or --language.")
        task = "abbreviation" if abbreviation is not None else "rewrite"
        selection = abbreviation if abbreviation is not None else language

    preview = ClinicalPreview(adapter)
    try:
        result = preview(task, text, selection)
    finally:
        preview.close()
    if result["candidate_status"] == "unavailable":
        raise RuntimeError(result["issues"][0])
    return {**result, "case_id": case_id, "original": result["source"]}


if __name__ == "__main__":
    if sys.argv[1:2] == ["bengali"]:
        from bengali_translation import BengaliTranslator

        parser = argparse.ArgumentParser(prog="demo.py bengali", description="Check a fictional note and produce a Bengali draft locally on CPU.")
        parser.add_argument("--text", required=True, help="Original English instructions")
        args = parser.parse_args(sys.argv[2:])
        result = BengaliTranslator().guarded(args.text)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        sys.exit(1 if result.get("candidate_status") == "unavailable" else 0)
    elif sys.argv[1:2] == ["model"]:
        parser = argparse.ArgumentParser(prog="demo.py model", description="Run the local AI on a fictional clinical note.")
        parser.add_argument("--adapter", required=True, type=Path)
        source = parser.add_mutually_exclusive_group()
        source.add_argument("--case-id", help="Use a bundled synthetic development example")
        source.add_argument("--text", help="Enter a new fictional English sentence or discharge note")
        task = parser.add_mutually_exclusive_group()
        task.add_argument("--abbreviation", help="Explain this abbreviation in --text")
        task.add_argument("--language", choices=["en", "bn"], help="Rewrite --text in this language")
        args = parser.parse_args(sys.argv[2:])
        try:
            result = model_preview(args.adapter, args.case_id, text=args.text, abbreviation=args.abbreviation,
                                   language=args.language)
            print(json.dumps(result, ensure_ascii=False, indent=2))
        except (ValueError, RuntimeError, OSError) as error:
            parser.exit(1, f"Model demo unavailable: {error}\n")
    else:
        main()
