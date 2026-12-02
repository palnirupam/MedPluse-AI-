"""Loopback-only clinical documentation demo and FDA label exploration CLI."""
import argparse
import html
import json
import re
from pathlib import Path
from threading import Lock
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
MODES = {"Source excerpts": "extractive", "Base SLM": "base", "Fine-tuned SLM": "tuned"}


def render_result(result):
    action = result.get("action", "idle")
    label = {"answer": "Source-backed excerpt", "clarify": "A detail is needed", "abstain": "Evidence is insufficient", "escalate": "Seek urgent medical help", "error": "Model unavailable", "idle": "Ready when you are"}.get(action, "Result")
    mode = html.escape(str(result.get("mode", "extractive")))
    answer_text = str(result.get("answer", "Ask about a supported medicine to see the original label text."))
    reason_text = str(result.get("reason", ""))
    answer_lang = "hi" if re.search(r"[\u0900-\u097f]", answer_text) else "bn" if re.search(r"[\u0980-\u09ff]", answer_text) else "en"
    reason_lang = "hi" if re.search(r"[\u0900-\u097f]", reason_text) else "bn" if re.search(r"[\u0980-\u09ff]", reason_text) else "en"
    answer = html.escape(answer_text)
    reason = html.escape(reason_text)
    if result.get("fallback_reason"):
        reason += " The requested model did not produce a valid excerpt; the original source text is shown instead."
    if result.get("provenance_origin") == "system_exact_excerpt_match":
        reason += " Source identity was attached from the unique exact excerpt; the model did not emit citations."
    training = result.get("runtime", {}).get("adapter_metadata") or {}
    if training.get("training_kind") == "tiny_smoke":
        reason += f" Adapter status: {int(training.get('optimizer_steps', 0))}-step training smoke; candidate-reviewed final training is pending."
    timing = result.get("timings_ms", {})
    total = timing.get("total", timing.get("total_ms"))
    duration = f" · {float(total):.0f} ms" if isinstance(total, (int, float)) else ""
    return f'<section class="answer-card" role="status" aria-live="polite"><div class="result-label">{html.escape(label)}</div><div class="answer-text" lang="{answer_lang}">{answer}</div><div class="result-reason" lang="{reason_lang}">{reason}</div><div class="result-meta">{mode}{duration}</div></section>'


def render_evidence(evidence):
    if not evidence:
        return '<div class="empty-source"><span class="source-icon">+</span><strong>No label evidence to display</strong><p>Matched source excerpts appear here after a supported question.</p></div>'
    cards = []
    for item in evidence:
        quote = html.escape(str(item.get("quote", "")))
        source = html.escape(str(item.get("source_id", "")))
        chunk = html.escape(str(item.get("chunk_id", "")))
        url = str(item.get("source_url", ""))
        parsed = urlparse(url)
        link = f'<a href="{html.escape(url, quote=True)}" target="_blank" rel="noopener noreferrer">Open original source ↗</a>' if parsed.scheme == "https" and parsed.hostname in {"api.fda.gov", "open.fda.gov", "dailymed.nlm.nih.gov"} else ""
        cards.append(f'<article class="source-card"><div class="source-kicker">OPENFDA LABEL</div><div class="source-quote">{quote}</div><div class="source-id">Source: {source}<br>Excerpt: {chunk}</div>{link}</article>')
    return "".join(cards)


def load_chunks(path):
    rows = [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]
    if not rows or any(not isinstance(row, dict) or not row.get("id") or not row.get("text") for row in rows):
        raise ValueError("The source corpus is empty or invalid. Rebuild the validated labels first.")
    return rows


def make_runner(chunks, adapter_path):
    active = {"mode": None, "model": None, "ranker": None}
    lock = Lock()

    def run(query, mode):
        from medpulse import respond
        if mode not in {"extractive", "base", "tuned"}:
            raise ValueError("Unknown demo mode")
        if mode == "extractive":
            return respond(query, chunks)
        gated = respond(query, chunks)
        if gated["action"] != "answer":
            gated["requested_mode"] = mode
            return gated
        with lock:
            return run_model(query, mode)

    def run_model(query, mode):
        from medpulse import respond

        if mode == "tuned" and not (Path(adapter_path) / "adapter_config.json").is_file():
            raise ValueError("No trained adapter is available. Run the training smoke test first; base mode is not substituted.")
        if mode == "tuned":
            training = json.loads((Path(adapter_path) / "training_metadata.json").read_text(encoding="utf-8"))
            if not training.get("reload_verified"):
                raise ValueError("The trained checkpoint has not passed its reload verification; this mode is unavailable.")
        from ml_runtime import DenseRanker, QwenGenerator
        manifest = json.loads((ROOT / "data/model_manifest.json").read_text(encoding="utf-8"))
        revisions = {item["model_id"]: item["revision"] for item in manifest}
        if active["ranker"] is None:
            active["ranker"] = DenseRanker(device="cpu", revision=revisions["intfloat/multilingual-e5-small"])
        if active["mode"] != mode:
            if active["model"] is not None:
                active["model"].close()
            active["model"] = QwenGenerator(adapter_path=str(adapter_path) if mode == "tuned" else None, quantization="4bit", revision=revisions["Qwen/Qwen3-1.7B"])
            active["mode"] = mode
        result = respond(query, chunks, ranker=active["ranker"], generator=active["model"])
        result["runtime"] = active["model"].metadata
        result["requested_mode"] = mode
        return result
    return run


