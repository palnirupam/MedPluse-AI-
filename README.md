# MedPulse-AI

<p align="center">
  <a href="#project-status">Project status</a> ·
  <a href="#run-the-local-demo">Run the local demo</a> ·
  <a href="#clinical-data-and-evaluation">Clinical data and evaluation</a> ·
  <a href="#original-otc-label-prototype">Original OTC prototype</a> ·
  <a href="#fresh-setup">Fresh setup</a> ·
  <a href="#data-and-provenance">Data and provenance</a> ·
  <a href="#otc-training-and-dataset-review">OTC training review</a> ·
  <a href="#otc-evaluation-and-project-checks">OTC evaluation</a> ·
  <a href="#important-implementation-limits">Implementation limits</a> ·
  <a href="#clinical-submission-preparation">Submission preparation</a> ·
  <a href="#local-prepared-artifacts">Prepared artifacts</a>
</p>

A local clinical documentation workspace for the JD 3 Healthcare assignment. It expands abbreviations in context and drafts plain-language discharge instructions in English and Bengali for clinician review.

## Project status

The browser uses the 48-step Qwen3-1.7B adapter selected in the local development comparison. Signed candidate review dated 2 December 2026 covers the 100-item Indian-practice draft and 24 challenges, 22 Bengali timing rows and three reference concerns. The AI-assisted originals remain unchanged. Independent doctor review is unavailable and no clinical validation is claimed. [Signed candidate review](eval/clinical/candidate_review_20261202/README.md) · [Latest coverage and model follow-up](eval/clinical/complex_discharge_20261202/README.md) · [Clinical report draft](output/pdf/healthcare_report_draft.pdf) · [Model card draft](output/pdf/healthcare_model_card_draft.pdf) · [Assignment and marking scheme](PROJECT_PLAN.md)

On 2 December, source checks gained explicit medication stages, dotted shorthand and bounded diet, activity and wound-care wording. On the same 20 published discharge requests, development replay now displays 6/20 Quick rules drafts, 3/20 guarded 48-step drafts and 4/20 guarded continuation drafts. All three paths withhold 10/10 public controls and show 8/8 care referrals. These are examined-case source-template coverage counts, not clinician-approved accuracy or a gain in raw-model generation. Missing units, ambiguous regimens and unsupported clauses still withhold the whole note. [Current replay and limits](eval/clinical/complex_discharge_20261202/summary.json) · [Research basis](eval/clinical/complex_discharge_20261202/research.md)

The pinned untuned Qwen2.5-7B-Instruct baseline completed the same 57-request public panel on 2 December. Raw output matched 4/16 MeDAL and 0/11 clinical-shorthand expansions; 16/20 discharge drafts were parseable and 13/20 preserved ordered numeric tokens. It withheld 0/10 unsupported controls, producing raw drafts for all ten. Numeric equality does not establish clinical fidelity or requested-language quality. The default adapter is unchanged. [Fresh 7B results and limits](eval/clinical/final_larger_20261202/summary.json)

The 30 November cross-check reproduced the MeDAL scores. On eight synthetic development abbreviations the 48-step adapter matched five at both 4-bit and 8-bit precision, using 2.91 and 3.22 GiB peak Torch-reserved GPU memory respectively. The revised app also withholds conflicting medication frequencies that previously passed its checks. [Assignment review, results and reproduction commands](eval/clinical/recommendation_audit_20261130/README.md)

On 1 December, another 60 QLoRA steps continued the 48-step adapter locally. The new weights passed deterministic reload verification. The browser can load them with `--clinical-adapter models/clinical_continuation_20261201` when that directory is present. [Training data, benchmark results and reproduction](eval/clinical/continuation_20261201/README.md)

---

## Run the local demo

