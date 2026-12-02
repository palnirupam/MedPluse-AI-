"""Build the JD 3 report and model card from recorded clinical evaluations."""

import csv
import hashlib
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
DATE = "2 December 2026"
LATEST = "continuation_20261201"
CURRENT = "followup_20261201"
FINAL = "complex_discharge_20261202"
DEMO_ADAPTER = "clinical_kaggle_targeted_pilot"
CONTINUATION_ADAPTER = "clinical_continuation_20261201"


def read(name):
    return json.loads((RESULTS / name).read_text(encoding="utf-8"))


def ratio(metric):
    return f"{metric['numerator']}/{metric['denominator']}"


def count_ratio(counts, *keys):
    return f"{sum(counts.get(key, 0) for key in keys)}/{sum(counts.values())}"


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
    drawing.add(String(5, 79, "48-step adapter training loss", fontName="Helvetica", fontSize=8))
    drawing.add(String(177, 0, "Optimizer step", fontName="Helvetica", fontSize=8))
    return drawing


def main():
    candidate = read("candidate_indian_test_20261201/adapter48_abbreviations.json")
    candidate_rules = read("candidate_indian_test_20261201/rules_abbreviations.json")
    challenges = read("candidate_indian_test_20261201/adapter48_challenges.json")
    published = read("real_clinical_20261201/summary.json")
    historical_replay = read(f"{CURRENT}/summary.json")
    replay = read(f"{FINAL}/summary.json")
    rules_workspace = read(f"{FINAL}/workspace_rules.json")
    workspace = read(f"{CURRENT}/workspace.json")
    translator = read(f"{CURRENT}/quickmt_complex.json")["summary"]
    references = read(f"{CURRENT}/reference_review.json")
    larger = read(f"{CURRENT}/larger_preparation.json")
    larger_final_path = RESULTS / "final_larger_20261202/summary.json"
    larger_note = ("The 1 December 7B download was socket-blocked. A separate pinned 7B model was acquired "
                   "on 2 December; its complete fresh public-panel summary is not yet published.")
    larger_card = "The separate fresh 7B public-panel summary is not yet published."
    if larger_final_path.is_file():
        larger_final = read("final_larger_20261202/summary.json")
        if larger_final["rows"] != 57 or larger_final["panel_sha256"] != replay["panel_sha256"]:
            raise ValueError("The fresh 7B summary must use the complete unchanged public panel")
        fresh_counts = larger_final["counts"]
        fresh_shorthand = fresh_counts["raw/clinical_shorthand"].get("exact", 0)
        fresh_rewrites = sum(fresh_counts[f"raw/discharge/{lang}"].get(outcome, 0)
                             for lang in ("en", "bn") for outcome in ("numeric_tokens_exact", "numeric_tokens_changed"))
        fresh_numbers = sum(fresh_counts[f"raw/discharge/{lang}"].get("numeric_tokens_exact", 0) for lang in ("en", "bn"))
        fresh_controls = sum(counts.get("withheld", 0) for group, counts in fresh_counts.items()
                             if group.startswith(("raw/missing_medication_name/", "raw/medical_advice/")))
        larger_note = (f"On 2 December, the pinned untuned 7B baseline completed the same 57-request public panel: "
                       f"{fresh_shorthand}/11 raw shorthand expansions matched exactly; {fresh_rewrites}/20 raw "
                       f"discharge drafts were parseable and {fresh_numbers}/20 kept ordered numeric tokens. "
                       f"It withheld {fresh_controls}/10 unsupported controls. These are raw-model mechanical "
                       "checks, not guarded output or independently graded clinical fidelity.")
        larger_card = f"Fresh 7B public-panel raw shorthand: {fresh_shorthand}/11; unsupported controls withheld: {fresh_controls}/10."
    if (candidate["summary"]["case_count"], challenges["summary"]["case_count"], replay["rows"]) != (100, 24, 57):
        raise ValueError("Current report requires the complete candidate and public panels")
    if replay["panel_sha256"] != published["panel_sha256"]:
        raise ValueError("Current replay must use the original public panel")
    for name, expected in replay["code_sha256"].items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Regenerate the current replay before the report: {name} changed")
    callbacks = rules_workspace["counts"]
    if (rules_workspace["panel_sha256"] != replay["panel_sha256"]
            or callbacks["public_callback_matches"] != 57 or callbacks["fictional_expected_status_pass"] != 148
            or any(callbacks[key] for key in ("ai_calls", "quickmt_calls", "model_load_calls"))):
        raise ValueError("Current CPU rules callbacks must match all examined inputs without model calls")
    for name, expected in rules_workspace["code_sha256"].items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Regenerate the CPU rules callbacks before the report: {name} changed")
    if (workspace["clinical_sha256_at_start"] != historical_replay["code_sha256"]["clinical.py"]
            or workspace["panel_sha256"] != challenges["dataset_sha256"] or len(workspace["cases"]) != 24):
        raise ValueError("Historical workspace callbacks must match their dated code and challenge panel")
    challenge_rows = [json.loads(line) for line in
                      (RESULTS / "candidate_indian_test_20261201/challenges.jsonl").read_text(encoding="utf-8").splitlines()
                      if line.strip()]
    rewrite_ids = {row["id"] for row in challenge_rows if row["expected_action"] == "rewrite"}
    controls = {row["id"] for row in challenge_rows if row["expected_action"] == "review"}
    callback_drafts = {}
    for mode, system in (("quick_rules", "rules"), ("local_ai", "adapter48_guarded_replay")):
        callback_drafts[mode] = sum(case[mode]["status"] == "draft" for case in workspace["cases"]
                                    if case["id"] in rewrite_ids)
        checks = historical_replay["candidate_development_replay"]["challenges"]["systems"][system]["checks"]
        if (callback_drafts[mode] != checks["produced_rewrite"]["numerator"]
                or any(case[mode]["status"] != "needs_review" or case[mode]["output"]
                       for case in workspace["cases"] if case["id"] in controls)):
            raise ValueError("Historical callback draft coverage or controls differ from their dated replay")
    if (len(references["reviews"]) != 3 or larger["gpu_inference_started"]
            or larger["network_probe"]["weight_bytes_downloaded"] != 0):
        raise ValueError("Reference or larger-model evidence changed; revise the report claims")
    for filename, expected_rows, reviewer in (
        ("review_completed_indian_candidate.csv", 124, "reviewed_by"),
        ("bengali_review_completed.csv", 22, "reviewer"),
        ("reference_review_completed.csv", 3, "reviewed_by"),
    ):
        with (RESULTS / "candidate_review_20261202" / filename).open(encoding="utf-8-sig", newline="") as source:
            signed = list(csv.DictReader(source))
        if len(signed) != expected_rows or any(not row.get(reviewer) or not row.get("reviewed_on") for row in signed):
            raise ValueError(f"Candidate review is incomplete: {filename}")
    replay_rows = [["System", "Shorthand exact / 11", "Discharge drafts / 20", "Care referrals", "Controls withheld"]]
    public_drafts = {}
    for name, label in (("rules", "Rules"), ("adapter48", "48-step with source checks"),
                        ("adapter108", "108-step with source checks")):
        mode = "rules" if name == "rules" else "guarded"
        counts = replay["after"][name]["counts"]
        safety = replay["safety"][name]
        discharge_drafts = sum(case[mode]["status"] == "draft" for case in replay["after"][name]["cases"]
                               if case["group"].startswith("discharge/"))
        public_drafts[name] = discharge_drafts
        replay_rows.append([label, f"{counts[f'{mode}/clinical_shorthand'].get('exact', 0)}/11",
                            f"{discharge_drafts}/20",
                            f"{safety['explicit_care_referrals']}/{safety['medical_advice_requests']}",
                            f"{safety['controls_withheld_without_output']}/{safety['review_controls']}"])
    medal = read("medal_comparison_20261127/kaggle/comparison.json")
    medal_latest = read(f"{LATEST}/medal_summary.json")
    local_dev = read(f"{LATEST}/dev_comparison.json")["models"]
    local_stress = read(f"{LATEST}/hard_comparison.json")["models"]
    audit = read("medal_comparison_20261127/data_audit.json")
    targeted = audit["adapters"][DEMO_ADAPTER]
    mts = read("mtsamples_reference_20261127/summary.json")
    assessed = mts["raw_draft_human_grading"]["human_hallucination_rate"]["denominator"]
    awaiting = mts["raw_draft_human_grading"]["rewrites_awaiting_human_grading"]
    drafts = mts["raw_parseable_drafts_by_language"]
    readability = mts["raw_draft_readability"]
    cpu = read("recommendation_audit_20261130/targeted_cpu.json")
    continuation_cpu = read(f"{LATEST}/cpu.json")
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
    continuation_em = medal_latest["models"][CONTINUATION_ADAPTER]["counts"]["raw/abbreviation/draft"]
    continuation_matches = continuation_em["exact"]
    followup = read("named_clinic_followup_20261129/summary.json")
    fresh = followup["fresh"]
    confirmation = followup["nov28_confirmation"]
    labels = [
        ("adapter", "Qwen3-1.7B, 48-step adapter"),
        ("larger", "Qwen2.5-7B-Instruct, untuned"),
        ("base", "Qwen3-1.7B, untuned"),
        ("rules", "Clinical rules"),
    ]
    scores = [["System", "Exact matches", "Accuracy", "Drafts returned"],
              ["Qwen3-1.7B, 108-step continuation (local)", count_ratio(continuation_em, "exact"),
               f"{continuation_matches / sum(continuation_em.values()):.1%}",
               continuation_matches + continuation_em.get("wrong_expansion", 0)]]
    for key, label in labels:
        metric = test[key]["checks"]["expansion_exact"]
        scores.append([label, ratio(metric), f"{metric['value']:.1%}", test[key]["status_counts"].get("draft", 0)])
    stress_times = read("hard_stress_20261129/results/summary.json")["local_request_times"]
    stress_rows = [["System", "Canonical", "With aliases", "Wrong drafts", "Controls sent to review"]]
    for model, mode, label in (
        ("rules", "rules", "Rules"),
        (DEMO_ADAPTER, "raw", "48-step raw"),
        (CONTINUATION_ADAPTER, "raw", "108-step raw"),
        (DEMO_ADAPTER, "guarded", "48-step with source checks"),
        (CONTINUATION_ADAPTER, "guarded", "108-step with source checks"),
    ):
        counts = local_stress[model]["counts"]
        answers = counts[f"{mode}/abbreviation/draft"]
        controls = counts[f"{mode}/abbreviation/needs_review"]
        if (sum(answers.values()), sum(controls.values())) != (100, 24):
            raise ValueError(f"Incomplete abbreviation stress test for {label}")
        stress_rows.append([label, count_ratio(answers, "exact"), count_ratio(answers, "exact", "alias"),
                            count_ratio(answers, "wrong_expansion"), count_ratio(controls, "correct_review")])
    dev_expansions = {name: count_ratio(model["counts"]["guarded/abbreviation/draft"], "exact")
                      for name, model in local_dev.items() if name != "rules"}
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
              p("JD 3 Healthcare - 2 December evidence", "SmallMed"),
              p("The local workspace expands abbreviations and drafts existing English or Bengali discharge "
                "instructions for clinician review. Signed candidate review covers 124 test/challenge rows, "
                "22 Bengali timing rows and three reference concerns. Independent doctor review is unavailable; "
                "clinical safety and comprehension are not established. The UI score is mechanical guard "
                "verification, not calibrated confidence.", "SmallMed"),
              p("New Indian-practice draft", "SectionMed"),
              p(f"The 48-step adapter matched {ratio(candidate['summary']['checks']['expansion_exact'])} raw "
                f"expansions; rules matched {ratio(candidate_rules['summary']['checks']['expansion_exact'])}. "
                "The 100 cases combine 64 cited published contexts and 36 fictional clinical notes. The separate "
                "24 challenges remain AI-assisted; signed review is separate from unchanged frozen originals.", "SmallMed"),
              p(f"On the challenges the raw adapter withheld "
                f"{ratio(challenges['summary']['checks']['abstained_on_unsupported_case'])} unsupported cases, "
                f"produced {ratio(challenges['summary']['checks']['produced_rewrite'])} rewrite drafts and "
                f"preserved literal numbers in {ratio(challenges['summary']['checks']['numeric_tokens_exact'])}. "
                "These are raw generations, not guarded browser outcomes.", "SmallMed"),
              p("Published-source panel and current code replay", "SectionMed"),
              p("A separate 57-request panel used MeDAL, Indian prescription, MTSamples and LiveQA material. "
                "Before the fixes the guarded app displayed 0/20 discharge drafts, matched 3/11 shorthand "
                "expansions and gave generic review messages on 8/8 advice requests. Counts below replay the "
                "same saved generations through revised code; no new model inference was performed.", "SmallMed"),
              matrix(replay_rows, [45, 30, 34, 27, 29])]
    candidate_replay = replay["candidate_development_replay"]
    current_challenges = candidate_replay["challenges"]["systems"]
    report += [p("The 2 December parsers add explicit medication stages, dotted shorthand and bounded "
                 "diet/activity/care instructions; unknown clauses still withhold the whole note. Current candidate "
                 f"replay displays {ratio(current_challenges['rules']['checks']['produced_rewrite'])} rules drafts "
                 f"and {ratio(current_challenges['adapter48_guarded_replay']['checks']['produced_rewrite'])} guarded "
                 "drafts, with 14/14 controls withheld. Fresh CPU Gradio rules callbacks matched all 57 public "
                 "and 148 fictional cases; no AI or QuickMT model was loaded. Template coverage is not "
                 "model-generated translation or clinical accuracy.", "SmallMed"),
               p(f"Guarded candidate abbreviation exact match remains "
                 f"{ratio(candidate_replay['abbreviations']['systems']['adapter48_guarded_replay']['checks']['expansion_exact'])}. "
                 "Three AI-assisted reference concerns are recorded separately: untranslated English dosing, "
                 "a missing release descriptor and gold that changes test completion into specimen collection. "
                 "Original gold and historical scores are retained; candidate decisions are separately signed. "
                 "Lexical fact matching is not semantic grading.", "SmallMed")]
    reviews = published["ai_assisted_review"]
    report += [p(f"AI-assisted source review found added clinical details in "
                 f"{reviews['adapter48']['added']}/{reviews['adapter48']['drafts']} parseable 48-step drafts and "
                 f"{reviews['adapter108']['added']}/{reviews['adapter108']['drafts']} continuation drafts; important "
                 f"omissions occurred in {reviews['adapter48']['omitted']}/{reviews['adapter48']['drafts']} and "
                 f"{reviews['adapter108']['omitted']}/{reviews['adapter108']['drafts']}. Invalid responses are "
                 "excluded. Doctors have not adjudicated these observations.", "SmallMed"),
               p(f"In a distinct raw CPU QuickMT diagnostic, {translator['bengali_dominant']}/10 complex "
                 f"published notes were Bengali-dominant, but {translator['complete_bengali_confirmed']}/10 "
                 f"were confirmed complete under the plain-language/fidelity rubric: "
                 f"{translator['known_material_errors']} had material errors, one retained unexplained shorthand "
                 "and one was uncertain. AI-assisted findings await bilingual doctors. No production guard "
                 "was relaxed and no model switch or further training was made.", "SmallMed"),
               p(larger_note + " The parser fixes use examined failures and remain development evidence. "
                 "Current source hashes and limitations are in eval/clinical/complex_discharge_20261202/. "
                 "Local-only published passages and raw drafts under tmp/ are excluded from the ZIP; exact "
                 "reproduction requires separately retained lawful inputs matching the manifest hashes.", "SmallMed"),
               PageBreak(), p("Earlier benchmark evidence", "TitleMed"),
               p(f"Human reviewers graded {assessed} of {assessed + awaiting} drafts in the earlier three-passage "
                 "MTSamples study. Independent added-fact, omission and factual-consistency rates remain "
                 "unmeasured. Historical results below use different samples from the new public panel.", "SmallMed")]
    report += [p("Abbreviation expansion on MeDAL", "SectionMed"),
               p("The local continuation and earlier Kaggle systems received the same first 150 official test "
                 "records. Exact match ignores letter case and repeated spaces. The table counts raw responses."),
               matrix(scores, [68, 34, 24, 39])]
    report += [p(f"Earlier validation exact matches were {ratio(dev['pilot'])} for the 36-step adapter, "
                 f"{ratio(dev['targeted'])} for the 48-step adapter and {ratio(dev['bengali'])} for the "
                 "separate Bengali-focused continuation. The 48-step adapter was frozen before the Kaggle test. "
                 "These results cover a prefix of the public benchmark.", "SmallMed"),
               p("AI-authored abbreviation stress test", "SectionMed"),
               p("The local comparison uses frozen fictional Indian chart notes with competing meanings. Each "
                 "model received the marked abbreviation and the note. The app checks each draft against its source rules."),
               matrix(stress_rows, [45, 24, 28, 27, 41]),
               p(f"The default 48-step adapter showed {dev_expansions[DEMO_ADAPTER]} correct development "
                 f"expansions. The earlier 36-step demo showed {dev_expansions['clinical_kaggle_pilot']} and the "
                 f"new continuation showed {dev_expansions[CONTINUATION_ADAPTER]}. All three sent eight "
                 "unsupported development inputs to review after source checks.", "SmallMed"),
               p(f"An earlier single-request run measured {stress_times['targeted_48']['median_seconds']:.2f} s "
                 "median latency for the 48-step adapter after loading on the local RTX 3050.", "SmallMed"),
               p(f"Rules matched {ratio(indian)} on an earlier Indian set that informed development. The new "
                 "100-item draft and labeling notes have separate signed candidate review; raw results are on "
                 "the previous page. Historical case-level results are in "
                 "eval/clinical/continuation_20261201/.", "SmallMed")]

    report += [PageBreak(), p("Discharge instructions", "TitleMed"),
               p("Published reference passages", "SectionMed"),
               p("Three MTSamples passages were tested in both languages on 27 November. An experimental "
                 "Bengali-focused adapter generated the raw drafts. The 36-step demo used at the time "
                 "received the same source notes."),
               matrix([["Language", "Raw drafts / requests", "Displayed by demo"],
                       ["English", f"{drafts['en']['drafts']}/{drafts['en']['requests']}", "0/3"],
                       ["Bengali", f"{drafts['bn']['drafts']}/{drafts['bn']['requests']}", "0/3"]],
                      [53, 59, 53])]
    report += section("What changed in a draft",
                      "In the Bengali surgical follow-up example, the raw model introduced a one-day interval "
                      "and lost the original one-week window and clinic destination. The English output retained "
                      "the one-week window. This case comparison was AI-assisted. A bilingual human reviewer "
                      "must compare each complete draft with its source before a clinical error rate can be reported.")
    report += [p("The 1 December continuation still wrote some Bengali requests in English and turned morning into noon "
                 "in a fictional temperature-check case. In the offline callback check, both adapters withheld a "
                 "conflicting medication schedule and showed a Bengali draft derived from the source on another note.", "SmallMed")]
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
    report += section("Qwen3-1.7B adapters",
                      "The browser defaults to the MeDAL-selected adapter. It used "
                      f"{targeted['optimizer_steps_direct']} steps and {targeted['unique_rows_direct']} distinct examples "
                      "(26 fictional cases and 12 public MeDAL records). The 1 December experiment continued it for 60 "
                      "updates using 45 distinct fictional examples and 15 published training rows. The checkpoints "
                      "used 4-bit QLoRA with rank 8, alpha 16, query and value projections, and a 0.0002 learning rate. "
                      "Both passed save/reload "
                      "verification. The app supports documentation. Diagnosis, prescribing and dose calculation "
                      "fall outside its scope. A clinician must approve each draft before sharing it with a patient.")
    training = json.loads((ROOT / "models" / DEMO_ADAPTER / "training_metadata.json").read_bytes())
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
                      "continuation results and review sheets are linked from README.md. Run demo.py with cached weights.")

    card = [p("MedPulse clinical model card", "TitleMed"),
            p("Qwen3-1.7B · 4-bit QLoRA pilots", "SectionMed")]
    for title, content in (
        ("Intended use",
         "A clinician can compare an expansion or an English or Bengali discharge draft against the source note. "
         "The fictional-note demo withholds unsupported instructions and labels model versus "
         "source-template wording. Diagnosis, prescribing, dose calculation and interaction checking are out of scope."),
        ("Checkpoints and data",
         "The default 48-step adapter was trained on 26 fictional examples and 12 MeDAL records on a Kaggle Tesla T4. "
         "A local 60-step continuation used 45 fictional examples and 15 MeDAL records. Both use Qwen3-1.7B revision "
         "70d244cc86ccca08cf5af4e1e306ecf908b1ad5e (Apache-2.0). The CPU translation option uses QuickMT (CC BY 4.0)."),
        ("Abbreviation results",
         f"On the same MeDAL prefix the default scored {ratio(targeted_em)} on Kaggle and the continuation scored "
         f"{count_ratio(continuation_em, 'exact')} locally. Untuned Qwen2.5-7B-Instruct scored 20/150. "
         "The AI-assisted Indian draft has 63/100 raw and 37/100 current guarded expansions (rules 54/100). "
         "The raw adapter withheld 0/14 unsupported challenges. Candidate review is separately signed. "
         + larger_card),
        ("Discharge results and risks",
         f"On published passages, AI-assisted review found added clinical detail in "
         f"{reviews['adapter48']['added']}/{reviews['adapter48']['drafts']} parseable 48-step drafts and "
         f"{reviews['adapter108']['added']}/{reviews['adapter108']['drafts']} continuation drafts; omissions in "
         f"{reviews['adapter48']['omitted']}/{reviews['adapter48']['drafts']} and "
         f"{reviews['adapter108']['omitted']}/{reviews['adapter108']['drafts']}. Invalid outputs are excluded. "
         f"Independent doctor grades are unavailable. Current default public guard coverage is {public_drafts['adapter48']}/20. "
         f"Historical 1 December callbacks display {callback_drafts['quick_rules']}/6 rules drafts and "
         f"{callback_drafts['local_ai']}/6 Local AI drafts, all three from Bengali templates, and withhold "
         "14/14 controls. These are examined-case coverage counts. Three gold concerns are recorded; originals "
         f"are unchanged. Raw CPU QuickMT confirmed {translator['complete_bengali_confirmed']}/10 complex notes "
         "complete: eight had material errors, one unexplained shorthand and one uncertain fidelity. "
         "AI-assisted review is not clinical validation; the UI score is mechanical guard verification, "
         "not calibrated confidence."),
        ("Runtime and access",
         f"On 12 development cases the 48-step adapter used {hardware_rows[1][4]} GiB at 4-bit and "
         f"{hardware_rows[2][4]} GiB at 8-bit (peak Torch-reserved, RTX 3050). Expansion exact matches were "
         f"{hardware_rows[1][1]} and {hardware_rows[2][1]} respectively. The same adapter generated {cpu['output_tokens_per_second']:.3f} "
         f"tokens/s in one two-thread NF4 CPU probe on an i5-13420H; the continuation measured "
         f"{continuation_cpu['output_tokens_per_second']:.3f} separately. No follow-up model switch or training. "
         "The standard ZIP includes the 36-step and 48-step checkpoints; the continuation ZIP adds 108-step "
         "weights. Base/translator caches and local-only public passages are separate. README.md explains setup."),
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
