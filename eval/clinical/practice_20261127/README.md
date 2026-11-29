# Abbreviation practice, 27 November 2026

Codex authored 25 fictional sentences, their suggested expansions and the context clues in [abbreviations.jsonl](abbreviations.jsonl). The candidate can review and correct them. Keep this development batch separate from the candidate's own final 100. The fictional settings provide practice with Indian prescribing notation and general clinical shorthand. They do not establish how frequently the terms occur in India.

The 25 rows cover 15 abbreviations, including OD, BD, TDS, QID, HS, SOS and PRN. Contrasting contexts distinguish OD on a pharmacy organiser from OD on a vision chart, HS in a sleep diary from HS in a concentration table, and PT as a laboratory test from PT as the person signing a gait assessment. The original context and labeling rationale are recorded on every row. A different spelling or synonym can be clinically equivalent even when the exact-match metric counts it as a miss.

The batch passed the project's clinical split checks. Its IDs, scenario-family identifiers and normalised input sentences were compared with 738 rows in ten existing files. These included the clinical training and development sets, the Indian abbreviation, discharge, scope and care-referral sets, the archived clinical smoke Indian set and three local 150-row MeDAL splits. No matches were found for those fields or for a contiguous five-word sequence across batches. Each prompt contains its target once and none spells out its full answer. Several meanings and scenario types intentionally recur.

## Practice result

The unmodified rules baseline matched 13 of 25 suggested expansions, sent 11 for review and returned one mismatching expansion. It read the PT who signed a staff-role box as “physical therapy.” The suggested label is “physiotherapist.” The questions and labels were constructed with knowledge of the project, and candidate review is pending. [Saved rule results](rules.json)

The offline RTX 3050 run used the same 25 rows with the untuned Qwen3-1.7B and the previously trained QLoRA pilot. Both models emitted a raw draft on all 25 rows. The untuned model matched 0/25 suggested expansions and the pilot matched 12/25. The pilot expanded TDS to “twice daily” on both TDS cases, changing the frequency. It also returned “four times a day” for the two QID cases labelled “four times daily.” Strict exact matching counts both QID paraphrases as misses. The 7B baseline has not been run on this batch. [Base generations](base.json) · [Pilot generations](adapter.json)

The guarded demo displayed 7/25 expansions, all seven matching the suggested labels. The rules withheld 11 before inference, and verification withheld another seven after the model ran. Coverage on the two published MTSamples instructions was 0/4 across their English and Bengali requests. Those four requests ended before inference. The earlier bilingual pilot also has a source-by-source review of its three emitted discharge drafts, with observations recorded as AI-assisted. [Guarded abbreviations](guarded.json) · [MTSamples reference check](mtsamples_reference_probe.json) · [Pilot rewrite observations](pilot_rewrite_observations.md)

To repeat the practice runs from the project root, use `--system rules`, `--system base`, or `--system adapter --adapter models/clinical_kaggle_pilot` with the same dataset.

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/evaluate_clinical.py --dataset eval/clinical/practice_20261127/abbreviations.jsonl --system rules
```

## Terminology sources

The practice sentences use the project's documented dosing conventions. The original clinical brief supplies the seven Indian dosing abbreviations. Two public glossaries were consulted on 27 November 2026 for individual meanings. The links below document terminology checks and the applicable source terms. The sentences were written for this batch.

- NHS, *Abbreviations you may find in your health records*, covers the staff-role sense of PT and terms including BP, ECG, FBC, INR and PTT. Information from the NHS website is licensed under the Open Government Licence v3.0. [NHS glossary](https://www.nhs.uk/nhs-app/nhs-app-help-and-support/health-records-in-the-nhs-app/abbreviations-commonly-found-in-medical-records/) · [NHS terms](https://www.nhs.uk/our-policies/terms-and-conditions/)
- U.S. National Library of Medicine, MedlinePlus, *Appendix B: Some Common Abbreviations*, covers examples including PRN, QID, BP, IV, PT as a coagulation test, PTT and RA as rheumatoid arthritis. MedlinePlus distinguishes government and third-party content in its reuse guidance. [MedlinePlus glossary](https://medlineplus.gov/appendixb.html) · [Terms for using content](https://medlineplus.gov/about/using/usingcontent/)
