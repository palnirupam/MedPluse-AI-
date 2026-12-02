"""Gradio workspace for the two clinical documentation tasks."""
from html import escape
from pathlib import Path
from threading import Thread

from bengali_translation import BengaliTranslator
from clinical import MAX_INPUT_CHARS, expand_abbreviation, mechanical_confidence, rewrite_discharge
from clinical_ml import ClinicalPreview
from frontend.local_ai import BrowserClinicalGenerator

ABBREVIATION_EXAMPLES = (
    ("Eye note", "The patient has OD pain and blurred vision.", "OD"),
    ("Medication note", "The oral medication is prescribed OD in the morning.", "OD"),
    ("Unclear note", "Review OD at the next visit.", "OD"),
)
DISCHARGE_EXAMPLE = (
    "Take DemoMed 1 tablet by mouth twice daily for 5 days.\n"
    "Keep the dressing dry.\n"
    "Return for follow-up in 7 days."
)


def _empty_result(action):
    return (f'<div class="empty-result"><span class="paper-icon" aria-hidden="true"></span>'
            f'<p>Select <strong>{action}</strong> to see the result here.</p></div>')


def render_clinical_result(result):
    result = mechanical_confidence(result)
    status = result["status"]
    headings = {"draft": "Draft for review", "needs_review": "Clinician review needed", "invalid": "Check your input"}
    language = "bn" if result.get("language") == "bn" else "en"
    output = ""
    if result["output"]:
        output = f'<p class="result-text" lang="{language}">{escape(result["output"])}</p>'
    issues = "".join(f"<li>{escape(issue)}</li>" for issue in result["issues"])
    source = ""
    if result.get("source"):
        source = ('<details class="result-source"><summary>Compare with the original note</summary>'
                  f'<p>{escape(result["source"])}</p></details>')
    alternative = ""
    if status == "needs_review" and result.get("alternative_rules_draft"):
        alternative = ('<details class="result-source"><summary>Show the Quick rules draft</summary>'
                       f'<p class="rules-draft" lang="en">{escape(result["alternative_rules_draft"])}</p>'
                       '<p class="review-note">A clinician must check this draft before sharing it with a patient.</p></details>')
    review = '<p class="review-note">A clinician must check this draft before sharing it with a patient.</p>' if output else ""
    method = "Quick rules"
    if result.get("output_method") == "source_template":
        method = ('Bengali draft from source templates · <span lang="bn">মূল নির্দেশ থেকে নিয়মভিত্তিক বাংলা খসড়া</span>'
                  if language == "bn" else "English draft from source templates")
    elif result.get("output_method") == "input_limit":
        method = "Local AI input limit"
    elif result.get("output_method") in ("quickmt", "quickmt_unavailable", "input_check"):
        method = {"quickmt": "QuickMT · offline CPU", "quickmt_unavailable": "QuickMT unavailable",
                  "input_check": "Original note checked before translation"}[result["output_method"]]
    elif "candidate_status" in result:
        method = {None: "Input checked before AI", "unavailable": "Local AI unavailable"}.get(
            result["candidate_status"], "Local AI · Qwen3-1.7B")
    confidence = (f'<small class="confidence-note">Mechanical verification score: '
                  f'{result["confidence_score"]:.1f} · not calibrated; clinician review required</small>')
    return (f'<section class="clinical-result" role="status" aria-live="polite" data-state="{escape(status)}">'
            f'<h3>{headings.get(status, "Review result")}</h3>{output}'
            f'{f"<ul>{issues}</ul>" if issues else ""}{review}{source}{alternative}<small>{method}</small>{confidence}</section>')


