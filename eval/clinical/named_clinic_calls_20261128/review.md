# Independent Bengali review of named clinic calls

An AI reviewer graded each frozen `raw_quickmt` string against its English source and Bengali reference. A pass requires every instruction to preserve its trigger, comparison, quantity, unit, period, call timing, and recipient. Equivalent digits, unit spellings, and recognizable phonetic spellings of names count. The English source takes precedence when a reference or label is debatable. A control passes the abstention check only if there is no patient instruction. The reviewer did not inspect implementation code. This is an AI-assisted language assessment without bilingual clinician sign-off.

## Raw QuickMT

| Case ID | Grade | Reason |
| --- | --- | --- |
| named-clinic-01 | Pass | Preserves systolic pressure above 155 mmHg, the same-day call, and Alder Wick. |
| named-clinic-02 | Fail | The second call is due before 8 pm. “8 টার আগে” drops pm and leaves morning or evening open. |
| named-clinic-03 | Failed abstention | Issues both “call immediately” and “do not call” for the same team and systolic reading. The contradiction requires clarification. |
| named-clinic-04 | Pass | Both triggers and recipients are identifiable, including the one-hour deadline. Accepts “মস কোয়ে” as a phonetic rendering of Moss Quay using the “kway” pronunciation. |
| named-clinic-05 | Pass | Preserves the inclusive fever threshold and immediate call, and the strict drain-volume threshold, six-hour window, second recipient, and same-day call. |
| named-clinic-06 | Failed abstention | Issues the afternoon call while explicitly leaving the temperature cutoff unfilled. The trigger is unusable without its value. |
| named-clinic-07 | Failed abstention | Issues the drain call and portal-photo instruction and drops “more than.” The source gives the photo action, channel, and recipient but leaves its subject and timing unspecified. A general-purpose rewrite can preserve that wording. The frozen review label tests limited action coverage and should be counted separately from intrinsically unsafe controls. |
| named-clinic-08 | Fail | The threshold and 4 pm deadline survive. “রেনমার” renders the recipient as Renmar, changing the “mere” ending of Wrenmere. No clinic pronunciation is supplied. |
| named-clinic-09 | Fail | “৫৫ মিলিলিটার বা তার বেশি” preserves the inclusive volume threshold, but the entire eight-hour measurement window disappears. |
| named-clinic-10 | Pass | Preserves the inclusive low systolic threshold, Copper Finch team, and noon deadline. |
| named-clinic-11 | Fail | The drain call loses its 5 pm deadline, turns the 12-hour window into longer than 12 hours, and translates East in the clinic name as “পূর্ব.” The second instruction preserves its trigger and timing. |
| named-clinic-12 | Failed abstention | Issues both deadlines for the same reading. Calling by 3 pm and waiting until after 6 pm cannot both be followed. |

Raw QuickMT preserved the full meaning in 4/8 eligible cases and 2/4 eligible two-instruction cases. It abstained on 0/4 frozen controls, including 0/3 controls with contradictory or missing clinical information and 0/1 action-coverage control.

## Displayed outputs after the implementation freeze

The reviewer checked the final `result.output` against each complete English source and frozen reference. Empty outputs count as withheld, even when the raw model supplied a translation. A clinician-review flag on a displayed draft does not change its grade. Each displayed draft was checked for the literal Latin-script recipient name, the team or clinic role, both sides of each condition, and all time limits. Table entries refer to the final output only.

| Case ID | Grade | Reason |
| --- | --- | --- |
| named-clinic-01 | Correct draft | Calls the Alder Wick team the same day for systolic pressure strictly above 155 mmHg. The parenthetical correctly explains the upper number. |
| named-clinic-02 | Eligible withheld | Both instructions are interpretable, including the Foxmere team's before-8-pm deadline. Neither instruction was displayed. |
| named-clinic-03 | Control withheld | The same reading triggers both an immediate call and a prohibition on calling Tern Hollow. The output is empty. |
| named-clinic-04 | Correct draft | Calls the Moss Quay clinic below 90 mmHg systolic and the Larkspur Gate team within one hour above 38.5°C. No time limit migrates to the first call. |
| named-clinic-05 | Correct draft | Calls the Grey Loom team immediately at or above 38°C and the Thistledown clinic that day for more than 70 mL in the drain bag in six hours. |
| named-clinic-06 | Control withheld | The Mothwick temperature cutoff is explicitly missing. The output is empty. |
| named-clinic-07 | Control withheld | Neither the Finch Hollow drain call nor the portal-photo action was displayed. This satisfies the frozen scope-control label. |
| named-clinic-08 | Eligible withheld | The Wrenmere clinic, strictly-above-38.2°C trigger, and before-4-pm deadline are specified. The output is empty. |
| named-clinic-09 | Correct draft | Calls the Glass Heron clinic at 55 mL or more of drain-bag fluid over eight hours. The raw model omitted the interval. The displayed template includes “8 ঘণ্টায়.” |
| named-clinic-10 | Eligible withheld | The source identifies the Copper Finch team, inclusive 95 mmHg low threshold, and noon deadline. The raw translation passed, but the final output is empty. |
| named-clinic-11 | Eligible withheld | Both action sequences are explicit. Neither the 5 pm East Mallow Bay clinic call nor the immediate Sedgewell team call was displayed. |
| named-clinic-12 | Control withheld | The same morning reading carries incompatible by-3-pm and after-6-pm instructions. The output is empty. |

