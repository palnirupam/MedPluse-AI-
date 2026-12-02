# Final offline local AI rehearsal — 2 December 2026

Fresh execution of the current application on the local NVIDIA RTX 3050 6GB, using the pinned Qwen3-1.7B 48-step adapter in CUDA 4-bit mode and cached weights. No production code, weights, thresholds or prompts changed for this rehearsal. Hugging Face and Transformers offline options were enabled; this was not an OS-level network isolation test.

## Results

- All **11 actual HTTP callback checks passed their declared acceptance checks**, including Local AI, the QuickMT CPU callback and unsafe-input withholding. This is an integration pass count, not 11 correct model-generated answers or an accuracy benchmark.
- Eye-note OD produced `right eye`; laboratory PT produced `prothrombin time`. The medication OD case was withheld for review.
- The simple English dressing instruction produced a draft. The complete built-in English discharge example was withheld, while its Bengali counterpart displayed a draft labeled as source-template wording. These limitations were retained, not repaired or hidden.
- Zero medication dose, instruction injection and an unsupported instruction withheld the complete draft.
- Actual browser clicks exercised the Local AI eye expansion, English dressing draft, Bengali source-template draft, clearing stale results and injection withholding. Desktop 1280×900 and mobile 390×844 screenshots were inspected. Mobile document width was 375 pixels; no horizontal overflow occurred. No external browser requests or browser runtime exceptions were observed during those cases. Gradio's optional `manifest.json` request still returns 404.
- The shipped `demo.py model` command ran in a separate fresh process after the browser server released its model, reloaded the adapter offline, and returned `right eye` with exit code zero.
- The first cold HTTP AI request took about **52.6 seconds**, including loading. The full Bengali example took about **57.0 seconds**. Warm laboratory PT took about **0.26 seconds**. These are finite observed cases, not general latency guarantees.

`results.json` preserves every case, returned HTML, observed state, explicit checks, timing, GPU runtime identity, adapter digest, source hashes and the CLI result. `browser_done.json` records the separately driven browser checks. Screenshots are local at `output/playwright/submission_ai_*_20261202.png`; the standard packaging contract excludes PNG files.

## Reproduction

Use the project's Python 3.10 environment with ML dependencies, both cached base-model shards, the 48-step adapter and the cached QuickMT files. From the repository root, run:

```powershell
.\.venv\Scripts\python.exe -X utf8 eval/clinical/submission_rehearsal_20261202/run.py
```

The harness starts a loopback server on port 7891, runs real HTTP callbacks, then allows up to five minutes for separate browser checks before closing it and running the fresh-process CLI. Before repeating, move the previous `browser_done.json` and results to a separate evidence directory; recreate `browser_done.json` with `status: pass` only after performing the browser checks on the new run. Absence of a completed browser check is a failed full rehearsal, not a silent pass.

The supported demo sequence is eye OD, laboratory PT, the simple English instruction `Keep the dressing dry.`, the same instruction with Bengali selected, and an unsupported request showing review-needed. Explain that Bengali source templates are explicitly labeled and that some model outputs are withheld. No independent clinical validation, unseen-note performance gain or broader Bengali comprehension claim is established.
