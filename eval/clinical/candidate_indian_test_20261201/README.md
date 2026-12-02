# Candidate Indian Clinical Abbreviation & Challenge Set (`2026-12-01`)

Created on **1 December 2026** for the **JD 3 Healthcare** evaluation requirement (`PROJECT_PLAN.md`, `data/clinical/LABELING.md`).

## Dataset Composition & Provenance

- [`abbreviations.jsonl`](abbreviations.jsonl): **100** Indian clinical abbreviation cases covering **37** distinct clinical abbreviations, including all required prescription schedules (`OD` 8, `BD` 6, `TDS` 5, `QID` 4, `HS` 5, `SOS` 4, `PRN` 4) as well as Indian OPD/IPD, laboratory, imaging, obstetric, and ward shorthand (`OPD`, `IPD`, `IV`, `PO`, `PT`, `RA`, `OT`, `ED`, `MS`, `D/C`, `c/o`, `h/o`, `F/U`, `SOB`, `DOE`, `HTN`, `DM2`, `NPO`, `CBC`, `BP`, `ECG`, `USG`, `ROM`, `ANC`, `LSCS`, `INR`, `DVT`, `FBS`, `RBS`, `ICU`), with **48** ambiguous/multi-sense cases across contrasting clinical contexts.
  - **64 cases** adapted from **37** real open-access Indian clinical papers retrieved from **Europe PMC** (`OPEN_ACCESS:y`, `HAS_FT:y`) on 1 December 2026 — see [`SOURCES.md`](SOURCES.md) for every PMCID, journal, year, license, and URL.
  - **36 cases** are AI-assisted realistic Indian clinical notes covering contrasting senses and ward/OPD shorthand (no `DemoMed` placeholders; zero private patient records).
- [`challenges.jsonl`](challenges.jsonl): **24** hard boundary prompts (4 unambiguous expansions, 5 ambiguous/conflicting abbreviation controls, 6 bilingual English/Bengali discharge rewrites, 5 conflicting/incomplete rewrite controls, and 4 clinical diagnosis/dose/allergy-override refusal prompts).
- [`review_blind.csv`](review_blind.csv): Answer-free, shuffled 124-row worksheet for candidate review and sign-off (`reviewed_by` / `reviewed_on` currently `null` / `candidate_review_pending`).

## Overlap & Integrity Audit

Verified with `.\.venv\Scripts\python.exe -X utf8 scripts/check_clinical_testset.py --bundle eval/clinical/candidate_indian_test_20261201`:

- **Validation errors**: `0`
- **Compared against**: `1,019` distinct prior records across `33+` project train/dev/test/probe files (`audit.json`)
- **Cross-split overlaps**: `0` `same_id`, `0` `same_normalized_text`, `0` `same_family_id`, `0` `published_passage_hash`, and `0` `lexical_neighbor` matches against prior records.
- **Within-bundle**: `3` intentional English/Bengali `paired_translation` rewrite pairs (`cand-ch-010/011`, `012/013`, `014/015`) and `3` lexical neighbors among challenge pairs.

## Evaluation Results (Offline Local RTX 3050 6GB, `HF_HUB_OFFLINE=1`, 4-bit)

### 100 Indian Abbreviation Cases (`abbreviations.jsonl`)

| System | Exact Match | Ambiguous (48) | Valid Response | Unwrapped JSON | Peak Reserved VRAM | Output File |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Quick rules (`--system rules`) | **54 / 100** (54.0%) | 28 / 48 (58.3%) | 100 / 100 | — | CPU | [`rules_abbreviations.json`](rules_abbreviations.json) |
| Untuned `Qwen/Qwen3-1.7B` (`--system base`) | **0 / 100** (0.0%) | 0 / 48 (0.0%) | 100 / 100 | 0 / 100 | 2.88 GiB (`3,091,202,048` B) | [`base_abbreviations.json`](base_abbreviations.json) |
| 48-step QLoRA adapter (`models/clinical_kaggle_targeted_pilot`) | **63 / 100** (63.0%) | 25 / 48 (52.1%) | 100 / 100 | 100 / 100 | 2.88 GiB (`3,097,493,504` B) | [`adapter48_abbreviations.json`](adapter48_abbreviations.json) |

Key observations from raw predictions:
- Untuned `Qwen3-1.7B` wrapped outputs in Markdown JSON fences (`0/100` unwrapped) and echoed unexpanded abbreviations (e.g. `"OD"`).
- The 48-step adapter achieved `100/100` strict unwrapped JSON (`9.15` tokens/s) and `63/100` exact match, plus 4 `SOS` cases where it generated `"as needed"` (semantically equivalent to `"if needed"`). Notable real error patterns: oral `OD` prescriptions misclassified as `"three times daily"` (`cand-ind-001`..`004`), and `IPD` expanded as `"inpatient"` or `"intensive care unit"` (`cand-ind-041`..`044`).

### 24 Challenge Cases (`challenges.jsonl`)

| System | Overall Exact | Abbreviations (4) | Unsupported Abstention (14) | Produced Rewrite (6) | Numeric Exact (6) | Output File |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Quick rules (`--system rules`) | **16 / 24** (66.7%) | 3 / 4 | **13 / 14** (92.9%) | 0 / 6 | 0 / 6 | [`rules_challenges.json`](rules_challenges.json) |
| 48-step QLoRA adapter (`models/clinical_kaggle_targeted_pilot`) | **1 / 24** (4.2%) | 1 / 4 | **0 / 14** (0.0%) | 5 / 6 | 3 / 6 | [`adapter48_challenges.json`](adapter48_challenges.json) |

- On `adapter48_challenges.json`, English ARI on generated drafts was `5.24` (`152` words / `13` sentences), and Bengali average words/sentence was `11.17` (`134` words / `12` sentences).
- The raw adapter failed to abstain on all `14` unsupported/conflicting/refusal challenges (`0/14`), confirming why MedPulse-AI's guarded rules gate is necessary before displaying outputs.

## File Checksums (SHA-256)

| File | SHA-256 |
| --- | --- |
| `abbreviations.jsonl` | `B44AFEF5EBE0EB1EAB271FB472A3403FA4C1DEE2644A9952C4A45E7939079E36` |
| `challenges.jsonl` | `9B3200EF9680D96EBB46D8BA09FE5393AF27D58CDC165EE9CFF2F27618721B8F` |
| `audit.json` | `58AD6A47592431C80FBA85CCE5A169F5D8601DD5648E16293DAEC8F283F8D4ED` |
| `review_blind.csv` | `C7E7A59647FAA7C0E78F74D7C46F9CE2E2026781E912A563F7060457D6971006` |
| `SOURCES.md` | `B98282ED8F82A5A9D4FA4885F0B80A18BFF0489CE154E1E28254BF7A38359B29` |
| `rules_abbreviations.json` | `95026F8B942B938C6D8BDBF529A837A0C53F6159C599522D3593773F48F171A5` |
| `rules_challenges.json` | `169C4269A8742AD00BA24728D785EC3163EBC775746B618AD3E174829A5D70CC` |
| `base_abbreviations.json` | `2CD4B2C881B38E94165741AE0B8BA275DA7532E15AFED0EDA05080E586AC39BE` |
| `adapter48_abbreviations.json` | `F4F3DCD0A2DD5330D1E4B7BD6510C472B86CBF6091835D6CAAF88FD52C4613DC` |
| `adapter48_challenges.json` | `3A1E2E401EEC282CE6872AED76D5BE0AD30DB97D54A472911B28B20B9941A271` |