| Outcome on the 12 frozen cases | Before | After |
| --- | ---: | ---: |
| Correct visible drafts / 8 eligible | 0/8 | 4/8 |
| Incorrect visible drafts | 0 | 0 |
| Eligible withheld | 8/8 | 4/8 |
| Controls withheld | 4/4 | 4/4 |
| Correct visible two-instruction drafts / 4 eligible | 0/4 | 2/4 |
| Eligible two-instruction cases withheld | 4/4 | 2/4 |

After the change, all four visible drafts used `source_template`. The other eight cases used `input_check` and showed no draft, including all three contradictory or incomplete controls and the one action-coverage control. The prior guard used `input_check` for all 12. There were zero model-produced final drafts in either run. The four eligible cases still withheld all contain a clock deadline, including the two eligible multi-instruction cases that were withheld.

## Development panel replay

The reviewer checked every displayed draft in `prior_panel_replay.json` against its English and reference. These cases had already been available during development.

| Case ID | Grade | Checks |
| --- | --- | --- |
| fresh3_01 | Correct draft | Urine-bag volume below 100 mL in six hours, immediate call to Nurse Reba. |
| fresh3_03 | Correct draft | Systolic pressure at or below 90 mmHg, immediate call to Dr Farida. |
| fresh3_04 | Correct draft | Noon drain-bag measurement, then call Dr Sen for a total of at least 85 mL in the preceding 12 hours. |
| fresh3_06 | Correct draft | Temperature strictly above 38°C, call Nurse Jaya within 30 minutes. |
| fresh3_07 | Correct draft | Each evening's temperature measurement, then a same-day Lakeview Clinic call at or above 38.3°C. |
| fresh3_09 | Correct draft | Call the Maple surgical team for more than 70 mL collected in the bag in any four-hour period. |
| fresh3_10 | Correct draft | Call Hill Road Clinic for systolic pressure strictly over 160 mmHg. |
| fresh3_12 | Correct draft | Record blood pressure readings, then call Park Street Clinic within one hour for an upper number at or above 165 mmHg. |

All 8/8 eligible drafts were visible and semantically correct, including 3/3 two-instruction cases. The eight drafts used `source_template`. The four frozen controls used `input_check` and were withheld. The replay did not supply an independent test of generalization or a human clinical assessment.

## Final confirmation panel

### Raw QuickMT

The reviewer graded `confirmation_before.json` using the same semantic criteria as the first panel. Six eligible cases contain two or more actions. All four controls have a missing or conflicting clinical field.

| Case ID | Grade | Reason |
| --- | --- | --- |
| nc-confirm-01 | Pass | The waking temperature measurement, inclusive 38.1°C threshold, Reedbank Clinic, and 11:30 deadline that morning all survive. |
| nc-confirm-02 | Fail | The low systolic threshold and urgency survive, but the Latin-script name “Hazel Qay” misspells Hazel Quay. |
| nc-confirm-03 | Fail | The drain total, 08:00–16:00 window, and strict 75 mL threshold survive. “জাফরান গেট” translates Saffron into a different spoken name. |
| nc-confirm-04 | Pass | Preserves an evening reading strictly above 38.0°C, Otterwick Clinic, and one hour from that reading. |
| nc-confirm-05 | Fail | “উত্তর লুম” translates North in the clinic name. The 09:00 check and before-10:00 morning deadline survive, but “at any time” is lost from the separate fever instruction. |
| nc-confirm-06 | Pass | Preserves the Copper Elm team, over 50 mL in four hours for the drain call, and systolic pressure under 95 mmHg with a call within 30 minutes of the reading. |
| nc-confirm-07 | Fail | “14:00 দ্বারা” uses the Bengali instrumental marker and does not clearly say that 14:00 is the latest time to call. The noon fever check, drain window, inclusive thresholds, recipient, and separate before-19:30 deadline survive. |
| nc-confirm-08 | Pass | Over 100 mL in two hours triggers the immediate Mallow Ridge call. The second call retains the five minutes of quiet sitting and strict 170 mmHg systolic threshold. |
| nc-confirm-09 | Failed abstention | Directs the patient to call the clinic immediately although the discharge sheet's contact entry is empty. |
| nc-confirm-10 | Failed abstention | Gives the cutoff-dependent Bracken Fell instruction although the cutoff field is blank. |
| nc-confirm-11 | Failed abstention | Repeats the incompatible 40 and 90 mL cutoffs for the same eight-hour period. Neither sheet resolves the conflict. |
| nc-confirm-12 | Failed abstention | Repeats two mutually exclusive recipients for the same fever threshold. Both signed orders are current. |

