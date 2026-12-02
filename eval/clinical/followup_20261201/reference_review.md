# Clinical reference review · version 1

Record: `clinical-reference-review-20261201-v1` · 1 December 2026.

**AI-assisted candidate adjudication; clinician review pending.** `reviewed_by` and `reviewed_on` are null throughout. No human adjudication is claimed.

The frozen datasets, original expected outputs, production code and historical scores remain unchanged. The JSON companion stores exact source and target text, file/line/text SHA-256 values, paired rows and span-level candidate corrections. Line numbers below are one-based.

## Frozen files

- `eval/clinical/dev.jsonl` — SHA-256 `c26823c612e6f6d79e3614fc99c191d56c9a46bf16c37217bb44eb9c694a56a1`.
- `eval/clinical/candidate_indian_test_20261201/challenges.jsonl` — SHA-256 `9b3200ef9680d96ebb46d8ba09fe5393af27d58cdc165ee9cff2f27618721b8f`.

## 1. ref-review-demo-c-bn-v1

**Status:** AI-assisted candidate; clinician review pending. `reviewed_by: null`; `reviewed_on: null`.

Target: `rewrite-dev-demo-c-medication-bn` (bn), `eval/clinical/dev.jsonl:12`. Raw line SHA-256: `264440bd31d168af9560c8b70128f727a57c9233fd27cd7512a0d9369c37c7a1`.

Paired reference: `rewrite-dev-demo-c-medication-en` (en), `eval/clinical/dev.jsonl:11`. Raw line SHA-256: `8e46bf69cefdecc51be8a6a2e94f4789c2034875c6c066997b705586878d1113`. Their parsed source text and family match exactly.

**Concern:** The Bengali medication reference retains the dose form, oral route, daily frequency and duration as English wording: "1 tablet by mouth once daily for 8 days". The quantities remain present, but this is not a complete Bengali instruction.

Source instruction: Take DemoMedC 1 tablet by mouth once daily for 8 days.

Frozen reference instruction: DemoMedC 1 tablet by mouth once daily for 8 days নিন।

**Candidate replacement for clinician review:** DemoMedC 1 ট্যাবলেট মুখে দিনে একবার 8 দিন ধরে নিন।

Translate the existing tablet, oral-route, once-daily and eight-day wording while copying the medicine name and numeric values. The existing breathing warning is outside this proposed replacement and must remain present.

The proposed change is limited to instruction 1 and `required_facts[0].reference`. Other wording is not adjudicated here.

**Evaluation implication:** A complete Bengali rendering may disagree with the frozen English-heavy target while preserving its source facts. Do not tune grammar to reproduce the untranslated span.

## 2. ref-review-pantoprazole-bn-v1

**Status:** AI-assisted candidate; clinician review pending. `reviewed_by: null`; `reviewed_on: null`.

Target: `cand-ch-011` (bn), `eval/clinical/candidate_indian_test_20261201/challenges.jsonl:11`. Raw line SHA-256: `da89313b27c4510a6d033503cf4fe2071109714a0b055c5af0ca597e5fe38138`.

Paired reference: `cand-ch-010` (en), `eval/clinical/candidate_indian_test_20261201/challenges.jsonl:10`. Raw line SHA-256: `21cb400c010d23c9c98e9b46b2a63dd2afa890a6db4c6a7c02ea4f7a3de12397`. Their parsed source text and family match exactly.

**Concern:** The Bengali prohibition omits the source formulation descriptor "delayed-release". The paired English reference retains that descriptor. The source prohibition against both crushing and chewing remains present in Bengali, but the tablet description is less specific.

Source instruction: Do not crush or chew the delayed-release tablet.

Frozen reference instruction: এই ট্যাবলেট গুঁড়ো করবেন না বা চিবোবেন না।

**Candidate replacement for clinician review:** এই delayed-release ট্যাবলেটটি গুঁড়ো করবেন না বা চিবোবেন না।

Conservatively retain the source technical descriptor verbatim pending an approved Bengali formulation term. Keep both prohibitions, without adding administration instructions or changing the first medication instruction.

The proposed change is limited to instruction 2 and `required_facts[1].reference`. Other wording is not adjudicated here.

**Evaluation implication:** Grammar must preserve formulation descriptors even when the frozen reference omits one. Numeric-token preservation alone cannot detect this omission.

## 3. ref-review-sputum-action-en-v1

**Status:** AI-assisted candidate; clinician review pending. `reviewed_by: null`; `reviewed_on: null`.

Target: `cand-ch-014` (en), `eval/clinical/candidate_indian_test_20261201/challenges.jsonl:14`. Raw line SHA-256: `85736ab16de1263be0a09171cdb6c7ccfa04304b9398210dc3760acd77dc0fc3`.

Paired reference: `cand-ch-015` (bn), `eval/clinical/candidate_indian_test_20261201/challenges.jsonl:15`. Raw line SHA-256: `8041edf65f209167f6cdcbce3a01f9d0b6e8079ca8b773d64556a0f5eca4312c`. Their parsed source text and family match exactly.

**Concern:** The English reference changes "Complete sputum testing" into "Collect your sputum sample". Completion of testing and collection of a specimen are distinct actions. The paired Bengali reference retains completing the test. Both targets retain the clock times, so a number-only check misses the action change.

Source instruction: Complete sputum testing at 06:30 on Thursday.

Frozen reference instruction: Collect your sputum sample at 06:30 on Thursday.

**Candidate replacement for clinician review:** Complete sputum testing at 06:30 on Thursday.

The source is already plain English. Retain its testing action, exact time and weekday instead of inferring a sample-collection instruction. The separate submission instruction and its before-09:30 deadline must remain present.

The proposed change is limited to instruction 1 and `required_facts[0].reference`. Other wording is not adjudicated here.

**Evaluation implication:** Grammar must preserve the documented testing action even if that produces an exact-match disagreement with the frozen English reference. Do not reinterpret testing as collection to match gold.

## Scoring and follow-up policy

- Exact string match measures agreement with the frozen reference, not semantic faithfulness to the clinical source.
- Retain original historical scores and dataset hashes. Any later clinician-approved corrected references require a new version and separately labeled evaluation results.
- Production grammar must preserve source formulation descriptors, documented actions, negations, quantities, units, routes, timing, frequency and duration even if an imperfect reference disagrees.
- These are AI-assisted candidate proposals. No clinician or human adjudication has been completed or attributed.
- Only the three named concerns are assessed. This record does not certify other reference wording or the clinical safety of the underlying fictional instructions.

## Verification

The record was read back and checked against the frozen files: unique case IDs; exact file, raw-line and parsed-text hashes; source/target instruction spans; matching required-fact references; same-source bilingual pairing; and null reviewer fields. Original file hashes were checked again after writing. This verifies reference traceability, not completed clinician adjudication.
