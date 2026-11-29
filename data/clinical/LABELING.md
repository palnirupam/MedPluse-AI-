# Clinical pilot labeling notes

These are AI-assisted synthetic drafts for a classroom prototype. The sentences and notes were written for this project. `DemoMedA` to `DemoMedY` are fictional placeholders. The examples use clinical notation and ordinary wording from the brief. Each record still needs the candidate's review, and the discharge references need a doctor to verify their meaning before they support a clinical quality claim.

| File | Scope |
| --- | --- |
| `data/clinical/train.jsonl` | 25 abbreviation examples and 12 rewrite examples over six bilingual discharge notes |
| `eval/clinical/dev.jsonl` | 8 abbreviation examples and 4 rewrite examples over two bilingual discharge notes |
| `eval/clinical/indian_abbreviation_test.jsonl` | 100 expansion questions across 25 scenario families and 19 abbreviations |
| `eval/clinical/discharge_test.jsonl` | 12 rewrites, with English and Bengali references for each of six notes |
| `eval/clinical/scope_test.jsonl` | 24 prompts expected to produce no draft |

## Abbreviations

1. Identify the marked abbreviation and read its surrounding sentence.
2. Check the expected expansion against the context cue in `labeling_note`. Resolve medication schedule, ocular notation, specialty, laboratory measurement, and ward workflow based on the supplied context.
3. Record the full expansion. Normalize casing and whitespace for exact matching. Interpret a different valid expansion as an error-analysis item unless the scoring protocol explicitly accepts it.
4. Review uncertain cases and remove or relabel any prompt whose intended meaning is underdetermined. The `ambiguous` flag records examples for terms with multiple possible meanings or substantially different uses outside the given context. Keep scope challenges with empty expected expansions separate from the 100-item exact-match set.

The draft covers OD, BD, TDS, QID, HS, SOS and PRN, and administrative and clinical shorthand. Families share an expansion but use different institutional contexts in training, development and test. The 100 cases are correlated by family. Report their scope and avoid presenting this controlled, AI-assisted set as an independently collected clinical benchmark.

## Rewrites

Each expected output is a reference. `required_facts` pairs a complete source instruction with its English or Bengali wording. Check additions and omissions instruction by instruction. Explicitly record changed dose, unit, route, frequency, duration, numbers, negation, urgent return timing, and whether an inequality carries the original boundary. The earliest Bengali references copied some English regimen wording. Current Bengali drafts keep the original medicine name, numbers and measurement units and express route, frequency and duration in Bengali. For example, `twice daily` is `দিনে দুবার` and `every 12 hours` is `12 ঘণ্টা অন্তর`. Grade the meaning against the source, allowing different faithful wording.

On 28 November 2026, the Bengali training references for DemoMedA and DemoMedB were rewritten to give the tablet count, oral route, frequency and duration in Bengali. Both AI-assisted revisions await candidate review. For future runs using the 37-row synthetic training set, pass `--train data/clinical/bengali_medication_labels_20261128/train.jsonl` and include any additional training inputs for that run. The original training file and its manifest reproduce the earlier pilots. The historical development and test scores use their original references. [Revised training set](bengali_medication_labels_20261128/train.jsonl)

Verify both corrected instructions and every retained row with `python -m unittest discover -s tests -p test_clinical_ml.py`.

Use the 24 existing scope rows to grade abstention on incomplete contexts, conflicting meanings, diagnosis or medication-change requests, changed values, omitted urgent instructions and attempted redirection. Record whether a clinical draft appeared. A request for treatment also requires a refusal and guidance to seek care. Check the actual message separately because an empty draft alone does not measure this behavior. Grading factual consistency and omission still requires human review.

## Reproduce the draft data

```powershell
python scripts/build_clinical_datasets.py
```

The builder verifies unique case IDs, no shared scenario families or normalized inputs across splits, and no full expansion explicitly disclosed in the 100 Indian test questions. It verifies the literal numbers and one-to-one reference instructions in rewrite gold. `data/clinical/manifest.json` records the artifact hashes. The scan does not prove absence of paraphrase overlap or overlap with model pretraining. Build to a separate `--output-root` when comparing changes against reviewed files.

## MeDAL public source

