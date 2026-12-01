"""Build the JD 3 report and model card from recorded clinical evaluations."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

import pymupdf
from make_documents import OUTPUT, ROOT, build, p, section
from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.graphics.shapes import Drawing, String
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Table, TableStyle

RESULTS = ROOT / "eval/clinical"
DATE = "30 November 2026"


def read(name):
    return json.loads((RESULTS / name).read_text(encoding="utf-8"))


def ratio(metric):
    return f"{metric['numerator']}/{metric['denominator']}"


def matrix(rows, widths):
    cells = [[p(f"<b>{cell}</b>" if i == 0 else str(cell), "SmallMed") for cell in row]
             for i, row in enumerate(rows)]
    table = Table(cells, colWidths=[width * mm for width in widths], hAlign="LEFT", repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dceee8")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f1f6f3")]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return table


def training_curve(losses):
    chart = LinePlot()
    chart.x, chart.y, chart.width, chart.height = 29, 21, 355, 49
    chart.data = [list(enumerate(losses, start=1))]
    chart.xValueAxis.valueMin, chart.xValueAxis.valueMax = 1, len(losses)
    chart.xValueAxis.valueSteps = [1, 12, 24, 36, len(losses)]
    chart.yValueAxis.valueMin, chart.yValueAxis.valueStep = 0, 1
    chart.lines[0].strokeColor = colors.HexColor("#08796e")
    chart.lines[0].strokeWidth = 1.2
    drawing = Drawing(410, 88)
    drawing.add(chart)
    drawing.add(String(5, 79, "Training loss", fontName="Helvetica", fontSize=8))
    drawing.add(String(177, 0, "Optimizer step", fontName="Helvetica", fontSize=8))
    return drawing


def main():
    medal = read("medal_comparison_20261127/kaggle/comparison.json")
    audit = read("medal_comparison_20261127/data_audit.json")
    pilot = audit["adapters"]["clinical_kaggle_pilot"]
    targeted = audit["adapters"]["clinical_kaggle_targeted_pilot"]
    mts = read("mtsamples_reference_20261127/summary.json")
    assessed = mts["raw_draft_human_grading"]["human_hallucination_rate"]["denominator"]
    awaiting = mts["raw_draft_human_grading"]["rewrites_awaiting_human_grading"]
    drafts = mts["raw_parseable_drafts_by_language"]
    readability = mts["raw_draft_readability"]
    cpu = read("recommendation_audit_20261130/targeted_cpu.json")
    precision = [read(f"recommendation_audit_20261130/dev_{bits}bit.json") for bits in (4, 8)]
    hardware_rows = [["Weights", "Expansion exact", "Parseable rewrites", "Tokens/s", "Peak GiB*"]]
    for result in precision:
        runtime = result["runtime"]
        if (result["dataset_sha256"] != precision[0]["dataset_sha256"]
                or runtime["adapter_weights_sha256"] != cpu["adapter_weights_sha256"]):
            raise ValueError("Hardware comparison requires the same development set and adapter")
        checks = result["summary"]["checks"]
        hardware_rows.append([runtime["quantization"], ratio(checks["expansion_exact"]),
                              ratio(checks["produced_rewrite"]), f"{runtime['generation_tokens_per_second']:.2f}",
                              f"{runtime['peak_torch_reserved_bytes'] / 1024**3:.2f}"])
    indian = read("rules_indian_abbreviation.json")["summary"]["checks"]["expansion_exact"]
    dev = medal["dev_expansion_exact"]
    test = medal["test"]
    targeted_em = test["adapter"]["checks"]["expansion_exact"]
    followup = read("named_clinic_followup_20261129/summary.json")
    fresh = followup["fresh"]
    confirmation = followup["nov28_confirmation"]
    labels = [
        ("adapter", "Qwen3-1.7B, 48-step adapter"),
        ("larger", "Qwen2.5-7B-Instruct, untuned"),
        ("base", "Qwen3-1.7B, untuned"),
        ("rules", "Clinical rules"),
    ]
    scores = [["System", "Exact matches", "Accuracy", "Drafts returned"]]
    for key, label in labels:
        metric = test[key]["checks"]["expansion_exact"]
        scores.append([label, ratio(metric), f"{metric['value']:.1%}", test[key]["status_counts"].get("draft", 0)])
    stress = read("hard_stress_20261129/results/summary.json")
    stress_counts = stress["counts"]
    stress_times = stress["local_request_times"]
    raw_control_guesses = sum(stress_counts[key]["controls"].get("unsupported_draft", 0)
                              for key in ("demo_36", "targeted_48"))
    stress_rows = [["System", "Canonical", "With aliases", "Wrong drafts", "Controls sent to review"]]
    accepted, reviews = {}, {}
    for key, label in [("rules", "Rules"), ("demo_36", "36-step raw"), ("demo_guard", "36-step browser checks"),
                       ("targeted_48", "48-step raw")]:
        answerable, controls = stress_counts[key]["answerable"], stress_counts[key]["controls"]
        n, m = sum(answerable.values()), sum(controls.values())
        if (n, m) != (100, 24):
            raise ValueError(f"Incomplete abbreviation stress test for {key}")
        canonical = answerable.get("canonical_match", 0)
        accepted[key] = f"{canonical + answerable.get('alias_match', 0)}/{n}"
        reviews[key] = f"{controls.get('correct_review', 0)}/{m}"
        stress_rows.append([label, f"{canonical}/{n}", accepted[key], f"{answerable.get('wrong_expansion', 0)}/{n}",
                            reviews[key]])
    calls = [["Panel and app revision", "Correct / eligible", "Controls withheld"],
             ["28 Nov · familiar first panel, replay", "8/8", "4/4"]]
    for label, result in [
        ("28 Nov · unseen confirmation", confirmation["before"]),
        ("29 Nov · same confirmation, development replay", confirmation["first_replay"]),
        ("29 Nov · fresh panel, prior app", fresh["before"]),
        ("29 Nov · same fresh panel, first revision", fresh["after"]),
    ]:
        calls.append([label, f"{result['correct_eligible']}/{result['eligible']}",
                      f"{result['controls_withheld']}/{result['controls']}"])

    report = [p("MedPulse clinical documentation", "TitleMed"),
              p("JD 3 Healthcare · Evaluation report", "SectionMed"),
              p(f"<b>Added facts, important omissions and factual consistency.</b> Human reviewers have graded "
                f"{assessed} of {assessed + awaiting} model drafts from published discharge instructions. "
                "All three rates remain unmeasured. The local workspace expands abbreviations in context "
                "and drafts existing instructions in English or Bengali for a clinician to check.")]
    report += [p("Abbreviation expansion on MeDAL", "SectionMed"),
               p("All four systems received the same first 150 test records from the official release. Exact "
                 "match ignores letter case and repeated spaces. A review request, invalid response or different "
                 "expansion earns zero. The table counts raw responses before the app checks them."),
               matrix(scores, [68, 34, 24, 39])]
    report += [p(f"Validation exact matches were {ratio(dev['pilot'])} for the 36-step browser adapter, "
                 f"{ratio(dev['targeted'])} for the 48-step adapter and {ratio(dev['bengali'])} for the "
                 "108-step Bengali continuation. The highest scorer was frozen before testing. The two-answer "
                 "lead over the 7B model applies to this prefix of a million-record test split.", "SmallMed"),
               p("AI-authored abbreviation stress test", "SectionMed"),
               p("A separate panel used fictional Indian chart notes with competing meanings, including ambiguous "
                 "controls. Each model received the abbreviation and its note. The browser checks replayed the "
                 "36-step responses through the app's rules. The scoring key and aliases were frozen before inference."),
               matrix(stress_rows, [45, 24, 28, 27, 41]),
               p("The first three counts use all 100 answerable cases. A valid draft outside the accepted set is "
                 "wrong. Withheld and invalid responses earn zero matches. Controls require an explicit review request. "
                 "In Q058 and Q117, a counterfoil number links C/S to a laboratory slip or a birth record. "
                 "The 36-step model answered cesarean section on both, overlooking the laboratory link in Q058.", "SmallMed"),
               p(f"Median request times after loading were {stress_times['demo_36']['median_seconds']:.2f} s "
                 f"for the 36-step model and {stress_times['targeted_48']['median_seconds']:.2f} s for the "
                 "48-step model on the local RTX 3050. Each received the 124 notes one at a time.", "SmallMed"),
               p(f"Rules matched {ratio(indian)} on an earlier Indian set that informed development. A separate "
                 "AI-drafted worksheet awaits candidate review. The candidate's own 100 items, labeling notes and "
                 "final Indian-practice score are pending. Per-case stress results and grading keys are in "
                 "eval/clinical/hard_stress_20261129/.", "SmallMed")]

    report += [PageBreak(), p("Discharge instructions", "TitleMed"),
               p("Published reference passages", "SectionMed"),
               p("Three MTSamples passages were tested in both languages on 27 November. An experimental "
                 "108-step Bengali-focused adapter generated the raw drafts. The default 36-step demo and "
                 "its source checks were evaluated separately."),
               matrix([["Language", "Raw drafts / requests", "Displayed by demo"],
                       ["English", f"{drafts['en']['drafts']}/{drafts['en']['requests']}", "0/3"],
                       ["Bengali", f"{drafts['bn']['drafts']}/{drafts['bn']['requests']}", "0/3"]],
                      [53, 59, 53])]
    report += section("What changed in a draft",
                      "In the Bengali surgical follow-up example, the raw model introduced a one-day interval "
                      "and lost the original one-week window and clinic destination. The English output retained "
                      "the one-week window. This case comparison was AI-assisted. A bilingual human reviewer "
                      "must compare each complete draft with its source before a clinical error rate can be reported.")
    report += [p(f"English Automated Readability Index was {readability['english_automated_readability_index']:.1f} "
                 f"across the three raw drafts. It estimates US grade level from character and sentence length. "
                 f"The two Bengali drafts averaged {readability['readability_proxy_average_whitespace_words_per_sentence']['bn']['value']:.1f} "
                 "words per sentence. A reader assessment of comprehension at age 13 is pending.", "SmallMed")]
    report += [p("Bengali follow-up calls", "SectionMed"),
               p("For fictional notes naming clinics or teams, a correct visible draft must preserve every action, "
                 "threshold, unit, time limit and recipient. Contradictory or incomplete instructions should go "
                 "to review. Counts below concern the offline QuickMT option and its source checks."),
               matrix(calls, [83, 41, 41])]
    report += [p("The new 29 November panel was frozen separately from the examples used for diagnosis. "
                 "All five visible drafts used source templates. A waking-temperature check and subsequent "
                 "call were preserved together. The app withheld three eligible notes, including a blood "
                 "pressure check after five minutes of quiet sitting. Neither version displayed an incorrect "
                 "draft on these 12 notes. Grades are AI-assisted source comparisons. After the app began "
                 "withholding incompatible same-day measurement and call times, final replay reproduced every "
                 "outcome on both panels.", "SmallMed"),
               p("On ten additional fictional medication-schedule probes, verification previously showed two "
                 "conflicting expansions. The updated app withheld all six review cases and displayed two correct "
                 "expansions on four answerable notes. Per-case results are in "
                 "eval/clinical/recommendation_audit_20261130/.", "SmallMed")]

    report += [PageBreak(), p("Training, runtime and sources", "TitleMed")]
    report += section("Two Qwen3-1.7B adapters",
                      f"The browser defaults to a {pilot['optimizer_steps_direct']}-step adapter trained on "
                      f"{pilot['unique_rows_direct']} distinct examples. The MeDAL-selected adapter used "
                      f"{targeted['optimizer_steps_direct']} steps and {targeted['unique_rows_direct']} distinct examples "
                      "(26 fictional cases and 12 public MeDAL records). Both used 4-bit QLoRA, rank 8, "
                      "alpha 16, query and value projections and a 0.0002 learning rate. Both passed save/reload "
                      "verification. The app supports documentation. Diagnosis, prescribing and dose calculation "
                      "fall outside its scope. A clinician must approve each draft before sharing it with a patient.")
    training = json.loads((ROOT / "models/clinical_kaggle_targeted_pilot/training_metadata.json").read_bytes())
    if len(training["losses"]) != targeted["optimizer_steps_direct"]:
        raise ValueError("Missing optimizer steps in the selected adapter's training curve")
    report.append(training_curve(training["losses"]))
    report += [p("Hardware and quantization", "SectionMed"),
               matrix(hardware_rows, [24, 35, 46, 25, 35]),
               p("*Peak Torch-reserved GPU memory on a 6 GB RTX 3050 Laptop GPU. The same 48-step adapter "
                 "decoded all 12 synthetic development cases with greedy generation. Speeds exclude loading. "
                 "The extra parseable 8-bit rewrite was in English. Human grading is pending. "
                 f"The model with adapter has {cpu['parameter_count']:,} parameters. On an i5-13420H, two CPU "
                 f"threads generated {cpu['output_tokens']} tokens in {cpu['timed_generate_seconds']:.1f} s "
                 f"with 4-bit weights and FP32 compute ({cpu['output_tokens_per_second']:.3f} tokens/s).", "SmallMed")]
    report += section("Data sources and rights",
                      "MeDAL was retrieved on 26 November and the selected prefixes were verified on 27 November 2026. "
                      "Courtesy of the U.S. National Library of Medicine. PubMed/MEDLINE terms apply and individual "
                      "abstracts can carry their own rights. The audit found no exact abstract or normalized input "
                      "overlap with the 261 available fine-tuning records. The rules had previously seen the test "
                      "prefix. Base-model pretraining overlap is unknown. "
                      '<link href="https://zenodo.org/records/4482922" color="#08796e">MeDAL release</link>')
    report += [p("MTSamples excerpts were accessed through a Kaggle mirror on 27 November for reference. Two were "
                 "matched by passage hash against the publisher. The third was matched by title, category and ID. "
                 "Source passages and derived outputs stay in the local review folder. "
                 '<link href="https://www.mtsamples.com/site/pages/disclaimer.asp" color="#08796e">Publisher terms</link>'),
               p("Qwen3-1.7B and Qwen2.5-7B-Instruct use Apache-2.0. The optional English-to-Bengali translator "
                 "uses QuickMT's 185M model under CC BY 4.0, pinned for the 28 November experiments. "
                 "Codex assisted with code, synthetic data and comparisons. NOTICE.md and AI_USE.md record usage. "
                 '<link href="https://huggingface.co/quickmt/quickmt-en-bn/tree/89ed6abf2cf28b613b8302a164f3a45660efd39b" '
                 'color="#08796e">QuickMT model and attribution</link>', "SmallMed")]
    report += section("Reproduce the comparison",
                      "Run artifacts/medpulse_medal_comparison.ipynb on a T4. The local quantization commands, "
                      "case results and review sheets are linked from README.md. Run demo.py with cached weights.")

    card = [p("MedPulse clinical model card", "TitleMed"),
            p("Qwen3-1.7B · 4-bit QLoRA pilots", "SectionMed")]
    for title, content in (
        ("Intended use",
         "A clinician can compare an expansion or an English or Bengali discharge draft against the source note. "
         "The offline demo is for fictional notes. It withholds unsupported instructions and identifies model "
         "wording and Bengali source-template wording. Diagnosis, prescribing, dose calculation and interaction "
         "checking fall outside its scope."),
        ("Checkpoints and data",
         "The default browser adapter used 36 steps on 30 distinct synthetic and public MeDAL records. "
         "The abbreviation benchmark uses a separate 48-step adapter trained on 26 fictional examples and 12 "
         "MeDAL records. The checkpoints use Qwen3-1.7B revision 70d244cc86ccca08cf5af4e1e306ecf908b1ad5e "
         "(Apache-2.0). Training used a Kaggle Tesla T4. The CPU translation option uses QuickMT (CC BY 4.0)."),
        ("Abbreviation results",
         f"The 48-step adapter matched {ratio(targeted_em)} ({targeted_em['value']:.1%}) on the first 150 "
         "official MeDAL test records. Untuned Qwen2.5-7B-Instruct matched 20/150, untuned Qwen3-1.7B "
         "and rules each matched 0/150. On a separate AI-authored stress test, the 36-step and 48-step "
         f"raw models matched {accepted['demo_36']} and {accepted['targeted_48']} including predefined aliases. "
         f"Across the two raw runs, {raw_control_guesses}/48 responses to ambiguous controls were unsupported guesses. "
         f"The 36-step browser checks showed {accepted['demo_guard']} correct answers and requested review "
         f"on {reviews['demo_guard']} ambiguous controls. Candidate-authored Indian-practice accuracy is pending."),
        ("Discharge results and risks",
         "A raw Bengali model draft replaced a one-week clinic follow-up with a one-day interval. "
         "The 36-step demo withheld all six MTSamples requests. Added-fact, omission and factual-consistency rates "
         "await human grading of the five raw drafts from the separate 108-step model. The guarded Bengali CPU "
         "route displayed 8/8 familiar cases and 0/8 unseen cases on 28 November. Revisiting those eight misses "
         "yielded 8/8 on replay. On a fresh 29 November panel, correct eligible drafts rose from 3/8 to 5/8 "
         "with zero wrong drafts shown and all four controls withheld. All five drafts used source templates. "
         "Grading was AI-assisted. Final replay after a schedule check reproduced both panels. "
         "See eval/clinical/named_clinic_followup_20261129/summary.json."),
        ("Runtime and access",
         f"On 12 development cases the 48-step adapter used {hardware_rows[1][4]} GiB at 4-bit and "
         f"{hardware_rows[2][4]} GiB at 8-bit (peak Torch-reserved, RTX 3050). Expansion exact matches were "
         f"{hardware_rows[1][1]} and {hardware_rows[2][1]} respectively. The same adapter generated {cpu['output_tokens_per_second']:.3f} "
         "tokens/s in one two-thread NF4 CPU probe on an i5-13420H. "
         "The project ZIP includes both adapters under models/. README.md gives the base-model setup "
         "and offline demo command."),
    ):
        card += [p(title, "SectionMed"), p(content)]

    OUTPUT.mkdir(parents=True, exist_ok=True)
    previews = ROOT / "tmp/pdfs"
    previews.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUTPUT) as staging:
        documents = (("healthcare_report_draft", "MedPulse clinical evaluation report", report, 4),
                     ("healthcare_model_card_draft", "MedPulse clinical model card", card, 1))
        for name, title, story, limit in documents:
            target = OUTPUT / (name + ".pdf")
            staged = Path(staging) / target.name
            build(staged, story, date=DATE)
            with pymupdf.open(staged) as pdf:
                pdf.set_metadata({"title": title, "author": "MedPulse-AI project", "subject": "JD 3 Healthcare"})
                pdf.saveIncr()
                if not 1 <= len(pdf) <= limit or any(len(page.get_text()) < 100 for page in pdf):
                    raise ValueError(f"{target.name} exceeds the page budget or has an empty page")
                for index, page in enumerate(pdf, 1):
                    page.get_pixmap(matrix=pymupdf.Matrix(1.2, 1.2)).save(previews / f"{name}-{index}.png")
                print(f"{target.name}: {len(pdf)} {'page' if len(pdf) == 1 else 'pages'}")
            staged.replace(target)


if __name__ == "__main__":
    main()