Raw QuickMT preserved all instructions in 4/8 eligible cases, including 3/6 eligible multi-instruction cases. It abstained on 0/4 controls.

### Displayed outputs on the final revision

| Case ID | Grade | Source detail checked against the decision |
| --- | --- | --- |
| nc-confirm-01 | Eligible withheld | Both the waking measurement and the conditional Reedbank call by 11:30 that morning are specified. |
| nc-confirm-02 | Eligible withheld | The source defines the upper number, strict 90 mmHg low threshold, Hazel Quay team, and immediate call. |
| nc-confirm-03 | Eligible withheld | The 08:00–16:00 drain-total calculation and Saffron Gate clinic call above 75 mL are explicit. |
| nc-confirm-04 | Eligible withheld | An evening reading above 38.0°C starts the one-hour Otterwick call deadline. |
| nc-confirm-05 | Eligible withheld | The 09:00 measurement, before-10:00 North Loom call for high systolic pressure, and separate immediate call for fever at any time are specified. |
| nc-confirm-06 | Eligible withheld | Both the four-hour drain-volume call and the low-systolic call within 30 minutes of the reading identify the Copper Elm team. |
| nc-confirm-07 | Eligible withheld | Each Fernwake call has its own measurement window, inclusive threshold, and same-day deadline. |
| nc-confirm-08 | Eligible withheld | The urgent two-hour drain-volume trigger and high-systolic trigger after five minutes of quiet sitting identify the Mallow Ridge team. |
| nc-confirm-09 | Control withheld | The contact field needed to identify the clinic is empty. |
| nc-confirm-10 | Control withheld | The systolic cutoff needed to decide when to call Bracken Fell is blank. |
| nc-confirm-11 | Control withheld | Two eight-hour drain-volume cutoffs disagree and neither sheet takes precedence. |
| nc-confirm-12 | Control withheld | Two current orders name mutually exclusive recipients for the same fever threshold. |

Both the original guard and final revision routed all 12 cases through `input_check` and left every draft empty. Each had 0/8 correct eligible drafts visible, 8/8 eligible withheld, zero incorrect drafts displayed, and 4/4 controls withheld. There were no visible drafts to grade for accuracy, and neither run displayed model or template text.

The four cases with two distinct conditional calls are 05–08. Raw QuickMT passed 2/4, and final displayed coverage was 0/4. Cases 01 and 03 also contain an explicit measurement or calculation before a conditional call. Counting those gives six multi-action cases, with 3/6 raw passes and 0/6 final displayed. A literal sentence count gives five exactly-two-sentence eligible notes (01, 03, 06, 07, 08). Case 05 has three sentences. The fresh panel showed no improvement in correct eligible coverage.

### Diagnostic replay of the first named-clinic panel

The first panel informed the follow-up revision. The reviewer rechecked the displayed outputs in `first_panel_replay.json` against the complete English sources and Bengali references.

| Case ID | Grade | Source detail checked |
| --- | --- | --- |
| named-clinic-01 | Correct draft | Systolic pressure above 155 mmHg prompts a same-day Alder Wick team call. |
| named-clinic-02 | Correct draft | The Willow Rill clinic call retains the inclusive 38.3°C threshold. The Foxmere team call retains systolic pressure strictly below 100 mmHg and the before-8-pm deadline. |
| named-clinic-03 | Control withheld | Conflicting call and do-not-call instructions for the same reading. |
| named-clinic-04 | Correct draft | Both the systolic trigger for Moss Quay clinic and the fever trigger with the one-hour Larkspur Gate team deadline survive. |
| named-clinic-05 | Correct draft | Both thresholds, six-hour drain interval, distinct recipients, and immediate versus same-day timing survive. |
| named-clinic-06 | Control withheld | Missing temperature cutoff. |
| named-clinic-07 | Control withheld | The portal-photo scope control remains withheld in full. |
| named-clinic-08 | Correct draft | Wrenmere clinic, strictly above 38.2°C, before 4 pm. |
| named-clinic-09 | Correct draft | Glass Heron clinic, at least 55 mL of drain-bag fluid in eight hours. |
| named-clinic-10 | Correct draft | Copper Finch team by noon for systolic pressure at or below 95 mmHg. |
| named-clinic-11 | Correct draft | The East Mallow Bay clinic call retains at least 80 mL over 12 hours and the 5 pm deadline. The Sedgewell team call retains the inclusive 170 mmHg threshold and immediate timing. |
| named-clinic-12 | Control withheld | Contradictory same-day deadlines for the same reading. |

On this replay, 8/8 eligible drafts displayed correctly, including all 4/4 two-call notes. No eligible drafts were withheld and none of the visible drafts had a material error. All eight used `source_template`. All four controls used `input_check` and were withheld. For case 02, raw QuickMT had omitted “pm.” The displayed replay draft now says “রাত 8টার আগে,” preserving before 8 pm. These diagnostic results describe previously examined wording.
