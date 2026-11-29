# Kaggle comparison after 60 additional training steps

These AI-assisted observations compare the parent and continued adapters' raw responses on the same 16 synthetic development requests. Both Kaggle reports record a Tesla T4 and the same dataset SHA-256. The application’s source-template fallback was outside this evaluation. There were no human grades for either model. [English sources and draft references](../../../../data/clinical/targeted_pilot_20261127/dev.jsonl) · [Parent outputs](parent_targeted16.json) · [Continued outputs](continued_targeted16.json)

**Abbreviations.** Exact matches rose from 5/6 to 6/6. In `target-dev-outreach-tally`, the source records one BD dose before work and one after work each day. The parent said “three times daily” and the continued adapter said “twice daily.” Both models gave the reference expansions on the other five cases.

**English rewrites.** Both adapters produced five drafts. Both kept the Wednesday appointment and immediate hospital return for inability to swallow, the morning measurement and strict threshold above 101°F for an immediate clinic call, the outer-bandage restriction through Sunday evening and the instruction card, and the same-day surgery-clinic call for spreading redness. On the form-handover note the continued adapter copied the source verbatim, restoring “clinic desk” where the parent substituted “clinic office.” Both kept the Friday deadline and the copy at home.

**Bengali rewrites.** Each adapter produced four parseable drafts for five requests. All five Bengali cases are below. The case IDs use the prefix `target-dev-` and suffix `-bn`.

| Case | Source instruction and comparison |
| --- | --- |
| `swallowing-urgent` | Keep the Wednesday appointment and return to hospital immediately if unable to swallow. The parent introduced “মঙ্গল রাত” and lost the clear trigger and urgency. The continued draft includes “সঙ্গে সঙ্গে” and an apparent, misspelled reference to hospital, but gives an unintelligible weekday and changes inability to swallow to garbled wording about difficulty eating. |
| `fever-strict` | Measure temperature in the morning and call the clinic immediately above 101°F. The parent changed morning to noon. The continued draft recovers “সকালে তাপমাত্রা মাপুন” and includes “101°F বেশি হলে”, but ends with “ক্লিনিকে সর্বাধিকতম করুন”, which gives no intelligible instruction to call immediately. |
| `dressing-endpoint` | Leave the outer bandage on until Sunday evening and bring the instruction card on return. The parent repeated a Monday-night line. The continued draft introduces “সঙ্গে সঙ্গে” and “সকালে”, loses the Sunday-evening endpoint and adds “বাতাসের কারণে” (because of the wind) to the return instruction. The source gives no wind-related condition. |
| `redness-change` | Inspect the skin around the wound each morning and call the surgery clinic the same day if redness spreads. Both models repeated text and ended inside a JSON string. Neither produced a Bengali draft for review. |
| `handover-form` | Submit the form to the clinic desk by Friday and keep a copy at home. The parent introduced Wednesday night and said to keep the form. The continued draft mentions a copy and home, but says “বৃহস্পতির রাতে” (apparently Thursday night) and omits the desk. Neither preserves the Friday deadline. |

Both runs passed the numeric-token check on nine of ten rewrite requests, including all four parseable Bengali drafts. That check does not detect the changed weekday or lost call instruction documented above. Clinical factual consistency and omission rates remain unmeasured.
