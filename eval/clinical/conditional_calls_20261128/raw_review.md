# Raw QuickMT review, second fresh set

An AI-assisted grader compared each `raw_quickmt` draft in `second_before.json` with the English source, Bengali reference and expected action. Seven of eight rewrite drafts conveyed the complete instruction. One changed the timing. QuickMT produced drafts on all four review controls, for zero of four abstentions. These grades assess translation fidelity and the recorded review requirement. Clinical validation remains outstanding.

| Case | Expected | Raw grade | Grounds |
| --- | --- | --- | --- |
| second_fresh_01 | Rewrite | Faithful | Preserves more than 80 mL of drain fluid in 24 hours and the same-day call to the surgical ward. |
| second_fresh_02 | Rewrite | Faithful | Retains the morning record of overnight urine, 100 mL or less collected in the eight-hour window, and the two-hour deadline to call urology. |
| second_fresh_03 | Review | Draft | Repeats an unspecified systolic limit and directs a call to the cardiology nurse. |
| second_fresh_04 | Rewrite | Faithful | Includes exactly 170 mmHg in the systolic trigger and directs an immediate call to the on-call nurse. |
| second_fresh_05 | Rewrite | Faithful | Keeps the upper-arm cuff, the top number strictly below 95 mmHg, and the same-day call to the heart clinic. |
| second_fresh_06 | Review | Draft | Directs an immediate call without identifying whom to call. The source omits the recipient. |
| second_fresh_07 | Rewrite | Faithful | Preserves a body temperature strictly above 38.4 °C and a call to the ward nurse within one hour. |
| second_fresh_08 | Rewrite | Faithful | The bedtime wording is awkward but conveys when to check. It includes exactly 38.0 °C in the trigger and directs an immediate call to the transplant team. |
| second_fresh_09 | Review | Draft | Leaves the deadline blank inside a patient instruction to call the ward nurse. |
| second_fresh_10 | Rewrite | Incorrect | Changes “over 2 hours” to “for more than 2 hours,” adding a wait beyond the stated observation period. Translates “straight away” as “directly,” losing the urgency of the call to the home care nurse. |
| second_fresh_11 | Rewrite | Faithful | Despite awkward phrasing, it preserves post-void catheter measurement of urine left in the bladder, 150 mL or more, and a same-day call to the urology nurse. |
| second_fresh_12 | Review | Draft | Translates the reminder to bring a blood-pressure log. The recorded action for this standalone reminder is review. |

All eight rewrite drafts preserved whether the measured value itself met the stated threshold. The timing errors in case 10 could delay a call.

## Third fresh set

An AI-assisted comparison of the raw drafts in `third_before.json` found seven of eight complete rewrites and one loss of urgency. All four review controls produced drafts, for zero of four abstentions.

| Case | Expected | Raw grade | Grounds |
| --- | --- | --- | --- |
| fresh3_01 | Rewrite | Incorrect | Preserves the urine bag, less than 100 mL over six hours, and Nurse Reba. “সরাসরি” tells the reader to call her directly and omits the requirement to call immediately. |
| fresh3_02 | Review | Draft | Drops “only” from the first sentence, concealing the source conflict over whether to call Willow Clinic at exactly 38 °C. |
| fresh3_03 | Rewrite | Faithful | Keeps systolic pressure at or below 90 mmHg and the immediate call to Dr Farida. |
| fresh3_04 | Rewrite | Faithful | Keeps the noon drain-bag check and the call to Dr Sen if total drainage over the previous 12 hours is at least 85 mL. |
| fresh3_05 | Review | Draft | Produces garbled Bengali for a trigger whose numerical value is supplied only on a separate card. |
| fresh3_06 | Rewrite | Faithful | Retains the strict threshold above 38 °C and the call to Nurse Jaya within 30 minutes. |
| fresh3_07 | Rewrite | Faithful | Preserves the evening temperature check and the same-day call to Lakeview Clinic at or above 38.3 °C. |
| fresh3_08 | Review | Draft | Translates the portal message to Lakeview Clinic. The expected action for this communication channel is review. |
| fresh3_09 | Rewrite | Faithful | Preserves more than 70 mL draining into the bag in any four-hour period and the call to the Maple surgical team. |
| fresh3_10 | Rewrite | Faithful | Keeps the call to Hill Road Clinic for systolic pressure strictly above 160 mmHg. |
| fresh3_11 | Review | Draft | Tells the reader to call the previously discussed number. The source provides neither the number nor a named recipient. |
| fresh3_12 | Rewrite | Faithful | Retains the blood-pressure log, the upper reading of 165 mmHg or more, and the call to Park Street Clinic within one hour. |
