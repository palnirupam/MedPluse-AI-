"""Source-backed extraction LoRA; smoke runs are explicitly unreviewed drafts."""
import argparse
import hashlib
import json
import random
import time
from datetime import datetime, timezone
from pathlib import Path

from ml_runtime import GENERATION_SETTINGS, MODEL_ID, QwenGenerator, build_messages, package_versions
from scripts.build_datasets import read_jsonl, validate_splits, validate_training


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def encode_training_row(tokenizer, row):
    prompt = tokenizer.apply_chat_template(build_messages(row["query"], row["contexts"]), tokenize=False,
                                           add_generation_prompt=True, enable_thinking=False)
    prefix = tokenizer(prompt, add_special_tokens=False)["input_ids"]
    target = tokenizer(json.dumps(row["target"], ensure_ascii=False) + tokenizer.eos_token,
                       add_special_tokens=False)["input_ids"]
    if len(prefix) > GENERATION_SETTINGS["max_input_tokens"] or len(target) > GENERATION_SETTINGS["max_new_tokens"]:
        return None  # Complete sections stay intact; token-budget exclusions are recorded in metadata.
    return {"input_ids": prefix + target, "attention_mask": [1] * (len(prefix) + len(target)),
            "labels": [-100] * len(prefix) + target}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", default="data/train.jsonl")
    parser.add_argument("--chunks", default="data/chunks.jsonl")
    parser.add_argument("--dev", default="eval/dev_40.jsonl")
    parser.add_argument("--test", default="eval/test_100.jsonl")
    parser.add_argument("--output", default="artifacts/adapter")
    parser.add_argument("--model", default=MODEL_ID)
    parser.add_argument("--revision", default="main")
    parser.add_argument("--device", default="auto")
    parser.add_argument("--quantization", choices=("4bit", "none"), default="4bit")
    parser.add_argument("--steps", type=int, default=100)
    parser.add_argument("--seed", type=int, default=17)
    parser.add_argument("--smoke", action="store_true", help="At most 3 optimizer steps; no final-training claim")
    parser.add_argument("--allow-unreviewed-smoke", action="store_true")
    args = parser.parse_args()
    if args.steps < 1 or (args.smoke and args.steps > 3):
        parser.error("steps must be positive; smoke is limited to 3 steps")
    rows, chunks = read_jsonl(args.train), read_jsonl(args.chunks)
    validate_training(rows, chunks)
    if not rows:
        parser.error("No training rows")
    validate_splits({"train": rows, "dev": read_jsonl(args.dev), "test": read_jsonl(args.test)})
    reviewed = all(r.get("review_status") == "candidate_reviewed" for r in rows)
    if not reviewed and not (args.smoke and args.allow_unreviewed_smoke):
        parser.error("Candidate review pending; only --smoke --allow-unreviewed-smoke is allowed")
    output = Path(args.output)
    if output.exists() and any(output.iterdir()):
        parser.error("Output is nonempty; choose a fresh artifact directory to preserve prior weights")
    import torch
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    random.seed(args.seed)
    torch.manual_seed(args.seed)
    runtime = QwenGenerator(model_id=args.model, revision=args.revision, device=args.device,
                            quantization=args.quantization).load()
    if args.quantization == "4bit":
        model = prepare_model_for_kbit_training(runtime.model, use_gradient_checkpointing=True)
    else:
        model = runtime.model
        model.gradient_checkpointing_enable()
        model.enable_input_require_grads()
    model = get_peft_model(model, LoraConfig(r=8, lora_alpha=16, lora_dropout=0.0, bias="none",
                                           task_type="CAUSAL_LM", target_modules=["q_proj", "v_proj"]))
    runtime.model = model
    runtime.mode = "qwen-adapter-training"
    model.config.use_cache = False
    encoded, skipped = [], []
    for row in rows:
        item = encode_training_row(runtime.tokenizer, row)
        if item is None:
            skipped.append(row["id"])
        else:
            encoded.append((row, item))
    if not encoded:
        raise ValueError("No complete source examples fit recorded token budgets")
    if args.smoke:
        encoded = sorted(encoded, key=lambda pair: len(pair[1]["input_ids"]))[:3]
    optimizer = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad), lr=2e-4)
    model.train()
    start = time.perf_counter()
    losses = []
    output.mkdir(parents=True, exist_ok=True)
    metadata = {"base_model_id": args.model, "base_model_revision": runtime.metadata["revision"],
                "tokenizer_revision": runtime.metadata["tokenizer_revision"],
                "chat_template_sha256": runtime.metadata["chat_template_sha256"],
                "generation_settings": GENERATION_SETTINGS, "seed": args.seed, "packages": package_versions(),
                "runtime": dict(runtime.metadata), "training_kind": "tiny_smoke" if args.smoke else "source_backed_lora",
                "candidate_reviewed": reviewed, "training_status": "started", "optimizer_steps": 0,
                "reload_verified": False, "train_sha256": file_hash(args.train),
                "corpus_sha256": file_hash(args.chunks), "test_sha256": file_hash(args.test),
                "test_use": "Family/hash guard only; never used as optimizer input or checkpoint selection",
                "heldout_ingredient": "loratadine", "source_ids": sorted({s for row, _ in encoded for s in row["source_ids"]}),
                "examples_used": len(encoded), "skipped_token_budget_case_ids": skipped,
                "training_settings": {"lr": 2e-4, "lora_r": 8, "lora_alpha": 16, "target_modules": ["q_proj", "v_proj"],
                                      "batch_size": 1, "gradient_checkpointing": True, "steps": args.steps},
                "created_at_utc": datetime.now(timezone.utc).isoformat()}

    def save_checkpoint(status, checkpoint_model):
        checkpoint_model.save_pretrained(output)
        runtime.tokenizer.save_pretrained(output)
        metadata.update(training_status=status, optimizer_steps=len(losses), losses=losses,
                        elapsed_seconds=time.perf_counter() - start)
        metadata["artifact_sha256"] = {p.name: file_hash(p) for p in output.iterdir()
                                       if p.is_file() and p.name != "training_metadata.json"}
        (output / "training_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    try:
        for step in range(args.steps):
            _, item = encoded[step % len(encoded)]
            batch = {k: torch.tensor([v], device=model.device) for k, v in item.items()}
            optimizer.zero_grad(set_to_none=True)
            loss = model(**batch).loss
            if not torch.isfinite(loss):
                raise RuntimeError("Nonfinite loss; stopping before optimizer update")
            loss.backward()
            torch.nn.utils.clip_grad_norm_((p for p in model.parameters() if p.requires_grad), 1.0)
            optimizer.step()
            losses.append(float(loss.detach().cpu()))
            print(json.dumps({"step": step + 1, "loss": losses[-1], "kind": metadata["training_kind"]}), flush=True)
            if (step + 1) % 10 == 0:
                save_checkpoint("training_checkpoint", model)
        save_checkpoint("smoke_trained" if args.smoke else "trained", model)
    except BaseException:
        if losses:
            save_checkpoint("interrupted_checkpoint", model)
        raise
    probe_row = encoded[0][0]
    model.eval()
    model.config.use_cache = True
    probe_before = runtime(probe_row["query"], probe_row["contexts"])
    metadata["runtime"] = dict(runtime.metadata)
    del optimizer, model
    runtime.close()
    reloaded = QwenGenerator(adapter_path=output, model_id=args.model, quantization=args.quantization,
                              device=args.device).load()
    probe_after = reloaded(probe_row["query"], probe_row["contexts"])
    if probe_before != probe_after:
        raise RuntimeError("Saved adapter reload changed deterministic smoke output; inspect artifact before use")
    metadata.update(reload_verified=True, reload_runtime=dict(reloaded.metadata),
                    probe={"case_id": probe_row["id"], "raw_generation": probe_after,
                           "scope": "Save/reload equality check; output is not a clinical quality score"})
    (output / "training_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    reloaded.close()
    print(json.dumps({"artifact": str(output), "optimizer_steps": len(losses), "reload_verified": True,
                      "training_kind": metadata["training_kind"], "candidate_reviewed": reviewed}, indent=2))


if __name__ == "__main__":
    main()
