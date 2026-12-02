# Complex discharge follow-up — 2 December 2026

The source guard now handles explicit medication stages, dotted medication shorthand, and bounded diet, activity, wound-care and driving instructions. It still withholds the **whole note** when any clause is unsupported. No route, dose, missing unit or clinical decision is inferred.

## Same-panel development replay

The unchanged 57-request published panel includes 20 discharge requests: ten excerpts, each requested in English and Bengali. Previously saved adapter generations were replayed through the revised guard. These questions informed the changes, so this is development regression evidence, not an unseen test or new model inference.

| Path | Previous discharge drafts | Current discharge drafts | Public review controls withheld | Explicit care referrals |
| --- | ---: | ---: | ---: | ---: |
| Quick rules | 2/20 | 6/20 | 10/10 | 8/8 |
| Guarded 48-step default | 1/20 | 3/20 | 10/10 | 8/8 |
| Guarded 108-step continuation | 1/20 | 4/20 | 10/10 | 8/8 |

Counts and source hashes are in [summary.json](summary.json). The three visible default-adapter discharge drafts use Bengali source templates. Source-template coverage is not raw-model improvement, clinical accuracy or evidence of patient comprehension. The default remains the 48-step adapter selected on the earlier development comparison.

Candidate development replay remains 54/100 abbreviation matches for rules and 37/100 for the guarded default. On the separate 24 candidate challenges, rules display 6/6 rewrite drafts and the guarded default displays 3/6; both withhold 14/14 controls. These repeated questions are not fresh candidate-authored assessments.

## Boundary fixes and independent engineering review

- Medication periods such as `p.o.`, `q.6h.` and `b.i.d.` no longer split a complete instruction accidentally.
- Only explicit `then` stages can form a medication course. Unknown tails, missing quantities or units, zero values and conflicting same-medicine regimens require review.
- A driving duration and both explicit clearance conditions stay together; changed conjunctions or incomplete conditions withhold the note.
- Both medication parsers reject reserved words such as `No`, `Not`, `If` and `Without` as medicine names. Independent review found this unsafe affirmative-rewrite bug; regression tests failed before the shared fix and pass afterward.
- Permission to resume medicines remains permission in both languages; a bare imperative remains an imperative. No medication reconciliation list is invented.

An independent engineering agent reviewed the boundaries and reran the new regressions plus 26 integration probes after fixes. This is software review, **not independent doctor review**. The signed candidate records are stored separately in [candidate_review_20261202](../candidate_review_20261202/README.md). The user reported that independent doctor review is unavailable; no clinician approval is claimed.

The full software suite passed 246 tests. Fresh actual Gradio Quick rules callbacks covered all 57 public requests and 148 fictional boundary requests: all public callbacks matched direct rules, 144 reserved-name cases were withheld, and four permission/directive cases preserved modality. No AI, QuickMT or model-load callback was invoked in this CPU-only check. [Software verification](verification.json) · [Sanitized callback record](workspace_rules.json)

## Reproduce

From the repository root, with the unchanged, separately retained lawful input and raw checkpoints:

```powershell
.\.venv\Scripts\python.exe -X utf8 eval/clinical/complex_discharge_20261202/replay.py --panel tmp/real_clinical_20261201/panel.jsonl --raw-dir tmp/real_clinical_20261201/run
.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests -q
```

The replay verifies the original panel and checkpoint hashes, exports counts, and removes source passages and rewritten derivatives. Public-source passages and raw local model outputs remain excluded from the ZIPs. The distributable fictional regressions run without that local panel or model weights.

The separate pinned Qwen2.5-7B-Instruct run completed all 57 requests on 2 December. Raw exact matches were 4/16 on MeDAL and 0/11 on clinical shorthand. Sixteen of 20 discharge responses were parseable and 13/20 retained ordered numeric tokens. All ten unsupported controls received raw drafts (zero withheld). These mechanical checks do not establish clinical fidelity or Bengali language quality; the model did not replace the default. [Completion, protocol and hashes](../final_larger_20261202/summary.json)

[Research constraints](research.md) explain why unsupported wording remains withheld. Wider complex-note coverage and independent bilingual clinical adjudication remain limitations. The 100-plus-24 candidate panel was not rerun with 7B in this phase.