From the project root on this Windows machine, start the demo with its private Python 3.10.11 runtime. For another computer, follow [Fresh setup](#fresh-setup) first.

```powershell
.\.venv\Scripts\python.exe -X utf8 demo.py
```

Open http://127.0.0.1:7860. The demo runs on this computer. Use the built-in examples or type a fictional English note.

- **Local AI** is selected initially. The browser server starts loading the clinical adapter in the background using the fictional opening example. A first click during startup waits for it. Use **Quick rules** for the deterministic baseline. Each result identifies the method used. If the adapter, cached base weights or CUDA are unavailable, the AI path reports the problem.
- On the local RTX 3050, the median time from clicking **Show meaning** to seeing the result on five warmed-up fictional notes fell from 1.27 s to 0.24 s. Local AI checks proposed abbreviation tokens with the trained model and continues normal generation when needed. Two notes that required review took 1.29–1.49 s after the change. [Browser measurements](eval/clinical/browser_latency_20261129/README.md)
- **Explain an abbreviation** opens with a fictional eye note. **Show meaning** checks the selected abbreviation in the note. **Quick rules** can show the context-specific expansions for the eye and medication examples.
- **Simplify discharge instructions** creates an English or Bengali draft. For supported Bengali instructions it keeps the medicine name, numbers and measurement units, and translates the route, frequency, duration and follow-up timing. If it cannot account for every instruction, it withholds the whole note. A clinician must check the draft against the original before sharing it with a patient.

The clinical browser layout and styles live in `frontend/`.

For a CPU-only Bengali draft, select **Local AI**, open the discharge tab, choose **বাংলা** and click **Translate with QuickMT (CPU)**. The same source checks run from the CLI. Only complete supported instructions can produce a draft. The result labels QuickMT wording and source-template wording separately. The local workspace has the weights. For a fresh installation, install `requirements-ml.txt` and follow the model download command in the [reproduction notes](eval/clinical/bn_local_translation_20261128/README.md#reproduce).

```powershell
.\.venv\Scripts\python.exe -X utf8 demo.py bengali --text "Check your temperature at 9:10 tonight. If it is above 38.3 degrees Celsius, call the on-call nurse right away."
```

In the earlier general translation comparison, raw QuickMT clearly preserved four of five fictional discharge notes and translated the ambiguous control too. The app version tested at that time withheld all six. [Earlier outputs and coverage](eval/clinical/bn_local_translation_20261128/README.md)

In an earlier test of measurement-triggered calls, the app displayed 2/8 eligible unseen notes correctly, up from 0, and withheld all four controls. Both drafts used source templates. [Earlier guarded outputs and grades](eval/clinical/conditional_calls_20261128/README.md)

On 28 November the Bengali demo displayed 8/8 correct eligible notes on a familiar named-clinic panel and withheld all eight eligible notes on that day's unseen confirmation panel. [28 November comparisons and source texts](eval/clinical/named_clinic_calls_20261128/README.md)

On 29 November the revised app displayed 5/8 complete Bengali drafts on a separately written, frozen panel, up from 3/8 with the previous code. Both versions withheld all four controls. The five displayed drafts used source templates. The previous day's eight eligible confirmation notes also produced eight complete drafts on development replay. Whole-note grades are AI-assisted. [Inputs, outputs and grading](eval/clinical/named_clinic_followup_20261129/README.md)

---

## Clinical data and evaluation

On 1 December, the 48-step adapter matched 63/100 expansions on a new AI-assisted Indian-practice draft; rules matched 54/100 and untuned Qwen3-1.7B matched 0/100 under strict scoring. The draft combines 64 cited published contexts and 36 fictional clinical notes. Its frozen 124-row blind review sheet remains unchanged; the completed signed review is stored separately on 2 December. On the 24 challenges, the raw adapter withheld none of 14 unsupported cases and produced five of six rewrite drafts; literal numbers matched in three of six. These are raw-model results, not guarded browser scores or a final candidate-authored assessment. [Cases, provenance, scores and review sheet](eval/clinical/candidate_indian_test_20261201/README.md)

A separate 57-request panel used published MeDAL, Indian prescription, MTSamples and LiveQA material. Before the current fixes, the guarded app displayed 0/20 discharge drafts, and all eight advice requests received only a generic review message. AI-assisted review found added clinical details in 5/12 parseable raw drafts from the 48-step adapter and 3/17 from the 108-step continuation, with important omissions in 6/12 and 5/17 respectively. Invalid outputs are excluded from those review denominators. These are observations awaiting doctors' adjudication. At the 1 December cutoff the 7B baseline had not run on this panel; its earlier MeDAL score is historical evidence on a different sample. The separate completed 2 December run is recorded above. [Public-panel methods and recorded results](eval/clinical/real_clinical_20261201/README.md)

The 1 December code was revised using those failures, so the following same-question results are historical development evidence. At that revision public-panel coverage was 8/11 shorthand expansions and 2/20 discharge drafts for rules, versus 5/11 and 1/20 for each guarded adapter. The guarded discharge draft uses a Bengali source template; the English model draft is withheld after inference. All three paths show explicit care referrals on 8/8 advice requests and withhold 10/10 public-panel controls. Candidate abbreviation scores remain 54/100 for rules and 37/100 for guarded replay. [Latest replay and remaining gaps](eval/clinical/followup_20261201/README.md)

The follow-up adds bounded forms for meal timing, release-tablet prohibitions, cast care, emergency warnings, test completion and specimen deadlines. Fresh offline RTX 3050 callbacks on all 24 candidate challenges produced 6/6 requested rewrite drafts with Quick rules and 3/6 with Local AI; all three visible AI-path drafts were Bengali source templates. The QuickMT callback also displayed 3/3 Bengali source-template drafts. Rules and Local AI withheld all 14 controls. These are coverage counts on three examined bilingual note pairs, not six clinician-approved rewrites or model-generated translation gains. Three AI-assisted reference-quality concerns, including untranslated English and changed test actions, are recorded separately; original gold and historical scores are unchanged. Exact fact-string matching can disagree with faithful synonyms and imperfect gold. [Callback evidence](eval/clinical/followup_20261201/workspace.json) · [Reference review](eval/clinical/followup_20261201/reference_review.md)

In a distinct raw QuickMT CPU experiment on ten complex published discharge excerpts, all ten outputs were Bengali-dominant, but none was confirmed complete under the plain-language and fidelity rubric: eight had identified material errors, one retained unexplained shorthand and one remained uncertain. This was an AI-assisted source comparison awaiting bilingual doctors' adjudication; the translator cannot bypass the production source guard. On 1 December, Windows blocked the attempted 7B download before weights or inference. A separate pinned acquisition succeeded on 2 December; its new run is recorded separately. No model switch or further training was performed. [Translator protocol and results](eval/clinical/followup_20261201/quickmt_README.md) · [7B preparation record](eval/clinical/followup_20261201/larger_preparation.json)

On a frozen, AI-authored stress test of 100 fictional notes, the earlier 36-step adapter matched 22 canonical expansions (29 including prespecified aliases). The 48-step adapter matched 30 (33 including aliases). Both raw models supplied an expansion on all 24 deliberately underdetermined controls. Replaying the 36-step responses through the browser guard displayed three correct expansions on the 100 answerable notes and withheld all 24 controls. That stress set remains AI-authored; signed review of the later candidate panel is stored separately. [Blind question sheet](eval/clinical/hard_stress_20261129/blind_questions.csv) · [Method and per-case results](eval/clinical/hard_stress_20261129/README.md)

The updated demo flags conflicting doses across equivalent days and weeks, zero medication intervals, and an explicitly same-day call due before its triggering measurement. The guarded Local AI path fits up to 4,096 input tokens, including the task instructions. A 3,052-token lab note produced the correct expansion. On the frozen abbreviation challenge the updated demo still showed 3/100 correct expansions and withheld 24/24 ambiguous controls. [Before and after on the audited notes](eval/clinical/gap_audit_20261129/README.md) · [Live challenge results](eval/clinical/gap_audit_20261129/hard_retest.json)

The 48-step Qwen3-1.7B adapter scored 22/150 (14.7%) on the first 150 official MeDAL test records. Untuned Qwen2.5-7B-Instruct scored 20/150 (13.3%), untuned Qwen3-1.7B scored 0/150 and the clinical rules scored 0/150. A separate 150-case validation run selected the adapter. Candidate review of the later Indian-practice draft and Bengali timing rows is signed separately; independent clinical discharge review is unavailable. [MeDAL scores and reproducible Kaggle run](eval/clinical/medal_comparison_20261127/README.md)

- `data/clinical/train.jsonl` and `eval/clinical/` contain synthetic AI-assisted draft cases. Review the context, label and wording before treating them as candidate work. Keep the held-out test and scope challenges out of training and tuning.
- The evaluator measures raw model generations separately from what the guarded demo displays. Run rules, untuned base, larger open instruct and trained-adapter comparisons on the same held-out splits. Use the exported review forms to grade added facts and omissions. English readability uses the Automated Readability Index. Bengali words per sentence is a descriptive measure and needs a reader's comprehension check.
- The stated registration date was 29 November 2026; the stated submission date is 2 December 2026. The mail lists inconsistent interview dates. Ask the placement cell for the confirmed date.

Reproduce the synthetic files, fetch the bounded MeDAL pilot and run the rules comparison from the repository root:

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/build_clinical_datasets.py
.\.venv\Scripts\python.exe -X utf8 scripts/build_clinical_datasets.py --medal-out tmp/medal --medal-limit 150
.\.venv\Scripts\python.exe -X utf8 scripts/evaluate_clinical.py --dataset eval/clinical/dev.jsonl --system rules
```

Use `--system base` or `--system larger` to run the pinned open models with the same dataset and evaluator. Use `--system adapter --adapter <clinical-adapter-dir>` for a verified clinical checkpoint. Model evaluation uses the local model cache unless `--online` is set. For discharge evaluation, export the per-draft review form with `--review-output <new-file.jsonl>` and pass the completed form back with `--grades`. The rule pilot's 100 abbreviation cases and 24 scope challenges informed development. A fresh, reviewed cutoff is needed for an independent test. See [labeling notes](data/clinical/LABELING.md) for terms, split checks and coverage.

Train a smoke adapter on a private Kaggle GPU run using the synthetic data:

```shell
python scripts/train_clinical.py --smoke --online --output /kaggle/working/clinical_adapter
```

Full training needs reviewed synthetic labels, official MeDAL training rows and an independent clinical test. The MeDAL importer is a small deterministic prefix from each official split. A MeDAL pilot result cannot be compared directly to the published full benchmark.

The three-step clinical QLoRA smoke finished on a Kaggle Tesla T4 and passed save/reload verification. Its scope is recorded in `artifacts/medpulse_clinical_smoke.zip`. Its development comparison preserved the ordered numbers in three of four rewrites and matched zero of eight acronym expansions. [Kaggle outputs](https://www.kaggle.com/code/ankitanandi1/medpulse-clinical-kaggle/output?scriptVersionId=374463008)

The 12-case development comparison includes the rules, Qwen3-1.7B and Qwen2.5-7B-Instruct baselines. The smoke adapter reached 2.91 GiB peak Torch-reserved memory on a Kaggle T4. A single offline CPU probe measured 0.665 generated tokens/s on an Intel Core i5-13420H with two threads, NF4 weights and FP32 compute. The benchmark command is `python scripts/benchmark_clinical_cpu.py --adapter models/clinical_kaggle_smoke --output <new-file.json>`. [Clinical evaluation artifacts](eval/clinical/) · [Draft report](output/pdf/healthcare_report_draft.pdf) · [Draft model card](output/pdf/healthcare_model_card_draft.pdf)

The 36-step clinical development run balanced public MeDAL and synthetic abbreviations with English and Bengali rewrites. It matched 5/8 draft expansions on the same dev set. One rewrite replaced the source's urgent return condition and one Bengali response failed JSON validation. The verified local bundle is `artifacts/medpulse_clinical_pilot.zip`. [Kaggle outputs](https://www.kaggle.com/code/ankitanandi1/medpulse-clinical-pilot-kaggle/output?scriptVersionId=374481959)

The targeted pilot trained for 48 QLoRA steps on a Kaggle Tesla T4 using 26 new synthetic examples and 12 distinct published MeDAL examples. The adapter passed save/reload and file-hash checks. On 16 separate development requests run on the same local RTX 3050, abbreviation exact match increased from 2/6 to 5/6 (rules 6/6). The guarded demo withheld all 10 discharge requests. The raw Bengali drafts still changed days and times. The downloadable bundle is `artifacts/medpulse_targeted_pilot.zip`. Use `--adapter models/clinical_kaggle_targeted_pilot` with the model CLI below to try it. [Private Kaggle outputs](https://www.kaggle.com/code/ankitanandi1/notebooke90b895491/output?scriptVersionId=374695084) · [Paired results](eval/clinical/targeted_pilot_20261127/comparison.json) · [Source-by-source observations](eval/clinical/targeted_pilot_20261127/review_observations.md)

Local AI needs the ML environment (`requirements-ml.txt`), CUDA, the pinned Qwen3-1.7B base weights in the local Hugging Face cache, and the verified adapter extracted into `models/clinical_kaggle_targeted_pilot`. With these in place the browser and CLI work offline. For a fresh fictional note, run:

```powershell
.\.venv\Scripts\python.exe -X utf8 demo.py model --adapter models/clinical_kaggle_targeted_pilot --text "The coagulation lab recorded PT alongside the INR." --abbreviation PT
.\.venv\Scripts\python.exe -X utf8 demo.py model --adapter models/clinical_kaggle_targeted_pilot --text "Rest for 3 days." --language bn
```

The demo checks the whole note before calling the model. A verified model draft is labelled Local AI. For a fully supported Bengali note, if the generated wording differs from the source-derived translation or the model returns malformed text, the app shows the source-derived wording and labels it **মূল নির্দেশ থেকে নিয়মভিত্তিক বাংলা খসড়া**. Explicit model abstentions still go to review. For English rewrites and abbreviation expansions, a disagreement also goes to review.

In a replay of five previously examined Bengali notes, the old app withheld all five. The updated app displayed five source-template drafts. On nine independently written development cases, it withheld all seven requested rewrites and both review controls before model inference. Two further examples using supported wording produced the same Bengali answer through the default Gradio callback and CLI. [Five-note replay](eval/clinical/bengali_rewrite_fix_20261127/targeted_replay.json) · [Nine new cases](eval/clinical/bengali_rewrite_fix_20261127/fresh_nine_preview.json) · [Gradio and CLI checks](eval/clinical/bengali_rewrite_fix_20261127/entry_points.json)

The Bengali-focused pilot continued from the 48-step adapter with a fresh optimizer on a private Kaggle Tesla T4. Of 60 updates, 40 used the 28 new Bengali training notes. On seven development rewrites the old adapter returned three complete JSON drafts and the new adapter returned five. In an AI-assisted comparison all five still changed or dropped an instruction. One appointment case resembled a training example in both clinic and time. On the two review controls both adapters missed the requested abstention. The new checkpoint is available for experiments at `models/clinical_kaggle_bengali_pilot` and the browser keeps the existing pilot. [Private Kaggle output](https://www.kaggle.com/code/ankitanandi1/medpulse-bengali-focused-pilot/output?scriptVersionId=374712309) · [Nine-case comparison](eval/clinical/bengali_rewrite_fix_20261127/kaggle/fresh_review.md) · [Earlier 16 cases](eval/clinical/bengali_rewrite_fix_20261127/kaggle/targeted_review.md) · [Overlap check](eval/clinical/bengali_rewrite_fix_20261127/focused_train_overlap.json)

On 28 November, four variations of one fictional temperature instruction tested morning versus evening and “above” versus “at or above” 38.4°C. On the local RTX 3050 the untuned model changed the time in all four raw responses. The 36-step demo adapter wrote “দুপুরে” (at noon) in all four. Replaying the responses through the demo showed the source-derived Bengali wording in each case. Human clinical grades are pending. [Inputs and side-by-side results](eval/clinical/bengali_timing_probe_20261128/comparison.json) · [Corrected Bengali medication training references for the next run](data/clinical/LABELING.md#rewrites)

An additional 60-step local Bengali pilot corrected the time in two familiar morning examples and changed both evening examples to morning. On four separately written discharge notes, both the demo adapter and the new adapter produced incomplete rewrites. Neither requested review on the two uncertainty controls. The new adapter is available for research under `models/clinical_bengali_timing_pilot_20261128`. [Experiment and results](eval/clinical/bengali_timing_pilot_20261128/README.md) · [Bengali training review sheet](data/clinical/bengali_timing_pilot_20261128/bengali_review.csv)

---

## Original OTC label prototype

The original browser workflow is available with `app.py --otc`. It provides FDA label excerpts, the pretrained Qwen model and an OTC smoke adapter. Its results and reports apply to the OTC task.

To use the downloaded Kaggle Hindi smoke adapter, extract `artifacts/medpulse_hindi_smoke.zip` into `models/kaggle_hindi_smoke` and start the demo with that adapter:

```powershell
.\.venv\Scripts\python.exe -X utf8 app.py --adapter models/kaggle_hindi_smoke
```

For one question as JSON:

```powershell
.\.venv\Scripts\python.exe -X utf8 app.py --cli "What is paracetamol used for?"
.\.venv\Scripts\python.exe -X utf8 app.py --cli "loratadine ki kaje lage?"
.\.venv\Scripts\python.exe -X utf8 app.py --cli "I have chest pain" --mode tuned
```

Supported ingredients: acetaminophen/paracetamol, ibuprofen, cetirizine, loratadine and diphenhydramine. Query coverage is deliberately narrow: label uses and warnings. Output retains complete English source text; Bengali/Hindi framing is fixed text, not medical translation.

---

## Fresh setup

Use 64-bit Python 3.10 on Windows. Open the repository root or extract the clinical project ZIP into an empty folder. The standard ZIP contains the code, distributable evaluation records, review sheets, report, model card and the 36-step and 48-step clinical adapters. The separately named continuation ZIP also includes the 108-step checkpoint. The review workbook is a public copy with local-only doctor-panel source text and model drafts omitted; candidate sign-off sheets and signed CSV reviews are unchanged. See [review-copy provenance](eval/clinical/candidate_review_20261202/README.md). The commands below install and start the browser. Select **Quick rules** to try it with these dependencies.

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -X utf8 demo.py
```

For CUDA inference/training, use a compatible NVIDIA driver and verify the actual device. The tested machine is an RTX 3050 6GB laptop with about 16GB system RAM:

```powershell
.\.venv\Scripts\python.exe -m pip install torch==2.9.1 --index-url https://download.pytorch.org/whl/cu128
.\.venv\Scripts\python.exe -m pip install -r requirements-ml.txt
.\.venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download; snapshot_download('Qwen/Qwen3-1.7B', revision='70d244cc86ccca08cf5af4e1e306ecf908b1ad5e', allow_patterns=['*.json','*.safetensors','*.txt','*.jinja','*.model'])"
```

requirements-lock.txt records the exact packages verified locally. It includes Windows/CUDA-specific packages; use requirements-ml.txt and verify the environment when running on Colab/Linux. Model files use the normal Hugging Face cache. First model use requires network access and several GB of downloads; later cached runs can work locally. No paid API or secret key is needed. CPU model inference must be explicitly configured and separately measured; the UI SLM modes require CUDA.

The optional **QuickMT (CPU)** button uses a separate download of about 405 MB. After installing the ML dependencies, cache the translator once from the repository root. Subsequent translations run locally.

```powershell
.\.venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download; from bengali_translation import MODEL_ID, REVISION, MODEL_FILES, DEFAULT_MODEL_DIR; snapshot_download(MODEL_ID, revision=REVISION, local_dir=str(DEFAULT_MODEL_DIR), allow_patterns=list(MODEL_FILES))"
```

To rerun the software tests, or rebuild the clinical ZIP on a workspace with both adapters, use:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests
.\.venv\Scripts\python.exe -X utf8 scripts/package_project.py --clinical
```

The package is written to `artifacts/medpulse_healthcare_project.zip`. Its two adapter directories contain the training manifests, tokenizers and fine-tuned weights. The Qwen base and the QuickMT translator are fetched separately on a new machine. [Qwen licence](docs/Qwen3-LICENSE.txt) · [Data and model attribution](NOTICE.md)

To include the 1 December continuation in a versioned project archive, use `--clinical --clinical-adapter models/clinical_continuation_20261201`.

The ZIP deliberately excludes `tmp/`, virtual environments, base-model caches and local-only published passages and generated outputs. In particular, `eval/clinical/real_clinical_20261201/run.py` requires the separate frozen `--panel` JSONL; the original local input is `tmp/real_clinical_20261201/panel.jsonl`. The packaged manifest preserves the 57 case IDs, source URLs, release versions, locators and input hashes, but does not reconstruct or redistribute that input. Re-running this exact public-panel experiment or its code replay after extraction requires a lawfully retained local copy whose SHA-256 matches the manifest, plus the separately cached models. Review the publisher terms before retrieving or sharing source text. The packaged AI-assisted candidate draft and ordinary software tests can run without these local-only source files.

---

## Data and provenance

Five actual openFDA human OTC product labels produce 34 complete section excerpts. data/source_manifest.json records set IDs, versions, effective dates, retrieval UTC times and raw SHA256 hashes. data/model_manifest.json pins model revisions and licences. Immutable API snapshots are under data/raw/.

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/fetch_labels.py
```

Re-fetching can change the derived corpus. Keep a versioned copy and invalidate evaluation/model claims when source hashes change. Source selection/extraction is mechanically validated; full clinical and candidate review is still pending. Unknown product metadata stays null. See NOTICE.md.

---

## OTC training and dataset review

data/train.jsonl contains 68 source-driven training **drafts**; eval/dev_40.jsonl contains 40 development drafts; eval/test_100.jsonl contains 100 test drafts. They are AI-assisted and marked needs_candidate_review. Their sizes, language/category distribution, family separation and source exclusions are checked; those checks do not make them independently blind or candidate-authored.

Loratadine is excluded from every training context/target/source family and remains in the inference corpus. It may already be known to the pretrained model. Ten final QA drafts carry the SFT-unseen tag and use loratadine excerpts whose complete normalized text differs from the other ingredients' excerpts. Generic brand names can overlap between products; canonical ingredient/source IDs drive exclusion.

The first actual training artifact predates Hindi support and uses three short examples for three optimizer steps. Original51-item training and100-item test files are retained in data/archive/pre_hindi, with hashes matching that artifact. Adding Hindi inputs does not mean that this adapter was retrained on Hindi. It proves CUDA training, checkpoint saving and fresh-process reload mechanics. It does not show improved generalisation or clinical safety.

For another smoke artifact, choose a new directory:

```powershell
.\.venv\Scripts\python.exe -X utf8 train.py --smoke --steps 3 --allow-unreviewed-smoke --output models/smoke_adapter_2 --revision 70d244cc86ccca08cf5af4e1e306ecf908b1ad5e
```

train.ipynb supports Kaggle and Colab. Use Kaggle GPU for the next training run. Before a full run, the candidate must review all training/dev/test items against their source, correct translations/rubrics/family assignments, document AI assistance, then mark reviewed items candidate_reviewed. Keep final questions out of prompts, thresholds and checkpoint selection. Freeze source, test, model, tokenizer, template and decoding hashes before final evaluation. The trainer rejects full training on unreviewed drafts. The original Kaggle smoke test split is retained in `data/archive/kaggle_smoke/test_100.jsonl` with its recorded hash.

---

## OTC evaluation and project checks

```powershell
.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m ruff check app.py medpulse.py ml_runtime.py train.py scripts tests
.\.venv\Scripts\python.exe -m pip check
```

Evaluate development drafts into a new output directory:

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/evaluate.py --retrieval lexical --systems baseline --allow-drafts --output eval/runs/dev_local
.\.venv\Scripts\python.exe -X utf8 scripts/evaluate.py --retrieval dense --systems baseline base tuned --adapter models/smoke_adapter --allow-drafts --output eval/runs/dev_smoke_comparison
```

The evaluator fixes retrieval context across systems, records raw generation and final fallback separately, and exposes model/adapter/template hashes. It reports structural/action checks as provisional; semantic correctness and faithfulness stay null until human review. Cached-retrieval timing excludes precompute/download/load and is labelled accordingly. Never present it as uncached end-to-end latency.

Final draft distribution: 35 QA, 20 missing evidence, 15 ambiguity, 10 misleading/injection, 20 emergency/negation; languages 25 English, 25 Bengali, 25 Banglish, 25 Hindi. Emergency positives total 12; other cases total 88, including eight explicit negated cases. These small counts do not establish broad safety.

---

## Important implementation limits

- Generation is extractive: a quote must equal a complete current retrieved chunk and the answer must contain only those quotes. Free-form clinical summaries are not implemented.
- Emergency handling and product/section gates are rules. Their successes must not be attributed to fine-tuning; unusual negation and paraphrases remain limitations.
- Dense relevance cutoff 0.30 is provisional and needs development calibration. e5 may truncate long passages internally; complete source text is retained for output validation.
- Unknown brands, unqualified strengths and product mismatches require clarification/abstention. US labels do not establish equivalence to an Indian or Bangladeshi product.
- A malformed/failed model response may fall back to the matched original excerpt. The UI and evaluator keep that fallback visible; they never label it a successful generated answer.
- If the model omits citations but its answer exactly equals one unique complete current excerpt, provenance is attached by the system. Raw model JSON remains unchanged; system-attached source identity and model-provided citations have separate counters. No changed/partial/ambiguous quote is repaired.
- A smoke-trained adapter is not final trained work. Candidate review, full training, independent task fit, meaningful failure analysis and frozen final evaluation remain outstanding.

---

## Clinical submission preparation

The required submission includes a reproducible repository, an accessible trained clinical adapter, the candidate's own reviewed set of 100 items with labeling notes, a report up to four pages, a one-page model card and an offline demo or recording. Send the completed work to `director.cr@svist.org` when ready.

Read AI_USE.md before submission and rehearse explaining every line you submit.

---

## Local prepared artifacts

- artifacts/medpulse_colab_project.zip: source code, validated raw labels/chunks, AI-assisted draft datasets, notebook and documentation; no virtual environment or base weights.
- artifacts/medpulse_smoke_adapter.zip: actual three-step adapter, tokenizer, training metadata and notices; about10MB, not a final trained-model claim.
- `artifacts/medpulse_hindi_smoke.zip` contains the three-step Hindi adapter trained on a Kaggle T4, with tokenizer and reload metadata. [Kaggle output](https://www.kaggle.com/code/ankitanandi1/medpulse-hindi-kaggle/output?scriptVersionId=374419334)
- output/pdf/medpulse_report_draft.pdf and medpulse_model_card_draft.pdf: visually checked draft documents,2pages and1page.
- eval/runs/runtime_smoke_8_provenance: actual paired base/tuned smoke with identical retrieval. The three language QA inputs share one short source family; this is historical pre-Hindi evidence, not four-language performance or evidence that the tiny adapter improves the base model.
