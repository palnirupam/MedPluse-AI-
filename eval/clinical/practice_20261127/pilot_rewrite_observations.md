# Pilot discharge rewrites, 27 November 2026

AI-assisted development notes on the raw pilot outputs for two synthetic discharge notes, each requested in English and Bengali. Three of the four requests produced a draft. Human and clinical grading remain pending. Keep these observations out of `--grades`. [Source instructions](../dev.jsonl) · [Saved generations](../kaggle_pilot_dev.json) · [Review form](../kaggle_pilot_dev_review.jsonl)

| Case | What the source and draft say | Observation for the reviewer |
| --- | --- | --- |
| `rewrite-dev-check-after-rest-en` | Both say “Rest for 4 days.” and “Return for follow-up in 8 days.” | The draft copies both instructions verbatim. It preserves both actions and times, adds nothing, and leaves “follow-up” unexplained. The reference uses “check-up”, which accounts for the failed exact match. |
| `rewrite-dev-check-after-rest-bn` | “Rest for 4 days.” became “4 দিন নিয়ম করুন।” and “Return for follow-up in 8 days.” became “8 দিন পর পরীক্ষা করুন।” | Both numbers survive. The first line replaces rest with a vague instruction involving a rule or routine. The second tells the reader to check or examine after 8 days and omits the instruction to **return** for follow-up. The draft does not identify a particular test. |
| `rewrite-dev-demo-c-medication-en` | Both say “Take DemoMedC 1 tablet by mouth once daily for 8 days.” The source says “Return immediately if you have trouble breathing.” The draft says “Return immediately if you have a cough or fever.” | The drug, regimen and urgency survive. The draft adds cough and fever as triggers for immediate return and removes the breathing-difficulty trigger. The numeric check passed despite this substitution. |

**Fourth request.** For `rewrite-dev-demo-c-medication-bn`, the source is the same medication and return instruction as in the English case above. The saved generation repeats Bengali tablet wording and ends inside the JSON string. The evaluator recorded `invalid` with an empty draft. Count this case when reporting draft coverage. There is no emitted draft to grade for additions or omissions.
