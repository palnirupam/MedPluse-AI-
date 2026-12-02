"""Fetch a bounded, source-backed openFDA OTC corpus; no dosing inference."""

import argparse
import hashlib
import json
import re
import time
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

MAX_RESPONSE_BYTES = 3_000_000
SECTIONS = (
    "indications_and_usage", "warnings", "do_not_use", "ask_doctor", "stop_use",
    "pregnancy_or_breast_feeding", "purpose",
)
INGREDIENTS = {
    "acetaminophen": ("acetaminophen",),
    "ibuprofen": ("ibuprofen",),
    "cetirizine": ("cetirizine hydrochloride", "cetirizine"),
    "loratadine": ("loratadine",),
    "diphenhydramine": ("diphenhydramine hydrochloride", "diphenhydramine"),
}


class _LabelHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.hidden += 1
        elif not self.hidden:
            if tag in ("p", "div", "li", "tr", "br", "h1", "h2", "h3", "ul", "ol"):
                self.parts.append("\n")
            elif tag in ("td", "th"):
                self.parts.append(" | ")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.hidden = max(0, self.hidden - 1)
        elif not self.hidden and tag in ("p", "div", "li", "tr", "h1", "h2", "h3", "ul", "ol"):
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def html_to_text(value):
    parser = _LabelHTML()
    parser.feed(value)
    parser.close()
    lines = [re.sub(r"\s+", " ", line).strip(" |") for line in "".join(parser.parts).splitlines()]
    return "\n".join(line for line in lines if line)


def _strings(value):
    if not isinstance(value, list) or any(not isinstance(v, str) for v in value):
        return []
    return [v.strip() for v in value if v.strip()]


def validate_label(label, ingredient):
    if ingredient not in INGREDIENTS or not isinstance(label, dict):
        raise ValueError("Unknown ingredient or malformed label")
    metadata = label.get("openfda", {})
    if not isinstance(metadata, dict):
        raise ValueError("Missing openFDA metadata")
    if _strings(metadata.get("product_type")) != ["HUMAN OTC DRUG"]:
        raise ValueError("Label is not a human OTC drug")
    substances = _strings(metadata.get("substance_name"))
    if len(substances) != 1 or substances[0].lower() not in INGREDIENTS[ingredient]:
        raise ValueError("Label is not the requested single active ingredient")
    if "active_ingredient" in label and len(_strings(label["active_ingredient"])) != 1:
        raise ValueError("Ambiguous active-ingredient section")
    if not re.fullmatch(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", str(label.get("set_id", ""))):
        raise ValueError("Missing or invalid set_id")
    if not re.fullmatch(r"[1-9][0-9]*", str(label.get("version", ""))):
        raise ValueError("Missing or invalid label version")
    try:
        datetime.strptime(label["effective_time"], "%Y%m%d")
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("Missing or invalid effective_time") from error
    for section in ("indications_and_usage", "warnings"):
        if not any(html_to_text(text) for text in _strings(label.get(section))):
            raise ValueError(f"Required complete section missing: {section}")


def make_chunks(label, ingredient, source_url):
    validate_label(label, ingredient)
    metadata = label["openfda"]
    active = " ".join(html_to_text(t) for t in _strings(label.get("active_ingredient")))
    # Extract only explicit label wording; never derive a dosage or concentration.
    strength_match = re.search(r"\b(?:\d+(?:\.\d+)?\s*(?:mg|mcg|g)(?:\s*/\s*\d+(?:\.\d+)?\s*mL)?|\d+(?:\.\d+)?\s*%)", active, re.I)
    form_match = re.search(r"\bin each (tablet|caplet|gelcap|capsule|softgel)\b", active, re.I)
    forms = _strings(metadata.get("dosage_form"))
    details = {
        "ingredient": ingredient,
        "brand": "; ".join(_strings(metadata.get("brand_name"))) or None,
        "formulation": "; ".join(forms) if forms else form_match.group(1) if form_match else None,
        "strength": strength_match.group(0) if strength_match else None,
        "route": "; ".join(_strings(metadata.get("route"))) or None,
        "population": None,
        "source_url": source_url,
    }
    chunks = []
    for section in SECTIONS:
        for index, value in enumerate(_strings(label.get(section))):
            text = html_to_text(value)
            if text:
                chunks.append({
                    "id": f"{label['set_id']}:v{label['version']}:{section}:{index}",
                    "source_id": label["set_id"], "section": section, "text": text, **details,
                })
    return chunks


def fetch_json(url):
    request = Request(url, headers={"User-Agent": "MedPulse-AI educational source-ingestion/0.1"})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=20) as response:
                raw = response.read(MAX_RESPONSE_BYTES + 1)
            if len(raw) > MAX_RESPONSE_BYTES:
                raise ValueError("openFDA response exceeds bounded size")
            payload = json.loads(raw)
            if not isinstance(payload, dict):
                raise ValueError("openFDA response is not a JSON object")
            return payload, raw
        except HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise
        except (URLError, TimeoutError):
            if attempt == 2:
                raise
        time.sleep(attempt + 1)


