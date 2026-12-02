# Discharge separator follow-up · 2 December 2026

This iteration adds conservative semicolon separation to the shared `clinical._discharge_instructions` parser. Multiple explicitly supported instructions can now be parsed from one semicolon-separated note. The existing whole-note checks still withhold conflicting medicine instructions, unsupported tails and conditions whose scope cannot be safely preserved. No model weights or default checkpoint changed.

## Regression evidence

Two bilingual regression tests cover explicit multiple-medicine instructions and adversarial conflicts, unknown tails and conditional scope. The positive regression first failed for both English and Bengali, then passed after the parser change. See [tests](../../../tests/test_discharge_coverage.py), [shared parser](../../../clinical.py) and [verification record](verification.json) for the exact checks and their results. Software test results establish only the examined parsing behavior.

## Frozen public-panel replay

The existing replay runner used the unchanged public panel and saved model generations. This was development replay, with no new model inference and no independent clinical grading. The replay output remains local at `tmp/discharge_semicolon_replay_20261202.json`; published source passages are not copied into this evidence folder.

| Guarded result | Quick rules | 48-step adapter | 108-step adapter |
| --- | ---: | ---: | ---: |
| Discharge requests producing a draft | 2/20 | 1/20 | 1/20 |
| Review controls withheld | 10/10 | 10/10 | 10/10 |
| Advice requests with explicit care referral | 8/8 | 8/8 | 8/8 |

These counts are unchanged by the separator fix. The displayed adapter discharge drafts use Bengali source templates. Supporting evidence: [earlier follow-up](../followup_20261201/README.md), [public-panel protocol](../real_clinical_20261201/README.md) and [replay runner](../gap_closure_20261201/replay.py). Complex discharge coverage and raw-model fidelity remain open limitations.

## Model and review status

The 48-step default already has CPU throughput and paired 4-bit/8-bit measurements in the [30 November audit](../recommendation_audit_20261130/README.md). Its current adapter SHA-256 matches those records: `7f82fa25b364c1f6f00276f805a3b6c3917225d18b834f11533070d4f46601cf`. The [CPU record](../recommendation_audit_20261130/targeted_cpu.json) measures one prompt at approximately 0.695 output tokens/s; the [4-bit](../recommendation_audit_20261130/dev_4bit.json) and [8-bit](../recommendation_audit_20261130/dev_8bit.json) runs record 2.91 and 3.22 GiB peak Torch-reserved GPU memory. These are existing measurements, not fresh benchmarks. The [development selection evidence](../continuation_20261201/README.md#adapter-selection) remains the basis for retaining the 48-step default.

The fresh public-panel 7B comparison remains missing because its weights are not cached locally. The [earlier preparation record](../followup_20261201/larger_preparation.json) documents the unsuccessful download attempt; no new download or 7B inference was attempted in this iteration.

[Signed candidate review files](../candidate_review_20261202/README.md) already exist and were not changed here. On 2 December 2026 the project owner reported that independent doctor review was unavailable. No clinician validation is claimed; candidate sign-off, software tests and AI-assisted observations do not replace it. Existing frozen datasets, historical scores and earlier evidence files remain unchanged.
