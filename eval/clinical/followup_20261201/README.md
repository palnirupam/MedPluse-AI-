# Clinical coverage and model quality follow-up

1 December 2026. This phase extends bounded discharge syntax and checks the remaining model and evaluation limitations. It preserves the [earlier gap-closure record](../gap_closure_20261201/README.md) and all original datasets. It does not establish independent clinical validation.

## Implemented coverage

Six reusable instruction forms now cover explicit oral medicine meal timing, no-crush/no-chew release formulations, cast care, localized emergency warnings, test completion times and specimen deadlines. Bengali preserves the release descriptor and test completion is not changed into specimen collection. Same-drug meal timing conflicts, zero quantities/intervals, mixed regimens, unknown conditions and unsupported tails still withhold the whole note.

| Development measure | Before this phase | After |
| --- | ---: | ---: |
| Candidate rewrite requests producing Quick rules drafts | 0/6 | 6/6 |
| Candidate rewrite requests producing guarded Local AI drafts | 0/6 | 3/6 |
| Candidate review controls withheld by rules and guarded replay | 14/14 | 14/14 |
| Published discharge requests producing Quick rules drafts | 2/20 | 2/20 |
| Published discharge requests producing guarded drafts | 1/20 | 1/20 |
| Published shorthand exact, rules / guarded replay | 8/11 / 5/11 | 8/11 / 5/11 |

The six candidate rewrite requests are three paired English/Bengali notes. All three visible Local AI Bengali drafts use source templates; the three English candidates remain withheld by the AI path. Quick rules exposes both languages. These are development coverage counts, not six clinician-approved rewrites or an improvement in raw model accuracy.

The unchanged candidate abbreviation panel scores 54/100 rules and 37/100 guarded replay; the historical raw adapter score remains 63/100. The published panel still has eighteen unsupported complex discharge requests. No default-model or weight change was made.

## Fresh verification

- All **201 unittest tests passed**, including novel positive and adversarial regressions for the new forms. Scoped Ruff and dependency checks passed.
- All **24 candidate challenges** were exercised through fresh actual Gradio callbacks with the 4-bit default adapter, offline on the RTX 3050. Visible results agree with replay: six Quick rules rewrites, three Local AI Bengali source-template rewrites, and all fourteen review controls withheld. The QuickMT callback also displayed three Bengali source-template drafts. [Callback outputs and model metadata](workspace.json).
- The replay checks original panel hashes, generation IDs/order and current source hashes. [Full replay](summary.json). No model inference is performed by the replay script itself.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests
.\.venv\Scripts\python.exe -m ruff check app.py clinical.py clinical_app.py clinical_ml.py bengali_translation.py demo.py frontend medpulse.py ml_runtime.py train.py scripts tests eval/clinical/gap_closure_20261201
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -X utf8 eval/clinical/gap_closure_20261201/replay.py --panel tmp/real_clinical_20261201/panel.jsonl --raw-dir tmp/real_clinical_20261201/run --output tmp/followup_replay.json
```

The published source panel and saved raw model outputs under `tmp/` remain local-only and are excluded from handoff ZIPs. Their source locators and digests are recorded in the original public-panel manifest. Fresh-extraction software tests do not require those local experiment files; exact replay does.

## Model and reference findings

Inspection found no train/inference encoding mismatch that would explain the Qwen Bengali failures. Repeating earlier unsuccessful prompt, sentence-splitting or Bengali-heavy pilots is not presented as a new fix. The default remains unchanged. [Model audit](model_audit.md).

A distinct raw QuickMT experiment completed ten whole-note translations of complex published discharge requests on CPU. All ten were Bengali-dominant and eight preserved ordered numeric tokens, yet eight had identified material errors. One further output retained unexplained shorthand and one remained uncertain. None met the complete plain-language/fidelity acceptance rubric. These are AI-assisted source comparisons, not doctor grades. The translator has not been allowed to bypass the source guard. [Frozen protocol](quickmt_protocol.json), [results](quickmt_complex.json), [review method](quickmt_README.md).

Three reference-quality concerns were recorded separately: untranslated English dosing in an older Bengali reference, a missing delayed-release descriptor, and English gold that changes test completion into sample collection. Original gold and historical scores were not edited. Proposed corrections remain pending candidate and clinician adjudication. [Versioned reference review](reference_review.md).

The fresh pinned 7B download failed before any bytes arrived because Windows rejected the socket connection with error 10013. The comparison remains blocked; no fresh larger-model score is invented. [Preparation and input hashes](larger_preparation.json).

## Still required

Complex multi-medication/staged courses and linked restrictions remain outside the verified whole-note grammar. Raw Qwen/QuickMT factual and omission errors remain unsolved. Candidate authorship/sign-off, bilingual clinician grading and comprehension review remain pending. Software test passes, template coverage and numeric equality must not be interpreted as clinical reliability.
