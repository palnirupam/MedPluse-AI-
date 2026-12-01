"""Measure cached 4-bit Qwen CPU generation on a single synthetic prompt."""

import argparse
import json
import platform
import sys
from pathlib import Path
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from clinical_ml import CLINICAL_CONTRACT, MODELS, render_prompt
from ml_runtime import validate_adapter
from scripts.build_datasets import read_jsonl


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adapter", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.output and args.output.exists():
        parser.error("Choose a fresh benchmark output path")

    import torch
    from huggingface_hub import snapshot_download
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    model_id, revision = MODELS["base"]
    adapter = validate_adapter(args.adapter, model_id) if args.adapter else None
    if adapter and (adapter.get("clinical_contract") != CLINICAL_CONTRACT
                    or adapter.get("base_model_revision") != revision or not adapter.get("reload_verified")
                    or not (args.adapter / "adapter_model.safetensors").is_file()):
        parser.error("Use a verified clinical adapter for the pinned base snapshot")
    snapshot = snapshot_download(model_id, revision=revision, local_files_only=True)
    tokenizer = AutoTokenizer.from_pretrained(snapshot, local_files_only=True, trust_remote_code=False)
    quantization = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                      bnb_4bit_compute_dtype=torch.float32, bnb_4bit_use_double_quant=True)
    start = perf_counter()
    model = AutoModelForCausalLM.from_pretrained(snapshot, local_files_only=True, trust_remote_code=False,
                                               dtype=torch.float32, device_map={"": "cpu"}, low_cpu_mem_usage=True,
                                               quantization_config=quantization)
    if adapter:
        from peft import PeftModel

        # PEFT otherwise redispatches an all-CPU device map using its automatic placement.
        model = PeftModel.from_pretrained(model, str(args.adapter), is_trainable=False, use_safetensors=True,
                                          device_map={"": "cpu"}, torch_device="cpu")
    model.eval()
    load_seconds = perf_counter() - start
    if not model.is_loaded_in_4bit or any(parameter.device.type != "cpu" for parameter in model.parameters()):
        raise RuntimeError("Expected all quantized model parameters to stay on CPU")
    row = read_jsonl("eval/clinical/dev.jsonl")[0]
    inputs = tokenizer(render_prompt(tokenizer, row), return_tensors="pt", add_special_tokens=False)
    settings = {"do_sample": False, "pad_token_id": tokenizer.eos_token_id, "temperature": None,
                "top_p": None, "top_k": None}
    with torch.inference_mode():
        model.generate(**inputs, max_new_tokens=1, **settings)
        start = perf_counter()
        output = model.generate(**inputs, max_new_tokens=16, min_new_tokens=16, **settings)
        elapsed = perf_counter() - start
    prompt_tokens = inputs.input_ids.shape[1]
    output_tokens = output.shape[1] - prompt_tokens
    assert output_tokens == 16
    report = {"model": model_id, "revision": revision, "adapter_kind": adapter["training_kind"] if adapter else None,
              "adapter_weights_sha256": adapter["artifact_sha256"]["adapter_model.safetensors"] if adapter else None,
              "parameter_count": model.get_nb_trainable_parameters()[1] if adapter else model.num_parameters(),
              "device": "cpu", "machine": platform.platform(), "cpu": platform.processor(),
              "torch_version": torch.__version__, "cpu_threads": torch.get_num_threads(),
              "weights": "bitsandbytes NF4 double-quant", "compute_dtype": "float32",
              "model_footprint_bytes": model.get_memory_footprint(), "case_id": row["id"], "load_seconds": load_seconds,
              "prompt_tokens": prompt_tokens, "output_tokens": output_tokens, "timed_generate_seconds": elapsed,
              "output_tokens_per_second": output_tokens / elapsed,
              "scope": "One synthetic prompt. Load excluded. Timed generation includes prefill and 16 output tokens."}
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