CSS = """
:root { --ink:#13302e; --teal:#08796e; --muted:#536967; --line:#dce6e2; }
.gradio-container { max-width:1200px!important; margin:auto!important; background:#f6f8f5!important; color:var(--ink); font-family:Segoe UI,Arial,sans-serif!important; }
.hero { padding:28px 8px 24px; display:flex; justify-content:space-between; align-items:center; gap:24px; }
.brand { display:flex; align-items:center; gap:12px; font-size:25px; font-weight:750; letter-spacing:-.8px; }
.brand-mark { background:var(--teal); color:white; border-radius:14px; width:42px; height:42px; display:grid; place-items:center; font-size:32px; font-weight:350; }
.hero-note { color:var(--muted); font-size:13px; text-align:right; }
.intro { margin:8px 8px 26px; }
.eyebrow { color:var(--teal); font-size:11px; letter-spacing:2px; font-weight:750; margin-bottom:12px; }
.intro h1 { color:var(--ink); font-size:40px; line-height:1.16; font-weight:700; letter-spacing:-1.3px; max-width:700px; margin:0 0 14px; }
.intro p { font-size:15px; line-height:1.7; color:var(--muted); max-width:690px; margin:0; }
.corpus-line { display:inline-block; margin-top:16px; padding:7px 12px; border:1px solid var(--line); border-radius:30px; background:white; font-size:12px; color:#305d56; }
#question-panel { background:white; border:1px solid var(--line); border-radius:18px; padding:24px; }
#evidence-panel { background:transparent; border:0; }
.section-label { color:var(--ink); font-size:18px; font-weight:650; margin:0 0 6px; }
.helper { color:var(--muted); font-size:13px; line-height:1.6; margin:0 0 16px; }
#ask-button { min-height:48px; background:var(--teal)!important; color:white!important; border:0!important; border-radius:10px!important; font-weight:650!important; }
#question textarea { min-height:116px; line-height:1.65; }
.answer-card { background:#f3f8f5; border:1px solid #d3e6dd; border-radius:13px; padding:22px; margin-top:8px; }
.result-label { color:#0c665c; font-weight:700; font-size:12px; text-transform:uppercase; letter-spacing:.7px; margin-bottom:12px; }
.answer-text { color:var(--ink); white-space:pre-wrap; line-height:1.75; font-size:15px; max-height:420px; overflow:auto; }
.result-reason { color:var(--muted); line-height:1.6; font-size:12px; margin-top:14px; }
.result-meta { font-size:11px; color:#536967; border-top:1px solid #d3e6dd; margin-top:16px; padding-top:12px; }
.source-card { background:white; border:1px solid var(--line); border-radius:15px; padding:21px; margin:12px 0; }
.source-kicker { color:var(--teal); font-size:10px; font-weight:750; letter-spacing:1.5px; margin-bottom:13px; }
.source-quote { font-size:13px; color:#304946; line-height:1.75; white-space:pre-wrap; max-height:330px; overflow:auto; }
.source-id { color:#617471; font-family:monospace; font-size:10px; line-height:1.6; margin:16px 0 10px; overflow-wrap:anywhere; }
.source-card a { color:#087166; font-size:12px; font-weight:650; }
.empty-source { background:#eef3ef; border:1px dashed #c6d7ce; border-radius:16px; padding:48px 24px; text-align:center; color:var(--muted); }
.empty-source strong { display:block; font-size:14px; color:#3d5b52; }
.empty-source p { font-size:12px; line-height:1.7; max-width:260px; margin:10px auto; }
.source-icon { display:block; margin-bottom:16px; font-size:30px; color:#759b8b; }
.notice { margin:24px 8px 12px; padding:15px 18px; border-radius:10px; background:#edf1e9; color:#536048; font-size:12px; line-height:1.7; }
button:focus-visible, a:focus-visible { outline:3px solid #e2a64b!important; outline-offset:3px; }
@media(max-width:640px) { .hero {padding:20px 4px;} .hero-note{display:none;} .intro h1{font-size:30px;} #question-panel{padding:17px;} .intro{margin:4px 4px 22px;} }
@media(prefers-reduced-motion:reduce) { * { animation:none!important; transition:none!important; } }
"""


