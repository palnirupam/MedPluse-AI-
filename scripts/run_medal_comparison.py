"""Select a clinical adapter on the released MeDAL dev prefix, then compare systems on test."""

import argparse
import gc
import hashlib
import json
import os
import sys
from collections import Counter
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from clinical_ml import CLINICAL_CONTRACT, MODELS, ClinicalGenerator, parse_result, render_prompt
from ml_runtime import GENERATION_SETTINGS, validate_adapter
from scripts.build_clinical_datasets import validate_splits
from scripts.build_datasets import read_jsonl
from scripts.evaluate_clinical import rule_answer, score_answer, summarize
from train import file_hash

MANIFEST = ROOT / "eval/clinical/kaggle_medal_pilot_manifest.json"
# In selection order for equal dev scores, in ascending cumulative optimizer steps (36, 48, 108).
ADAPTERS = {
    "pilot": (36, "5def51553f65d3eb7773cea2ecdd84a6d12ce6f76952fcfab942a7fe1f9aba4c"),
    "targeted": (48, "7f82fa25b364c1f6f00276f805a3b6c3917225d18b834f11533070d4f46601cf"),
    "bengali": (60, "211bf2e7f5a5ed14f4d88208dcd254003d984e304793934def293a23ec19ee3b"),
}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, value):
    # Replace a whole checkpoint so an interrupted batch can be regenerated.
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


def load_split(data, split, manifest):
    path = data / f"{split}.jsonl"
    released = manifest["files"][path.name]
    if released["rows"] != 150 or file_hash(path) != released["sha256"]:
        raise ValueError(f"Expected the released 150-row {path.name} with SHA-256 {released['sha256']}")
    rows = read_jsonl(path)
    if len(rows) != 150:
        raise ValueError(f"Incomplete {split} split")
    for row in rows:
        location = row["location"]
        words = row["text"].split()
        abstract = row["family"].removeprefix("medal-")
        if (row["id"] != f"medal-{split}-{abstract}-{location}" or not abstract.isdigit()
                or row["family"] != f"medal-{abstract}" or row["source"] != "medal"
                or row["task"] != "abbreviation" or row["review_status"] != "published_label"
                or row["expected_action"] != "expand" or not row["expected_expansion"].strip()
                or type(location) is not int or location < 0 or min(48, location) >= len(words)
                or words[min(48, location)] != f"[{row['abbreviation']}]"):
            raise ValueError(f"Invalid MeDAL ID, marked LOCATION or label for {row['id']}")
    validate_splits({split: rows})
    return rows


def adapter_info(paths):
    result = {}
    for name, (steps, digest) in ADAPTERS.items():
        path = paths[name]
        meta = validate_adapter(path, MODELS["base"][0])
        if (meta["artifact_sha256"].get("adapter_model.safetensors") != digest or meta["optimizer_steps"] != steps
                or meta.get("clinical_contract") != CLINICAL_CONTRACT or meta.get("reload_verified") is not True
                or meta.get("base_model_revision") != MODELS["base"][1]):
            raise ValueError(f"Expected the released clinical {name} adapter")
        if name == "bengali" and (meta.get("parent_optimizer_steps") != 48
                                  or meta.get("parent_adapter_weights_sha256") != ADAPTERS["targeted"][1]
                                  or meta.get("parent_training_metadata_sha256") != result["targeted"]["metadata_sha256"]):
            raise ValueError("Bengali adapter must descend from the supplied targeted adapter")
        result[name] = {"name": name, "training_steps": steps, "cumulative_steps": steps + meta.get("parent_optimizer_steps", 0),
                        "weights_sha256": digest, "config_sha256": meta["artifact_sha256"]["adapter_config.json"],
                        "metadata_sha256": file_hash(path / "training_metadata.json")}
    return result


@lru_cache(maxsize=2)
def model_weight_hashes(snapshot):
    paths = sorted(Path(snapshot).glob("*.safetensors"))
    if not paths:
        raise ValueError("Missing model weights in pinned snapshot")
    result = {}
    for path in paths:
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
                digest.update(block)
        result[path.name] = digest.hexdigest()
    return result


