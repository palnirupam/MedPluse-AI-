"""Offline, sentence-level English-to-Bengali translation using QuickMT."""

import hashlib
import re
import unicodedata
from functools import cached_property
from pathlib import Path

from clinical import mechanical_confidence, rewrite_discharge

MODEL_ID = "quickmt/quickmt-en-bn"
REVISION = "89ed6abf2cf28b613b8302a164f3a45660efd39b"
DEFAULT_MODEL_DIR = Path(__file__).resolve().parent / "models/quickmt-en-bn"
MODEL_FILES = {
    "config.json": "66edc5d58ceb812a41b4b784497001f815c35400884f40984b19de29e1bc3d69",
    "model.bin": "94b0183e99530f64e1574ec4489b31a4745e970b8e340572e1851e3320482695",
    "source_vocabulary.json": "fecbd1890ef34b0e057f6356da720f9078fd29f0a233a691bc948c4447d93a10",
    "src.spm.model": "43a755c834037d2ae49fbf18450da93ebd81f60be9b9b27f26480098c372e235",
    "target_vocabulary.json": "800bdd2602b1120ce5ccaff96337450e7da75fbf4cc9cf3e480c3e820f046f53",
    "tgt.spm.model": "c369113cd9a4199de2326aa56b83cdc4d39b2f23b5181b6a180af405f36357fd",
}

# Only the source renderer supplies this sentence. Each captured fact selects the
# wording allowed in the corresponding position in the complete model sentence.
_REFERENCE_CALL = re.compile(
    r"(?P<subject>[^।\n]+?) (?P<quantity>[0-9]+(?:\.[0-9]+)? *(?:°[CFcf]|mL|mmHg))"
    r"(?P<limit>-এর বেশি|-এর কম| বা তার বেশি| বা তার কম) হলে "
    r"(?:(?P<time>সঙ্গে সঙ্গে|এখনই|সেদিনই|আজই|(?P<deadline>[0-9]+(?:\.[0-9]+)? (?:মিনিটের|ঘণ্টার) মধ্যে)) )?"
    r"(?P<your>আপনার )?(?P<recipient>[^।\n]+) ফোন করুন।"
)
_BAGS = {
    "ড্রেনের ব্যাগে জমা তরলের পরিমাণ": r"ড্রেন(?:েজ)?(?:ের)? ব্যাগ(?:ে|টিতে)",
    "ব্যাগে জমা তরলের পরিমাণ": r"ব্যাগ(?:ে|টিতে)",
}
_SUBJECTS = {
    "তাপমাত্রা": r"(?:আপনার )?(?:শরীরের )?তাপমাত্রা",
    **{subject: rf"{bag} (?:জমা (?:হওয়া )?|থাকা )?তরলের পরিমাণ" for subject, bag in _BAGS.items()},
    "ড্রেন থেকে বের হওয়া তরলের পরিমাণ": r"ড্রেন থেকে বের(?:িয়ে আসা| হওয়া) তরলের পরিমাণ|ড্রেনের আউটপুট",
    "সিস্টোলিক রক্তচাপ (ওপরের সংখ্যা)": (
        r"(?:আপনার )?(?:সিস্টোলিক রক্তচাপ(?: \((?:ওপরের|উপরের) সংখ্যা\))?"
        r"|রক্তচাপের (?:ওপরের|উপরের) (?:সংখ্যা|নম্বর)(?:টি)?)"
    ),
}
_THAN = r"(?:(?:[- ]?এর|ের|র)(?: (?:চেয়ে|থেকে))?| (?:চেয়ে|থেকে))"
_OR = r"(?: (?:বা|অথবা)|(?:[- ]?এর|ের|র) সমান (?:বা|অথবা))"
_LIMITS = {
    "-এর বেশি": rf"{_THAN} (?:বেশি|ওপরে|উপরে)",
    "-এর কম": rf"{_THAN} (?:কম|নিচে|নীচে)",
    " বা তার বেশি": rf"{_OR} (?:(?:তার |তার চেয়ে )?(?:বেশি|ওপরে|উপরে)|ততোধিক)",
    " বা তার কম": rf"{_OR} (?:তার |তার চেয়ে )?(?:কম|নিচে|নীচে)",
}
_TIMES = {
    "সঙ্গে সঙ্গে": r"সঙ্গে সঙ্গে|সাথে সাথে|অবিলম্বে|তৎক্ষণাৎ|তাৎক্ষণিকভাবে",
    "এখনই": r"এখনই|এখুনি",
    "সেদিনই": r"সেদিনই?|সেই দিনই?|একই দিনে",
    "আজই": r"আজ(?:ই|কে|কেই)?",
}
_RECIPIENTS = {
    "ক্লিনিকে": r"ক্লিনিকে|ক্লিনিকটিতে",
    "অন-কল নার্সকে": r"অন[- ]?কল নার্সকে",
    "ওয়ার্ডের নার্সকে": r"ওয়ার্ডের নার্সকে|ওয়ার্ড নার্সকে",
    "ক্লিনিকের নার্সকে": r"ক্লিনিকের নার্সকে|ক্লিনিক নার্সকে",
    "সার্জারি ক্লিনিকে": r"(?:সার্জারি|সার্জিক্যাল|শল্যচিকিৎসা) ক্লিনিকে",
    "ওয়ার্ডে": r"ওয়ার্ডে|ওয়ার্ডটিতে",
    "চিকিৎসককে": r"চিকিৎসককে|ডাক্তারকে",
    "অন-কল চিকিৎসককে": r"অন[- ]?কল (?:চিকিৎসককে|ডাক্তারকে)",
    "নার্সকে": r"নার্সকে",
    "সার্জনকে": r"সার্জনকে|শল্যচিকিৎসককে",
    "সার্জারি দলকে": r"(?:সার্জারি|সার্জিক্যাল|শল্যচিকিৎসা) (?:দল|টিম)কে",
}
_CALL = r"(?:ফোন|কল|টেলিফোন) করুন"


