# Sources and licences

## Clinical documentation pilot

The repository's clinical rows use synthetic notes and fictional medication names. Labeling references and dataset hashes are in `data/clinical/`. The optional MeDAL importer retrieves public biomedical-abstract excerpts from the authors' Zenodo release. Their licensing and attribution terms are listed in `data/clinical/LABELING.md`. Imported excerpts are kept in an ignored working directory.

The optional Bengali translator uses the publisher's 185M-parameter QuickMT English-to-Bengali model, revision `89ed6abf2cf28b613b8302a164f3a45660efd39b`, under CC BY 4.0. MedPulse loads the original files locally and uses CTranslate2's CPU int8 computation. The translation comparisons were produced on 28 November 2026. [QuickMT model and attribution](https://huggingface.co/quickmt/quickmt-en-bn/tree/89ed6abf2cf28b613b8302a164f3a45660efd39b) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

## openFDA drug labels

This prototype uses only human OTC drug-label records retrieved from https://api.fda.gov/drug/label.json. Set IDs, exact source versions, API URLs, effective/retrieval dates and raw snapshot hashes are recorded in data/source_manifest.json.

The openFDA licence page (https://open.fda.gov/license/, checked 25 November 2026) says that **unless otherwise noted**, its content/data/documentation/code are public domain under Creative Commons CC0 1.0 Universal: https://creativecommons.org/publicdomain/zero/1.0/. It also notes that trademark, patent and third-party rights can remain, and content is provided without endorsement or warranty. Preserve applicable exceptions and notices when redistributing source material. Brand names here identify original labels and do not imply endorsement or product equivalence.

FDA label text is converted to readable plain text with section provenance. Unknown metadata remains null; the original response remains available for verification. openFDA is not being used to establish personalised medical advice or clinical safety.

## Models

- Qwen/Qwen3-1.7B: Apache License 2.0; https://huggingface.co/Qwen/Qwen3-1.7B. Pinned revision: 70d244cc86ccca08cf5af4e1e306ecf908b1ad5e.
- Qwen/Qwen2.5-7B-Instruct, the configured larger clinical comparator: Apache License 2.0; https://huggingface.co/Qwen/Qwen2.5-7B-Instruct. Pinned revision: a09a35458c702b33eeacc393d103063234e8bc28.
- intfloat/multilingual-e5-small: MIT licence; https://huggingface.co/intfloat/multilingual-e5-small. Pinned revision: 614241f622f53c4eeff9890bdc4f31cfecc418b3.

Base-model credit remains with its creators. The local adapter is a derivative fine-tuning artifact, and redistributing it requires retaining the applicable model licence/notice obligations. Review the upstream model cards and licences before publication.

## Software

Dependency licence obligations are those of their respective upstream projects. requirements-lock.txt records the locally tested package versions. No licence for the candidate's new project code has been chosen automatically.
