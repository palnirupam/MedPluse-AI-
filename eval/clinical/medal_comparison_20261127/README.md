# MeDAL abbreviation expansion on Kaggle

On 27 November 2026, the 48-step Qwen3-1.7B adapter matched 22 of 150 published test expansions (14.7%). The untuned Qwen2.5-7B-Instruct model matched 20 (13.3%). They agreed on eight correct answers. The adapter alone answered 14 correctly and the 7B model alone answered 12 correctly. [Test report](kaggle/comparison.json) · [Private Kaggle run, version 1](https://www.kaggle.com/code/ankitanandi1/medpulse-medal-comparison/output?scriptVersionId=374779252)

## Adapter selection

The three existing adapters saw the same 150 validation cases. The score counts drafts that match the released expansion after lowercasing and normalizing whitespace. A review request or an invalid response earns zero. The evaluator accepts a single JSON code fence. The runner saved the highest-scoring adapter before opening the test split. [Protocol](protocol.md) · [Frozen selection](kaggle/selection.json)

| Qwen3-1.7B adapter | Cumulative training steps | Validation exact matches | Accuracy |
| --- | ---: | ---: | ---: |
| Clinical pilot | 36 | 19/150 | 12.7% |
| Targeted pilot | 48 | 22/150 | 14.7% |
| Bengali-focused continuation | 108 | 20/150 | 13.3% |

## Test results

Every system received the same 150 test IDs in the same order. Scores use all 150 cases. A draft is a response the evaluator could read, regardless of its correctness. These are raw system results before the demo's verification step.

| System | Exact matches | Accuracy | Drafts | Sent for review | Invalid |
| --- | ---: | ---: | ---: | ---: | ---: |
| Targeted Qwen3-1.7B adapter | 22/150 | 14.7% | 149 | 0 | 1 |
| Untuned Qwen2.5-7B-Instruct | 20/150 | 13.3% | 150 | 0 | 0 |
| Untuned Qwen3-1.7B | 0/150 | 0.0% | 141 | 8 | 1 |
| Clinical rules | 0/150 | 0.0% | 0 | 149 | 1 |

The published expansion already appeared elsewhere in 17 of the excerpts. The adapter and the 7B model each matched 4/17 in that group. On the 133 excerpts without that phrase, the adapter matched 18 and the 7B model matched 16. The project had previously scored the rules on this prefix. An overlap audit found no matching abstract or normalized input among the 261 available fine-tuning records. Base-model pretraining overlap is unknown. [Data and overlap audit](data_audit.json)

Each cohort uses the first 150 records of an official million-record split, with up to 48 words on each side of the marked abbreviation. The two-answer test difference applies to that prefix. A comparison with published full-benchmark results requires matching their evaluation scope and method. The separate 100-case Indian-practice draft awaits candidate review. Bengali discharge quality requires its own source-based evaluation. [MeDAL release, courtesy of the U.S. National Library of Medicine](https://zenodo.org/records/4482922) · [Indian-practice review sheet](../indian_holdout_draft_20261127/review_blind.csv)

## Reproduction and verification

The Kaggle notebook uses the three pinned adapters listed in the frozen selection, fetches the official validation and test excerpts and verifies their SHA-256 digests. It ran 4-bit greedy inference on a Tesla T4 in batches of eight, with a final batch of six. Each model report records the model revision, weight and template hashes, and package versions. [Runnable notebook](../../../artifacts/medpulse_medal_comparison.ipynb) · [Comparison runner](../../../scripts/run_medal_comparison.py) · [Per-system reports](kaggle/)

The downloaded archives matched the SHA-256 values in the Kaggle log. Independent local replay reproduced all 900 model scores and 150 rules decisions, including every case ID, status and aggregate. The raw generations are stored privately. [Kaggle log](https://www.kaggle.com/code/ankitanandi1/medpulse-medal-comparison/log?scriptVersionId=374779252)
