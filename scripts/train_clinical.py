"""Train the clinical draft adapter with assistant-only QLoRA on CUDA."""

import argparse
import json
import random
import sys
import tempfile
from datetime import datetime, timezone
from itertools import cycle
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from clinical_ml import CLINICAL_CONTRACT, ClinicalGenerator, encode_training_row, expected_result
from ml_runtime import GENERATION_SETTINGS, package_versions, validate_adapter
from scripts.build_clinical_datasets import validate_splits
from scripts.build_datasets import read_jsonl
from train import file_hash

DEFAULT_TRAIN = "data/clinical/bengali_medication_labels_20261128/train.jsonl"
DEFAULT_TEST = (
    "eval/clinical/indian_abbreviation_test.jsonl", "eval/clinical/discharge_test.jsonl", "eval/clinical/scope_test.jsonl",
    "eval/clinical/indian_holdout_draft_20261127/abbreviations.jsonl",
    "eval/clinical/indian_holdout_draft_20261127/challenges.jsonl",
)
PILOT_GROUPS = (("medal", "abbreviation"), ("synthetic", "bn"),
                ("synthetic", "abbreviation"), ("synthetic", "en"))
BN_REWRITE = ("synthetic", "bn")
BENGALI_CYCLE = (BN_REWRITE, BN_REWRITE, ("synthetic", "en"),
                 BN_REWRITE, BN_REWRITE, ("synthetic", "abbreviation"),
                 BN_REWRITE, BN_REWRITE, ("medal", "abbreviation"))


def load_splits(paths):
    splits = {}
    for split, files in paths.items():
        rows = [row for path in files for row in read_jsonl(path)]
        splits[split] = rows
    validate_splits(splits)
    return splits


def pilot_eligible(row):
    if row["source"] == "medal":
        return row["task"] == "abbreviation" and row["review_status"] == "published_label"
    return (row["source"] == "synthetic" and row["review_status"] in ("candidate_reviewed", "candidate_review_pending")
            and (row["task"] == "abbreviation" or row["task"] == "rewrite" and row.get("language") in ("en", "bn")))


