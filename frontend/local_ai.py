"""Verify a proposed abbreviation with the browser's local causal language model."""
import json
from time import perf_counter

from clinical import expand_abbreviation
from clinical_ml import MODELS, render_prompt
from ml_runtime import GENERATION_SETTINGS

# The stock generator sets do_sample=False. These checkpoint values do not
# introduce logits processors, stopping criteria or non-greedy search in that mode.
_GREEDY_OPTIONS = {"bos_token_id", "eos_token_id", "pad_token_id", "do_sample", "temperature",
                   "top_p", "top_k", "transformers_version", "_from_model_config"}


def _verified_prefix(model, ids, mask, proposal, eos):
    """Read target argmax tokens only while their preceding tokens were verified."""
    import torch

    proposed = ids.new_tensor([proposal])
    joined = torch.cat((ids, proposed), dim=1)
    joined_mask = torch.cat((mask, torch.ones_like(proposed)), dim=1)
    # Include the last prompt position, which predicts the first proposed token,
    # and the last candidate position, which can predict EOS.
    logits = model(input_ids=joined, attention_mask=joined_mask, use_cache=False,
                   logits_to_keep=len(proposal) + 1).logits[0]
    top = logits.topk(2, dim=-1)
    winners = top.indices[:, 0].tolist()
    margins = (top.values[:, 0].float() - top.values[:, 1].float()).tolist()
    for index, (token, margin) in enumerate(zip(winners, margins, strict=True)):
        # Block and incremental GPU kernels may round differently near a tie.
        if not margin >= 1.0:
            return None
        if token in eos or index == len(proposal) or token != proposal[index]:
            return winners[:index + 1], index
    raise RuntimeError("Missing target prediction after the proposed continuation")


class BrowserClinicalGenerator:
    """Accelerate the pinned single-note abbreviation path and return raw model output."""

    def __init__(self, engine):
        self.engine = engine

    def close(self):
        self.engine.close()

    def _ordinary(self, row):
        raw = self.engine(row)
        self.engine.metadata.update(last_decode_path="ordinary", last_verified_tokens=0)
        return raw

    def __call__(self, row):
        engine = self.engine
        if (row["task"] != "abbreviation" or engine.device != "cuda"
                or (engine.model_id, engine.revision) != MODELS["base"]):
            return self._ordinary(row)
        rule = expand_abbreviation(row["text"], row["abbreviation"])
        if rule["status"] != "draft":
            return self._ordinary(row)
        engine.load()
        model, tokenizer = engine.model, engine.tokenizer
        config = model.generation_config
        if (model.config.model_type != "qwen3" or model.training
                or set(config.to_diff_dict()) - _GREEDY_OPTIONS or config.eos_token_id is None):
            return self._ordinary(row)
        eos = config.eos_token_id
        eos = {eos} if isinstance(eos, int) else set(eos)
        payload = json.dumps({"status": "draft", "output": rule["output"]}, ensure_ascii=False)
        proposal = tokenizer.encode(payload, add_special_tokens=False)
        budget = GENERATION_SETTINGS["max_new_tokens"]
        if not 0 < len(proposal) < min(budget, 48) or eos.intersection(proposal):
            return self._ordinary(row)

        import torch

        inputs = tokenizer(render_prompt(tokenizer, row), return_tensors="pt", add_special_tokens=False)
        if inputs.input_ids.shape[1] > GENERATION_SETTINGS["max_input_tokens"]:
            raise ValueError("Clinical input exceeds the token budget")
        inputs = inputs.to(model.device)
        ids, mask = inputs.input_ids, inputs.attention_mask
        start = perf_counter()
        with torch.inference_mode():
            try:
                verified = _verified_prefix(model, ids, mask, proposal, eos)
            except torch.cuda.OutOfMemoryError:
                # Release the verification frame and its temporary tensors before retrying.
                pass
            else:
                if verified is None:
                    return self._ordinary(row)
                generated, matched = verified
                path = "verified"
                if generated[-1] not in eos:
                    # Resume with the model's own first divergent token, preserving
                    # the original total token cap and both checkpoint EOS IDs.
                    prefix = ids.new_tensor([generated])
                    output = model.generate(input_ids=torch.cat((ids, prefix), dim=1),
                                            attention_mask=torch.cat((mask, torch.ones_like(prefix)), dim=1),
                                            max_new_tokens=budget - len(generated), do_sample=False,
                                            pad_token_id=tokenizer.pad_token_id)
                    generated = output[0, ids.shape[1]:].tolist()
                    path = "resumed"
                engine.metadata.update(last_output_tokens=len(generated), last_generation_seconds=perf_counter() - start,
                                       last_verified_tokens=matched, last_decode_path=path,
                                       peak_torch_allocated_bytes=torch.cuda.max_memory_allocated(),
                                       peak_torch_reserved_bytes=torch.cuda.max_memory_reserved())
                return tokenizer.decode(generated, skip_special_tokens=True).strip()
        torch.cuda.empty_cache()
        return self._ordinary(row)