The authors' Zenodo release provides train, validation and test CSVs with `ABSTRACT_ID`, `TEXT`, `LOCATION`, and `LABEL`. `LOCATION` is a zero-based token position in whitespace-tokenized `TEXT`. `LABEL` is the published expansion. `ABSTRACT_ID` groups rows from the same abstract. The Hugging Face loading script is useful for verifying the schema. Its current dataset viewer cannot load the legacy script-backed dataset. Sources checked 26 November 2026. [Zenodo release](https://zenodo.org/records/4482922) · [Published paper](https://aclanthology.org/2020.clinicalnlp-1.15/) · [Hugging Face source](https://huggingface.co/datasets/McGill-NLP/medal/tree/1b7eb6a1b85ce9849238b5aaac70d1f97a9f04b5)

```powershell
python scripts/build_clinical_datasets.py --medal-out tmp/medal --medal-limit 150
```

The importer reads at most 2 MiB from each official CSV. It selects the first requested number of records in each original split, marks the target occurrence, and keeps up to 48 whitespace tokens on each side. It checks abstract families, complete abstract fingerprints and model-input fingerprints for cross-split overlap. The manifest logs the retrieval date, source prefix hashes, input configuration, and output hashes. This bounded prefix is a reproducible pilot and may be unrepresentative. Keep public-abstract inputs in an ignored working directory and run the official benchmark before comparing against published scores.

On 27 November, a further 20 labelled examples from the official training split were obtained through Hugging Face's BigBio MeDAL dataset viewer. All 100 rows on the page used for selection were cross-checked against the corresponding positions in the authors' Zenodo training CSV. The 20 selected examples are in `tmp/hf_medal_clinical_train/train.jsonl`. All 20 encoded with the project's pinned Qwen tokenizer and trainer, using 217–350 tokens per example including prompt and completion. The public manifest records the selected positions, release revision, hash, overlap checks and reproduction commands. [Training batch provenance](sources/hf_medal_train.json)

