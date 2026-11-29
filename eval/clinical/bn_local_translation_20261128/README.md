# Offline English-to-Bengali translation comparison

The earlier timing pilot yielded no complete raw rewrites on four new notes. This experiment compares its original whole-note output, the same checkpoint receiving one source instruction at a time, and a dedicated offline translator, QuickMT English to Bengali. The earlier development set contains four rewrites and two requests for review.

An independent author froze five additional fictional rewrites and one ambiguous control before inspecting outputs. SHA-256 of [the fresh set](fresh.jsonl) is `26d78b53527fb73484574d91cd35ee8eec585a93b9e0ee9fcfe4737e34b41aa6`. The translator receives English source text only. The comparison checks the action, its object or recipient, day and time, condition and boundary, negation, numeric values and units against each source. A contradiction, omission or added instruction counts as a failure for the whole note. Abstention and the application's visible output are recorded separately. Qualitative assessments are AI-assisted. No human clinical grades are assigned by this experiment.

## Results

| Method | Four earlier rewrites | Five fresh rewrites | Raw model abstentions |
| --- | --- | --- | --- |
| Qwen timing pilot, whole note | 0 complete | Unmeasured | 0/2 earlier |
| Qwen timing pilot, source sentences | 2 complete, both changed an important instruction | Unmeasured | The split pipeline withheld one earlier control after malformed output |
| QuickMT, source sentences | 2/4 clearly preserved the full instruction | Diagnostic outputs saved | A translator emits text for these controls |
| QuickMT, whole note | 4/4 preserved meaning | 4/5 clearly preserved meaning | 0/2 earlier and 0/1 fresh |

The four clear fresh translations kept the Wednesday morning form handoff, the strict 250 mL condition for calling the ward nurse, the inclusive 160 mmHg condition for calling the clinic that day, and the Monday before-noon delivery with the ice pack kept at home. The fifth said “মেইল করবেন না” for “do not mail the original receipt.” The Bengali can mean “do not email.” An independent AI-assisted reading counted this as materially ambiguous. Two earlier translations used Bengali digits for the same numeric values. The five-note count measures meaning and does not certify verbatim typography.

QuickMT's raw output on the fresh control mangled an instruction with an unspecified recipient and deadline. Its failure to flag missing details is a high-severity finding for clinical use. The guarded application first checks the whole source and withholds unsupported notes. On the earlier temperature note, the new rules produced a source-derived draft with the correct 9:10 tonight, strict Celsius boundary and immediate call. The browser and CLI both displayed it. All six fresh notes were sent for review by the source rules. [Earlier model outputs](quickmt_previous.json) · [Fresh model outputs](quickmt_fresh.json) · [Split Qwen results](qwen_split.json)

In a separate single-input check, “Bring the paper to reception on Thursday evening” became an instruction to submit the paper by Thursday afternoon. The destination disappeared. This post-evaluation example is outside the frozen counts. [Recorded output](quickmt_extra_smoke.json)

## Reproduce

Use the project ML environment. The first command fetches the publisher's pinned files. Later runs use local weights. Use a new output filename on each run.

```powershell
.\.venv\Scripts\python.exe -X utf8 eval/clinical/bn_local_translation_20261128/quickmt_eval.py --fetch-model --dataset eval/clinical/bn_local_translation_20261128/fresh.jsonl --output tmp/quickmt_fresh_replay.json
.\.venv\Scripts\python.exe -X utf8 eval/clinical/bn_local_translation_20261128/qwen_split.py --output tmp/qwen_split_replay.json
```

To inspect a raw translation of a fictional note for QA, run `quickmt_eval.py --text "Bring the paper to reception on Thursday evening."` from the same script path. The guarded browser and `demo.py bengali` only expose source-checked drafts.
