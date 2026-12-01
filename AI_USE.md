# AI assistance disclosure

## Clinical documentation assignment

On 30 November Codex audited the JD 3 recommendations, replayed the saved MeDAL comparison, and measured the selected adapter on local GPU and CPU. Codex authored ten fictional scheduling probes and revised the clinical frequency checks, training defaults and evaluation tooling. These probes are development data. The independent candidate test and human discharge grades are pending. [Audit and case-level evidence](eval/clinical/recommendation_audit_20261130/README.md)

On 26 November 2026, Codex and collaborating AI agents implemented the clinical browser interface, rules baseline, synthetic draft datasets, split checks, experiment tooling and tests. Candidate review and clinician review are separate from those checks. The synthetic labels and instructions must be checked and corrected by the candidate before submission. Report the assistance and any training actually performed. The candidate must be able to explain the code and defend the evaluation.

On 27 November, Codex connected the existing fine-tuned adapter to new fictional notes in the browser and CLI, added referral and readability checks, revised the Healthcare plan and exercised fresh development examples. The previously trained weights were used for these runs.

Codex also prepared blank candidate-authoring templates, identified three public MTSamples pages and checked the publisher notice and mirror metadata. It updated the evaluator to accept partially graded review forms and tested that behavior with temporary decisions. The templates, source index and evaluator checks supply no candidate-authored answers or human clinical grades.

Later that day Codex authored 25 fictional abbreviation practice prompts and their suggested labels, compared saved discharge drafts with the originals, and ran the local models and guarded demo. These practice prompts and observations are development material. Codex also selected 20 published MeDAL training examples from Hugging Face and checked them against the authors' release. [Practice records](eval/clinical/practice_20261127/README.md) · [Data provenance](data/clinical/sources/hf_medal_train.json)