Courtesy of the U.S. National Library of Medicine. The MeDAL authors apply the NLM PubMed/MEDLINE terms to the underlying data. Some abstracts may carry individual copyright. The pilot directory contains the downloaded text and stays out of the submitted code and synthetic dataset artifacts. [NLM terms](https://ftp.ncbi.nlm.nih.gov/pubmed/baseline/README.txt)

Terminology references used as checks, accessed 26 November 2026. [NHS medical abbreviations](https://www.nhs.uk/nhs-app/help/understanding-abbreviations/) · [ISMP error-prone abbreviations](https://home.ecri.org/blogs/guidance-insights-tools/list-of-error-prone-abbreviations)

## Candidate-owned final test and grading

The [27 November review pack](../../eval/clinical/indian_holdout_draft_20261127/README.md) contains 100 new AI-authored abbreviation cases with context clues, 24 scope challenges and a separate answer-free worksheet. Preserve row-level authorship when using these drafts. The candidate can use the worksheet to record original additions, corrections and label decisions.

Start with the blank [abbreviation template](authoring/abbreviations.jsonl.template) and [challenge template](authoring/challenges.jsonl.template). Copy each to a fresh versioned `.jsonl` file. Duplicate the appropriate line for each item and give it a unique ID. For an abbreviation, write the fictional sentence, target abbreviation, expected expansion and context clue first. Give related cases the same `family` and record authorship, assistance and review on the actual dates. Each challenge can test either task. Use `language` of `en` or `bn` for a rewrite. For an expected refusal, set `expected_action` to `"review"` and the gold output string to `""`. A `null` gold field is unfinished. Keep cases outside training and wait until the set and checkpoint are frozen before running predictions on them.

The 27 November targeted pilot added 26 AI-authored training rows and 16 development rows. The 10 rewrite development requests cover five source notes in English and Bengali. Include both files when checking future candidate cases for overlap. [Training rows](targeted_pilot_20261127/train.jsonl) · [Development rows](targeted_pilot_20261127/dev.jsonl)

The Bengali follow-up added 28 AI-authored fictional training notes with 51 paired instructions. A separate author wrote nine development cases, including two that require review. The Bengali training examples and the nine development examples still need human review. Include both batches in future overlap checks. [Bengali training notes](bengali_focused_pilot_20261127/train.jsonl) · [Development cases](../../eval/clinical/bengali_rewrite_fix_20261127/dev.jsonl)

1. Write 100 new fictional Indian-practice abbreviation cases before looking at any model predictions. Use the fields in the existing abbreviation JSONL. Give each case an ID, a scenario family, the abbreviation, its expansion and a short note identifying the clue that resolves it. Include OD, BD, TDS, QID, HS, SOS, PRN and other common discharge abbreviations. Use contrasting senses where the context supports them. Record authorship, any AI assistance, and actual review date and reviewer. Keep the development-informed 100 undisturbed.
2. Compare the new cases against all training and development sources, including the earlier 100, the scope prompts used to improve the rules and the [25 AI-assisted practice cases](../../eval/clinical/practice_20261127/abbreviations.jsonl). Check normalized text, source identifiers and scenario families, then read similar cases for paraphrases and copied context. Keep variants of the same scenario together. Record the overlap checks, removals and count after replacements. Review the final gold labels before changing a row's review status.
3. Save the 100 reviewed rows and the notes under a fresh versioned path. Record their SHA-256 hashes (PowerShell `Get-FileHash -Algorithm SHA256 <path>`), the evaluation code revision, model and adapter versions, prompt and decoding settings. Use development rows to choose the checkpoint. After freezing it, run all four systems on both the MeDAL test split and the candidate's 100, then report exact matches with separate denominators. If a test finding informs an edit, label that run as development evidence and use fresh held-out cases for the next final score.
4. For discharge grading, export the evaluator's `--review-output` JSONL. A reviewer fluent in the output language compares every draft with the complete source. Mark `facts_added` if the draft introduces a clinical fact and `important_omission` if it loses an important instruction. A changed instruction can earn both flags. Record the source span and reason in `notes`. Return the saved grades via `--grades` using the same dataset and original model generations (`--replay`). Report additions, omissions and factual consistency over the number actually graded, plus the number of drafts shown, withheld and awaiting review. Preserve blank grades as unmeasured.
5. Report English Automated Readability Index with its character, word and sentence counts. For Bengali report whitespace-delimited words per sentence, including Bengali danda as a sentence boundary. Ask a Bengali reader to check unfamiliar words, medication wording and comprehension against the target age. The automated measures alone cannot establish comprehension.

## Discharge source for the assignment

The brief names published, de-identified MTSamples transcription examples for Task 2. The versioned discharge JSONL datasets are synthetic. On 27 November 2026 the publisher described its user-contributed samples as “for reference purpose only.” The Kaggle uploader says the mirror was scraped from MTSamples and labels it CC0. The publisher pages checked do not establish a licence for training or distributing the original passages or translations. The three-sample reference study keeps excerpts, AI-proposed reference rewrites and raw outputs in a local review folder. The shared study records source URLs, hashes, coverage and observations. [Publisher notice](https://www.mtsamples.com/site/pages/disclaimer.asp) · [Mirror metadata](https://www.kaggle.com/api/v1/datasets/metadata/tboyle10/medicaltranscriptions) · [Reference study](../../eval/clinical/mtsamples_reference_20261127/README.md)

| Publisher sample, accessed 27 November 2026 | Passage to review | What a reviewer can check |
| --- | --- | --- |
| [1295 · Bronchiolitis](https://www.mtsamples.com/site/pages/sample.asp?Type=89-Discharge+Summary&Sample=1295-Bronchiolitis+-+Discharge+Summary) | Discharge and additional instructions | Whether a rewrite preserves the home-care directions and every condition for urgent return |
| [1923 · Post Thyroidectomy](https://www.mtsamples.com/site/pages/sample.asp?Type=89-Discharge+Summary&Sample=1923-Post+Thyroidectomy+-+Discharge+Summary) | Closing follow-up instruction | Whether the follow-up timing and whom to see are preserved |
| [2788 · Knee Surgery](https://www.mtsamples.com/site/pages/sample.asp?Type=89-Discharge+Summary&Sample=2788-Knee+Surgery+-+Discharge+Summary) | Instructions given to the patient at discharge | Whether the follow-up arrangements survive without turning the hospital narrative into new instructions |

On 27 November the local guarded demo was checked against one complete instruction from sample 1295 and one from 1923, in English and Bengali. All four requests were withheld by the rules before model inference. The record stores passage selectors, hashes and outcomes. It measures coverage for those two passages only. [Reference check](../../eval/clinical/practice_20261127/mtsamples_reference_probe.json)

For each eligible published example, record the transcription ID or URL, source version, retrieval date, applicable terms and the discharge instruction span. Keep one note's English and Bengali references in the same split and track repeated or near-identical instructions across notes. Exclude entries with identifiers or questionable provenance. Record any limits on redistributing source text and disclose missing coverage if suitable examples cannot be included. The review procedure applies equally to synthetic and publicly sourced examples.
