# Bengali timing pilot, 28 November 2026

This local development experiment continues the 36-step Qwen3-1.7B adapter used by the demo. It uses the existing 60-step QLoRA schedule, seed 17, and a fresh optimizer. Forty steps use Bengali rewrites. Twenty rehearse English rewrites and abbreviation expansion. The training inputs are new fictional timing examples, the corrected 37-row synthetic training file, and 20 published MeDAL training rows. The synthetic references are AI-authored and await human review.

The new development set was written separately from the new training set. Four fictional notes call for a Bengali rewrite and two call for review. Both adapters receive the same English text and clinical prompt with greedy decoding. For each rewrite, compare the time, condition and requested action against the source. Record incomplete responses and inspect the two review decisions. Report raw generations and the outputs shown by the demo guard separately. The four previously inspected temperature variants provide an additional regression check. Their scores describe one familiar sentence pattern.

Run from the repository root using the local ML environment and cached model weights.

```powershell
python scripts/train_clinical.py --bengali-pilot-from models/clinical_kaggle_pilot --train data/clinical/bengali_timing_pilot_20261128/train.jsonl data/clinical/bengali_medication_labels_20261128/train.jsonl tmp/hf_medal_clinical_train/train.jsonl --dev eval/clinical/bengali_timing_pilot_20261128/dev.jsonl --test eval/clinical/scope_test.jsonl --seed 17 --output models/clinical_bengali_timing_pilot_20261128
```

The trainer checks the historical development scope-challenge file for split overlap. Only training rows enter optimizer batches. See the [MeDAL source and digest](../../../data/clinical/sources/hf_medal_train.json).

The RTX 3050 run completed all 60 updates and reproduced the same two probe outputs after saving and reloading. All 16 new training notes appeared in the schedule, accounting for 30 updates. The corrected DemoMedA and DemoMedB references appeared in three updates combined. SHA-256 verification covered both adapters, the training inputs and the frozen six-case file. Its digest was `827ce9feb402aa6daddec0323e402e3aa692ae5e0e0716613a3593ecf3ba3638`. The training and development files had distinct normalized source notes and no identical annotated source instructions. Both contain an urgent-call example involving 38.3°C. [Training metadata](../../../models/clinical_bengali_timing_pilot_20261128/training_metadata.json)

For bilingual clinical review, compare each English instruction with the proposed Bengali and record any changed or missing detail and its correction. The sheet covers all 22 Bengali training notes used in the run. The reviewer and date fields are blank. [Training review sheet](../../../data/clinical/bengali_timing_pilot_20261128/bengali_review.csv)

## Results

| On the six new notes | 36-step demo adapter | After 60 additional steps |
| --- | --- | --- |
| Complete raw drafts on the four requested rewrites | 0/4 | 0/4 |
| Explicit raw requests for review on the two controls | 0/2 | 0/2 |
| Requests deferred before inference in the demo replay | 6/6 | 6/6 |

All four requested rewrites produced incomplete model responses under the same 512-token limit. In one raw fragment the source specified 9:10 tonight and the continued adapter wrote 9:10 this morning. For the conflicting appointment times it produced complete JSON but called both times morning. The guard replay displayed no text from either adapter on these six cases. Human additions and omissions have no grades. [Six-case comparison](comparison.json) · [Parent raw output](parent.json) · [Continued raw output](continued.json)

In the four previously examined temperature cases the parent wrote noon every time. The continued adapter wrote morning every time. This corrected the daypart on the two morning cases and left both evening cases wrong. The demo replay used its source templates for all four. These observations apply to one sentence pattern. The new adapter remains an experiment. [Four-case regression comparison](prior_four_comparison.json)
