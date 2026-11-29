# Local AI abbreviation response time

On the RTX 3050 6 GB laptop, the median time from clicking **Show meaning** to the first animation frame with the current note’s result fell from 1.267 s to 0.238 s across five distinct notes. Both runs used the same 36-step Qwen3-1.7B adapter and Chrome 158 with the model already loaded. The opening example and the ambiguous control were measured separately. Each note ran once per version. These timings cover the abbreviation tab. [Before](browser_before.json) · [After](browser_after.json)

| Fictional note | Earlier (s) | Revised (s) | Visible result |
| --- | ---: | ---: | --- |
| Coagulation, PT | 1.518 | 0.195 | prothrombin time |
| Rehabilitation, OT | 2.226 | 0.222 | occupational therapy |
| Medication, BD | 1.267 | 1.493 | Clinician review needed |
| Clinic, OPD | 1.171 | 1.293 | Clinician review needed |
| Vitals, BP | 1.185 | 0.238 | blood pressure |

The opening eye note took 1.279 s before and 0.226 s after. The ambiguous OD note went to review in both runs. All seven results matched on visible wording, decision and method. Starting the server now begins model loading in the background. The experiment measured warmed requests; launch-to-ready time was not measured.

The browser uses the rule-derived abbreviation as a proposed completion. The trained model checks its tokens in a single causal forward pass. On divergence, it can continue from the tokens confirmed by the model. Close scores or unsupported settings trigger ordinary decoding. The clinical guard then compares the model's full answer with the source-derived reference before displaying it. Requests for discharge drafts continue to use their existing decoder.

In a separate check all 22 notes that reached inference on the frozen 124-note stress set matched their previous visible output, decision, attribution and source. Five exercised the browser controls and seventeen the same application's live Gradio queue. Three produced a draft and nineteen went to review. [Per-case comparison](guard_replay.json)

With the server running and warmed, run the browser benchmark in a Python environment with Playwright and Chrome installed. The recorded earlier version is Git commit `3cc2197`.

```powershell
python -B -X utf8 eval/clinical/browser_latency_20261129/browser_bench.py tmp/browser_latency_rerun.json
```
