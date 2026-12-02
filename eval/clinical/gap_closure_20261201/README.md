# Clinical gap fixes and verification

1 December 2026. This update fixes specific software failures while retaining whole-note source checks. It does not establish clinical readiness or close the candidate/doctor review requirements.

## What changed

- Medication shorthand recognizes bounded compact courses such as `TDSx5`, `TDSxfive` and dotted variants. Simple prescription entries can establish the intended frequency; disputed schedules, eye-treatment ambiguity and unsupported contexts still go to review.
- Quoted sentence boundaries no longer import another sentence's specialty. Negated or explicitly absent context cannot establish an ambiguous abbreviation's meaning. Unrelated negation does not suppress fixed-meaning abbreviations.
- Every review response includes the existing English or Bengali care guidance. Instruction-specific reasons and source text remain available, and medical-advice requests do not reach a model.
- Discharge parsing recognizes sequential numbered lists, bounded narrative instruction prefixes, and explicit diet/activity, shower, soaking and return-symptom instructions. Unknown tails, conditions, incomplete medicines and conflicting doses still withhold the whole draft.

## Paired development results

The unchanged 57-request published-note panel and saved raw generations were replayed through the final guards. The new code was developed with these cases available; these are development results, not an independent holdout.

| Measure | Before | After |
| --- | ---: | ---: |
| Published shorthand, correct Quick rules expansions | 3/11 | 8/11 |
| Published shorthand, correct guarded expansions, either adapter replay | 3/11 | 5/11 |
| Published discharge requests producing Quick rules drafts | 0/20 | 2/20 |
| Published discharge requests producing guarded drafts, either adapter replay | 0/20 | 1/20 |
| Medical-advice requests with explicit care referral | 0/8 | 8/8 |
| Published review controls withheld without output | 10/10 | 10/10 |
| Candidate challenge review controls withheld by rules | 13/14 | 14/14 |

The one guarded discharge draft is Bengali source-template output. The supported English note is still withheld after model inference. Quick rules can produce both language drafts. These counts must not be presented as raw-model translation accuracy.

On the AI-assisted 100-case Indian panel, current rules match 54/100 and guarded replay matches 37/100. The historical raw adapter score remains 63/100. All 14 candidate review controls are withheld by both current rules and guarded replay; all six candidate rewrite requests remain withheld. Candidate authorship, labels and clinical fidelity still require human review. See [machine-readable replay](summary.json), [earlier published-note results](../real_clinical_20261201/README.md) and [candidate provenance](../candidate_indian_test_20261201/README.md).

## Verification and reproduction

The final full suite passed 196 standard-library unittest tests. Scoped Ruff and dependency checks passed. Regression tests include independent wording, negated contexts, unsupported tails, conditional scope, dose conflicts, incorrect model output and untranslated Bengali candidates. Gradio deprecation and event-loop warnings remain upstream/environment maintenance items.

The same 57 inputs were also exercised through actual Gradio Local AI and Quick rules callbacks on the offline RTX 3050; Bengali inputs exercised QuickMT. The live run agrees with the replay's visible counts: 5/11 Local AI shorthand, 8/11 rules shorthand, 1/20 Local AI discharge drafts and 2/20 rules drafts. All ten review controls were withheld. The Bengali visible draft used source templates. [Live callback outputs and device metadata](workspace.json).

```powershell
.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests
.\.venv\Scripts\python.exe -m ruff check app.py clinical.py clinical_app.py clinical_ml.py bengali_translation.py demo.py frontend medpulse.py ml_runtime.py train.py scripts tests eval/clinical/gap_closure_20261201
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -X utf8 eval/clinical/gap_closure_20261201/replay.py --panel tmp/real_clinical_20261201/panel.jsonl --raw-dir tmp/real_clinical_20261201/run --output tmp/gap_closure_replay.json
```

Replay checks panel hashes, IDs/order and saved-output identities. No new inference is performed by `replay.py`. The approved local source panel and saved raw files under `tmp/` are intentionally excluded from distributable ZIPs; their source URLs, locators and hashes are recorded in the published-panel manifest. A fresh extraction can run tests and inspect the packaged evidence, but needs those local inputs to reproduce this exact public-source replay.

## Remaining work

- Eighteen of twenty published discharge requests are still unsupported by the rules. Guarded AI also withholds the supported English request. Complex regimens and unfamiliar phrasing need more reviewed coverage rather than relaxed verification.
- Raw adapters still make factual, omission, language and abbreviation errors. No new model training or independent clinical evaluation is claimed here.
- The candidate must author/review and sign off the 100 Indian examples and 24 challenges. A bilingual clinician must grade whole-draft additions, omissions and comprehension. Review fields remain pending.
- A same-protocol 7B comparison on the new panels has not run; those weights are not cached locally. The earlier official MeDAL-prefix comparison remains available.
- A live browser check displayed the corrected compact abbreviation. An additional browser form-fill check was blocked by the tool's automatic approval policy; the actual Gradio callbacks were checked separately as described above.

The final report is four pages and the model card one page. Source-template outputs, raw model outputs, development replays and pending human grades are identified separately.