def create_app(chunks_path=ROOT / "data/chunks.jsonl", adapter_path=ROOT / "models/smoke_adapter"):
    import gradio as gr
    chunks = load_chunks(chunks_path)
    runner = make_runner(chunks, adapter_path)
    source_count = len({row["source_id"] for row in chunks})
    ingredient_count = len({row["ingredient"] for row in chunks})

    def submit(query, label):
        try:
            result = runner(query, MODES[label])
        except (ValueError, RuntimeError, OSError, ImportError) as exc:
            result = {"action": "error", "answer": "This mode could not run.", "reason": str(exc)[:700], "mode": MODES.get(label, "unknown"), "evidence": []}
        return render_result(result), render_evidence(result.get("evidence", [])), result

    theme = gr.themes.Soft(primary_hue="teal", neutral_hue="gray").set(block_label_text_color="#194c42", block_label_background_fill="#e8f0eb", body_text_color_subdued="#52665e")
    with gr.Blocks(title="MedPulse · Label evidence", css=CSS, theme=theme, analytics_enabled=False) as demo:
        gr.HTML('<header class="hero"><div class="brand"><span class="brand-mark" aria-hidden="true">+</span>MedPulse</div><div class="hero-note">English · বাংলা · हिंदी · Banglish<br>Small language model research prototype</div></header>')
        gr.HTML(f'<section class="intro"><div class="eyebrow">EVIDENCE BEFORE ANSWERS</div><h1>A clearer answer.<br>A source you can check.</h1><p>Ask about a supported medicine. Read the original label, see why evidence was used, and explore where the assistant needs more information.</p><span class="corpus-line">{source_count} original labels · {ingredient_count} ingredients · {len(chunks)} source excerpts</span></section>')
        with gr.Row(equal_height=False):
            with gr.Column(scale=6, min_width=300, elem_id="question-panel"):
                gr.HTML('<h2 class="section-label">What would you like to check?</h2><p class="helper">English, বাংলা, हिंदी বা বাংলিশে লিখতে পারো। <span lang="hi">आप हिंदी में भी सवाल पूछ सकते हैं।</span> Answers preserve the original English label text.</p>')
                query = gr.Textbox(label="Your question / প্রশ্ন / सवाल", placeholder="What is paracetamol used for?", lines=4, max_lines=8, elem_id="question")
                mode = gr.Radio(list(MODES), value="Source excerpts", label="Compare a mode", info="Source excerpts run locally. SLM modes load the actual model; fine-tuned mode needs a saved adapter.")
                button = gr.Button("Check the evidence →", variant="primary", elem_id="ask-button")
                gr.Examples(["What is paracetamol used for?", "ইবুপ্রোফেনের সতর্কতা কী?", "पैरासिटामोल किस काम आती है?", "loratadine ki kaje lage?", "I have chest pain and cannot breathe"], inputs=query, label="Try a question")
                answer = gr.HTML(render_result({"action": "idle", "mode": "extractive"}))
            with gr.Column(scale=4, min_width=280, elem_id="evidence-panel"):
                gr.HTML('<h2 class="section-label">The evidence behind it</h2><p class="helper">Original excerpts and identifiers, so you can inspect the source yourself.</p>')
                evidence = gr.HTML(render_evidence([]))
        with gr.Accordion("Inspect the response and model trace", open=False):
            trace = gr.JSON(label="Response trace")
        gr.HTML('<aside class="notice">US label text; check your own product\'s label. This is a bounded educational prototype, not personalised treatment guidance. Source matching cannot establish clinical safety. AI-assisted datasets and training results require candidate review before submission.</aside>')
        button.click(submit, inputs=[query, mode], outputs=[answer, evidence, trace], concurrency_limit=1)
        query.submit(submit, inputs=[query, mode], outputs=[answer, evidence, trace], concurrency_limit=1)
    return demo


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", help="Run one question as JSON instead of starting the browser demo")
    parser.add_argument("--mode", choices=["extractive", "base", "tuned"], default="extractive")
    parser.add_argument("--otc", action="store_true", help="Open the original FDA label demo")
    parser.add_argument("--adapter", help="Use this saved adapter with the FDA label demo")
    parser.add_argument("--clinical-adapter", type=Path, help="Use this saved adapter with the clinical browser demo")
    parser.add_argument("--port", type=int, default=7860)
    args = parser.parse_args()
    if args.clinical_adapter is not None and (args.otc or args.adapter or args.cli is not None):
        parser.error("--clinical-adapter requires the clinical browser demo")
    adapter = args.adapter or str(ROOT / "models/smoke_adapter")
    if args.cli is not None:
        result = make_runner(load_chunks(ROOT / "data/chunks.jsonl"), adapter)(args.cli, args.mode)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        from starlette.middleware import Middleware

        from clinical_app import LocalBrowserContent, create_clinical_app

        app_kwargs = {"middleware": [Middleware(LocalBrowserContent)]}
        if args.otc or args.adapter:
            demo = create_app(adapter_path=adapter)
        else:
            demo = create_clinical_app(warm_ai=True, adapter_path=args.clinical_adapter)
        demo.queue(default_concurrency_limit=1, max_size=16).launch(server_name="127.0.0.1", server_port=args.port,
                                                       share=False, show_error=False, pwa=False, app_kwargs=app_kwargs)


if __name__ == "__main__":
    main()
