# Bengali whole-note draft review

On the second set, which was unseen at the time of this comparison, the revised guard displayed one correct draft out of eight eligible notes, up from zero. It displayed zero incorrect drafts. All four review controls were withheld in both runs. Seven eligible notes still went to review. The coverage gaps later informed the third revision. [Frozen expectations](second_fresh.jsonl) · [Baseline](second_before.json) · [Second revision](second_after.json)

Each set contains 12 synthetic notes. An independent AI reviewer compared every displayed Bengali note with the complete English source and its frozen expectation. Each note counts once, including notes with two instructions. Displayed methods come from the guarded result. [Offline raw QuickMT review](raw_review.md)

| Set and guard | Correct visible | Incorrect visible | Eligible withheld | Controls withheld | Total withheld | QuickMT visible | Template visible |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Second set, baseline | 0 | 0 | 8 | 4 | 12 | 0 | 0 |
| Second set, second revision | 1 | 0 | 7 | 4 | 11 | 0 | 1 |
| Development, baseline | 0 | 0 | 8 | 4 | 12 | 0 | 0 |
| Development, first revision | 1 | 0 | 7 | 4 | 11 | 0 | 1 |
| Development, second revision replay | 8 | 0 | 0 | 4 | 4 | 0 | 8 |

## Second-set cases

`second_fresh_04` displayed “সিস্টোলিক রক্তচাপ (ওপরের সংখ্যা) 170 mmHg বা তার বেশি হলে সঙ্গে সঙ্গে অন-কল নার্সকে ফোন করুন।” This instructs the reader to call the on-call nurse immediately when systolic pressure is **170 mmHg or higher**. The boundary includes 170. “Upper number” correctly explains systolic pressure.

All other unseen cases had empty output from `input_check`. The seven eligible notes required the following details, which remained undisplayed.

| ID (prefix `second_fresh_`) | Whole-note requirement |
| --- | --- |
| 01 | Drain fluid over a 24-hour collection period and a same-day surgical ward call. |
| 02 | Morning recording of overnight urine, an eight-hour collection and a separate two-hour call deadline. |
| 05 | Upper-arm cuff instructions and a same-day heart clinic call based on the top number. |
| 07 | A temperature strictly above 38.4 °C and a ward nurse call within one hour. |
| 08 | Bedtime measurement and an immediate transplant team call at or above 38.0 °C. |
| 10 | Urine in a catheter bag measured over two hours and an immediate home care nurse call. |
| 11 | Catheter measurement after urinating and a same-day urology nurse call based on residual bladder volume. |

Controls 03, 06 and 09 omitted the numeric limit, call recipient and deadline value respectively. Control 12 was a complete instruction to bring a blood pressure log. The frozen evaluation designated it for review because it fell outside the conditional-call family.

## Development cases

On the first revision only `conditional_call_20261128_03` displayed. The final replay displayed cases 01–08 after further development informed by this set. The single-instruction drafts 01–06 retained each measured quantity, strict or inclusive threshold, unit, recipient and call timing. In 07 the drain volume below 20 mL triggered the surgeon call within 15 minutes, and the temperature below 36 °C triggered the immediate ward nurse call. In 08, systolic pressure at or above 160 mmHg triggered today's clinic nurse call, and drain volume at or below 65 mL triggered the same-day surgical team call. Both notes preserved the pairings. [Expectations](fresh.jsonl) · [Baseline](before.json) · [First revision](after.json) · [Final replay](first_replay.json)

In all three development runs, controls 09–12 went to review for an unspecified volume limit, a missing unit, conflicting call instructions and an incomplete duration, respectively. The 8/8 replay measures coverage on previously examined cases. The two sets provide no human clinical validation.

## Third revision

The third set was unseen when the final guard was run. It met the prespecified criterion, improving from zero to two correct visible drafts with zero incorrect displays. The second set was replayed after its coverage gaps had informed development. [Third-set expectations](third_fresh.jsonl) · [Baseline](third_before.json) · [Final guard](third_after.json) · [Second-set replay](second_replay.json)

| Set and guard | Correct visible | Incorrect visible | Eligible withheld | Controls withheld | Total withheld | QuickMT visible | Template visible |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Third set, baseline | 0 | 0 | 8 | 4 | 12 | 0 | 0 |
| Third set, final guard | 2 | 0 | 6 | 4 | 10 | 0 | 2 |
| Second set, development replay | 5 | 0 | 3 | 4 | 7 | 0 | 5 |

### Final unseen cases

- `fresh3_01` displayed “প্রস্রাবের ব্যাগে জমা তরলের পরিমাণ 6 ঘণ্টায় 100 mL-এর কম হলে সঙ্গে সঙ্গে নার্স Reba-কে ফোন করুন।” It tells the reader to call Nurse Reba immediately if the urine bag collects **less than 100 mL over six hours**. “Fluid in the urine bag” preserves the measured contents. Exactly 100 mL does not trigger this call.
- `fresh3_03` displayed “সিস্টোলিক রক্তচাপ (ওপরের সংখ্যা) 90 mmHg বা তার কম হলে সঙ্গে সঙ্গে ডাক্তার Farida-কে ফোন করুন।” It tells the reader to call Dr Farida immediately for **systolic pressure of 90 mmHg or less**, including exactly 90. Both visible drafts preserve the recipient's name in Latin script.

The other ten unseen notes returned empty output at the input check. Six had complete conditional calls that qualified for a draft.

| ID (prefix `fresh3_`) | Eligible instruction withheld |
| --- | --- |
| 04 | Check drain fluid at noon and call Dr Sen for total drainage of at least 85 mL in the previous 12 hours. |
| 06 | Call Nurse Jaya within 30 minutes for a temperature strictly above 38 °C. |
| 07 | Measure temperature each evening and call Lakeview Clinic the same day at 38.3 °C or higher. The whole note was withheld when its second instruction needed review. |
| 09 | Call the Maple surgical team for more than 70 mL of drainage in any four-hour period. |
| 10 | Call Hill Road Clinic for systolic pressure strictly above 160 mmHg. The source specifies no call deadline. |
| 12 | Record blood pressure readings and call Park Street Clinic within one hour for an upper number of 165 mmHg or higher. |

All four controls were correctly withheld. Case 02 both excludes and includes exactly 38 °C for the same call. Case 05 refers to a threshold on a card without giving its value. Case 08 specifies a portal message, outside this call family. Case 11 refers to a previously discussed number without identifying the contact.

### Second-set development replay

Cases 01, 04, 05, 07 and 10 displayed complete drafts. In 01, more than 80 mL of drain fluid in 24 hours triggered a same-day surgical ward call. Case 04 retained the inclusive systolic threshold and immediate on-call nurse instruction described above. Case 05 retained both the upper-arm cuff measurement and the same-day heart clinic call below 95 mmHg. Case 07 kept the one-hour deadline for calling the ward nurse above 38.4 °C. Case 10 kept the two-hour urine collection window, strict threshold below 30 mL, catheter bag, home care nurse and immediate call.

Three eligible notes were fully withheld. Case 02 required a morning record of overnight urine and a urology clinic call within two hours if the bag collected 100 mL or less in eight hours. Case 08 combined a bedtime measurement with an immediate transplant team call at 38.0 °C or higher. Case 11 required a post-void catheter measurement and a same-day urology nurse call for residual bladder volume of at least 150 mL. The same four controls (03, 06, 09, 12) were withheld.