def _matches_threshold_call(candidate, reference):
    facts = _REFERENCE_CALL.fullmatch(reference)
    if not facts or facts["subject"] not in _SUBJECTS:
        return False
    subject = rf"(?:{_SUBJECTS[facts['subject']]})"
    bound = rf"{re.escape(facts['quantity'])}{_LIMITS[facts['limit']]}"
    condition = rf"{subject} {bound}"
    if facts["subject"] in _BAGS:
        # In Bengali the quantity can precede the noun, as in “50 mL of fluid”.
        condition = rf"(?:{condition}|{_BAGS[facts['subject']]} {bound} তরল)"
    # A named service outside the alias table must match the source renderer verbatim.
    label = facts["recipient"]
    recipient = rf"{facts['your'] or ''}(?:{_RECIPIENTS.get(label, re.escape(label))})"
    action = rf"{recipient} {_CALL}"
    if facts["time"]:
        timing = re.escape(facts["deadline"]) + "ই?" if facts["deadline"] else _TIMES[facts["time"]]
        action = rf"(?:(?:{timing}) {action}|{recipient} (?:{timing}) {_CALL})"
    action = rf"(?:দয়া করে |অনুগ্রহ করে )?{action}"
    if_clause = rf"(?:যদি {condition}|{subject} যদি {bound}) (?:হয়|থাকে)"
    trigger = rf"(?:{condition} (?:হলে|থাকলে)|{if_clause})"
    sentence = rf"(?:{trigger},? (?:তাহলে |তবে )?{action}|{action},? {if_clause})[।.]?"
    return re.fullmatch(unicodedata.normalize("NFC", sentence), unicodedata.normalize("NFC", candidate.strip())) is not None


def _matches_draft(candidate, reference):
    if candidate.split() == reference.split():
        return True
    # A Bengali full stop separates instructions without splitting decimal values.
    sentences = re.split(r"(?<=।)\s*(?=\S)", candidate.strip())
    instructions = reference.splitlines()
    return len(sentences) == len(instructions) and all(
        sentence.split() == expected.split() or _matches_threshold_call(sentence, expected)
        for sentence, expected in zip(sentences, instructions)
    )


class IncompleteTranslation(ValueError):
    """The source or generated text exceeded what the translation runtime could return."""


class BengaliTranslator:
    def __init__(self, model_dir=DEFAULT_MODEL_DIR):
        self.model_dir = Path(model_dir)

    @cached_property
    def _runtime(self):
        import ctranslate2
        from sentencepiece import SentencePieceProcessor

        for name, expected in MODEL_FILES.items():
            digest = hashlib.sha256()
            with (self.model_dir / name).open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
            if digest.hexdigest() != expected:
                raise ValueError(f"QuickMT file differs from the pinned model: {name}")
        translator = ctranslate2.Translator(str(self.model_dir), device="cpu", compute_type="int8", intra_threads=2)
        source = SentencePieceProcessor(model_file=str(self.model_dir / "src.spm.model"))
        target = SentencePieceProcessor(model_file=str(self.model_dir / "tgt.spm.model"))
        return translator, source, target

    def translate_sentences(self, sentences: list[str]) -> list[str]:
        """Return one raw translation per input sentence in input order."""
        if not isinstance(sentences, list) or any(not isinstance(s, str) or not s.strip() for s in sentences):
            raise ValueError("Supply a list of nonempty English sentences.")
        if not sentences:
            return []
        translator, source, target = self._runtime
        tokens = [source.encode(s, out_type=str) for s in sentences]
        if any(len(row) > 512 for row in tokens):
            raise IncompleteTranslation("Translation input exceeds 512 source tokens.")
        outputs = translator.translate_batch(tokens, beam_size=4, max_batch_size=8, max_input_length=512,
                                             max_decoding_length=256, return_end_token=True)
        translations = []
        for result in outputs:
            candidate = result.hypotheses[0]
            if not candidate or candidate[-1] != "</s>":
                raise IncompleteTranslation("The translation stopped before the end of the sentence.")
            text = target.decode(candidate[:-1])
            if not text.strip():
                raise IncompleteTranslation("The model returned an empty translation.")
            translations.append(text)
        return translations

    def guarded(self, text: str) -> dict:
        """Display a whole-note draft only when every source instruction is supported."""
        result = rewrite_discharge(text, "bn")
        result.update(task="rewrite", language="bn", candidate_status=None, matched_rules=False, output_method="input_check")
        if result["status"] != "draft":
            return mechanical_confidence(result)
        try:
            candidate, = self.translate_sentences([text])
        except IncompleteTranslation:
            result.update(candidate_status="invalid", output_method="source_template")
            return mechanical_confidence(result)
        except (ImportError, OSError, RuntimeError, ValueError) as exc:
            result.update(status="needs_review", candidate_status="unavailable", output_method="quickmt_unavailable",
                          output="", issues=[f"QuickMT could not run locally. {exc}"])
            return mechanical_confidence(result)
        if _matches_draft(candidate, result["output"]):
            result.update(output=candidate, candidate_status="draft", matched_rules=True, output_method="quickmt")
        else:
            result.update(candidate_status="draft", output_method="source_template")
        return mechanical_confidence(result, basis=("quickmt_exact_match" if result["output_method"] == "quickmt"
                                                    else "source_template_exact_match"))
