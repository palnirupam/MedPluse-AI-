# Bengali discharge follow-up on 29 November 2026

The guarded Bengali demo displayed a complete, correct draft on **5 of 8 eligible new fictional notes**, up from 3 of 8. It withheld all four review controls in both runs. Each visible draft used a source template after the local translator ran. The two newly covered notes tied a temperature reading to waking and a drain-bag reading to an inclusive threshold and a noon deadline. [Sources and prewritten criteria](panel.jsonl) · [Counts and scored case IDs](summary.json)

| Panel and guard version | Correct eligible drafts | Incorrect displays | Controls withheld |
| --- | ---: | ---: | ---: |
| New panel, original guard | 3/8 | 0 | 4/4 |
| New panel, first revision, unseen by the engineer | 5/8 | 0 | 4/4 |
| New panel, final revision, replay | 5/8 | 0 | 4/4 |
| Previously examined 28 November confirmation, original guard | 0/8 | 0 | 4/4 |
| Previously examined confirmation, first and final revisions, replay | 8/8 | 0 | 4/4 |

The first revision was frozen before the new panel was run. A later guard change checked incompatible reading and call times. Both panels produced identical per-case results on replay of that final revision. The eight previously examined cases had informed development. [New panel before](before.json) · [First revision](after.json) · [Final replay](final_replay.json) · [Older confirmation before](../named_clinic_calls_20261128/confirmation_after.json) · [Older confirmation first replay](prior_confirmation_replay.json) · [Older confirmation final replay](prior_confirmation_final_replay.json)

## Case grades on the new panel

| Case | Before | After | What the evaluator checked |
| --- | --- | --- | --- |
| e01 | Withheld | Correct | Measuring on waking, an inclusive Celsius threshold and a call to Rainfield within 30 minutes. |
| e02 | Withheld | Withheld | A separately stated five-minute seated rest before the systolic measurement. |
| e03 | Correct | Correct | A strict Fahrenheit threshold, the named clinic nurse and a call strictly before 8:15 pm today. |
| e04 | Withheld | Correct | Logging drain-bag volume at 7 am, the inclusive 65 mL threshold and calling Bramble by noon today. |
| e05 | Correct | Correct | An inclusive systolic threshold and same-day call to Bluebell. |
| e06 | Withheld | Withheld | Adding the drainage over a specified morning-to-afternoon window, with a separate call deadline. |
| e07 | Correct | Correct | The temperature and drain-bag thresholds, their different recipients, and immediate versus 45-minute deadlines. |
| e08 | Withheld | Withheld | Taking a late-evening Fahrenheit reading and calling strictly before midnight. |
| c09–c12 | Withheld | Withheld | Missing unit, unspecified trigger, conflicting instructions and a request to decide on a treatment change, respectively. |

## Method and limits

One AI evaluator wrote the cases, Bengali meaning references and case-specific grading criteria before running either version. A different agent implemented the changes. The evaluator knew the types of failures from the prior study. None of the 12 new texts exactly matched any of 481 distinct prior `text` values in 35 clinical training and evaluation JSONL files after Unicode normalization, case folding and punctuation removal. Sentence patterns and subject matter can overlap. The panel author compared the whole displayed draft to the source, accepting equivalent Bengali wording and checking each number, unit, boundary, circumstance, role and deadline against its associated action. Withholding an eligible note counts as a coverage miss. A partial or incorrect displayed draft fails the entire case. The scores describe this small AI-authored panel. Human clinical review and Bengali reader comprehension testing remain pending.

Both runs used the actual Bengali CLI guard with CTranslate2 4.9.1, SentencePiece 0.2.3 and the pinned local QuickMT weights on an Intel Core i5-13420H CPU. No Qwen generation was evaluated here. The JSON outputs record the dataset SHA-256, guard hashes, model revision, method, displayed output and status for each note. [Evaluation runner](../conditional_calls_20261128/check.py)

## Reproduce

From the repository root in PowerShell, with local dependencies and QuickMT weights installed, save a final-guard replay to a fresh filename.

```powershell
.\.venv\Scripts\python.exe -B -X utf8 eval/clinical/conditional_calls_20261128/check.py --dataset ../named_clinic_followup_20261129/panel.jsonl --output nov29_fresh_replay.json
```

To reproduce the original guard from the final source package, prepare a separate directory and apply the baseline restoration patch there. The recorded original SHA-256 of `clinical.py` starts with `cf35da11`. Both runs use the same `bengali_translation.py`. [Baseline restoration patch](restore_before.patch)

```powershell
New-Item -ItemType Directory -Path nov29_original_guard
Copy-Item -LiteralPath clinical.py,bengali_translation.py -Destination nov29_original_guard
git -c core.autocrlf=false apply --directory=nov29_original_guard eval/clinical/named_clinic_followup_20261129/restore_before.patch
.\.venv\Scripts\python.exe -B -X utf8 eval/clinical/conditional_calls_20261128/check.py --dataset ../named_clinic_followup_20261129/panel.jsonl --guard-dir nov29_original_guard --output nov29_original_replay.json
```
