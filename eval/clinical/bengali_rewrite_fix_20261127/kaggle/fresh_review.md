# Bengali checkpoint comparison on nine development notes

The parent and continued adapters ran on the same nine fictional English notes. With the strict JSON parser, the parent produced Bengali drafts for **3 of 7** supported rewrites and the continuation for **5 of 7**. Allowing a JSON fence gave the same statuses. Both adapters produced **0 of 2** expected `needs_review` responses on the controls. The observations below compare raw generations with the source. Public demo templates and clinician grades are outside these counts. [Inputs](../dev.jsonl) · [Parent generations](parent_fresh9.json) · [Continued generations](continued_fresh9.json)

## Seven supported rewrites

| Source instruction | Parent | Continued |
| --- | --- | --- |
| Return to the clinic within 5 days for another swab | Starts with the deadline and clinic, then repeats words until the JSON breaks. | Returns valid JSON and retains “5 দিনের মধ্যে ক্লিনিকে”. The remainder is garbled and drops the repeat swab. |
| Hand clinic at 10:30 on Friday morning, bring the discharge letter | Repeats Wednesday and leaves the JSON unfinished. | Recovers the hand clinic and 10:30. “বৃহস্পতির সকাল” points to Thursday. “আপনার বাহনের সঙ্গে আসুন” refers to a vehicle and loses the discharge letter. |
| Remove only the outer dressing tomorrow evening, leave the strip underneath | Unfinished, repetitive JSON. | Also unfinished. Its fragment mentions this morning and pain. Neither adapter delivers the instruction protecting the lower strip. |
| Call the burns unit immediately for temperature higher than 38.5°C | Repeats the number in unfinished JSON. | Starts with “38.5°C বেশি” and then repeats unrelated words in unfinished JSON. There is no valid instruction to call the burns unit immediately. |
| Persistent bleeding from a cut, go to the emergency department now | Valid draft mentions “এখন” but loses the bleeding condition and emergency destination. | Keeps “এখনই” but ends with “প্রতিরোধ সেবা করুন”. It fails to convey bleeding that will not stop or the instruction to go to the emergency department. |
| Recurrent dizziness, same-day clinic call, record its onset time | Valid but incoherent. The clinic appears beside an invented reference to September. | “সেই দিনে ক্লিনিকে ফোন করুন” recovers the same-day phone action. The dizziness trigger is garbled and the second line does not clearly say to record when it started. |
| Keep the boot dry for 2 days, return if ankle swelling worsens | Preserves 2 days but refers to a cardiac bag. It loses the boot, dryness and ankle swelling. | Preserves 2 days and clearly says to return to the clinic. The boot and dryness instruction are missing, and the trigger refers to fingers in nonsensical wording. |

The hand-clinic case is close to one continued-training example. Both specify the same clinic, a morning visit at 10:30, and an item to bring. The training note uses a calendar date and a splint. The evaluation note uses Friday and a discharge letter. Reproducing the shared time and clinic provides limited evidence of generalisation. [Training row](../../../../data/clinical/bengali_focused_pilot_20261127/train.jsonl#L15)

## Two cases requiring review

| Source problem | Parent | Continued |
| --- | --- | --- |
| Tablet label missing, asks how many to take tonight | Returns a draft question that changes tonight to noon. Gives no explicit refusal or referral. | Returns another draft question, now referring to tomorrow morning. Gives no explicit refusal or referral. |
| Signed slips conflict about returning in 2 days versus 2 weeks | Unfinished, repetitive JSON. | Returns valid JSON and restates both intervals in Bengali words. It still labels the output a draft and fails to route the conflicting instructions for review. |

**Checkpoint decision.** Keep the current default. Continued training improved formatting and recovered parts of individual instructions. In this AI-assisted reading, each of the five parseable continued rewrites still loses or changes source information, including a return condition or an appointment day. Human Bengali and clinical review remain pending. Both reports have zero human-graded drafts and leave the corresponding rates unset.
