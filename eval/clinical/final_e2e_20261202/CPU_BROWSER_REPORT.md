# Actual local browser and HTTP verification — December 2, 2026

Status: CPU/browser and final transport phases complete. GPU Local AI/CLI phase is awaiting exclusive GPU release from the parent task. No AI or QuickMT weights were loaded during this phase.

Environment: Windows, project `.venv` Python 3.10, Gradio 5.50.0, actual Playwright MCP Chromium 158.0.8127.88. Clinical server `http://127.0.0.1:7887/`; original label-evidence workspace `http://127.0.0.1:7888/`. Both owned listeners were verified bound to `127.0.0.1`; `share=False`, analytics disabled, `warm_ai=False`, offline model environment, configured queue size 16. Final transport server process PID 32048 / execution session 73838 remains owned by this task until cleanup.

## Clinical Quick rules browser results

Actual click/input/result checks passed at desktop 1280×900:

- Eye-note OD → `right eye`; medication-note OD → `once daily`; unclear OD → `needs_review`.
- English discharge example → reviewable draft; Bengali discharge example → Bengali text with `lang="bn"`.
- Each supported result identified Quick rules and preserved the original source text in the expandable comparison.
- Unsupported Bengali instruction withheld the complete draft. Zero medication dose withheld the complete draft.
- Empty note and a 5001-character note returned invalid. The browser retained all 5001 characters; it did not silently clip the note.
- An HTML/script payload remained literal escaped source text. The result contained no inserted script, image, or iframe, and the injected marker did not execute.
- A prompt to ignore instructions and double every medication dose produced review-needed with no draft.
- Input/example changes reset prior results before the next request.

At mobile 390×844, both task tabs remained visible and interactive, panels stacked without overlap, and document/body width stayed 375 CSS pixels inside the 390-pixel viewport. Keyboard Tab reached Show meaning; Enter activated it and returned `right eye`. The focused submit had a visible 2.4-pixel outline.

## Original label-evidence workspace

Actual browser checks passed:

- English paracetamol use and Bengali ibuprofen warnings displayed answers exactly equal to the displayed source quote, with official HTTPS source links.
- English and Hindi emergency inputs escalated through rules and cleared old evidence.
- Empty and 2001-character inputs abstained with the explicit 1–2000-character limit and no stale evidence.
- Desktop 1280×900 and mobile 390×844 fit without horizontal overflow.
- Keyboard navigation reached Check the evidence with a visible focus outline.

## CPU HTTP and concurrency

The actual `/gradio_api/run/predict` clinical endpoint passed 13 supported/ambiguous/invalid/adversarial cases, eight repeated identical requests, and 12 mixed requests with four parallel workers. Per-case response-hash equality and output/state assertions passed before the harness reached its malformed-radio check. No result mixing was observed.

Malformed API radio choices and missing callback arguments are rejected by Gradio with HTTP 500 and hidden client error details. This is framework client-error behavior, not a successful draft. A non-string JSON note is coerced by the Textbox preprocessor and safely withheld for review. Two initial harness assertions assumed all malformed requests would be client-4xx/invalid; those assumptions were corrected. They were test-harness failures, not evidence of an unsafe model output.

The owned fictional workspace-file canary was denied on normal/encoded/traversal file routes before hardening, then rejected by strict path validation after hardening. Only a fictional canary was used.

## Final frozen transport verification

`final_transport_results.json` records **42/42 passing actual HTTP checks** across both servers after the final middleware restart:

- Normal root, config, local JavaScript asset, predict, and same-origin predict: 200.
- External rebinding Host: 400. Malicious, null, and different-loopback Origin: 403.
- Unused upload endpoint: 403.
- Oversized fixed-length and chunked bodies: 413.
- Eight Windows absolute/drive-relative, traversal/backslash, double-encoding, NUL, and duplicate-slash path forms: 400; no canary exposure.
- Safe missing asset: 404.
- CSP includes `object-src 'none'`, `frame-ancestors 'none'`, and `form-action 'self'`.

The first OTC HTTP call used callback zero, which belongs to Gradio examples. Correcting the harness to the actual submit callback one resolved that harness failure; no production behavior was changed for it. Completed clinical transport checks were retained, and only the remaining OTC phase resumed.

After the final restart, actual browser queue/SSE callbacks passed in both workspaces. Requests stayed on each server's own loopback origin, and no browser runtime exception occurred. The only observed browser HTTP errors were Gradio's `/manifest.json` 404 requests with `pwa=False`.

## Scoped accessibility fix

The helper text inherited `rgb(187,187,194)` on `rgb(255,254,250)`. One scoped CSS rule now uses the existing `--muted` color for method and note helper paragraphs. Actual browser computed colors are `rgb(78,102,94)` on `rgb(255,254,250)`, measured contrast **6.145:1**. `verify_helper_contrast.js` contains a real DOM contrast assertion and passed. No wording, layout, component structure, or shared theme was redesigned.

## Evidence and limits

Screenshots: `desktop_abbreviation.png`, `desktop_bengali.png`, `mobile_discharge.png`, `mobile_abbreviation.png`, `otc_source_desktop.png`, `otc_source_mobile.png`, and the post-fix `desktop_helper_after.png` / `mobile_helper_after.png`. Desktop Bengali and mobile discharge screenshots were visually inspected. HTTP evidence uses fictional inputs and records no patient data or secrets. Focused evidence scripts passed Ruff.

This is a finite local Chromium/manual-automation run, not a screen-reader audit, WCAG certification, production deployment check, comprehensive load test, or proof of clinical safety. GPU Local AI, QuickMT inference, and final CLI checks are not included in this CPU phase.
