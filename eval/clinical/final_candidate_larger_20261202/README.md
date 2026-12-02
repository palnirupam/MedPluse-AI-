# Fresh 7B candidate comparison · 2 December 2026

All **124 frozen candidate requests** completed in one fresh offline pass: the 100 Indian abbreviation cases followed by all 24 challenges, in their original order. The model was `Qwen/Qwen2.5-7B-Instruct` at revision `a09a35458c702b33eeacc393d103063234e8bc28`, using NF4 4-bit weights, batch size one, two CPU threads and the existing greedy protocol: 1,536 maximum input tokens, 512 maximum new tokens, no sampling, and no input truncation. No adapter or default weights were changed. The [completion receipt](completion_runtime.json) records the completed run and cleanup.

Final scoring is pending the production source freeze. The later comparison will use a fresh Python process and will not perform additional inference.

## Frozen inputs and prior comparison coverage

| Input | Requests | SHA-256 |
| --- | ---: | --- |
| `candidate_indian_test_20261201/abbreviations.jsonl` | 100 | `b44afef5ebe0eb1eab271fb472a3403fa4c1dee2644a9952c4a45e7939079e36` |
| `candidate_indian_test_20261201/challenges.jsonl` | 24 | `9b3200ef9680d96ebb46d8ba09fe5393af27d58cdc165ee9cff2f27618721b8f` |

The comparison uses existing saved raw base-model generations for the 100 abbreviation cases and existing raw default 48-step adapter generations for all 124 cases. A historical raw base result for the 24 challenges is unavailable. Those runs are historical comparisons, not fresh inference or a new timing comparison.

The original frozen dataset and blind worksheet remain unchanged. The separate signed candidate review has 124 candidate, 22 Bengali-label and three reference-review records; its hashes are preserved in the scoring manifest. Candidate sign-off does not constitute independent clinician review.

## Runtime and reproducibility

The inference runner phase took **1,475.21 seconds**, including model loading, weight hashing, generation, checkpoint writes and cleanup. Pure generation time was not recorded separately. The model footprint at load was **5,443,300,608 bytes**; this is not peak memory. The reused batch helper does not record end-of-run Torch peak memory. All four weight hashes equal the earlier completed pinned 7B public-panel run. The post-process cleanup observation recorded 323 MiB device-wide use and 5,679 MiB free; it is a single device sample, not a process-only or peak measurement.

From the repository root, with the project environment and pinned weights already cached, a clean run uses:

```powershell
.\.venv\Scripts\python.exe -u -X utf8 eval/clinical/final_candidate_larger_20261202/run.py --phase generate
.\.venv\Scripts\python.exe -X utf8 eval/clinical/final_candidate_larger_20261202/run.py --phase score
```

The private output directory is `tmp/final_candidate_larger_20261202/`. Preserve an existing completed run before starting a new run in a clean output directory. The generation helper resumes only a checkpoint whose model, source hashes, frozen input hashes, settings and completed ID prefix match; mismatches fail closed. This completed run was not resumed or restarted. The preserved original driver is `tmp/final_candidate_larger_20261202/generation_runner_original.py`; its hash is recorded separately from the updated scoring driver. The driver changes after inference began were import lint corrections and report wording, with no generation-protocol change.

## Interpretation and redistribution limits

Raw model output, current guarded replay and Quick rules are separate measurements. Guarded replay supplies each saved raw generation to the current application gate; it is not a new model run. Raw scoring accepts one enclosing Markdown JSON fence while reporting strict unwrapped JSON separately. The application gate uses its current strict parser and may withhold the candidate or display a labeled source-template result.

Exact expansion labels, numeric-token equality, required-fact strings, JSON validity and readability are mechanical measures. They do not establish clinical fidelity, correct additions or omissions, comprehension, or patient readiness. No independent clinician addition, omission or comprehension grades were created. Readability groups refer to the requested language, without independent output-language validation.

The original bundle identifies 64 abbreviation cases as adaptations from published papers. Source passages and generated clinical drafts therefore remain local under `tmp/`; the distributable evidence contains only IDs, statuses, methods, checks, aggregates and hashes. No model cache, weight files or raw clinical passages are included here.
