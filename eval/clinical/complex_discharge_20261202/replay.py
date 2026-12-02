"""Replay unchanged local public generations; export counts without source passages."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from eval.clinical.gap_closure_20261201.replay import candidate_replay, guard_checks, validate_checkpoint
from eval.clinical.real_clinical_20261201.run import score
from scripts.build_datasets import read_jsonl
from scripts.run_medal_comparison import write_json
from train import file_hash


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel", type=Path, required=True)
    parser.add_argument("--raw-dir", type=Path, required=True)
    args = parser.parse_args()
    rows = read_jsonl(args.panel)
    digest = file_hash(args.panel)
    previous = json.loads((ROOT / "eval/clinical/followup_20261201/summary.json").read_bytes())
    if digest != previous["panel_sha256"] or len(rows) != 57:
        raise ValueError("Use the unchanged 57-request published panel")
    systems, raw_hashes = {"rules": score(rows)}, {}
    for name in ("adapter48", "adapter108"):
        path = args.raw_dir / f"{name}_raw.json"
        checkpoint = json.loads(path.read_bytes())
        validate_checkpoint(rows, checkpoint, digest)
        raw_hashes[name] = file_hash(path)
        systems[name] = score(rows, checkpoint)
    safety = {name: guard_checks(rows, result["cases"], "rules" if name == "rules" else "guarded")
              for name, result in systems.items()}
    for name, checks in safety.items():
        if checks["controls_withheld_without_output"] != checks["review_controls"]:
            raise ValueError(f"Review control produced output: {name}")
        if checks["explicit_care_referrals"] != checks["medical_advice_requests"]:
            raise ValueError(f"Care referral is missing: {name}")
    # Public text and its rewritten derivatives stay in the separately retained local panel.
    for system in systems.values():
        for case in system["cases"]:
            for mode in ("rules", "raw", "guarded"):
                if mode in case:
                    case[mode].pop("output", None)
                    case[mode].pop("issues", None)
    candidate = candidate_replay()
    for panel in candidate.values():
        for system in panel["systems"].values():
            system.pop("cases", None)
    code = ("clinical.py", "clinical_ml.py", "clinical_medication.py", "clinical_narrative.py",
            "bengali_translation.py", "frontend/workspace.py",
            "eval/clinical/complex_discharge_20261202/replay.py")
    result = {
        "date": "2026-12-02", "rows": len(rows), "panel_sha256": digest,
        "measurement": "Development regression replay of saved generations; no new adapter inference or clinical grading",
        "code_sha256": {name: file_hash(ROOT / name) for name in code},
        "saved_generation_sha256": raw_hashes,
        "before_counts": {name: system["counts"] for name, system in previous["after"].items()},
        "after": systems, "safety": safety, "candidate_development_replay": candidate,
        "human_review": "Independent clinician review unavailable, as reported by the user on 2026-12-02",
        "fresh_panel_7b_comparison": "See ../final_larger_20261202; separate fresh inference, not adapter improvement",
    }
    write_json(Path(__file__).with_name("summary.json"), result)
    print(json.dumps({"counts": {name: system["counts"] for name, system in systems.items()},
                      "safety": safety}, indent=2))


if __name__ == "__main__":
    main()