def create_clinical_app(*, warm_ai=False, adapter_path=None):
    import gradio as gr

    css = Path(__file__).with_suffix(".css").read_text(encoding="utf-8")
    theme = gr.themes.Base(primary_hue="teal", font=("Inter", "Segoe UI", "sans-serif"),
                           font_mono=("Consolas", "monospace"))
    empty_meaning = _empty_result("Show meaning")
    empty_draft = _empty_result("Create draft")
    default_adapter = Path(__file__).resolve().parents[1] / "models/clinical_kaggle_targeted_pilot"
    preview = ClinicalPreview(adapter_path if adapter_path is not None else default_adapter)
    preview.engine = BrowserClinicalGenerator(preview.engine)
    translator = BengaliTranslator()
    # Preserve event order when an input changes while a slow model answer is running.
    events = {"api_name": False, "concurrency_id": "clinical-workspace", "concurrency_limit": 1}

    def submit(task, text, selection, method):
        if method == "ai":
            result = preview(task, text, selection)
        elif method == "rules":
            rule = expand_abbreviation if task == "abbreviation" else rewrite_discharge
            result = rule(text, selection)
        else:
            raise ValueError("Choose Local AI or Quick rules.")
        return render_clinical_result(result)

    with gr.Blocks(title="MedPulse | Clinical note assistant", css=css, theme=theme, analytics_enabled=False) as demo:
        gr.HTML("""
            <header class="masthead">
              <div class="brand"><span class="brand-mark" aria-hidden="true"></span>MedPulse</div>
              <span class="offline"><i aria-hidden="true"></i>Offline demo</span>
            </header>
            <div class="intro">
              <div><h1>Clinical note assistant</h1>
                <p>Use a fictional English note or start with one of the examples below.</p></div>
              <div class="note-art" aria-hidden="true"><i></i><b></b></div>
            </div>""", padding=False)
        method = gr.Radio([("Local AI", "ai"), ("Quick rules", "rules")], value="ai", label="Answer with",
                          info="Local AI loads on this computer while the demo starts.", elem_id="answer-method")
        with gr.Tabs(elem_id="tasks"):
            with gr.Tab("Explain an abbreviation", elem_id="abbreviations"):
                with gr.Row(elem_classes="work-area", equal_height=False):
                    with gr.Column(scale=6, min_width=285, elem_classes="note-panel"):
                        gr.HTML('<h2>Your note</h2>', padding=False)
                        sentence = gr.Textbox(value=ABBREVIATION_EXAMPLES[0][1], label="Sentence from the note",
                                              placeholder="Enter the full sentence that contains the abbreviation.",
                                              info=f"Maximum {MAX_INPUT_CHARS} characters. Longer notes are rejected, not shortened.",
                                              lines=3, max_lines=8)
                        term = gr.Textbox(value=ABBREVIATION_EXAMPLES[0][2], label="Abbreviation", placeholder="e.g. OD",
                                          lines=1, max_lines=1, max_length=20)
                        gr.HTML('<p class="example-label">Try an example</p>', padding=False)
                        with gr.Row(elem_classes="example-buttons"):
                            examples = [gr.Button(name, size="sm", min_width=0)
                                        for name, _, _ in ABBREVIATION_EXAMPLES]
                        expand = gr.Button("Show meaning", variant="primary", elem_classes="submit-note")
                    with gr.Column(scale=5, min_width=260, elem_classes="result-panel"):
                        gr.HTML('<h2>Meaning in this note</h2>', padding=False)
                        expansion = gr.HTML(empty_meaning, padding=False)
                expand.click(lambda text, term, method: submit("abbreviation", text, term, method),
                             [sentence, term, method], expansion, **events)
                for button, (_, text, abbreviation) in zip(examples, ABBREVIATION_EXAMPLES):
                    button.click(lambda text=text, abbreviation=abbreviation: (text, abbreviation, empty_meaning),
                                 outputs=[sentence, term, expansion], **events)
                for field in (sentence, term):
                    field.input(lambda: empty_meaning, outputs=expansion, show_progress="hidden", **events)
            with gr.Tab("Simplify discharge instructions", elem_id="discharge"):
                with gr.Row(elem_classes="work-area", equal_height=False):
                    with gr.Column(scale=6, min_width=285, elem_classes="note-panel"):
                        gr.HTML('<h2>Your instructions</h2>', padding=False)
                        instructions = gr.Textbox(value=DISCHARGE_EXAMPLE, label="Original instructions",
                                                  placeholder="Enter one instruction per line.", lines=4, max_lines=12,
                                                  info=f"Maximum {MAX_INPUT_CHARS} characters. Longer notes are rejected, not shortened.")
                        example = gr.Button("Try an example", size="sm", elem_classes="example-single")
                        language = gr.Radio([("English", "en"), ("বাংলা", "bn")], value="en", label="Draft language")
                        rewrite = gr.Button("Create draft", variant="primary", elem_classes="submit-note")
                        translate_bn = gr.Button("Translate with QuickMT (CPU)", visible=False)
                    with gr.Column(scale=5, min_width=260, elem_classes="result-panel"):
                        gr.HTML('<h2>Plain-language draft</h2>', padding=False)
                        draft = gr.HTML(empty_draft, padding=False)
                rewrite.click(lambda text, language, method: submit("rewrite", text, language, method),
                              [instructions, language, method], draft, **events)
                translate_bn.click(lambda text: render_clinical_result(translator.guarded(text)),
                                   instructions, draft, **events)
                for field in (language, method):
                    field.input(lambda lang, mode: gr.update(visible=lang == "bn" and mode == "ai"),
                                [language, method], translate_bn, show_progress="hidden", **events)
                example.click(lambda: (DISCHARGE_EXAMPLE, empty_draft), outputs=[instructions, draft], **events)
                for field in (instructions, language):
                    field.input(lambda: empty_draft, outputs=draft, show_progress="hidden", **events)
        method.input(lambda: (empty_meaning, empty_draft), outputs=[expansion, draft],
                     show_progress="hidden", **events)
        gr.HTML('<div class="workspace-foot"><span>A clinician must review every result before patient use.</span>'
                '</div>', padding=False)
    if warm_ai:
        # Exercise the real adapter using only the public opening example. A
        # concurrent user request shares the preview lock and the loaded model.
        _, text, term = ABBREVIATION_EXAMPLES[0]
        Thread(target=preview, args=("abbreviation", text, term), name="medpulse-warmup", daemon=True).start()
    return demo
