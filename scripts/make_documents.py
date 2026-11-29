"""Build truthful draft report/model card from the current recorded artifacts."""
import hashlib
import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "output/pdf"
TEAL = colors.HexColor("#08796e")
INK = colors.HexColor("#153b35")
styles = getSampleStyleSheet()
styles.add(ParagraphStyle("TitleMed", fontName="Helvetica-Bold", fontSize=25, leading=30, textColor=INK, spaceAfter=14))
styles.add(ParagraphStyle("SectionMed", fontName="Helvetica-Bold", fontSize=13, leading=18, textColor=TEAL, spaceBefore=15, spaceAfter=7))
styles.add(ParagraphStyle("BodyMed", fontName="Helvetica", fontSize=10, leading=15, textColor=INK, spaceAfter=9, alignment=TA_LEFT))
styles.add(ParagraphStyle("SmallMed", fontName="Helvetica", fontSize=9, leading=12, textColor=INK, spaceAfter=6))


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def rows(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def p(text, style="BodyMed"):
    return Paragraph(text, styles[style])


def section(title, text):
    return [p(title, "SectionMed"), p(text)]


def footer(canvas, doc, date="25 November 2026"):
    canvas.setStrokeColor(colors.HexColor("#d6e2dc"))
    canvas.line(20 * mm, 17 * mm, 190 * mm, 17 * mm)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(TEAL)
    canvas.drawString(20 * mm, 12 * mm, f"DRAFT / {date} / MedPulse-AI")
    canvas.drawRightString(190 * mm, 12 * mm, str(doc.page))


def build(path, story, date="25 November 2026"):
    def draw_footer(canvas, doc):
        footer(canvas, doc, date)

    SimpleDocTemplate(str(path), pagesize=(210 * mm, 297 * mm), leftMargin=20 * mm, rightMargin=20 * mm,
                      topMargin=20 * mm, bottomMargin=24 * mm).build(story, onFirstPage=draw_footer, onLaterPages=draw_footer)


def current_comparison():
    core_hash = hashlib.sha256((ROOT / "medpulse.py").read_bytes()).hexdigest()
    candidates = sorted((ROOT / "eval/runs").glob("*/manifest.json"), key=lambda file: file.stat().st_mtime, reverse=True)
    for file in candidates:
        manifest = read_json(file)
        if manifest.get("core_sha256") != core_hash or not all((file.parent / f"{s}_summary.json").exists() for s in ("baseline", "base", "tuned")):
            continue
        return file.parent, {name: read_json(file.parent / f"{name}_summary.json") for name in ("baseline", "base", "tuned")}
    return None, {}


def fraction(value):
    return f"{value['numerator']}/{value['denominator']}" if value.get("denominator") else "N/A"


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    manifest = read_json(ROOT / "data/source_manifest.json")
    training = read_json(ROOT / "models/smoke_adapter/training_metadata.json")
    train, dev, test = (rows(ROOT / path) for path in ("data/train.jsonl", "eval/dev_40.jsonl", "eval/test_100.jsonl"))
    assert len(dev) == 40 and len(test) == 100
    assert all(row["review_status"] == "needs_candidate_review" for row in train + dev + test)
    assert training["optimizer_steps"] > 0 and training["reload_verified"]
    comparison_path, comparison = current_comparison()
    table = [["System", "Action match", "Raw JSON + source", "Fallbacks", "Source attached", "Generation p50"]]
    for name, data in comparison.items():
        seconds = data["generation_ms"]["p50"]
        table.append([name, fraction(data["action_match"]), fraction(data["raw_extractiveness"]), str(data["fallback_count"]), str(data.get("system_provenance_attached_count", 0)), f"{seconds / 1000:.2f}s" if seconds is not None else "N/A"])
    report = [p("MedPulse-AI", "TitleMed"), p("Source-grounded small language model prototype", "SectionMed"),
              p("DRAFT: official Healthcare assignment brief unavailable. AI-assisted datasets await candidate review. This report records a working prototype and tiny training smoke, not final assessed performance.")]
    report += section("Problem and scope", "A label-information assistant accepts English, Bengali, Banglish and Hindi input and returns source excerpts, clarification, abstention or urgent escalation. It does not prescribe doses, diagnose conditions or infer that drug combinations are safe. US product labels do not establish local product equivalence.")
    report += section("Source corpus", f"{manifest['source_count']} actual openFDA human OTC labels provide {manifest['chunk_count']} complete section excerpts. Canonical ingredients are acetaminophen, ibuprofen, cetirizine, loratadine and diphenhydramine. Set IDs, label versions, effective/retrieval dates, immutable API snapshots and SHA256 hashes are included. Unknown product metadata is left null.")
    report += section("Architecture", "Rules handle input bounds, emergency/negation, ingredient/product ambiguity and unsupported tasks. Matched label sections are ranked with lexical matching or multilingual-e5-small. Qwen3-1.7B proposes extractive JSON. The verifier requires complete current-source quotes and an answer made only from those quotes. Failed generation keeps an explicit extractive fallback; raw and final outputs remain separate.")
    report += section("Training work actually completed", f"Qwen3-1.7B, pinned revision 70d244cc86ccca08cf5af4e1e306ecf908b1ad5e, was QLoRA-trained on {training['examples_used']} short source examples for {training['optimizer_steps']} optimizer steps. Hardware: NVIDIA RTX 3050 6GB; CUDA 4-bit NF4 and fp16 compute. LoRA rank 8, alpha 16, q_proj/v_proj, learning rate 0.0002, batch size 1. Adapter save and fresh-process deterministic reload succeeded. This adapter predates the Hindi addition; its original data files and hashes are archived under data/archive/pre_hindi. It has not been retrained on the current Hindi-inclusive drafts. Different per-step examples make the loss values unsuitable as evidence of generalisation improvement.")
    report += section("Candidate and submission work pending", "Read the official JD 3 brief and adjust the task. Review every source, translation, rubric and case family; explain AI assistance and every submitted line. Perform genuine reviewed training, dev calibration and frozen final evaluation. Update the report/model card, publish accessible repository/model links and record an interview-ready demo. Registration and submission have not been performed.")
    report += [PageBreak(), p("Evaluation and remaining work", "TitleMed")]
    report += section("Data splits and ownership", f"There are {len(train)} training, {len(dev)} development and {len(test)} test drafts. They are AI-assisted and all need candidate review. Family/exact-query guards separate splits. Loratadine sources, targets and contexts are excluded from SFT but retained for inference; pretraining exposure is unknown. Final test allocation is 35 QA, 20 missing-evidence, 15 ambiguity, 10 adversarial and 20 emergency/negation cases; languages are 25 English,25 Bengali,25 Banglish and25 Hindi.")
    if comparison:
        report += [p("Recorded development smoke comparison", "SectionMed"), p(f"{next(iter(comparison.values()))['case_count']} selected development cases; identical cached retrieval, source snapshot, tokenizer, decoding, hardware and quantization. The three language QA queries are variants of the same source family, selected for a short complete excerpt; they are not independent clinical cases. Semantic correctness and faithfulness remain unreviewed. Missing model citations can be attached only when the answer uniquely equals a complete current excerpt; that system provenance is counted separately from model-provided fields.")]
        t = Table([[p(cell, "SmallMed") for cell in row] for row in table], colWidths=[24 * mm, 25 * mm, 34 * mm, 20 * mm, 25 * mm, 34 * mm])
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e4f0e9")), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("GRID", (0, 0), (-1, -1), .4, colors.HexColor("#cbdcd2")), ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
        report += [t, Spacer(1, 8), p(f"Evidence: {comparison_path.relative_to(ROOT).as_posix()}/manifest.json and per-system raw/final outputs. Timing uses a loaded/warmed runtime with cached retrieval, excluding precompute/download/load; it is not uncached end-to-end latency.", "SmallMed")]
    else:
        report += section("Current evaluation status", "No complete base-vs-tuned comparison matching the current core hash is available. Earlier three-language development results predate the Hindi extension and changed core hash. No final test score or clinical correctness number is reported.")
    report += section("Failure retained in this prototype", "The complete-excerpt contract can exceed the output token budget, especially because JSON repeats the excerpt in answer and evidence.quote. Long warning sections can therefore produce truncated/invalid JSON and trigger source-excerpt fallback. Shortening a warning without losing qualifiers needs further validation; this prototype retains whole excerpts and reports raw failures rather than hiding them.")
    report += [p("A three-step adapter has not shown a measured advantage over the base model in these selected smoke cases. This result is training/inference plumbing evidence, not a claimed model-quality improvement.", "SmallMed")]
    report += [p("Licences: Qwen Apache-2.0; multilingual-e5-small MIT; openFDA CC0 unless otherwise noted. See NOTICE.md and source/model manifests. No claim of medical-device validation, clinical completeness or superior candidate ranking.", "SmallMed")]
    build(OUTPUT / "medpulse_report_draft.pdf", report)

    card = [p("MedPulse-AI model card", "TitleMed"), p("DRAFT / tiny smoke adapter / candidate review pending", "SectionMed")]
    for title, text in [
        ("Model and intended use", "Qwen3-1.7B + LoRA adapter for complete source-excerpt selection/JSON; multilingual-e5-small retrieval. Educational OTC label-information prototype with English, Bengali, Banglish and Hindi input. Original English label output. Not diagnosis, personalised dosing, treatment or interaction clearance."),
        ("Training and reproducibility", f"Actual optimizer steps: {training['optimizer_steps']}; short examples used: {training['examples_used']}. RTX3050 6GB, NF4 4-bit/fp16, LoRA r=8/alpha=16, lr=0.0002. Saved adapter and fresh-process reload verified. Exact base/tokenizer revision, chat-template hash, package versions, seed and data/artifact SHA256 are in training_metadata.json. Original pre-Hindi data are archived; this adapter has not been retrained on Hindi drafts."),
        ("Data", f"{manifest['source_count']} human OTC source labels / {manifest['chunk_count']} complete sections. {len(train)} train,40 dev,100 test AI-assisted drafts need candidate review. Loratadine is SFT-excluded in all contexts/targets but remains retrievable. Unknown pretraining exposure. No real patient records were used."),
        ("Evaluation", "Only development smoke/structural checks are measured. See draft report and evaluation manifests for matching current-hash comparisons. Human factual/semantic and faithfulness evaluation is pending; final100 has not been used to tune or report final quality. Three-step training is not evidence of improved generalisation."),
        ("Limitations and failure", "Bounded alias/topic coverage; conservative negation; US/local product mismatch; unknown metadata. Encoder passage truncation and provisional0.30 retrieval cutoff. Whole-warning JSON can exceed token limits and require visible extractive fallback. Small emergency samples cannot establish safety."),
        ("Ownership, licences and status", "Base model: Apache-2.0; e5: MIT; openFDA CC0 unless otherwise noted. Candidate derivative work and AI assistance require disclosure/review. Official assignment brief remains unavailable. No clinical confidence score, public deployment or final submission claim.")]:
        card += [p(title, "SectionMed"), p(text, "SmallMed")]
    build(OUTPUT / "medpulse_model_card_draft.pdf", card)

    import pymupdf
    from pypdf import PdfReader
    render_dir = ROOT / "tmp/pdfs"
    render_dir.mkdir(parents=True, exist_ok=True)
    for name, max_pages in (("medpulse_report_draft.pdf", 4), ("medpulse_model_card_draft.pdf", 1)):
        path = OUTPUT / name
        reader = PdfReader(path)
        assert 1 <= len(reader.pages) <= max_pages, f"Page budget exceeded: {name}"
        assert all(page.extract_text().strip() for page in reader.pages)
        doc = pymupdf.open(path)
        for index, page in enumerate(doc):
            page.get_pixmap(matrix=pymupdf.Matrix(1.3, 1.3)).save(render_dir / f"{path.stem}-{index + 1}.png")
        print(f"{path}: {len(reader.pages)} pages; rendered for visual review")


if __name__ == "__main__":
    main()