Codex subsequently wrote 26 targeted training rows and 16 separate development rows, prepared and ran the private 48-step Kaggle notebook, and verified its downloaded adapter. Codex compared both checkpoints on the same local GPU and annotated clear changes in their raw responses. The synthetic references and observations await human review. [Kaggle run](https://www.kaggle.com/code/ankitanandi1/notebooke90b895491/output?scriptVersionId=374695084) · [Paired review](eval/clinical/targeted_pilot_20261127/review_observations.md)

For the Bengali follow-up, Codex revised the source templates and the browser's output attribution, tested a two-example Bengali prompt on five previously examined notes, and checked the app on nine separately written synthetic cases. It also wrote 28 new fictional training notes, prepared a Bengali-focused QLoRA notebook and ran 60 additional training steps on private Kaggle compute. The case comparisons are AI-assisted. Human assessments of added facts, omissions and comprehension remain pending. [Prompt experiment](eval/clinical/bengali_rewrite_fix_20261127/prompt_probe_review.md) · [Demo results](eval/clinical/bengali_rewrite_fix_20261127/fresh_nine_preview.json) · [Private Kaggle run](https://www.kaggle.com/code/ankitanandi1/medpulse-bengali-focused-pilot?scriptVersionId=374712309)

Codex wrote a separate draft of 100 Indian-practice abbreviation cases and 24 scope challenges for candidate review. The initial authors saw the row templates and task specifications. An AI-assisted comparison with earlier examples led to scenario replacements and label edits before any inference on the new questions. The per-item provenance records AI authorship, and the candidate review fields are blank. [Draft, labeling notes and overlap audit](eval/clinical/indian_holdout_draft_20261127/README.md)

Codex subsequently used the public MTSamples mirror for a six-request development check and compared the Bengali-focused adapter with the current demo on three instruction excerpts. Separate AI-written English and Bengali reference drafts were prepared from the source passages. The source comparisons are AI-assisted observations, and all human grading fields remain blank. [Reference study](eval/clinical/mtsamples_reference_20261127/README.md)

For the MeDAL abbreviation comparison, Codex fixed the sample and scoring rules, prepared the notebook, ran the existing adapters and untuned baselines on private Kaggle compute, and replayed the saved outputs locally. Exact-match labels came from the published MeDAL release. The run used the first 150 validation and 150 test records. [Protocol, scores and provenance](eval/clinical/medal_comparison_20261127/README.md)

On 28 November, Codex authored a four-variant timing probe, revised two synthetic Bengali medication training labels and added a check for conflicting doses on the same schedule. Separate AI sessions then wrote 16 fictional training notes and a frozen six-case development set. Codex ran and reloaded a 60-step local QLoRA continuation, compared it with the demo adapter, and inspected the raw generations. The clinical grades and the training review sheet await human input. [Local pilot results](eval/clinical/bengali_timing_pilot_20261128/README.md)

For the offline translation comparison, separate Codex sessions authored a frozen synthetic verification set, ran the Qwen and QuickMT comparisons, and assessed the raw translations against the source. The independent assessment counted the ambiguous postal instruction as a failure. Codex also added source checks for explicit clock times and the guarded QuickMT browser and CLI paths. The QuickMT weights were published by QuickMT. [Methods, outputs and limitations](eval/clinical/bn_local_translation_20261128/README.md)

Codex extended Bengali discharge drafts for measurement-triggered telephone calls. Separate AI sessions authored three frozen panels and graded the raw model and displayed drafts. Coverage gaps from the first two panels informed revisions. The third panel supplied the final unseen evaluation. [Protocol, outputs and grades](eval/clinical/conditional_calls_20261128/README.md)

Codex then added source-spelled clinic and team names and expanded the handling of multi-instruction notes. Separate AI sessions wrote two new test panels and graded raw and guarded results against each whole English note. Absolute call deadlines were added after the first comparison. [Named-clinic evaluation](eval/clinical/named_clinic_calls_20261128/README.md)

On 29 November Codex restored project-local Python, exercised the actual browser with the 36-step Qwen adapter and the CPU translator, and prepared the clinical ZIP, updated report and model card. One AI session revised Bengali source templates using earlier development examples. Another froze new fictional notes and their expected meaning before running either version and compared each visible draft with its source. A separate review examined impossible same-day deadlines. No new model training took place. The 100 Indian-practice examples and the clinical grades still require the candidate's and reviewers' own work. [Evaluation record](eval/clinical/named_clinic_followup_20261129/README.md)

Codex and collaborating AI agents then authored a separate synthetic stress test of 100 contextual abbreviation questions and 24 ambiguity controls. The answer key, permitted aliases, case order and scoring code were committed before model inference. The two existing clinical adapters each received one offline request per note, and the 36-step outputs were replayed through the browser guard. The stress set remains AI-authored and pending human review. [Blind questions and experiment](eval/clinical/hard_stress_20261129/README.md)

Codex added browser-only verification of proposed abbreviation tokens by the existing local model, background model warm-up and CPU regression tests. Paired Chrome measurements compared seven fictional notes, and the live Gradio application was checked against the stored decisions on all 22 stress cases eligible for model inference. [Timing and verification results](eval/clinical/browser_latency_20261129/README.md)

## Original OTC label prototype

This provisional project was built with OpenAI Codex and collaborating AI agents on 25 November 2026 at the candidate's request.

Hindi aliases, fixed framing and AI-assisted Hindi questions were added at the candidate's request. These do not constitute Hindi medical translation or Hindi-specific fine-tuning; the original smoke adapter and its archived data remain unchanged.

AI assistance includes plan review, Python source ingestion and safety/retrieval logic, UI, training/runtime/evaluation scripts, automated tests, documentation and source-backed draft questions/targets. The original openFDA label text was retrieved from the API, not invented by an AI model.

The train/dev/test items are **AI-assisted drafts**, not independently blind tests or fully candidate-authored/reviewed work. Automated source copying, counts and exclusion checks do not replace checking meaning, translation, expected actions, failure cases and suitability for the official assignment.

The candidate must review and understand the implementation, rewrite/correct examples where needed, record the actual tools and changes in the final report, and be able to explain every submitted line. Do not claim personal authorship of all generated code or clinical expertise that was not exercised.

Actual local training is initially only a tiny three-step QLoRA smoke experiment. Full candidate-reviewed training and final assessment are separate steps. The saved metadata records the training type and whether candidate review happened.
