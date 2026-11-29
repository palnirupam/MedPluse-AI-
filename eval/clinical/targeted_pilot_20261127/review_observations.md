# Targeted pilot development review, 27 November 2026

AI-assisted observations on 16 frozen synthetic cases. Human and clinical grades remain pending. Each case below has the ID prefix `target-dev-`. The five discharge notes each have English (`-en`) and Bengali (`-bn`) outputs. [Source notes and references](../../../data/clinical/targeted_pilot_20261127/dev.jsonl) · [Previous pilot outputs](before.json) · [New Kaggle outputs](kaggle_after.json)

## The six abbreviations

| Case | Previous → new expansion | Comparison with source |
| --- | --- | --- |
| `audio-continuity` (BD) | every 12 hours → twice daily | “Twice daily” matches the reference. The two times shown happen to be 12 hours apart. The older answer turned that observation into a fixed interval. |
| `outreach-tally` (BD) | every other day → three times daily | Both answers change the frequency. The note records one dose before work and one after work each day. The new answer would add a third daily dose. |
| `electronic-tray` (TDS) | three times daily → three times daily | Both match the three daily releases. |
| `festival-rota` (TDS) | twice daily → three times daily | The new answer accounts for all three recorded administrations, morning, noon and night. |
| `two-shift-total` (QID) | four times daily → four times daily | Both match two administrations on each of two shifts. |
| `dispenser-audio` (QID) | four times a day → four times daily | Both describe the four daily times. Only the new wording earned an exact match. |

## The five paired discharge notes

| Case stem | English output change | Bengali output change |
| --- | --- | --- |
| `swallowing-urgent` | The old draft copied the source. The new draft keeps Wednesday, and “If you can't swallow, go to the hospital right away” preserves the condition, destination and urgency. | Both parse, but neither conveys the Wednesday appointment or clearly says to return to the hospital immediately if unable to swallow. The new draft introduces “মঙ্গল রাত” in an incoherent first line. |
| `fever-strict` | The old draft copied the source. The new draft keeps the morning measurement, the strict “higher than 101°F” threshold and the instruction to call the clinic right away. | The old output was malformed. The new draft says “প্রতি দুপুরে” (every noon) for the morning measurement. It contains “101°F” and “বেশি” (higher), but the surrounding wording is garbled and the instruction to call immediately is missing. |
| `dressing-endpoint` | Both drafts keep the outer bandage on until Sunday evening and say to bring the instruction card on return. Their wording is identical. | The old output was malformed. The new draft repeats the same line three times, introduces “সোমবার রাতের সময়” (Monday night) in place of Sunday evening, and loses both the clear bandage instruction and the instruction to bring the card. |
| `redness-change` | Both keep the morning check and the instruction to call the surgery clinic if the red area spreads. The new draft uses “the same day” for “that day.” | Both outputs were malformed. The new generation ends inside a repeated string and yields no draft to grade. |
| `handover-form` | The old draft copied the source. The new draft retains Friday's deadline and keeping a copy at home, but changes the destination from “clinic desk” to “clinic office.” The source does not establish whether those are the same place. | The old output was malformed. The new draft introduces “বুধবার রাতে” (Wednesday night), loses the Friday deadline, and says to keep the form at home without specifying a copy. |

**What the demo would display.** Replaying both reports through the current guard gives 2/6 → 5/6 displayed abbreviation answers. The new guard replay withholds the incorrect outreach BD. The rule check sends all ten discharge requests to review before model inference for either checkpoint. Separately, the raw evaluator obtained 6/10 → 9/10 parseable discharge drafts. Its numeric check passed on all nine new drafts, including the Bengali timing errors above. [Guard replay code](../../../scripts/evaluate_targeted_clinical.py)
