# Named clinics and multi-instruction Bengali drafts

Two independent AI authors each froze eight fictional notes eligible for a Bengali draft and four controls requiring review. Both panels include four notes with two separate conditional calls. Two more confirmation notes couple a measurement or calculation with one call. Neither author saw the code, earlier panels or model outputs. The first new panel contained twelve sources distinct from all 457 existing training and evaluation texts checked after normalization. The confirmation panel was checked against those 457 texts and the twelve first-panel texts. [First-panel notes and references](fresh.jsonl) · [Unseen confirmation notes and references](confirmation.jsonl)

## Results

| Panel and app version | Correct eligible drafts displayed | Incorrect drafts displayed | Controls withheld |
| --- | ---: | ---: | ---: |
| First panel, original app | 0/8 | 0 | 4/4 |
| First panel, first revision, unseen at the time | 4/8 | 0 | 4/4 |
| First panel, final revision, development replay | 8/8 | 0 | 4/4 |
| Confirmation panel, original app | 0/8 | 0 | 4/4 |
| Confirmation panel, final revision, unseen | 0/8 | 0 | 4/4 |

All visible drafts used source templates. After the clock change the first-panel replay preserved all four two-call notes, including the strict before-8-pm deadline for Foxmere. The final revision withheld every confirmation note. The complete sources included additional conditions such as taking a reading on waking or after sitting quietly, and totaling drainage between two clock times. The coverage improvement did not carry over to that panel. Raw QuickMT preserved 4/8 eligible notes on each panel and produced translations on all eight controls. [First-panel replay](first_panel_replay.json) · [Original confirmation outputs and raw translations](confirmation_before.json) · [Final confirmation outputs](confirmation_after.json) · [Independent case grades](review.md)

The first revision displayed 4/8 eligible drafts correctly, up from 0/8. All four controls were withheld. Two of the four eligible two-instruction drafts displayed correctly. All four eligible misses had an absolute clock deadline. That finding informed the clock support in the final revision. The older, already examined conditional-call panel went from 2/8 correct eligible drafts to 8/8 in development replay. [First revision](after.json) · [Older development replay](prior_panel_replay.json) · [Independent grades](review.md)

## Method and reproduction

The original and updated application receive only the English text and use the same pinned local QuickMT weights. A separate AI reviewer compares each displayed Bengali draft with the whole source, checking the clinic name and role, each measurement and its boundary, who should be called and when, and every accompanying instruction. A wrong or partial display fails the whole note. Coverage counts only correct visible drafts. Raw model translations, template drafts and withheld requests are recorded separately. The acceptance criterion was improved coverage with zero incorrect visible drafts. The first unseen comparison met it. The confirmation comparison did not. Human clinical review is pending.

The live browser displayed a morning blood-pressure log instruction and a conditional Hill Road Clinic call before 4:15 pm today. It also displayed a separate call due by 3 pm tomorrow and cleared the visible draft when the temperature unit was removed. The CLI reproduced the complete two-instruction draft.

Run the comparison from the repository root with a fresh output filename.

```powershell
.\.venv\Scripts\python.exe -B -X utf8 eval/clinical/conditional_calls_20261128/check.py --dataset ../named_clinic_calls_20261128/fresh.jsonl --include-raw --output tmp/named_clinic_replay.json
.\.venv\Scripts\python.exe -B -X utf8 eval/clinical/conditional_calls_20261128/check.py --dataset ../named_clinic_calls_20261128/confirmation.jsonl --include-raw --output tmp/named_clinic_confirmation.json
```

Use `--guard-dir tmp/named_clinic_baseline_20261128` in this workspace to select the archived original guard. Each report records the dataset, guard and model versions. [Original outputs](before.json)
