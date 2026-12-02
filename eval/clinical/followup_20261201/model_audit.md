# Model quality follow-up

1 December 2026. The follow-up separates software coverage, raw translation quality and missing external benchmark evidence. No change to the default checkpoint is justified by these findings alone.

## Encoding and runtime inspection

Training and inference use the same `clinical_ml.render_prompt`, with thinking disabled and no extra special tokens. Training masks the prompt and supervises the JSON completion plus EOS. Batched evaluation uses left padding and attention masks. Inspection found no encoding mismatch that explains the Bengali errors.

The 60-update continuation used ten positive Bengali references and five Bengali review controls, each once in its fifteen Bengali updates. Raw failures include repeated phrases to the output limit, English responses to Bengali requests, changed timings and omitted instructions. These are generation/fidelity failures, not just malformed JSON. This limited training exposure does not prove which hyperparameter causes them.

The previous Bengali prompt with examples, Qwen sentence-splitting experiment and Bengali-heavy pilots already failed material fidelity checks. They have not been repeated as a claimed new fix. The default remains the 48-step adapter with the existing source checks. Source-template output is separately labeled.

## Distinct translator diagnostic

The cached QuickMT whole-note translator is being measured separately on the ten complex published Bengali discharge requests. Earlier work measured raw QuickMT on simpler fictional notes and the guarded app on these complex notes; those are different questions. The protocol is frozen before translation. Raw outputs must not bypass the production guard, and translation fluency or numeric equality alone does not establish fidelity. Any source comparison by the assistant is explicitly AI-assisted and awaits a bilingual clinician.

See `quickmt_protocol.json` and `quickmt_complex.json` for the frozen selection, actual outcomes and limitations when the diagnostic completes.

## Fresh larger-model comparison

The exact pinned `Qwen/Qwen2.5-7B-Instruct` revision was requested anonymously through the installed Hugging Face client. The host rejected the socket connection with Windows error 10013 before any weights downloaded. No fresh 7B inference or score is claimed. The preparation record locks the 57/100/24 input hashes, cache target and model revision; historical shard hashes are explicitly unverified against current weights.

Once network access and weights are available, use the existing resumable published-panel runner, with the workspace-local cache configured before importing the model runtime:

```powershell
$env:HF_HUB_CACHE = 'D:/MedPulse-AI/tmp/hf_larger_cache'
.\.venv\Scripts\python.exe -B -X utf8 eval/clinical/real_clinical_20261201/run.py --panel tmp/real_clinical_20261201/panel.jsonl --output eval/clinical/followup_20261201/larger_public --systems larger --batch-size 5
```

Adjust the workspace/cache path on another machine. Do not run a 7B job concurrently with the demo or another GPU model on the 6 GB device. The earlier official MeDAL-prefix comparison remains historical evidence, not a substitute score on these newer panels.

## Human requirements

Candidate authorship/sign-off, clinician adjudication of reference wording, whole-draft factual/omission grades and comprehension assessment remain pending. They cannot be completed by labeling AI judgments as human review. Frozen original references and historical scores are retained; proposed reference corrections have their own versioned record.
