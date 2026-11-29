"""Measure a real Gradio click through the first painted result for that exact note."""
import argparse
import json
from pathlib import Path
from statistics import median

from playwright.sync_api import sync_playwright

RUNS = [
    ("first_click", "OD", "The patient has OD pain and blurred vision."),
    ("coagulation", "PT", "At the coagulation bench the registrar entered PT beside the INR."),
    ("therapy", "OT", "During rehabilitation the therapist recorded OT for daily living skills."),
    ("frequency", "BD", "An inpatient medication chart lists the oral tablets as BD."),
    ("clinic", "OPD", "The clinic registrar put OPD in the follow-up appointment column."),
    ("pressure", "BP", "On the vitals sheet the nurse entered BP alongside the systolic reading."),
    ("ambiguous", "OD", "The referral note says OD at the next visit."),
]

WATCH = """(button, expected) => {
  button.addEventListener('click', () => {
    const start = performance.now();
    window.benchmarkResult = null;
    const panel = document.querySelector('#abbreviations');
    const check = () => {
      const result = panel.querySelector('.clinical-result');
      if (!result || result.querySelector('.result-source p')?.textContent !== expected) return;
      requestAnimationFrame(() => {
        if (!result.isConnected || result.getClientRects().length === 0) return;
        window.benchmarkResult = {
          seconds: (performance.now() - start) / 1000,
          status: result.dataset.state,
          wording: result.querySelector('.result-text')?.textContent ?? '',
          method: result.querySelector('small')?.textContent ?? '',
        };
        observer.disconnect();
        button.dataset.benchNote = expected;
      });
    };
    const observer = new MutationObserver(check);
    observer.observe(panel, {childList:true, subtree:true, characterData:true, attributes:true});
    check();
  }, {capture:true, once:true});
}"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--url", default="http://127.0.0.1:7860/")
    parser.add_argument("--cold-only", action="store_true")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a fresh output file.")
    records = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(args.url, wait_until="domcontentloaded")
        panel = page.locator("#abbreviations")
        button = panel.get_by_role("button", name="Show meaning")
        source = panel.get_by_role("textbox", name="Sentence from the note", exact=True)
        term = panel.get_by_role("textbox", name="Abbreviation", exact=True)
        assert page.get_by_role("radio", name="Local AI", exact=True).is_checked(timeout=30000)
        for name, abbreviation, note in RUNS[:1] if args.cold_only else RUNS:
            if source.input_value() != note:
                source.fill(note)
            if term.input_value() != abbreviation:
                term.fill(abbreviation)
            panel.locator(".empty-result").wait_for(state="visible")
            page.evaluate("window.benchmarkResult = null")
            button.evaluate(WATCH, note)
            button.click()
            page.get_by_role("button", name="Show meaning").and_(
                page.locator("[data-bench-note=" + json.dumps(note) + "]")
            ).wait_for(timeout=120000)
            value = page.evaluate("window.benchmarkResult")
            if name == "ambiguous":
                assert value["status"] == "needs_review" and not value["wording"], value
            if name == "first_click":
                assert value["wording"] == "right eye", value
            assert "unavailable" not in value["method"].lower(), value
            records.append(dict(id=name, abbreviation=abbreviation, text=note, **value))
            print(name, value, flush=True)
        version = browser.version
        browser.close()
    result = {"browser": version, "url": args.url, "rows": records}
    warm = [r["seconds"] for r in records if r["id"] not in {"first_click","ambiguous"}]
    if warm:
        result["median_warm_supported_s"] = median(warm)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
