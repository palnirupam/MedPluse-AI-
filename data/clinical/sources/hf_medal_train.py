"""Reproduce the local BigBio MeDAL training batch from the repository root."""

import csv
import hashlib
import io
import json
from pathlib import Path
from urllib.request import urlopen

from scripts.build_clinical_datasets import ROOT, jsonl, medal_rows, read_medal_prefix, signature
from scripts.build_datasets import read_jsonl


def main():
    manifest = json.loads(Path(__file__).with_suffix(".json").read_text(encoding="utf-8"))
    with urlopen(manifest["rows_url"], timeout=30) as response:
        if response.headers.get("X-Revision") != manifest["revision"]:
            raise ValueError("Unexpected Hugging Face dataset revision")
        records = json.load(response)["rows"]
    if [record["row_idx"] for record in records] != list(range(150, 250)):
        raise ValueError("Expected training positions 150 through 249 in order")

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["ABSTRACT_ID", "TEXT", "LOCATION", "LABEL"])
    for record in records:
        row = record["row"]
        if record["truncated_cells"] or len(row["location"]) != 1 or len(row["label"]) != 1:
            raise ValueError(f"Incomplete published label at train position {record['row_idx']}")
        writer.writerow([row["abstract_id"], row["text"], row["location"][0], row["label"][0]])

    batch = medal_rows(buffer.getvalue(), "train", len(records))
    upstream, _ = read_medal_prefix(manifest["upstream_file"])
    if batch != medal_rows(upstream, "train", 250)[150:]:
        raise ValueError("Hugging Face data differ from the authors' training split")
    selected = [batch[position - 150] for position in manifest["zero_based_train_positions"]]
    previous = [row for name in manifest["compare_with"] for row in read_jsonl(ROOT / name)]
    for row in selected:
        if any(row["id"] == other["id"] or row["family"] == other["family"]
               or row["abstract_sha256"] == other.get("abstract_sha256")
               or signature(row["text"]) == signature(other["text"]) for other in previous):
            raise ValueError(f"Duplicate clinical example {row['id']}")
        previous.append(row)

    payload = jsonl(selected)
    if len(selected) != manifest["rows"] or hashlib.sha256(payload).hexdigest() != manifest["sha256"]:
        raise ValueError("The training extract differs from the recorded batch")
    output = ROOT / manifest["local_output"]
    output.parent.mkdir(parents=True, exist_ok=True)
    if not output.exists():
        with output.open("xb") as stream:
            stream.write(payload)
    elif output.read_bytes() != payload:
        raise FileExistsError(f"An existing file differs from this extract: {output}")
    print(f"Verified {len(selected)} training examples at {output}")


if __name__ == "__main__":
    main()
