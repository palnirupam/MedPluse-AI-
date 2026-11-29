# Bengali conditional call instructions

Three independent AI authors each wrote eight fictional notes requiring a Bengali draft and four controls requiring review. Each set was frozen before it was scored. The first and second revisions each displayed one correct draft on their respective unseen set. The remaining seven eligible notes in each round informed the next revision. The third author had no access to the earlier cases, code or outputs. The third set evaluates the resulting application on unseen wording. [First set](fresh.jsonl) · [Second set](second_fresh.jsonl) · [Third set](third_fresh.jsonl)

## Final unseen results

| Outcome | Original app | Updated app |
| --- | ---: | ---: |
| Eligible notes with a correct visible draft | 0/8 | 2/8 |
| Eligible notes withheld | 8/8 | 6/8 |
| Controls withheld as expected | 4/4 | 4/4 |
| Incorrect drafts displayed across all requests | 0/12 | 0/12 |

The two visible drafts came from source templates. One retained an immediate call to Nurse Reba for less than 100 mL collected in six hours. The other retained an immediate call to Dr Farida at or below 90 mmHg systolic, including exactly 90. Raw QuickMT preserved 7/8 eligible notes and translated all four controls. In the Nurse Reba note it rendered “straight away” as “directly,” which lost the urgency. Six eligible notes remained unsupported, including calls to clinics with proper names. Clinical review by a person is pending. [Original app and raw translations](third_before.json) · [Updated app](third_after.json) · [Independent guarded grades](guarded_review.md) · [Independent raw grades](raw_review.md)

The updated code reproduced 8/8 correct eligible drafts on the first development set and 5/8 on the second. Both replays withheld all four controls. These cases informed development. The final twelve source texts were distinct from the 345 earlier evaluation texts checked after normalization. [First development replay](first_replay.json) · [Second development replay](second_replay.json)

The live browser displayed the Nurse Reba draft and a separate cardiology-nurse call with a 20-minute deadline. Removing the temperature unit from the second source cleared the draft and showed the clinician review message. The CLI reproduced the Dr Farida result.

## Method and reproduction

Use the same local QuickMT weights with the original and revised guards. Run the real whole-note guard on each English source. For each displayed output, inspect the measured quantity and its context, literal value and unit, strict or inclusive comparison, who should be called and when, every other source instruction, and any unsupported addition. Score the entire note. Count any displayed draft on a review control as an incorrect display. Separately count withheld notes and whether a displayed draft came from QuickMT or a source-derived template. The acceptance criterion for this small experiment is a greater number of correct visible drafts than the baseline and zero incorrect visible drafts.

The runner verifies each data digest, records the model revision and source hashes, and keeps the original English next to the displayed Bengali. Raw model output is recorded separately for offline review. An English action-first note can place its call deadline before its threshold. The Bengali reference can put the threshold first. Reviewers check the number and unit attached to each action. The references are synthetic and the grading is AI-assisted.

Run the following commands from the repository root with pinned local weights and new output filenames.

```powershell
.\.venv\Scripts\python.exe -B -X utf8 eval/clinical/conditional_calls_20261128/check.py --output tmp/conditional_call_replay.json
.\.venv\Scripts\python.exe -B -X utf8 eval/clinical/conditional_calls_20261128/check.py --dataset second_fresh.jsonl --include-raw --output tmp/conditional_call_second_replay.json
.\.venv\Scripts\python.exe -B -X utf8 eval/clinical/conditional_calls_20261128/check.py --dataset third_fresh.jsonl --output tmp/conditional_call_third_replay.json
```
