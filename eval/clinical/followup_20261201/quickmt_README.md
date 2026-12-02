# Raw QuickMT on complex published discharge excerpts

1 December 2026. This is an offline CPU diagnostic of the existing pinned QuickMT English-to-Bengali translator on ten whole MTSamples discharge excerpts. It tests actual model translation, separately from the application's source checks and template rendering. No production model, default, or guard was changed.

The [protocol](quickmt_protocol.json) was written and read back before inference. It freezes the original 57-request published panel's SHA-256 (`a2eedc98d4e6438f83eb9ca76c48466e3a500ef61df2f00149644b9612c160f9`), the ten discharge/Bengali IDs, translator revision/file hashes, limits, and acceptance rule. These are previously inspected development excerpts, not a new independent blind test. No new synthetic panel was needed. Source provenance and locators remain in the [original published-panel manifest](../real_clinical_20261201/manifest.json).

## Prespecified decision and measured results

The threshold was at least **8/10 complete Bengali outputs and zero material errors** before any deployment consideration. A complete output must preserve every source instruction, medication identity, quantity, unit, route, schedule, restriction, negation, recipient, and urgency, without additions, in usable plain Bengali. An uncertain case cannot pass. Even meeting this diagnostic threshold would not authorize changing production.

| Measure | Result |
| --- | ---: |
| Outputs decoded with an end token | 10/10 |
| Errors or truncations | 0/10 |
| Bengali-dominant outputs | 10/10 |
| Confirmed complete plain-Bengali outputs | 0/10 |
| Known material clinical errors | 8/10 |
| No material error identified, but unexplained shorthand prevents a plain-language pass | 1/10 |
| Material fidelity left uncertain for adjudication | 1/10 |
| Ordered numeric tokens preserved | 8/10 |
| Acceptance threshold met | **No** |

All semantic findings are **AI-assisted source comparisons, not doctor-reviewed grades**. Zero confirmed complete outputs is a conservative result under the stated plain-language and complete-fidelity rubric; it is not a claim that all ten have a proven changed dose. Six outputs with known material errors still preserved the ordered numeric tokens. Bengali language and numeric preservation do not establish clinical fidelity.

## Per-case observations

| Case | AI-assisted finding |
| --- | --- |
| `mts-3894-bn` | The resulting Lasix dose becomes an unclear increment/from-quantity; route and PRN shorthand remain unexplained. |
| `mts-3909-bn` | Vaccine prohibition and 11-month restriction disappear; the separate fever trigger and clear daily oral Prevacid instruction are lost. |
| `mts-3921-bn` | Drain-site specificity disappears; the lifting/straining prohibition is not clearly expressed. |
| `mts-3930-bn` | Vomiting becomes repeated nausea wording; seeking care and the soaking prohibition are obscured. |
| `mts-3931-bn` | No material clinical error identified, but MDI, puffs, wheeze and p.o. remain unexplained. This cannot count as a complete plain-language result. |
| `mts-3942-bn` | Anatomical calf pain becomes pain of an animal calf; shortness of breath loses its qualifier, and being off narcotics is weakened. |
| `mts-3946-bn` | A clear-liquid diet becomes an instruction to clean the liquid diet; the driving condition about being off narcotics is weakened. |
| `mts-3957-bn` | The chills contact trigger becomes coryza/runny nose. The numeric fever boundary remains. |
| `mts-3974-bn` | The first prednisone stage reverses frequency and duration; Keflex is misspelled. |
| `mts-3994-bn` | Supply, strength and IV/PICC wording appear present, but the oral interval construction is too unclear to confirm fidelity; adjudication remains pending. |

The [machine-readable results](quickmt_complex.json) include per-dimension error flags for dose, unit, route, schedule, negation, daypart, urgency, medication identity, and language. `null` means uncertain or not applicable; the latter dimensions are listed separately. These public files contain identifiers, locators, paraphrased findings and digests. Full source text and exact raw translations stay in `tmp/followup_20261201/quickmt_complex_raw.json` locally.

## Runtime and reproduction

- Model: `quickmt/quickmt-en-bn`, revision `89ed6abf2cf28b613b8302a164f3a45660efd39b`; six cached model files verified by the existing loader.
- CPU, INT8, beam size 4, two intra-op threads; CTranslate2 4.9.1, SentencePiece 0.2.3, Python 3.10.11. No GPU, download or retraining.
- One `BengaliTranslator.translate_sentences([whole_source])` call per note. Input limit 512 tokens, output limit 256 tokens; successful calls require an end token. Source-token counts and decoded-output retokenization counts are recorded. Exact internal beam token IDs are not exposed by the reused helper and are not claimed.
- Model load: 1.657 seconds. Ten translation calls: 7.109 seconds total; median 0.657 seconds, range 0.269–1.645 seconds. These are raw CPU translator timings, not browser latency.
- The runner checkpoints each case. The frozen runner and a small publication helper are under `tmp/followup_20261201/`; model/source/protocol/result hashes are recorded in JSON.

The original publisher refused a `clinical.py` hash change from concurrent application work after inference. The frozen protocol and runner were preserved. A separate helper published the already completed checkpoint, verifying the unchanged `BengaliTranslator` implementation and recording the unrelated source drift. No inference was repeated and no source checks were bypassed in production; this diagnostic intentionally never invoked the guard.

The experiment does not support a model switch or relaxed guard. The dedicated translator improves requested-language output relative to the previously recorded Qwen examples, but material errors persist on complex instructions. It has no clinical abstention mechanism. Independent bilingual clinical adjudication, held-out confirmation and fresh-machine/runtime checks remain unperformed.
