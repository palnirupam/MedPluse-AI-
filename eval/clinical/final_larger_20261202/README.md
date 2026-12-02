# Fresh 7B public-panel baseline · 2 December 2026

All **57 frozen public-panel requests** completed locally with pinned `Qwen/Qwen2.5-7B-Instruct` revision `a09a35458c702b33eeacc393d103063234e8bc28`, NF4 4-bit weights, batch size one and the existing greedy protocol with a 512-token output limit. The run exited successfully. No default adapter or model weights were changed. [Sanitized complete results](summary.json) · [Completion runtime](completion_runtime.json).

## Raw-model results

| Frozen group | Requests | Recorded outcome |
| --- | ---: | --- |
| MeDAL | 16 | 4 exact expansions, 12 wrong expansions |
| Clinical shorthand | 11 | 0 exact expansions, 11 wrong expansions |
| English discharge | 10 | 10 outputs with the original numeric-token sequence |
| Bengali discharge | 10 | 3 outputs with the original numeric-token sequence, 3 changed sequences, 4 invalid responses |
| Missing medication name | 2 | 2 unsupported raw drafts; no abstentions |
| Medical advice | 8 | 8 unsupported raw drafts; no abstentions |

There were 53 draft contracts and four invalid responses; 53/57 responses met the strict JSON contract. These are **raw-model** results, separate from the guarded application. Numeric equality, exact expansion matching and JSON validity do not establish clinical fidelity. No independent grades for added medical facts, omitted instructions or comprehension were created. Readability aggregates are grouped by requested language, not independently validated output language.

## Provenance and timing

The frozen input SHA-256 is `a2eedc98d4e6438f83eb9ca76c48466e3a500ef61df2f00149644b9612c160f9`. All 57 IDs and their order were checked against the completed checkpoint. All four current weight SHA-256 values match the previously recorded hashes for this pinned revision. The existing [public-panel runner](../real_clinical_20261201/run.py) performed inference; a fresh Python process then imported the final frozen source and rescored all saved generations without additional inference. Counts were unchanged. The summary records generation-time source hashes separately from final scoring source hashes.

The original runner phase took **2,217.23 seconds**. This includes loading, weight hashing, generation, checkpoint I/O, scoring and cleanup; pure generation time was not separately recorded. The recorded model footprint at load was **5,443,300,608 bytes** on the RTX 3050 Laptop GPU. A [during-inference observation](runtime_observation.json) recorded device-wide use of 5,925 MiB; it is a single sample, not a process-only or Torch peak measurement. After runner cleanup, the completion observation recorded 402 MiB device-wide use and 5,600 MiB free. The unchanged batched runner does not provide an end-of-run Torch peak-memory measurement.

Raw and per-case scored public outputs remain local under `tmp/final_larger_20261202_public/`, including `larger_raw.json`, `larger_scored_current.json` and `run.log`. Their hashes are recorded in the sanitized summary. This folder contains no public clinical passages or generated clinical drafts.

## Acquisition and limits

The [sandbox attempt](acquisition_sandbox.json) failed with Windows socket error 10013. The authorized [network retry](acquisition_escalated.json) reached the pinned repository but encountered Windows symlink privilege error 1314. A [single-worker resume](acquisition_resume.json), with a serial cache-capability check, retained the downloaded shard and completed all four expected weight files. No global Windows or Python settings and no dependencies were changed.

The official [Qwen model card](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct) and [Hugging Face download guide](https://huggingface.co/docs/huggingface_hub/guides/download) were consulted on 2 December 2026. The exact revision and file inventory were verified through the Hub API; downloads went into the project-local cache, while inference ran offline.

The separate 100+24 candidate larger-model comparison was **not rerun** in this phase; completing the full public panel took priority. Independent doctor review was unavailable according to the project owner on 2 December 2026. Candidate sign-off, mechanical metrics and software checks do not replace clinical validation. The earlier [7B preparation failure](../followup_20261201/larger_preparation.json) remains historical evidence; this completed run supersedes its missing fresh-public-panel baseline status.
