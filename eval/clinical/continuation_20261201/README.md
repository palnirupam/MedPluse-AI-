# MedPulse clinical adapter continuation · 1 December 2026

The continuation starts from the verified 48-step Qwen3-1.7B adapter and uses 60 additional assistant-only QLoRA updates with a fresh optimizer on the local RTX 3050 Laptop GPU. It uses 15 distinct published MeDAL training records and 45 distinct fictional records, balanced across MeDAL abbreviations, clinical abbreviations, Bengali rewrites and English rewrites. The synthetic labels await candidate review. We separately verified the four-step smoke checkpoint, then trained and reloaded the 60-step checkpoint. The production-format loader verifies each adapter file against its training manifest.

The development panel includes 44 previously recorded, separate cases. The normalized input audit found no shared text with the new training rows. The split validator also checked the official MeDAL splits and the project's abbreviation, discharge and scope test files. The tables report raw responses and results after replaying the application's source checks. Numeric and reference-string matches are mechanical checks. A complete JSON response can still omit instructions, change timings or use the wrong language. Candidate-authored cases and independent discharge grades remain pending. [Synthetic training rows](../../../data/clinical/continuation_20261201/train.jsonl) · [Labeling rules](../../../data/clinical/LABELING.md)

## Adapter selection

| On the same local development panel | Earlier demo, 36 steps | Selected adapter, 48 steps | Continuation, 108 cumulative steps |
| --- | ---: | ---: | ---: |
| Answerable abbreviations shown correctly after source checks | 9/18 | 13/18 | 12/18 |
| Unsupported inputs withheld after source checks | 8/8 | 8/8 | 8/8 |
| Raw explicit requests for review on those controls | 0/8 | 0/8 | 0/8 |
| Complete JSON on answerable Bengali rewrites | 2/11 | 6/11 | 6/11 |
| English raw drafts with all numeric tokens in order | 7/7 | 6/7 | 7/7 |

The 48-step adapter is the default in the browser. The 108-step adapter is available through the explicit browser switch below. The guarded paths produced identical rewrite results on the development panel. The continuation still wrote some Bengali requests in English, and changed morning to noon in the fever case. The browser's source checks withheld the unsupported requests for all three adapters. [Per-case development results](dev_comparison.json)

Both adapters passed three offline checks through the actual Gradio callbacks. They expanded the clotting abbreviation, withheld a conflicting medication schedule, and showed a Bengali source-derived draft with the original numbers. [Rendered results and loaded checkpoint hashes](workspace_smoke.json)

## Fixed test panels

| Frozen fictional stress panel, both adapters run locally | Selected adapter, 48 steps | Continuation, 108 cumulative steps |
| --- | ---: | ---: |
| Raw canonical exact matches | 30/100 | 35/100 |
| Raw matches including aliases | 33/100 | 37/100 |
| Unsupported raw drafts on ambiguous controls | 24/24 | 24/24 |
| Correct answers shown after source checks | 5/100 | 5/100 |
| Ambiguous controls withheld after source checks | 24/24 | 24/24 |

The continuation matched **29/150** on the same first 150 official MeDAL test records used in the historical Kaggle comparison. The earlier 48-step adapter scored 22/150, untuned Qwen2.5-7B-Instruct 20/150, and untuned Qwen3-1.7B and rules each 0/150. The data hashes match. The continuation ran locally on an RTX 3050, and the historical model scores were recorded on Kaggle. These figures describe the bounded prefix. [Fictional stress results](hard_comparison.json) · [MeDAL results and runtime](medal_summary.json) · [Historical protocol](../medal_comparison_20261127/README.md)

## Resource measurements

The continuation used 2.91 GiB peak Torch-reserved GPU memory during its two reload probes at 4-bit. One separate CPU probe measured 0.55 generated tokens/s on an Intel Core i5-13420H, using two threads and NF4 weights. [CPU profile](cpu.json)

## Reproduce locally

Use the cached pinned Qwen3-1.7B base model, the repo's ML dependencies, and the saved 48-step adapter. The MeDAL excerpts stay local under the source terms. The training metadata records the SHA-256 of each input and adapter file.

```powershell
$python = '.\.venv\Scripts\python.exe'
$env:HF_HUB_OFFLINE = '1'
$env:OMP_NUM_THREADS = '2'
$env:MKL_NUM_THREADS = '2'
$env:HF_ENABLE_PARALLEL_LOADING = 'false'

& $python -B -X utf8 scripts/build_clinical_datasets.py --medal-out tmp/medal --medal-limit 150
& $python -B -X utf8 scripts/train_clinical.py --pilot-from models/clinical_kaggle_targeted_pilot --steps 60 `
  --train data/clinical/continuation_20261201/train.jsonl tmp/medal/train.jsonl `
  --dev eval/clinical/dev.jsonl tmp/medal/dev.jsonl `
  --test eval/clinical/indian_abbreviation_test.jsonl eval/clinical/discharge_test.jsonl eval/clinical/scope_test.jsonl `
    eval/clinical/indian_holdout_draft_20261127/abbreviations.jsonl eval/clinical/indian_holdout_draft_20261127/challenges.jsonl tmp/medal/test.jsonl `
  --output models/clinical_continuation_reproduction

& $python -B -X utf8 eval/clinical/continuation_20261201/run.py --panel dev --adapter `
  models/clinical_continuation_20261201 models/clinical_kaggle_targeted_pilot models/clinical_kaggle_pilot `
  --output tmp/continuation_dev_recheck
& $python -B -X utf8 eval/clinical/continuation_20261201/run.py --panel hard --adapter `
  models/clinical_continuation_20261201 models/clinical_kaggle_targeted_pilot --output tmp/continuation_hard_recheck
& $python -B -X utf8 eval/clinical/continuation_20261201/run.py --panel medal --adapter `
  models/clinical_continuation_20261201 --output tmp/continuation_medal_recheck

& $python -B -X utf8 demo.py --clinical-adapter models/clinical_continuation_20261201
```
