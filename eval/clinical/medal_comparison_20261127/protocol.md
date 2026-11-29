# MeDAL abbreviation evaluation, 27 November 2026

The comparison uses the previously prepared first 150 records of the official validation CSV and first 150 of the official test CSV. Each full split has 1,000,000 records. The local extract marks the abbreviation at the published token location and includes at most 48 whitespace-delimited words on either side. The validation and test input SHA-256 hashes are `2eebe6652ae9d1d45a169ec842a0359d820f4eb9dfc2a9ac45850eea783bedda` and `6a7cae11333827d9023aea393f2e2312bc2f9fc9b4aee06cc54abcf1ab211d25`. [Source and overlap audit](data_audit.json)

Before generating model scores, we fixed the following decisions.

1. Compare the clinical pilot, targeted pilot and Bengali-focused continuation on all 150 validation records. Select the most exact expansions. Break ties by fewer cumulative optimizer updates, in the order 36, 48, 108. The 108 updates comprise a 48-step parent and 60 additional steps. The three-step smoke adapter served as an installation check.
2. Save the selection before scoring any model on the test rows. Compare the existing clinical rules, untuned Qwen3-1.7B, untuned Qwen2.5-7B-Instruct and the selected Qwen3-1.7B adapter on the same 150 test IDs. Report on all 150, including abstentions, malformed outputs and wrong answers.
3. Use the existing clinical JSON instructions, greedy 4-bit inference, left-padded batches of eight and the existing 512-output-token limit. The evaluator accepts one JSON code fence. A correct response has draft status and matches the released expansion after case and whitespace normalization. No answer options or gold field are included in the prompt. The text of some published excerpts itself contains the expansion.

The rules had been scored on this test prefix previously. It is a convenience sample. Its score does not estimate performance on the entire MeDAL benchmark or establish Bengali discharge quality. The separate Indian-practice holdout awaits candidate review. [Prepared split manifest](../kaggle_medal_pilot_manifest.json) · [MeDAL release](https://zenodo.org/records/4482922)