def pilot_schedule(examples, steps, sampler, rotation=PILOT_GROUPS):
    groups = {key: [] for key in PILOT_GROUPS}
    for pair in examples:
        row, _ = pair
        key = (row["source"], row["language"] if row["task"] == "rewrite" else row["task"])
        groups[key].append(pair)
    for key, group in groups.items():
        if not group:
            raise ValueError(f"Pilot needs complete, encodable training examples for {key}")
        sampler.shuffle(group)
    streams = {key: cycle(group) for key, group in groups.items()}
    return [next(streams[rotation[step % len(rotation)]]) for step in range(steps)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", default=[DEFAULT_TRAIN], nargs="+")
    parser.add_argument("--dev", default=["eval/clinical/dev.jsonl"], nargs="+")
    parser.add_argument("--test", default=DEFAULT_TEST, nargs="+")
    parser.add_argument("--output", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--smoke", action="store_true", help="Up to three optimizer steps on synthetic training drafts")
    mode.add_argument("--pilot", action="store_true", help="Development-only QLoRA on synthetic drafts and published MeDAL labels")
    mode.add_argument("--pilot-from", type=Path, help="Continue balanced development QLoRA from verified adapter weights")
    mode.add_argument("--bengali-pilot-from", type=Path, help="60-step Bengali-focused pilot from verified adapter weights")
    parser.add_argument("--steps", type=int)
    parser.add_argument("--seed", type=int, default=17)
    parser.add_argument("--online", action="store_true", help="Allow downloads of the pinned base snapshot")
    args = parser.parse_args()
    initializer = args.pilot_from or args.bengali_pilot_from
    if initializer:
        args.pilot = True
    if args.bengali_pilot_from:
        if args.steps not in (None, 60):
            parser.error("The Bengali pilot uses 60 steps (40 Bengali plus 20 rehearsal)")
        args.steps = 60
    default_steps = 3 if args.smoke else 36 if args.pilot else 100
    steps = args.steps if args.steps is not None else default_steps
    if steps < 1 or args.smoke and steps > 3:
        parser.error("Step count must be positive and smoke is limited to three steps")
    if args.pilot and not 4 <= steps <= 60:
        parser.error("A development pilot needs 4 to 60 steps")
    if args.output.exists():
        parser.error("Choose a fresh output path to preserve previous adapters")
    paths = {"train": args.train, "dev": args.dev, "test": args.test}
    try:
        rows = load_splits(paths)["train"]
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.error(str(exc))
    reviewed = all(row["review_status"] in ("candidate_reviewed", "published_label") for row in rows)
    if args.pilot and not all(pilot_eligible(row) for row in rows):
        parser.error("A development pilot accepts only synthetic drafts and published MeDAL abbreviation labels")
    if not (args.smoke or args.pilot) and not reviewed:
        parser.error("Review training labels or use --smoke or --pilot for development")
    if args.smoke:
        rows = [row for row in rows if row["source"] == "synthetic"]
    if {row["task"] for row in rows} != {"abbreviation", "rewrite"}:
        parser.error("Training needs abbreviation and rewrite rows")
    for row in rows:
        expected_result(row)

    import torch
    from peft import LoraConfig, PeftModel, get_peft_model, prepare_model_for_kbit_training

    torch.manual_seed(args.seed)
    sampler = random.Random(args.seed)
    runtime = ClinicalGenerator(online=args.online).load()
    model = prepare_model_for_kbit_training(runtime.model, gradient_checkpointing_kwargs={"use_reentrant": False})
    if initializer:
        parent = validate_adapter(initializer, runtime.model_id)
        if (parent.get("clinical_contract") != CLINICAL_CONTRACT or parent.get("reload_verified") is not True
                or parent["base_model_revision"] != runtime.revision
                or parent.get("chat_template_sha256") != runtime.metadata["chat_template_sha256"]):
            raise ValueError("Initializer must match the clinical base revision and tokenizer template and pass reload")
        model = PeftModel.from_pretrained(model, str(initializer), is_trainable=True, use_safetensors=True)
    else:
        model = get_peft_model(model, LoraConfig(r=8, lora_alpha=16, bias="none", task_type="CAUSAL_LM",
                                                target_modules=["q_proj", "v_proj"]))
    model.peft_config["default"].base_model_name_or_path = runtime.model_id
    runtime.runtime.model = model
    model.config.use_cache = False
    examples, skipped = [], []
    for row in rows:
        encoded = encode_training_row(runtime.tokenizer, row)
        if encoded is None:
            skipped.append(row["id"])
        else:
            examples.append((row, encoded))
    if {row["task"] for row, _ in examples} != {"abbreviation", "rewrite"}:
        raise ValueError("Complete examples for both tasks must fit the token budget")
    if args.smoke:
        examples = [next(pair for pair in examples if pair[0]["task"] == "abbreviation"),
                    next(pair for pair in examples if pair[0].get("language") == "en"),
                    next(pair for pair in examples if pair[0].get("language") == "bn")]
    elif args.pilot:
        examples = pilot_schedule(examples, steps, sampler, BENGALI_CYCLE if args.bengali_pilot_from else PILOT_GROUPS)
    else:
        sampler.shuffle(examples)
    parameters = [parameter for parameter in model.parameters() if parameter.requires_grad]
    optimizer = torch.optim.AdamW(parameters, lr=2e-4)
    model.train()
    losses, used_ids = [], []
    for step in range(steps):
        if not (args.smoke or args.pilot) and step > 0 and step % len(examples) == 0:
            sampler.shuffle(examples)
        row, encoded = examples[step % len(examples)]
        batch = {key: torch.tensor([value], device=model.device) for key, value in encoded.items()}
        optimizer.zero_grad(set_to_none=True)
        loss = model(**batch).loss
        if not torch.isfinite(loss):
            raise RuntimeError("Training loss is nonfinite")
        loss.backward()
        torch.nn.utils.clip_grad_norm_(parameters, 1.0, error_if_nonfinite=True)
        optimizer.step()
        losses.append(float(loss.detach().cpu()))
        used_ids.append(row["id"])
        progress = {"step": step + 1, "task": row["task"], "loss": losses[-1]}
        if args.pilot:
            progress.update(id=row["id"], source=row["source"], language=row.get("language"))
        print(json.dumps(progress), flush=True)
    if args.smoke:
        training_kind, training_status = "clinical_synthetic_smoke", "smoke_trained"
    elif args.pilot:
        training_kind, training_status = "clinical_development_pilot", "pilot_trained"
    else:
        training_kind, training_status = "clinical_qlora", "trained"
    metadata = {"clinical_contract": CLINICAL_CONTRACT, "base_model_id": runtime.model_id,
                "base_model_revision": runtime.revision, "generation_settings": GENERATION_SETTINGS,
                "chat_template_sha256": runtime.metadata["chat_template_sha256"], "packages": package_versions(),
                "gpu": torch.cuda.get_device_name(), "optimizer_steps": steps, "losses": losses, "seed": args.seed,
                "training_kind": training_kind, "training_status": training_status, "examples_used": sorted(set(used_ids)),
                "training_labels_reviewed_or_published": reviewed, "reload_verified": False,
                "data_sha256": {split: {str(path): file_hash(path) for path in files} for split, files in paths.items()},
                "created_at_utc": datetime.now(timezone.utc).isoformat(), "skipped_token_budget_case_ids": skipped}
    if args.pilot:
        metadata.update(optimizer_example_ids=used_ids, pilot_schedule="Round robin by source, task, and rewrite language",
                        optimizer_example_groups=[(row["source"], row["task"], row.get("language")) for row, _ in examples])
    if args.bengali_pilot_from:
        metadata.update(training_kind="clinical_bengali_focused_pilot", pilot_schedule="Two Bengali steps then one rehearsal")
    if initializer:
        metadata.update(optimizer_initialization="fresh AdamW", parent_optimizer_steps=parent["optimizer_steps"],
                        parent_training_metadata_sha256=file_hash(initializer / "training_metadata.json"),
                        parent_adapter_weights_sha256=parent["artifact_sha256"]["adapter_model.safetensors"])
    model.eval()
    model.config.use_cache = True
    probes = [next(row for row, _ in examples if row["task"] == task) for task in ("abbreviation", "rewrite")]
    before = [runtime(row) for row in probes]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent, prefix=".training-") as temp:
        staging = Path(temp) / "adapter"
        model.save_pretrained(staging, safe_serialization=True)
        runtime.tokenizer.save_pretrained(staging)
        metadata["artifact_sha256"] = {path.name: file_hash(path) for path in staging.iterdir() if path.is_file()}
        (staging / "training_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        del optimizer, parameters, loss, batch, model
        runtime.close()

        reloaded = ClinicalGenerator().load()
        reloaded.runtime.model = PeftModel.from_pretrained(reloaded.model, str(staging), is_trainable=False,
                                                           use_safetensors=True).eval()
        if [reloaded(row) for row in probes] != before:
            raise RuntimeError("Reload changed deterministic output")
        metadata.update(reload_verified=True, reload_probe_ids=[row["id"] for row in probes],
                        reload_gpu_peak_torch_allocated_bytes=reloaded.metadata["peak_torch_allocated_bytes"],
                        reload_gpu_peak_torch_reserved_bytes=reloaded.metadata["peak_torch_reserved_bytes"])
        (staging / "training_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        staging.rename(args.output)
        reloaded.close()
    print(json.dumps({"artifact": str(args.output), "optimizer_steps": steps, "reload_verified": True,
                      "training_kind": metadata["training_kind"]}), flush=True)


if __name__ == "__main__":
    main()