def generate_batch(engine, rows):
    import torch

    tokenizer = engine.tokenizer
    tokenizer.padding_side = "left"
    prompts = [render_prompt(tokenizer, row) for row in rows]
    inputs = tokenizer(prompts, padding=True, return_tensors="pt", add_special_tokens=False)
    width = inputs.input_ids.shape[1]
    if width > GENERATION_SETTINGS["max_input_tokens"]:
        raise ValueError("Clinical input exceeds the token budget")
    with torch.inference_mode():
        output = engine.model.generate(**inputs.to(engine.model.device), do_sample=False, num_beams=1,
                                       max_new_tokens=GENERATION_SETTINGS["max_new_tokens"],
                                       pad_token_id=tokenizer.pad_token_id)
    return [text.strip() for text in tokenizer.batch_decode(output[:, width:], skip_special_tokens=True)]


def generations(path, rows, identity, adapter_path, online):
    checkpoint = read_json(path) if path.exists() else {**identity, "cases": [], "batch_sizes": []}
    cases = checkpoint["cases"]
    sizes = checkpoint["batch_sizes"]
    if (any(checkpoint.get(k) != v for k, v in identity.items())
            or [case["id"] for case in cases] != [row["id"] for row in rows[:len(cases)]]
            or not all(isinstance(case["raw_generation"], str) for case in cases)
            or sum(sizes) != len(cases) or any(n < 1 or n > identity["batch_size"] for n in sizes)):
        raise ValueError(f"Checkpoint does not match inputs, decoding settings, or model: {path.name}")
    if len(cases) == len(rows):
        return checkpoint
    import torch

    engine = ClinicalGenerator(identity["system"], adapter_path, "cuda", online)
    limit = min(sizes, default=identity["batch_size"])
    print(f"{path.stem}: loading {engine.model_id} at {len(cases)}/{len(rows)}", flush=True)
    try:
        engine.load()
        runtime = {**engine.metadata, "model_weights_sha256": model_weight_hashes(engine.runtime.model_id)}
        if "runtime" in checkpoint and any(checkpoint["runtime"].get(k) != v for k, v in runtime.items()
                                           if k != "offline_requested"):
            raise ValueError(f"Runtime differs from partially generated checkpoint: {path.name}")
        checkpoint.setdefault("runtime", runtime)
        while len(cases) < len(rows):
            batch = rows[len(cases):len(cases) + limit]
            try:
                outputs = generate_batch(engine, batch)
            except torch.cuda.OutOfMemoryError:
                if len(batch) == 1:
                    raise
            else:
                cases.extend({"id": row["id"], "raw_generation": raw} for row, raw in zip(batch, outputs, strict=True))
                sizes.append(len(batch))
                write_json(path, checkpoint)
                print(f"{path.stem}: {len(cases)}/{len(rows)}", flush=True)
                continue
            # Leave the exception handler first so the failed CUDA tensors can be released.
            gc.collect()
            torch.cuda.empty_cache()
            limit = max(1, len(batch) // 2)
            print(f"{path.stem}: CUDA memory limit, retrying with batch size {limit}", flush=True)
    finally:
        engine.close()
    return checkpoint


def score_cases(rows, raw_cases=None):
    cases = []
    for index, row in enumerate(rows):
        if raw_cases is None:
            result = rule_answer(row)
        else:
            raw = raw_cases[index]["raw_generation"]
            result = parse_result(raw, allow_fence=True)
        checks = score_answer(row, result)
        if raw_cases is not None:
            checks["unwrapped_json_contract"] = parse_result(raw)["status"] != "invalid"
        cases.append({"id": row["id"], "status": result["status"], "checks": checks})
    return cases


def stage(label, rows, identity, output, adapter_path, online):
    checkpoint = None
    metadata = {}
    if identity["system"] != "rules":
        path = output / "private" / f"{label}.json"
        checkpoint = generations(path, rows, identity, adapter_path, online)
        metadata = {"runtime": checkpoint["runtime"], "batch_sizes": checkpoint["batch_sizes"],
                    "private_generations_sha256": file_hash(path)}
    cases = score_cases(rows, checkpoint["cases"] if checkpoint else None)
    summary = {**summarize(cases), "status_counts": dict(Counter(case["status"] for case in cases))}
    write_json(output / f"{label}.json", {**identity, **metadata, "summary": summary, "cases": cases})
    print(f"{label}: expansion exact {summary['checks']['expansion_exact']['numerator']}/{len(cases)}", flush=True)
    return summary


def freeze_selection(path, dev_scores, dev_hash, adapters):
    if set(dev_scores) != set(ADAPTERS):
        raise ValueError("Expected a dev score for each of the three clinical adapters")
    for name in ADAPTERS:
        if dev_scores[name]["denominator"] != 150 or not 0 <= dev_scores[name]["numerator"] <= 150:
            raise ValueError(f"Selection requires all 150 dev scores for {name}")
    winner = max(ADAPTERS, key=lambda name: dev_scores[name]["numerator"])
    decision = {"split": "dev", "dataset_sha256": dev_hash, "expansion_exact": dev_scores, "adapters": adapters,
                "criterion": "Most normalized exact draft expansions on all 150 dev rows. Ties prefer fewer cumulative steps.",
                "tie_break": list(ADAPTERS), "selected_adapter": winner}
    if path.exists():
        saved = read_json(path)
        if {k: v for k, v in saved.items() if k != "frozen_at_utc"} != decision or not saved.get("frozen_at_utc"):
            raise ValueError("Existing frozen selection differs from current development decision")
    else:
        write_json(path, {**decision, "frozen_at_utc": datetime.now(timezone.utc).isoformat()})
    print(f"Frozen dev selection: {winner}", flush=True)
    return winner


def run(args):
    catalog = read_json(MANIFEST)
    paths = {name: getattr(args, name) for name in ADAPTERS}
    adapters = adapter_info(paths)
    dev = load_split(args.data, "dev", catalog)
    source_files = ("scripts/run_medal_comparison.py", "scripts/evaluate_clinical.py", "clinical_ml.py",
                    "ml_runtime.py", "clinical.py")
    protocol = {"generation_settings": {**GENERATION_SETTINGS, "padding_side": "left", "num_beams": 1},
                "batch_size": args.batch_size, "code_sha256": {name: file_hash(ROOT / name) for name in source_files}}
    dev_hash = catalog["files"]["dev.jsonl"]["sha256"]
    dev_scores = {}
    for name in ADAPTERS:
        identity = {**protocol, "split": "dev", "dataset_sha256": dev_hash, "system": "adapter",
                    "model_id": MODELS["base"][0], "revision": MODELS["base"][1], "adapter": adapters[name]}
        summary = stage(f"dev_{name}", dev, identity, args.output, paths[name], args.online)
        dev_scores[name] = summary["checks"]["expansion_exact"]

    selection = args.output / "selection.json"
    selected = freeze_selection(selection, dev_scores, dev_hash, adapters)
    test = load_split(args.data, "test", catalog)
    validate_splits({"dev": dev, "test": test})
    test_meta = {"split": "test", "dataset_sha256": catalog["files"]["test.jsonl"]["sha256"],
                 "selection_sha256": file_hash(selection)}
    summaries = {}
    for system in ("rules", "base", "adapter", "larger"):
        identity = {**test_meta, "system": system, "code_sha256": protocol["code_sha256"]}
        if system != "rules":
            model_id, revision = MODELS["base" if system == "adapter" else system]
            identity.update(**protocol, model_id=model_id, revision=revision)
        if system == "adapter":
            identity["adapter"] = adapters[selected]
        summaries[system] = stage(f"test_{system}", test, identity, args.output,
                                  paths[selected] if system == "adapter" else None, args.online)
    write_json(args.output / "comparison.json", {**test_meta, "source": catalog["source"], "scope": catalog["selection"],
               "source_prefixes": {s: catalog["prefixes"][s] for s in ("dev", "test")}, "selected_adapter": selected,
               "dev_dataset_sha256": dev_hash, "dev_expansion_exact": dev_scores, "test": summaries,
               "report_sha256": {f"test_{s}.json": file_hash(args.output / f"test_{s}.json") for s in summaries}})


def main():
    from filelock import FileLock

    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("data", *ADAPTERS, "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--online", action="store_true", help="Allow downloads of pinned model snapshots")
    parser.add_argument("--batch-size", type=int, default=8)
    args = parser.parse_args()
    if args.batch_size < 1:
        parser.error("--batch-size must be positive")
    private = args.output / "private"
    private.mkdir(parents=True, mode=0o700, exist_ok=True)
    with FileLock(private / "run.lock", timeout=0):
        run(args)


if __name__ == "__main__":
    main()