def save_raw_snapshot(path, raw):
    digest = hashlib.sha256(raw).hexdigest()
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("xb") as handle:
            handle.write(raw)
    except FileExistsError:
        if path.read_bytes() != raw:
            raise ValueError(f"Refusing to overwrite immutable source snapshot: {path}")
    return digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parents[1] / "data")
    args = parser.parse_args()
    directory = args.output_dir.resolve()
    sources, chunks, failures = [], [], []
    for ingredient, aliases in INGREDIENTS.items():
        selected = False
        for alias in aliases:
            for offset in range(5):
                query = f'openfda.product_type.exact:"HUMAN OTC DRUG" AND openfda.substance_name.exact:"{alias.upper()}"'
                url = "https://api.fda.gov/drug/label.json?" + urlencode({"search": query, "limit": 1, "skip": offset})
                try:
                    payload, raw = fetch_json(url)
                    labels = payload.get("results", [])
                    if not isinstance(labels, list):
                        raise ValueError("Expected a source label list")
                    if not labels:
                        break
                    if len(labels) != 1:
                        raise ValueError("Expected exactly one source label")
                    label = labels[0]
                    validate_label(label, ingredient)
                    retrieved_at = datetime.now(timezone.utc).isoformat()
                    digest = hashlib.sha256(raw).hexdigest()
                    relative = Path("raw") / ingredient / f"{label['set_id']}_v{label['version']}_{digest[:16]}.json"
                    save_raw_snapshot(directory / relative, raw)
                    source_url = "https://api.fda.gov/drug/label.json?" + urlencode({"search": f'set_id:"{label["set_id"]}"', "limit": 1})
                    label_chunks = make_chunks(label, ingredient, source_url)
                    sources.append({
                        "ingredient": ingredient, "set_id": label["set_id"], "version": str(label["version"]),
                        "label_version": str(label["version"]), "effective_time": label["effective_time"],
                        "retrieved_at_utc": retrieved_at, "raw_path": relative.as_posix(), "sha256": digest,
                        "api_request_url": url, "source_url": source_url,
                        "chunk_ids": [chunk["id"] for chunk in label_chunks],
                    })
                    chunks.extend(label_chunks)
                    print(f"Fetched {ingredient}: {label['set_id']} version {label['version']}; {len(label_chunks)} complete sections")
                    selected = True
                    break
                except HTTPError as error:
                    failures.append({"ingredient": ingredient, "candidate_alias": alias, "candidate_offset": offset, "error": str(error)})
                    if error.code == 404:
                        break
                except (URLError, TimeoutError, ValueError) as error:
                    failures.append({"ingredient": ingredient, "candidate_alias": alias, "candidate_offset": offset, "error": str(error)})
            if selected:
                break
        if not selected:
            print(f"No validated label fetched for {ingredient}")
    if not sources:
        raise SystemExit("No validated labels fetched; previous corpus has not been changed")
    directory.mkdir(parents=True, exist_ok=True)
    # Replace derived files only after all fetch attempts; raw snapshots remain immutable.
    chunks_temp = directory / "chunks.jsonl.tmp"
    chunks_temp.write_text("".join(json.dumps(chunk, ensure_ascii=False) + "\n" for chunk in chunks), encoding="utf-8")
    chunks_temp.replace(directory / "chunks.jsonl")
    manifest_temp = directory / "source_manifest.json.tmp"
    manifest_temp.write_text(json.dumps({
        "source": "openFDA drug label API", "scope_status": "provisional", "sources": sources,
        "failures": failures, "source_count": len(sources), "chunk_count": len(chunks),
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest_temp.replace(directory / "source_manifest.json")
    print(f"Saved {len(sources)} source labels and {len(chunks)} chunks; {len(failures)} rejected/failed attempts")


if __name__ == "__main__":
    main()
