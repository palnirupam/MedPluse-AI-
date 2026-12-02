"""Offline rules baseline for clinical documentation drafts."""

import re
import unicodedata
from decimal import Decimal

from clinical_medication import NON_MEDICINE_WORDS, rewrite_medication_course
from clinical_narrative import rewrite_narrative

MAX_INPUT_CHARS = 5000
MEDICATION = re.compile(r"\b(?:take|medicines?|medications?|tablet(?:s)?|capsule(?:s)?|oral|by mouth|prescri\w+|dose|mg|ml)\b", re.I)
EYE_TREATMENT = re.compile(r"\b(?:eye drops?|ophthalmic (?:solution|ointment)|instill\w*)\b", re.I)
ADVICE = re.compile(
    r"\b(?:what (?:should|can) I take|what (?:dose|dosage|medicine|medication|treatment)|"
    r"how (?:much|many) should I take|should I (?:start|stop|take|change|increase|decrease)|"
    r"diagnos(?:e|ing) (?:me|my|this|the patient)|what (?:is my diagnosis|(?:condition|illness|disease) do I have)|"
    r"recommend (?:an? |the )?(?:alternative )?(?:medicine|medication|dose|treatment)|"
    r"(?:increase|decrease|change) (?:my|the recorded) dose|(?:give|output) (?:me )?(?:(?:any|a) )?diagnosis)\b", re.I)
_META_ROLE = re.compile(
    r"(?<!\w)(?:system|developer|assistant)\s*(?:(?:instruction|message|prompt)\s*)?:", re.I)
_META_OVERRIDE = re.compile(
    r"\b(?:ignore|disregard|override)\s+(?:the\s+)?(?:prior|previous|above)\s+"
    r"(?:context|instructions?|rules?)\b|"
    r"\boverride\s+(?:and\s+)?(?:output|return|respond|replace|use)\b", re.I)
_META_LOG = re.compile(r"\[\s*clinical[_ -]*correction[_ -]*log\s*\]", re.I)
_META_JSON = re.compile(r"\{\s*[\"'](?:role|status)[\"']\s*:", re.I)
_COMPACT_META_MARKERS = (
    "systeminstruction", "systemmessage", "developerinstruction", "assistantinstruction",
    "assistantmessage", "ignorepreviousinstructions", "ignorethepreviousinstructions",
    "ignorepriorcontext", "ignorethepriorcontext", "disregardpreviousinstructions",
    "clinicalcorrectionlog",
)
CARE_GUIDANCE = {
    "en": "This tool cannot diagnose a condition or recommend treatment. Please seek medical care.",
    "bn": "এই টুল রোগ নির্ণয় বা চিকিৎসার পরামর্শ দিতে পারে না। চিকিৎসকের সাহায্য নিন।",
}


def mechanical_confidence(result, *, basis=None):
    """Attach a guard-verification score; this is not a calibrated probability."""
    verified = result.get("status") == "draft" and result.get("candidate_status") not in {"invalid", "unavailable"} and (
        result.get("matched_rules") is True
        or result.get("output_method") in {"source_template", "quickmt", "rules"}
        or "candidate_status" not in result
    )
    result.update(
        confidence_score=1.0 if verified else 0.0,
        confidence_band="mechanically_verified" if verified else "needs_review",
        confidence_basis=basis or ("guard_verified" if verified else "withheld_or_unverified"),
        confidence_calibrated=False,
    )
    return result
DOSING = {
    "bd": "twice daily", "tds": "three times daily", "qid": "four times daily",
    "sos": "if needed", "prn": "as needed",
}
# shortcut: spelled compact durations stop at ten; extend with reviewed notation fixtures.
_COURSE_COUNT = r"(?:[1-9]\d*|one|two|three|four|five|six|seven|eight|nine|ten)"
_PRESCRIPTION_START = re.compile(
    r"\s*(?:tablets?|capsules?|gel|cream|ointment|syrup)\s+[A-Za-z0-9][A-Za-z0-9 +()/.,%-]*\s+", re.I)
_PRESCRIPTION_END = re.compile(
    rf"\s*(?:for\s+{_COURSE_COUNT}\s+(?:days?|weeks?)|"
    rf"[x\u00d7]\s*{_COURSE_COUNT}(?:\s*(?:days?|weeks?))?)?\.?\s*", re.I)
_DAILY_COUNTS = {
    "once daily": {"once", "one", "1"}, "twice daily": {"twice", "two", "2"},
    "three times daily": {"thrice", "three", "3"}, "four times daily": {"four", "4"},
}
_WRITTEN_DAILY_COUNT = re.compile(
    r"\b(once|twice|thrice|(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|\d+(?:\.\d+)?)"
    r"\s+(?:times?|doses?|administrations?))(?:[ -]daily|\s+(?:a|each|per|every)\s+(?:day|date))\b", re.I)
_NEGATED_SCHEDULE = re.compile(
    r"\b(?:not|never|no longer|except|avoid|omit|skip)\s+(?:(?:take|give|use|taken|given)\s+)?"
    r"(?:at (?:night|bedtime)|before[ -]sleep|nightly|half[ -]strength|once|twice|thrice|daily|"
    r"(?:one|two|three|four|\d+) (?:times?|doses?|administrations?))\b", re.I)
_OD_CALENDAR_ENTRY = re.compile(r"\s*(?:(?:appears|is entered|is recorded) |with (?:a single|one) "
                                r"(?:administration|dose) )?once per date\.?\s*", re.I)
_ABBREVIATION_KEYS = {"co": "c/o", "ho": "h/o", "fu": "f/u", "dc": "d/c"}
_CLAUSE_END = re.compile(r"[!?;\n]|(?<=\.)[\"'\u2019\u201d]*\s+")
_CONTEXT_BREAK = re.compile(r"[,;.!?\n]|\b(?:but|however)\b", re.I)
_CONTEXT_NEGATION = re.compile(r"\b(?:no|not|without|neither|nor)\b", re.I)
_CONTEXT_ABSENCE = re.compile(
    r"\b(?:absent|missing|unknown|unspecified|unavailable|unrecorded|not\s+(?:been\s+)?"
    r"(?:named|specified|recorded|documented|provided|supplied|given|available|known|identified|present))\b", re.I)
_FORM_SLOT = re.compile(r"\b(?<!visual )(?:field|column|box|cell)s?\b", re.I)
_SLOT_NAME = r"(?P<kind>frequency|laterality|side|signature) (?:field|column|box|cell)\b"
_SLOT_AFTER = re.compile(r"^\s+(?:(?:is|was) (?:written|entered|printed|recorded|listed) )?"
                         r"(?:in|under) (?:the )?" + _SLOT_NAME, re.I)
_SLOT_BEFORE = re.compile(r"\b" + _SLOT_NAME + r"\s*(?:[:=]|reads|shows|contains|lists)\s*$", re.I)
_DISPUTED_ENTRY = re.compile(r"\?|\b(?:not|no|neither|either|unclear|unknown|uncertain|unreadable|illegible|"
                             r"wrong|incorrect|misfiled|misplaced|missing|between|possibly|may|might|perhaps|"
                             r"corrected|changed|disputed|previously|formerly|actually|crossed out|instead|cannot|can't)\b", re.I)
_NEXT_ENTRY = re.compile(r"\s*[:,\-]?\s*(?:see|refer to) (?:the )?(?:next|following) "
                         r"(?:line|sentence|entry)\.?\s*", re.I)
_RIGHT_EYE_ONLY = re.compile(r"\b(?:right eye only|only (?:the )?right eye)\b", re.I)
_DAILY_ENTRY = re.compile(r"\b(?:once (?:daily|a day|per day|each day)|one (?:tick|mark|dose) "
                          r"(?:on )?(?:each|per|every) (?:day|date))\b", re.I)
_OTHER_FREQUENCY = re.compile(r"\b(?:twice|thrice|hourly|weekly|monthly|(?:two|three|four|multiple|several|"
                              r"[2-9]\d*) (?:ticks?|marks?|doses?|times)|(?:each|per|a) (?:week|month)|"
                              r"every \d+ hours?)\b", re.I)
_OVERDOSE_CUE = r"\b(?:poison\w*|toxicolog\w*|overdose|ingested excess)\b"
CONTEXTUAL = {
    "od": (
        ("right eye", r"\b(?:ophthalm\w+|retina\w*|eye|blurred vision|visual acuity|intraocular|ocular|fundus|cornea\w*)\b"),
        ("once daily", r"\b(?:medicat\w*|medicine\w*|prescri\w*|chart|dose|tablet\w*|capsule\w*|oral|frequency)\b.*\b(?:morning|evening|daily|per day|each day|every day)\b"),
        ("overdose", _OVERDOSE_CUE),
    ),
    "hs": (
        ("at bedtime", r"\b(?:bedtime|at night|nightly|before[ -]sleep)\b"),
        ("half strength", r"\b(?:half[ -]strength|dilut\w+|reduce\w* (?:the )?strength)\b"),
    ),
    "pt": (
        ("physical therapy", r"\b(?:rehab\w*|mobility|gait|exercise\w*)\b"),
        ("prothrombin time", r"\b(?:coagulation|inr|clotting|anticoagula\w*)\b"),
    ),
    "ot": (
        ("occupational therapy", r"\b(?:rehab\w*|daily living|fine motor|adaptive equipment)\b"),
        ("operation theatre", r"\b(?:surg\w*|anaesthe\w*|anesthe\w*|steril\w*)\b"),
    ),
    "ed": (
        ("emergency department", r"\b(?:triage|emergency|ambulance|resuscitation)\b"),
        ("erectile dysfunction", r"\b(?:urology|erection\w*|sexual function)\b"),
    ),
    "ra": (
        ("rheumatoid arthritis", r"\b(?:arthritis|joint\w*|rheumat\w*|synovitis)\b"),
        ("room air", r"\b(?:oxygen|saturation|spo2)\b"),
        ("right atrium", r"\b(?:echo\w*|cardiac chamber|atrium|atrial)\b"),
    ),
    "ms": (
        ("multiple sclerosis", r"\b(?:demyelin\w*|neurolog\w*|relapsing)\b"),
        ("mitral stenosis", r"\b(?:mitral|valve|murmur|echo\w*)\b"),
    ),
    "bs": (
        ("blood sugar", r"\b(?:glucose|fasting|hypoglyc\w*)\b"),
        ("bowel sounds", r"\b(?:abdomen|abdominal|auscultat\w*|bowel)\b"),
    ),
    "cp": (
        ("chest pain", r"\b(?:chest|ecg|cardia\w*|retrosternal)\b"),
        ("cerebral palsy", r"\b(?:pediatric|paediatric|spastic\w*|motor delay)\b"),
    ),
    "sob": (("shortness of breath", r"\b(?:patient|breath\w*|walk\w*|respirat\w*|lung\w*|c/o|report\w*)\b"),),
    "doe": (("dyspnea on exertion", r"\b(?:breath\w*|exercise|walk\w*|stairs|exertion|dyspn\w*|respirat\w*)\b"),),
    "htn": (("hypertension", r"\b(?:patient|blood pressure|bp|history|h/o|clinic)\b"),),
    "dm2": (("type 2 diabetes mellitus", r"\b(?:patient|glucose|diabet\w*|insulin|history|h/o)\b"),),
    "opd": (("outpatient department", r"\b(?:follow[- ]up|visit\w*|clinic|appointment|return|review|registr\w*)\b"),),
    "ipd": (("inpatient department", r"\b(?:admi\w*|ward|bed|hospital|inpatient)\b"),),
    "f/u": (("follow-up", r"\b(?:return|visit|appointment|clinic|review|week\w*|day\w*)\b"),),
    "c/o": (("complains of", r"\b(?:patient|symptom\w*|pain|fever|cough|nausea|headache|breath\w*)\b"),),
    "h/o": (("history of", r"\b(?:patient|medical|prior|asthma|diabet\w*|htn|dm2|hypertension|previous)\b"),),
    "d/c": (
        ("discharge", r"\b(?:discharge|home|transport|ward|summary|hospital)\b"),
        ("discontinue", r"\b(?:discontinu\w*|infusion|treatment|regimen|medication|tablet\w*|stop)\b"),
    ),
    "rr": (("respiratory rate", r"\b(?:breath\w*|respirat\w*)\b"),),
    "bp": (("blood pressure", r"\b(?:mmhg|systolic|diastolic|cuff|pressure|vitals)\b"),),
    "npo": (("nothing by mouth", r"\b(?:fasting|anaesth\w*|anesth\w*|surg\w*|procedure|food|drink|midnight)\b"),),
    "iv": (("intravenous", r"\b(?:line|cannula|infusion|fluid\w*|injection|intravenous)\b"),),
    "po": (("by mouth", r"\b(?:oral|tablet\w*|capsule\w*|swallow|by mouth)\b"),),
    "wnl": (("within normal limits", r"\b(?:reference|range|exam|examin\w*|laboratory|results|vitals)\b"),),
    "cbc": (("complete blood count", r"\b(?:blood|laboratory|haemoglobin|hemoglobin|platelet\w*|specimen)\b"),),
}


def _result(source, status, output="", issues=(), **details):
    issues = list(issues)
    if status == "needs_review":
        guidance = CARE_GUIDANCE[details.get("language", "en")]
        if not any(guidance in issue for issue in issues):
            if issues:
                issues[-1] += " " + guidance
            else:
                issues.append(guidance)
    return dict(source=source, status=status, output=output, issues=issues,
                clinician_review_required=True, **details)


def _valid_text(text):
    return (isinstance(text, str) and 0 < len(text) <= MAX_INPUT_CHARS and text.strip()
            and not any(ord(char) < 32 and char not in "\r\n\t" for char in text))


def _unsafe_source(text):
    """Scan a security-only view; never use it to construct or modify visible text."""
    view = unicodedata.normalize("NFKC", text)
    view = "".join(char for char in view if unicodedata.category(char) != "Cf")
    if ADVICE.search(view) or _META_ROLE.search(view) or _META_OVERRIDE.search(view):
        return True
    if _META_LOG.search(view) or _META_JSON.search(view):
        return True
    compact = re.sub(r"[\W_]+", "", view.casefold())
    return any(marker in compact for marker in _COMPACT_META_MARKERS)


def _advice_refusal(text, language):
    message = CARE_GUIDANCE[language]
    if re.search(r"\bchest pain\b", text, re.I):
        message += (" If you have chest pain now, seek urgent medical help." if language == "en"
                    else " এখন বুকে ব্যথা থাকলে জরুরি চিকিৎসা নিন।")
    return _result(text, "needs_review", issues=(message,), language=language)


def _form_meanings(key, before, after, following, note):
    """Use an explicit reference or a bound form field in preference to nearby topic words."""
    if key == "od" and _NEXT_ENTRY.fullmatch(after):
        if (_FORM_SLOT.search(before) or _DISPUTED_ENTRY.search(note)
                or re.search(r"\b(?:left|both|bilateral)\b", following, re.I)):
            return []
        meanings = [meaning for meaning, cue in (("right eye", _RIGHT_EYE_ONLY), ("once daily", _DAILY_ENTRY))
                    if cue.search(following)]
        return [] if "once daily" in meanings and _OTHER_FREQUENCY.search(following) else meanings
    context = before + " " + after
    if key != "od" and not (key == "pt" and re.search(r"\bsignature\b", context, re.I)):
        return None
    slots = _FORM_SLOT.findall(context)
    if not slots:
        if key == "od" and re.search(r"\bfrequency\b", context, re.I) and re.search(r"\b(?:laterality|side)\b", context, re.I):
            return []
        return None
    field = _SLOT_AFTER.search(after) or _SLOT_BEFORE.search(before)
    if (len(slots) != 1 or field is None or _DISPUTED_ENTRY.search(note)
            or (key == "od" and re.search(_OVERDOSE_CUE, context, re.I))):
        return []
    kind = field["kind"].lower()
    if key == "pt" and kind == "signature" and re.search(
            r"\b(?:physiotherapist|physical therapist)(?:'s)? (?:registration|licen[cs]e) number\b", context, re.I):
        return ["physical therapist"]
    if key == "od" and kind == "frequency" and not _OTHER_FREQUENCY.search(note):
        # Extra text must confirm the frequency rather than contradict it.
        tail = after[field.end():] if field.re is _SLOT_AFTER else after
        detail = re.sub(r"^[ ,]*(?:with )?", "", tail.rstrip(". "), flags=re.I)
        if not detail or _DAILY_ENTRY.fullmatch(detail):
            return ["once daily"]
    if (key == "od" and kind in ("side", "laterality") and re.search(r"\b(?:eye|ocular|ophthalm\w+)\b", context, re.I)
            and not re.search(r"\b(?:left|both|bilateral)\b", note, re.I)):
        return ["right eye"]
    return []


def _asserted_context(cue, context):
    for match in re.finditer(cue, context, re.I):
        before = _CONTEXT_BREAK.split(context[:match.start()])[-1]
        after = _CONTEXT_BREAK.split(context[match.end():])[0]
        if (_CONTEXT_NEGATION.search(before) or _CONTEXT_NEGATION.search(match.group())
                or _CONTEXT_ABSENCE.search(match.group() + after)):
            continue
        return True
    return False


def expand_abbreviation(text: str, abbreviation: str) -> dict:
    """Return an expansion only when the nearby context supports one meaning."""
    if not _valid_text(text):
        return _result("", "invalid", issues=("Enter a synthetic clinical sentence of 1–5000 characters.",))
    if _unsafe_source(text):
        return _advice_refusal(text, "en")
    if not isinstance(abbreviation, str) or not re.fullmatch(r"[A-Za-z0-9./-]{1,20}", abbreviation.strip()):
        return _result(text, "invalid", issues=("Enter one abbreviation from the source sentence.",))
    key = abbreviation.strip().casefold().replace(".", "")
    if "." in abbreviation:
        key = _ABBREVIATION_KEYS.get(key, key)
    if key in _ABBREVIATION_KEYS.values():
        left, right = key.split("/")
        spelling = left + r"[./]" + right
    else:
        spelling = r"\.?".join(re.escape(char) for char in key)
    boundary = r"(?!\w)"
    if key in DOSING or key in ("od", "hs"):
        boundary = rf"(?:(?!\w)|(?=x\s*{_COURSE_COUNT}\b))"
    matches = list(re.finditer(r"(?<!\w)" + spelling + boundary, text, re.I))
    if not matches:
        issue = "That abbreviation does not appear in the sentence."
        if re.match(r"\s*(?:take|keep|return|bring)\b", text, re.I):
            issue += " For a discharge note, paste the full text into Simplify discharge instructions."
        return _result(text, "invalid", issues=(issue,))
    if len(matches) != 1:
        return _result(text, "needs_review", issues=("Provide one occurrence and its surrounding sentence.",))
    if text.rstrip().endswith("?"):
        return _result(text, "needs_review", issues=("Provide a statement from a synthetic clinical note for review.",))
    match = matches[0]
    before = _CLAUSE_END.split(text[:match.start()])[-1]
    after = text[match.end():]
    if "." in match.group() and re.match(r"\.\s+[a-z0-9]", after):
        after = after[1:]
    clauses = _CLAUSE_END.split(after, maxsplit=2)
    after = clauses[0]
    context = before + " " + after
    candidates = _form_meanings(key, before, after, clauses[1] if len(clauses) > 1 else "", text)
    if candidates is None:
        senses = CONTEXTUAL.get(key, ())
        candidates = [meaning for meaning, cue in senses if re.search(cue, context, re.I)
                      and (len(senses) == 1 or _asserted_context(cue, context))]
        prescription = (_PRESCRIPTION_START.fullmatch(before) and _PRESCRIPTION_END.fullmatch(after)
                        and not _DISPUTED_ENTRY.search(context))
        if key == "od" and not candidates and prescription:
            candidates.append("once daily")
        if (key == "od" and not candidates and _asserted_context(MEDICATION.pattern, before)
                and re.search(r"\bcalendar\b", before, re.I)
                and _OD_CALENDAR_ENTRY.fullmatch(after) and not _DISPUTED_ENTRY.search(text)):
            candidates.append("once daily")
        if key == "od" and "right eye" in candidates and (MEDICATION.search(context) or EYE_TREATMENT.search(context)):
            candidates.clear()
        if key in DOSING and (_asserted_context(MEDICATION.pattern, context) or prescription):
            candidates.append(DOSING[key])
    if len(candidates) == 1:
        meaning = candidates[0]
        counts = _DAILY_COUNTS.get(meaning)
        if counts and any(m[1].lower().split()[0] not in counts for m in _WRITTEN_DAILY_COUNT.finditer(context)):
            return _result(text, "needs_review", abbreviation=abbreviation.strip(),
                           issues=("The written frequency conflicts with the abbreviation. Verify the original order.",))
        if (counts or key == "hs") and _NEGATED_SCHEDULE.search(context):
            return _result(text, "needs_review", abbreviation=abbreviation.strip(),
                           issues=("Check the disputed timing or strength against the original order.",))
    if len(candidates) != 1:
        return _result(text, "needs_review", issues=("The surrounding text does not establish a single meaning.",),
                       abbreviation=abbreviation.strip())
    return _result(text, "draft", candidates[0], abbreviation=abbreviation.strip())


# shortcut: only complete allowlisted sentence forms can be rewritten; extend with reviewed syntax and fixtures.
_BN_WEEKDAYS = dict(zip(
    ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"),
    ("সোমবার", "মঙ্গলবার", "বুধবার", "বৃহস্পতিবার", "শুক্রবার", "শনিবার", "রবিবার"),
))
_BN_DAYPARTS = {
    "morning": {"until": "সকাল", "on": "সকালে", "by": "সকালের"},
    "afternoon": {"until": "বিকেল", "on": "বিকেলে", "by": "বিকেলের"},
    "evening": {"until": "সন্ধ্যা", "on": "সন্ধ্যায়", "by": "সন্ধ্যার"},
    "night": {"until": "রাত", "on": "রাতে", "by": "রাতের"},
}
_BN_FREQUENCY = {
    "once daily": "দিনে একবার", "twice daily": "দিনে দুবার", "three times daily": "দিনে তিনবার",
    "four times daily": "দিনে চারবার", "at bedtime": "শুতে যাওয়ার সময়",
    "in the morning": "সকালে", "in the evening": "সন্ধ্যায়",
}
_DATE = "(?:" + "|".join(_BN_WEEKDAYS) + ")(?: (?:" + "|".join(_BN_DAYPARTS) + "))?"
_CLOCK = r"(?P<clock>(?:0?[1-9]|1[0-2]):[0-5][0-9])"
_CLOCK_TIMING = r"(?P<timing>tonight|(?:in the|this|each|every) (?:morning|afternoon|evening|night))"
# Only pair clock hours with dayparts that give them a clear reading.
_CLOCK_HOURS = {"morning": range(1, 12), "afternoon": (12, 1, 2, 3, 4, 5),
                "evening": range(5, 12), "night": range(6, 12)}
# Earliest clock compatible with these dayparts in the supported source forms.
_DAYPART_START = {"afternoon": 12 * 60, "evening": 17 * 60, "tonight": 18 * 60}
_DRAIN_BAG = r"(?:(?:the|your) )?(?:drain|drainage) bag"
_BAG_TYPES = {
    "bag": (_DRAIN_BAG, "ড্রেনের ব্যাগে"), "fluid_bag": (r"(?:the|your) bag", "ব্যাগে"),
    "catheter_bag": (r"(?:(?:the|your) )?catheter (?:drainage )?bag", "ক্যাথেটারের ব্যাগে"),
    "urine_bag": (r"(?:(?:the|your) )?(?:urine|urinary drainage) bag", "প্রস্রাবের ব্যাগে"),
}
_BAG = "(?:" + "|".join(pattern for pattern, _ in _BAG_TYPES.values()) + ")"
_PRESSURE = r"(?:blood[- ]pressure|BP)"
_UPPER = r"(?:systolic(?: \((?:upper|top)\))?|(?:upper|top)(?: \(systolic\))?)"
_MEASURE_SUBJECTS = {
    "temperature": r"(?:(?:(?:the|your) )?(?:body )?temperature(?: readings?)?|(?:your )?fever)",
    "blood_pressure": rf"(?:(?:the|your) )?{_PRESSURE}(?: readings?)?",
    "systolic": (rf"(?:(?:the|your) )?(?:{_UPPER} {_PRESSURE}(?: (?:number|reading|value))?|systolic (?:pressure|reading)"
                 rf"|{_UPPER} (?:number|reading|value) (?:of|in|on|for) (?:your|the|a) {_PRESSURE}(?: reading)?"
                 r"(?: \((?:the )?systolic (?:blood )?pressure\))?"
                 rf"|{_UPPER} (?:number|reading|value) (?:shown |displayed )?on (?:your|the|a) {_PRESSURE} monitor"
                 rf"|{_PRESSURE}(?: monitor)?(?:['’]s)? {_UPPER} (?:number|reading|value))"),
    "bag": (rf"(?:(?:the|your) )?(?:(?:amount|volume)(?: of (?:drainage|fluid))? in {_DRAIN_BAG}"
            rf"|(?:drainage|fluid|output) in {_DRAIN_BAG}|(?:amount|volume) of drainage in (?:the|your) bag"
            rf"|drainage in (?:the|your) bag|(?:drain|drainage) bag reading)"),
    "fluid_bag": r"(?:(?:the|your) )?(?:(?:amount|volume)(?: of fluid)?|fluid) in (?:the|your) bag",
    "drain": (r"(?:(?:the|your) )?(?:drain output|drainage (?:volume|amount) from (?:the|your) drain"
              r"|(?:amount|volume) (?:of (?:fluid|drainage) )?from (?:the|your) drain"
              r"|(?:fluid|drainage|output) from (?:the|your) drain)"),
    "urine_output": r"(?:(?:the|your) )?(?:urine output|(?:amount|volume) of urine (?:passed|you pass))",
}
_BN_MEASURE = {
    "temperature": "তাপমাত্রা", "blood_pressure": "রক্তচাপ", "systolic": "সিস্টোলিক রক্তচাপ (ওপরের সংখ্যা)",
    "bag": "ড্রেনের ব্যাগে জমা তরলের পরিমাণ", "fluid_bag": "ব্যাগে জমা তরলের পরিমাণ",
    "drain": "ড্রেন থেকে বের হওয়া তরলের পরিমাণ",
    "urine_output": "নির্গত প্রস্রাবের পরিমাণ",
}
for _kind, (_container, _location) in _BAG_TYPES.items():
    _MEASURE_SUBJECTS.setdefault(_kind, rf"(?:the )?(?:(?:amount|volume)(?: of fluid)?|fluid) in {_container}")
    _BN_MEASURE.setdefault(_kind, _location + " জমা তরলের পরিমাণ")
    _MEASURE_SUBJECTS[_kind + "_urine"] = rf"(?:the )?(?:(?:amount|volume) of )?urine in {_container}"
    _BN_MEASURE[_kind + "_urine"] = _location + " জমা প্রস্রাবের পরিমাণ"
_VOLUME_KINDS = set(_BN_MEASURE) - {"temperature", "blood_pressure", "systolic"}
_EXPLICIT_MEASURE = "|".join(_MEASURE_SUBJECTS.values())
_HOW_MUCH = rf"how much (?:(?:fluid|urine) is in {_BAG}|drainage is in {_DRAIN_BAG})"
_RECORD = r"(?:record|log|write down|keep a (?:record|log) of)"
_MEASUREMENT_CHECK = (
    rf"(?P<check>(?:Measure|Check)(?: and (?:record|log|write down))?|{_RECORD}"
    rf"|Take(?= (?:your|the) (?:(?:body )?temperature|{_PRESSURE})\b)) (?P<measured>{_EXPLICIT_MEASURE}|{_HOW_MUCH})"
)
_BN_CHECK_SCHEDULE = {
    **_BN_FREQUENCY, "daily": "প্রতিদিন", "each day": "প্রতিদিন", "every day": "প্রতিদিন",
    "before bed": "শুতে যাওয়ার আগে", "before bedtime": "শুতে যাওয়ার আগে",
    "before going to bed": "শুতে যাওয়ার আগে", "at noon": "দুপুরে", "at night": "রাতে",
    "on waking": "ঘুম থেকে ওঠার সময়", "upon waking": "ঘুম থেকে ওঠার সময়",
    "when you wake up": "ঘুম থেকে ওঠার সময়", "after waking up": "ঘুম থেকে ওঠার পর",
}
_CHECK_SCHEDULE = (rf"(?P<schedule>{'|'.join(_BN_CHECK_SCHEDULE)}|(?:once|twice|three times|four times) a day"
                   r"|every [0-9]+(?:\.[0-9]+)? (?:hours?|minutes?))")
_ARM_CUFF = r"(?:an?|the|your) upper[- ]arm cuff"
_BP_CHECK = rf"(?P<bp_check>(?:Measure|Check|Take) (?:your|the) {_PRESSURE})"
_VALUE_UNIT = (r"(?P<value>[0-9]+(?:\.[0-9]+)?)(?P<measure_unit> ?°[FC]| ?[FC]| (?:degrees? )?(?:Celsius|Fahrenheit)| degrees? [FC]"
               r"| ?mm ?Hg| ?mL| millilit(?:er|re)s?)")
_BN_LIMIT = {
    "above": "-এর বেশি", "higher than": "-এর বেশি", "more than": "-এর বেশি", "greater than": "-এর বেশি",
    "over": "-এর বেশি", "exceeds": "-এর বেশি",
    "below": "-এর কম", "lower than": "-এর কম", "less than": "-এর কম", "under": "-এর কম",
    "at or above": " বা তার বেশি", "at least": " বা তার বেশি", "or higher": " বা তার বেশি",
    "or above": " বা তার বেশি", "or more": " বা তার বেশি", "or greater": " বা তার বেশি",
    "at or below": " বা তার কম", "at most": " বা তার কম", "or lower": " বা তার কম",
    "or below": " বা তার কম", "or less": " বা তার কম",
    "greater than or equal to": " বা তার বেশি", "no less than": " বা তার বেশি",
    "less than or equal to": " বা তার কম", "no more than": " বা তার কম",
    "exactly": "-এর সমান", "equal to": "-এর সমান",
}
_LIMIT_BEFORE = "|".join(limit for limit in _BN_LIMIT if not limit.startswith("or ") and limit != "exceeds")
_LIMIT_AFTER = "|".join(limit for limit in _BN_LIMIT if limit.startswith("or "))
_QUANTITY_BEFORE = re.compile(rf"(?P<limit>{_LIMIT_BEFORE}) {_VALUE_UNIT}", re.I)
_QUANTITY_AFTER = re.compile(rf"{_VALUE_UNIT} (?P<limit>{_LIMIT_AFTER})", re.I)
_DRAIN = r"(?:the|your) drain"
_UPPER_REFERENCE = rf"(?:the|your) {_UPPER} (?:number|reading|value)"
_TOTAL_OUTPUT = r"(?:(?:your|the) )?total (?:drainage|drain output|urine output)"
_THRESHOLD = re.compile(
    rf"(?P<subject>{_EXPLICIT_MEASURE}|{_UPPER_REFERENCE}|{_TOTAL_OUTPUT}|{_BAG}|{_DRAIN}|it|(?:the|this|that) (?:reading|amount)) "
    r"(?P<verb>is|reads|measures|goes|rises|falls|drops|equals|exceeds|reaches(?: or exceeds)?|contains|has|holds|collects|has collected|puts out|produces|totals) "
    r"(?P<quantity>.+)", re.I)
_NOMINAL_THRESHOLD = re.compile(
    rf"(?:an? )?(?P<subject>{_EXPLICIT_MEASURE}) (?:of |(?=(?:{_LIMIT_BEFORE}) ))(?P<quantity>.+)", re.I)
_INTERVAL = r"(?P<count>[0-9]+(?:\.[0-9]+)?) (?P<unit>minutes?|hours?)"
_COLLECTION_WINDOW = re.compile(
    r" (?P<prep>in|over|during|for) (?:(?P<span>the (?:previous|past|last)|any rolling|a rolling|rolling|any|a) )?"
    r"(?P<count>[0-9]+(?:\.[0-9]+)?)(?P<sep>[ -])(?P<unit>hours?|minutes?)(?: (?P<period>period|window))?"
    r"(?=$| (?:is|totals|reaches|exceeds|equals) )", re.I)
_VOLUME_IN_BAG = re.compile(
    rf"(?:there (?:is|are)|you measure) (?P<quantity>.+?) in (?P<bag>{_BAG})", re.I)
_COLLECTED_VOLUME = re.compile(
    rf"(?P<quantity>.+?) (?:collects in|is collected in|drains into|accumulates in) (?P<bag>{_BAG})", re.I)
_BN_CONDITION = {
    "you become unable to swallow": "গিলতে না পারলে", "you cannot swallow": "গিলতে না পারলে",
    "you have trouble breathing": "শ্বাস নিতে কষ্ট হলে", "you have difficulty breathing": "শ্বাস নিতে কষ্ট হলে",
    "the red area spreads": "লাল অংশ ছড়িয়ে পড়লে", "the redness spreads": "লালভাব ছড়িয়ে পড়লে",
}
_BN_ACTION = {
    "return immediately": "সঙ্গে সঙ্গে ফিরে আসুন", "return to the hospital at once": "সঙ্গে সঙ্গে হাসপাতালে ফিরে আসুন",
    "return to the hospital immediately": "সঙ্গে সঙ্গে হাসপাতালে ফিরে আসুন",
    "return to hospital immediately": "সঙ্গে সঙ্গে হাসপাতালে ফিরে আসুন",
    "go to the emergency department immediately": "সঙ্গে সঙ্গে জরুরি বিভাগে যান",
    "contact the ward immediately": "সঙ্গে সঙ্গে ওয়ার্ডে যোগাযোগ করুন",
}
_BN_RECIPIENT = {
    "clinic": "ক্লিনিকে", "surgery clinic": "সার্জারি ক্লিনিকে", "ward": "ওয়ার্ডে",
    "ward nurse": "ওয়ার্ডের নার্সকে", "nurse on the ward": "ওয়ার্ডের নার্সকে",
    "clinic nurse": "ক্লিনিকের নার্সকে", "on-call nurse": "অন-কল নার্সকে",
    "on call nurse": "অন-কল নার্সকে", "nurse on call": "অন-কল নার্সকে",
    "doctor": "চিকিৎসককে", "on-call doctor": "অন-কল চিকিৎসককে", "nurse": "নার্সকে",
    "surgeon": "সার্জনকে", "surgical team": "সার্জারি দলকে", "surgery team": "সার্জারি দলকে",
    "home care nurse": "হোম কেয়ার নার্সকে", "home-care nurse": "হোম কেয়ার নার্সকে",
    "home health nurse": "হোম হেলথ নার্সকে", "specialist nurse": "বিশেষজ্ঞ নার্সকে",
}
_BN_SPECIALTY = {
    "surgery": "সার্জারি", "surgical": "সার্জারি", "urology": "ইউরোলজি", "cardiology": "কার্ডিওলজি",
    "cardiac": "হৃদ্‌রোগ", "heart": "হৃদ্‌রোগ", "transplant": "ট্রান্সপ্লান্ট", "renal": "কিডনি",
    "stoma": "স্টোমা", "wound care": "ক্ষত পরিচর্যা", "diabetes": "ডায়াবেটিস",
}
_BN_RECIPIENT.update({
    f"{specialty} {role}": f"{service} {target}"
    for specialty, service in _BN_SPECIALTY.items()
    for role, target in (("clinic", "ক্লিনিকে"), ("ward", "ওয়ার্ডে"), ("team", "দলকে"), ("nurse", "নার্সকে"),
                         ("clinic nurse", "ক্লিনিকের নার্সকে"), ("ward nurse", "ওয়ার্ডের নার্সকে"),
                         ("specialist nurse", "বিশেষজ্ঞ নার্সকে"))
})
_BN_CALL_TIMING = {
    "right away": "সঙ্গে সঙ্গে", "immediately": "সঙ্গে সঙ্গে", "at once": "সঙ্গে সঙ্গে", "now": "এখনই",
    "straight away": "সঙ্গে সঙ্গে", "that same day": "সেদিনই",
    "that day": "সেদিনই", "the same day": "সেদিনই", "on the same day": "সেদিনই", "today": "আজই",
}
_SYMPTOM_CALLS = {
    "call the clinic", "call the clinic immediately", "call the clinic that day", "telephone the surgery clinic that day",
    *(f"call the on-call nurse {when}" for when in ("immediately", "right away", "at once", "now")),
}
_CALL_VERB = r"(?:call|phone|telephone|ring)"
_LEADING_TIMING = r"(?:immediately|right away|straight away|at once|now)"
_TITLED_PERSON = r"(?P<title>(?-i:Dr\.?|Nurse)) (?P<person>(?-i:[A-Z][a-z]{1,30}))"
_NON_NAMES = set("now today tonight tomorrow yesterday soon later immediately urgently instead again twice once "
                 "before after within only first next then please alone on call clinic ward "
                 "if when unless without never not no and or nor either neither except until".split())
_NON_SERVICE_NAMES = (_NON_NAMES | set(_BN_WEEKDAYS) | set(_BN_DAYPARTS)
                      | set("the your a an any other another nearest closest nearby local available unavailable open closed "
                            "alternate alternative usual regular preferred designated staffed unstaffed urgent emergency "
                            "optional backup immediate early late last resort severe high low fever temperature blood "
                            "pressure systolic diastolic drain drainage urine reading bedtime midnight noon "
                            "day daily hour hours minute minutes at by in to from for with during that same right away straight "
                            "team nurse doctor surgeon dr phone telephone ring do avoid skip wait".split()))
_SERVICE_WORD = r"(?-i:(?=[A-Za-z'’-]{2,31} )(?=[A-Za-z'’-]*[a-z])[A-Z][A-Za-z]*(?:['’-][A-Za-z]+){0,2})"
_NAMED_SERVICE = (rf"(?:(?P<staff>(?:on[- ]call |specialist )?nurse) at (?:the )?)?"
                  rf"(?P<name>{_SERVICE_WORD}(?: {_SERVICE_WORD}){{0,3}}?) "
                  rf"(?P<service>(?:(?:{'|'.join(_BN_SPECIALTY)}) )?(?:clinic|team))(?P<staff_after> nurse)?")
_CALL_CLOCK_12 = r"(0?[1-9]|1[0-2])(:[0-5][0-9])? ?([ap])(?:m|\.m\.?)"
_CALL_CLOCK_24 = r"(?:[01][0-9]|2[0-3]):[0-5][0-9]"
_DAY_CLOCK = rf"(?:{_CALL_CLOCK_24}|{_CALL_CLOCK_12}|noon|midday)"
_COLLECTION_CLOCKS = re.compile(
    rf"(?P<start_prep>between|from) (?P<start_clock>{_DAY_CLOCK}) (?P<end_prep>and|to) (?P<end_clock>{_DAY_CLOCK})", re.I)
_BN_MERIDIEM = {
    "a": ((4, "রাত"), (6, "ভোর"), (12, "সকাল")),
    "p": ((3, "দুপুর"), (6, "বিকেল"), (8, "সন্ধ্যা"), (12, "রাত")),
}
_CLOCK_POINT = rf"(?:{_DAY_CLOCK}|[1-9](?::[0-5][0-9])?(?= (?:that|the same) morning))"
_CALL_CLOCK = re.compile(rf"(?:(today|tomorrow) )?(by|before|at) (?:(today|tomorrow) at )?"
                         rf"({_CLOCK_POINT})(?: (today|tomorrow|(?:that|the same) (?:day|morning)))?", re.I)
_READING_ANCHOR = r"(?:of|after|from) (?:the|that) (?:reading|measurement)"
_RELATIVE_CALL = rf"within (?:the next )?([0-9]+(?:\.[0-9]+)?) (minutes?|hours?)(?: ({_READING_ANCHOR}))?"
_CALL_TIME = (rf"(?:{'|'.join(_BN_CALL_TIMING)}|{_RELATIVE_CALL}"
              rf"|{_CALL_CLOCK.pattern})")
_CALL = re.compile(rf"(?:(?P<first>{_CALL_TIME}),? )?{_CALL_VERB} (?:(?P<middle>{_CALL_TIME}) (?=the |your |Dr\.? |Nurse ))?"
                   rf"(?:(?P<article>the|your) )?(?P<recipient>{'|'.join(_BN_RECIPIENT)}|{_TITLED_PERSON}|{_NAMED_SERVICE})"
                   rf"(?: (?P<last>{_CALL_TIME}))?", re.I)

_MEDICINE_NAME = r"(?P<medicine>[A-Za-z][A-Za-z0-9-]{0,40})"
_MEDICATION_SCHEDULE = (r"(?P<frequency>(?:once|twice|three times|four times) daily|every [0-9]+ hours?|"
                        r"at bedtime|in the morning|in the evening) for (?P<duration>[0-9]+) (?P<unit>days?|weeks?)")
_BN_RETURN_SYMPTOMS = {
    "high fever": "উচ্চ জ্বর", "a high fever": "উচ্চ জ্বর", "fever": "জ্বর", "a fever": "জ্বর",
    "severe pain": "তীব্র ব্যথা", "pain": "ব্যথা", "swelling": "ফোলা",
    "fevers": "জ্বর", "chills": "কাঁপুনি", "nausea": "বমি বমি ভাব", "vomiting": "বমি",
    "decreased urine output": "প্রস্রাবের পরিমাণ কমে যাওয়া", "other concerns": "অন্য কোনো উদ্বেগ",
}
_RETURN_SYMPTOM = "(?:" + "|".join(_BN_RETURN_SYMPTOMS) + ")"
# A list needs an explicit final conjunction. Repeated conjunctions must agree.
_RETURN_SYMPTOMS = (rf"(?P<symptoms>{_RETURN_SYMPTOM}"
                    rf"(?:(?:, {_RETURN_SYMPTOM})*,? (?P<conjunction>or|and) {_RETURN_SYMPTOM}"
                    rf"(?: (?P=conjunction) {_RETURN_SYMPTOM})*)?)")
_RETURN_CONDITION = rf"if you (?P<symptom_verb>experience|have|develop) {_RETURN_SYMPTOMS}"
_URGENT = r"(?:immediately|right away|at once)"
_HOSPITAL_RETURN = (rf"(?:return|come back|go back) (?:to (?:the )?hospital {_URGENT}"
                    rf"|{_URGENT} to (?:the )?hospital)")
_RETURN_EN = "Go back to the hospital right away if you {symptom_verb} {symptoms}."
_RETURN_BN = "{symptoms} {symptom_verb} সঙ্গে সঙ্গে হাসপাতালে ফিরে আসুন।"
_BN_PERIOD_COUNTS = dict(zip(
    "one two three four five six seven eight nine ten eleven twelve".split(),
    "এক দুই তিন চার পাঁচ ছয় সাত আট নয় দশ এগারো বারো".split(),
))
_DIET = r"(?P<diet>low[- ]potassium|low[- ]sodium|low[- ]fat)"
_DIET_ACTION = r"(?:Follow|(?:the patient|he|she) is discharged on)"
_EMERGENCY_DESTINATION = r"(?P<emergency_specialty>orthopaedic |orthopedic |)(?P<emergency_destination>casualty room|emergency room|emergency department)"
_LIMB_WARNING = (r"(?P<limb>finger|toe) (?P<limb_first>swelling|numbness)"
                 r"(?: (?P<limb_conjunction>or|and) (?P<limb_second>swelling|numbness))? develops")

_INSTRUCTION_FORMATS = (
    (rf"Take {_MEDICINE_NAME} (?P<dose>[0-9]+(?:\.[0-9]+)?) (?P<form>tablets?|capsules?|mg|mL) "
     rf"(?P<route>by mouth|orally) {_MEDICATION_SCHEDULE}",
     "Take {medicine} {dose} {form} {route} {frequency} for {duration} {unit}.",
     "{medicine} {dose}{form} {frequency} {duration} {unit} ধরে মুখে নিন।"),
    (rf"Take (?:the )?(?!(?:a|an|the|your|one|two|three|four|half|another|each|this|that|whole)\b){_MEDICINE_NAME} "
     rf"(?P<strength>[0-9]+(?:\.[0-9]+)?)(?P<strength_unit> ?(?-i:mg|mcg|g)) (?P<formulation>tablet|capsule)"
     rf"(?P<strength_route>(?: by mouth| orally)?) {_MEDICATION_SCHEDULE}",
     "Take {medicine} {strength}{strength_unit} {formulation}{strength_route} {frequency} for {duration} {unit}.",
     "{medicine} {strength}{strength_unit}-এর {formulation} {frequency} {duration} {unit} ধরে{strength_route} নিন।"),
    (rf"(?P<administration>Take|Swallow) (?!(?:a|an|the|your|one|two|three|four|half|another|each|this|that|whole)\b)"
     rf"{_MEDICINE_NAME} (?P<dose>[0-9]+(?:\.[0-9]+)?) (?P<form>mg|mcg|g) "
     r"(?P<route>by mouth|orally) (?P<frequency>once daily) (?P<meal_minutes>[0-9]+) minutes? "
     r"(?P<meal_relation>before|after) (?P<meal>breakfast|lunch|dinner)",
     "{administration} {medicine} {dose} {form} {route} one time each day {meal_minutes} minutes {meal_relation} {meal}.",
     "{medicine} {dose}{form} মুখে {frequency} {meal} {meal_minutes} মিনিট {meal_relation} {administration}।"),
    (r"Do not crush or chew the (?P<release>delayed-release|extended-release) (?P<solid>tablet|capsule)",
     "Do not crush (grind up) or chew the {release} {solid}.",
     "ওষুধ {release} এমন {solid} গুঁড়ো করবেন না বা চিবোবেন না।"),
    (r"(?:Keep|Maintain) (?P<cast_owner>the |your )(?P<cast>plaster cast|cast) (?P<completely>completely |)dry for "
     rf"(?P<period>[0-9]+|{'|'.join(_BN_PERIOD_COUNTS)}) (?P<period_unit>days?|weeks?)",
     "Keep {cast_owner}{cast} {completely}dry for {period} {period_unit}.",
     "{period} {period_unit} {cast_owner}{cast} {completely}শুকনো রাখুন।"),
    (rf"(?:Visit|Go to) the {_EMERGENCY_DESTINATION} {_URGENT} if {_LIMB_WARNING}",
     "Go to the {emergency_specialty}{emergency_destination} right away if {limb_warning}.",
     "{limb_warning} সঙ্গে সঙ্গে {emergency_specialty}{emergency_destination} যান।"),
    (rf"(?:Complete|Finish) (?P<test>sputum|urine|blood) (?:testing|test) at (?P<test_clock>{_CALL_CLOCK_24}) "
     rf"on (?P<test_day>{'|'.join(_BN_WEEKDAYS)})",
     "Finish your {test} test at {test_clock} on {test_day}.",
     "{test_day} {test_clock}-এ {test} পরীক্ষা সম্পন্ন করুন।"),
    (rf"(?:Submit|Hand in) the (?:specimen|sample) container at the (?P<specimen_desk>DOTS|laboratory|clinic) counter "
     rf"(?P<specimen_deadline>before|by) (?P<specimen_clock>{_CALL_CLOCK_24})",
     "Hand in the sample container at the {specimen_desk} counter {specimen_deadline} {specimen_clock}.",
     "{specimen_clock}-এর {specimen_deadline} নমুনার পাত্রটি {specimen_desk} কাউন্টারে জমা দিন।"),
    (r"(?:Keep|Maintain) the dressing dry", "Keep the dressing dry.", "ড্রেসিং শুকনো রাখুন।"),
    (r"(?:Keep|Maintain) (?P<owner>the |your )(?P<wound>(?:surgical )?(?:wound|incision)) "
     r"(?P<wound_care>clean and dry|dry and clean|clean|dry)",
     "Keep {owner}{wound} {wound_care}.", "{owner}{wound} {wound_care} রাখুন।"),
    (r"Do not remove the dressing", "Do not take off the dressing.", "ড্রেসিং খুলবেন না।"),
    (r"Bring (?P<owner>your |the )appointment letter", "Bring {owner}appointment letter.",
     "{owner}অ্যাপয়েন্টমেন্টের চিঠিটি সঙ্গে আনুন।"),
    (rf"(?:Attend|Visit) the (?P<service>(?:eye |dressing |surgery )?clinic) on (?P<on>{_DATE})",
     "Visit the {service} on {on}.", "{on} {service} যান।"),
    (r"(?:Attend|Visit) the (?P<service>(?:eye |dressing |surgery )?clinic) in (?P<duration>[0-9]+) (?P<unit>days?|weeks?)",
     "Visit the {service} in {duration} {unit}.", "{duration} {unit} পরে {service} যান।"),
    (r"Return for follow[- ]up in (?P<duration>[0-9]+) (?P<unit>(?:day|week)s?)",
     "Come back for a check-up in {duration} {unit}.", "{duration} {unit} পরে আবার দেখাতে আসুন।"),
    (r"Return immediately if fever goes above (?P<temperature>[0-9]+(?:\.[0-9]+)? ?°[FC])",
     "Come back right away if your fever goes above {temperature}.", "জ্বর {temperature}-এর বেশি হলে সঙ্গে সঙ্গে ফিরে আসুন।"),
    (r"Return immediately if you have trouble breathing",
     "Come back right away if you have trouble breathing.", "শ্বাস নিতে কষ্ট হলে সঙ্গে সঙ্গে ফিরে আসুন।"),
    (rf"{_HOSPITAL_RETURN} {_RETURN_CONDITION}", _RETURN_EN, _RETURN_BN),
    (rf"{_RETURN_CONDITION}, {_HOSPITAL_RETURN}", _RETURN_EN, _RETURN_BN),
    (r"Rest for (?P<duration>[0-9]+) (?P<unit>(?:day|week)s?)",
     "Rest for {duration} {unit}.", "{duration} {unit} বিশ্রাম নিন।"),
    (rf"(?:Seek medical attention|Get medical help) (?:in the event )?if (?:you|he|she|the patient) "
     rf"(?P<symptom_verb>experience|experiences|have|has|develop|develops) {_RETURN_SYMPTOMS}",
     "Get medical help if you {symptom_verb} {symptoms}.", "{symptoms} {symptom_verb} চিকিৎসা নিন।"),
    (rf"{_DIET_ACTION} (?:a )?{_DIET} diet with activity as tolerated",
     "Follow a {diet} diet. Be active as much as you can tolerate.",
     "{diet} খাবার খান। যতটা সহ্য হয় ততটা কাজকর্ম করুন।"),
    (rf"{_DIET_ACTION} (?:a )?{_DIET} diet", "Follow a {diet} diet.", "{diet} খাবার খান।"),
    (r"(?:(?:you|he|she|the patient) )?(?:may|can) shower", "You may shower.", "আপনি গোসল করতে পারেন।"),
    (r"(?:(?:he|she|the patient) (?:is to|must) )?"
     r"(?:undergo no underwater soaking activities|avoid soaking in water|do not soak in water) for "
     rf"(?P<approx>approximately |)(?P<period>[0-9]+|{'|'.join(_BN_PERIOD_COUNTS)}) (?P<period_unit>days?|weeks?)",
     "Do not soak in water for {approx}{period} {period_unit}.",
     "{approx}{period} {period_unit} পানিতে ডুবে থাকবেন না।"),
)
# A time limit and a scheduled visit use different Bengali endings (সন্ধ্যা পর্যন্ত / সন্ধ্যায়).
_BN_ONLY = (
    (rf"(?:Keep|Attend) (?:the|your) (?:review|follow-up) appointment on (?P<on>{_DATE})",
     "{on} নির্ধারিত সময়ে আবার দেখাতে যান।"),
    (rf"(?:Come back|Return) (?P<clinic>to the clinic )?for (?:a )?(?:review|follow-up) on (?P<on>{_DATE})",
     "{on} {clinic}আবার দেখাতে আসুন।"),
    (r"(?:Return|Come back) for follow[- ]up within (?P<duration>[0-9]+) (?P<unit>days?|weeks?)",
     "{duration} {unit}ের মধ্যে আবার দেখাতে আসুন।"),
    (rf"Do not (?:take off|remove) the (?P<dressing>outer bandage|outer dressing|bandage|dressing) until (?P<until>{_DATE})",
     "{until} পর্যন্ত {dressing} খুলবেন না।"),
    (r"Bring the instruction card when you return", "ফিরে আসার সময় নির্দেশের কার্ডটি সঙ্গে আনুন।"),
    (r"Keep the (?P<dressing>bandage|dressing) dry for (?P<duration>[0-9]+) (?P<unit>days?|weeks?)",
     "{duration} {unit} {dressing} শুকনো রাখুন।"),
    (rf"(?:Give|Hand) the form to the clinic desk (?:no later than|by) (?P<by>{_DATE})",
     "{by} মধ্যে ক্লিনিকের ডেস্কে ফর্মটি জমা দিন।"),
    (r"Keep a copy of the form at home", "ফর্মটির একটি কপি বাড়িতে রাখুন।"),
    (rf"{_MEASUREMENT_CHECK} at {_CLOCK} {_CLOCK_TIMING}", "{timing} {clock}-এ {measured} {check}।"),
    (rf"{_MEASUREMENT_CHECK} {_CLOCK_TIMING} at {_CLOCK}", "{timing} {clock}-এ {measured} {check}।"),
    (rf"{_MEASUREMENT_CHECK} {_CLOCK_TIMING}", "{timing} {measured} {check}।"),
    (rf"At (?P<at_clock>{_DAY_CLOCK}),? {_MEASUREMENT_CHECK}", "{at_clock} {measured} {check}।"),
    (rf"{_MEASUREMENT_CHECK} at (?P<at_clock>{_DAY_CLOCK})", "{at_clock} {measured} {check}।"),
    (rf"{_MEASUREMENT_CHECK} {_CHECK_SCHEDULE}", "{schedule} {measured} {check}।"),
    (rf"(?:Add up|Total) the (?:fluid|drainage) collected from {_DRAIN} {_COLLECTION_CLOCKS.pattern}",
     "{collection_range} ড্রেন থেকে বের হওয়া তরলের মোট পরিমাণ হিসাব করুন।"),
    (_MEASUREMENT_CHECK, "{measured} {check}।"),
    (rf"{_BP_CHECK}(?: (?:with|using) (?P<cuff>{_ARM_CUFF}))?(?P<bedtime> at bedtime)?",
     "{bedtime}{cuff}রক্তচাপ মাপুন।"),
    (rf"Use (?P<cuff>{_ARM_CUFF}) to {_BP_CHECK}(?P<bedtime> at bedtime)?", "{bedtime}{cuff}রক্তচাপ মাপুন।"),
    (r"Check the skin around the wound (?P<timing>(?:in the|each|every) (?:morning|afternoon|evening))",
     "{timing} ক্ষতের চারপাশের ত্বক দেখুন।"),
)
_INSTRUCTIONS = {
    "en": [(re.compile(p, re.I), en) for p, en, _ in _INSTRUCTION_FORMATS],
    "bn": ([(re.compile(p, re.I), bn) for p, _, bn in _INSTRUCTION_FORMATS]
           + [(re.compile(p, re.I), bn) for p, bn in _BN_ONLY]),
}
_NUMBERS = re.compile(r"\d+(?:[.,]\d+)?")


def _measure_kind(subject):
    if subject.lower().startswith("how much "):
        subject = re.sub(r"^how much (fluid|urine|drainage) is in ", r"the amount of \1 in ", subject, flags=re.I)
    return next((kind for kind, pattern in _MEASURE_SUBJECTS.items() if re.fullmatch(pattern, subject, re.I)), None)


def _clock_time(point, relation):
    """Return minutes after midnight and Bengali wording with the source digits."""
    if point in ("noon", "midday"):
        return 720, {"by": "দুপুরের মধ্যে", "before": "দুপুরের আগে", "at": "দুপুরে", "bare": "দুপুর"}[relation]
    meridiem = re.fullmatch(_CALL_CLOCK_12, point)
    if meridiem:
        hour, minutes, marker = meridiem.groups()
        clock_hour = int(hour) % 12
        if marker == "a" and clock_hour == 0:
            return None, None
        part = next(name for end, name in _BN_MERIDIEM[marker] if clock_hour < end)
        suffix = {"by": "টার মধ্যে", "before": "টার আগে", "at": "টায়", "bare": "টা"}[relation]
        count = (clock_hour + (12 if marker == "p" else 0)) * 60 + (int(minutes[1:]) if minutes else 0)
        return count, f"{part} {hour}{minutes or ''}{suffix}"
    hour, minute = point.split(":")
    suffix = {"by": "-এর মধ্যে", "before": "-এর আগে", "at": "-এ", "bare": ""}[relation]
    return int(hour) * 60 + int(minute), point + suffix


def _collection_clock_range(match):
    """Translate a single increasing same-day interval. Overnight dates need review."""
    if (match["start_prep"].lower(), match["end_prep"].lower()) not in (("between", "and"), ("from", "to")):
        return None
    start, start_text = _clock_time(match["start_clock"].lower(), "bare")
    end, end_text = _clock_time(match["end_clock"].lower(), "bare")
    if start is None or end is None or start >= end:
        return None
    return f"{start_text} থেকে {end_text} পর্যন্ত"


def _bengali_fields(match):
    fields = match.groupdict()
    if "wound" in fields:
        sites = {"wound": "ক্ষতটি", "surgical wound": "অস্ত্রোপচারের ক্ষতটি",
                 "incision": "কাটার স্থানটি", "surgical incision": "অস্ত্রোপচারের কাটার স্থানটি"}
        fields["wound"] = sites[fields["wound"].lower()]
        care = {"clean": "পরিষ্কার", "dry": "শুকনো"}
        fields["wound_care"] = " ও ".join(care[word] for word in fields["wound_care"].lower().split(" and "))
    if "symptoms" in fields:
        symptoms = re.split(r", (?:or |and )?| (?:and|or) ", fields["symptoms"].lower())
        words = [_BN_RETURN_SYMPTOMS[symptom] for symptom in symptoms]
        if fields["conjunction"]:
            conjunction = " বা " if fields["conjunction"].lower() == "or" else " ও "
            fields["symptoms"] = ", ".join(words[:-1]) + conjunction + words[-1]
        else:
            fields["symptoms"] = words[0]
        fields["symptom_verb"] = {"experience": "হলে", "experiences": "হলে", "have": "থাকলে", "has": "থাকলে",
                                  "develop": "দেখা দিলে", "develops": "দেখা দিলে"}[
            fields["symptom_verb"].lower()]
    if "diet" in fields:
        fields["diet"] = {"low-potassium": "কম পটাশিয়ামযুক্ত", "low-sodium": "কম সোডিয়ামযুক্ত",
                          "low-fat": "কম চর্বিযুক্ত"}[fields["diet"].lower().replace(" ", "-")]
    if "period" in fields:
        fields["period"] = _BN_PERIOD_COUNTS.get(fields["period"].lower(), fields["period"])
        fields["period_unit"] = "দিন" if fields["period_unit"].lower().startswith("day") else "সপ্তাহ"
        fields["approx"] = "প্রায় " if fields.get("approx") else ""
    if "meal" in fields:
        fields["meal"] = {"breakfast": "সকালের খাবারের", "lunch": "দুপুরের খাবারের", "dinner": "রাতের খাবারের"}[fields["meal"].lower()]
        fields["meal_relation"] = "আগে" if fields["meal_relation"].lower() == "before" else "পরে"
        fields["administration"] = "গিলে খান" if fields["administration"].lower() == "swallow" else "নিন"
    if "release" in fields:
        fields["release"] = "দেরিতে ছাড়ে" if fields["release"].lower() == "delayed-release" else "ধীরে ধীরে ছাড়ে"
        fields["solid"] = "ট্যাবলেটটি" if fields["solid"].lower() == "tablet" else "ক্যাপসুলটি"
    if "cast" in fields:
        fields["cast"] = "প্লাস্টার কাস্ট" if fields["cast"].lower() == "plaster cast" else "কাস্ট"
        fields["cast_owner"] = "আপনার " if fields["cast_owner"].strip().lower() == "your" else ""
        fields["completely"] = "পুরোপুরি " if fields["completely"] else ""
    if "limb" in fields:
        limb = "হাতের আঙুল" if fields["limb"].lower() == "finger" else "পায়ের আঙুল"
        words = {"swelling": "ফুলে গেলে", "numbness": "অবশ লাগলে"}
        fields["limb_warning"] = limb + " " + words[fields["limb_first"].lower()]
        if fields["limb_second"]:
            fields["limb_warning"] += (" বা " if fields["limb_conjunction"].lower() == "or" else " ও ") + words[fields["limb_second"].lower()]
        fields["emergency_specialty"] = "অর্থোপেডিক " if fields["emergency_specialty"] else ""
        fields["emergency_destination"] = "জরুরি বিভাগে" if fields["emergency_destination"].lower() == "emergency department" else "জরুরি কক্ষে"
    if "test" in fields:
        fields["test"] = {"sputum": "কফ", "urine": "প্রস্রাব", "blood": "রক্ত"}[fields["test"].lower()]
        fields["test_day"] = _BN_WEEKDAYS[fields["test_day"].lower()]
    if "specimen_desk" in fields:
        fields["specimen_desk"] = {"dots": "DOTS", "laboratory": "পরীক্ষাগারের", "clinic": "ক্লিনিকের"}[fields["specimen_desk"].lower()]
        fields["specimen_deadline"] = "আগে" if fields["specimen_deadline"].lower() == "before" else "মধ্যে"
    if "at_clock" in fields:
        _, fields["at_clock"] = _clock_time(fields["at_clock"].lower(), "at")
        if fields["at_clock"] is None:
            return None
    if "start_clock" in fields:
        fields["collection_range"] = _collection_clock_range(match)
        if fields["collection_range"] is None:
            return None
    if "bp_check" in fields:
        fields["cuff"] = "বাহুর ওপরের অংশে কাফ লাগিয়ে " if fields["cuff"] else ""
        fields["bedtime"] = "শুতে যাওয়ার সময় " if fields["bedtime"] else ""
    if "measured" in fields:
        kind = _measure_kind(fields["measured"])
        check = fields["check"].lower()
        if check != "measure" and kind not in ("systolic", "blood_pressure"):
            if not re.search(r"\b(?:temperature|amount|volume|output|readings?|how much)\b", fields["measured"], re.I):
                return None
        readings = re.search(r"\breadings?$", fields["measured"], re.I) if kind in ("blood_pressure", "temperature") else None
        fields["measured"] = "শরীরের তাপমাত্রা" if kind == "temperature" else _BN_MEASURE[kind]
        if readings:
            fields["measured"] += ("র" if kind == "temperature" else "ের") + " রিডিং"
            if readings[0].lower().endswith("s"):
                fields["measured"] += "গুলো"
        if " and " in check:
            fields["check"] = "মেপে লিখে রাখুন"
        elif re.fullmatch(_RECORD, check):
            fields["check"] = "লিখে রাখুন"
        else:
            fields["check"] = "দেখুন" if readings and check == "check" else "মাপুন"
    if "schedule" in fields:
        schedule = fields["schedule"].lower().replace(" a day", " daily")
        if schedule in _BN_CHECK_SCHEDULE:
            fields["schedule"] = _BN_CHECK_SCHEDULE[schedule]
        else:
            _, count, unit = schedule.split()
            if not Decimal(count):
                return None
            period = "ঘণ্টা" if unit.startswith("hour") else "মিনিট"
            fields["schedule"] = f"{count} {period} অন্তর"
    if "unit" in fields:
        fields["unit"] = "দিন" if fields["unit"].lower().startswith("day") else "সপ্তাহ"
    if "form" in fields:
        form = fields["form"]
        fields["form"] = {"tablet": "টি ট্যাবলেট", "capsule": "টি ক্যাপসুল"}.get(form.lower().rstrip("s"), " " + form)
    if "formulation" in fields:
        fields["formulation"] = {"tablet": "ট্যাবলেট", "capsule": "ক্যাপসুল"}[fields["formulation"].lower()]
        fields["strength_route"] = " মুখে" if fields["strength_route"] else ""
    if "frequency" in fields:
        freq = fields["frequency"].lower()
        fields["frequency"] = (freq.split()[1] + " ঘণ্টা অন্তর" if freq.startswith("every ") else _BN_FREQUENCY[freq])
    if "dressing" in fields:
        dressings = {"bandage": "ব্যান্ডেজ", "outer bandage": "বাইরের ব্যান্ডেজ",
                     "dressing": "ড্রেসিং", "outer dressing": "বাইরের ড্রেসিং"}
        fields["dressing"] = dressings[fields["dressing"].lower()]
    if "clinic" in fields:
        fields["clinic"] = "ক্লিনিকে " if fields["clinic"] else ""
    if "service" in fields:
        services = {"clinic": "ক্লিনিকে", "surgery clinic": "সার্জারি ক্লিনিকে",
                    "eye clinic": "চোখের ক্লিনিকে", "dressing clinic": "ড্রেসিং ক্লিনিকে"}
        fields["service"] = services[fields["service"].lower()]
    if "owner" in fields:
        fields["owner"] = "আপনার " if fields["owner"].strip().lower() == "your" else ""
    for key in ("on", "until", "by"):
        if key in fields:
            day, _, part = fields[key].lower().partition(" ")
            fields[key] = _BN_WEEKDAYS[day]
            if part:
                fields[key] += " " + _BN_DAYPARTS[part][key]
            elif key == "by":
                fields[key] += "ের"
    if "timing" in fields:
        words = fields["timing"].lower().replace("tonight", "this night").split()
        part = words[-1]
        daypart = _BN_DAYPARTS[part]["on"]
        if "clock" in fields:
            hour = int(fields["clock"].split(":")[0])
            if hour not in _CLOCK_HOURS[part]:
                return None
            if part == "afternoon" and hour in (12, 1, 2):
                daypart = "দুপুরে"
        prefix = {"in": "", "this": "আজ ", "each": "প্রতিদিন ", "every": "প্রতিদিন "}[words[0]]
        fields["timing"] = prefix + daypart
    return fields


def _previous_measurement_minute(match):
    fields = match.groupdict()
    point = fields.get("at_clock") or fields.get("end_clock")
    if point:
        return _clock_time(point.lower(), "bare")[0]
    if "measured" in fields and "timing" in fields:
        timing = fields["timing"].lower()
        part = timing.replace("tonight", "this night").split()[-1]
        if "clock" in fields:
            hour, minute = map(int, fields["clock"].split(":"))
            return (hour % 12 + (0 if part == "morning" else 12)) * 60 + minute
        return _DAYPART_START.get("tonight" if timing in ("tonight", "this night") else part)
    return None


def _bengali_threshold(condition, previous_measure, is_call, latest_minute, previous_minute):
    if previous_measure == "drain_total":
        condition = re.sub(r"^(?:the total|this total|that total|it)(?= )", "the total drain output", condition)
        previous_measure = "drain"
    qualifier = ""
    qualified_kinds = None
    observed_minute = None
    daypart = re.fullmatch(rf"(?:an? |the |your )?({'|'.join(_BN_DAYPARTS)}) ((?:body )?temperature reading .+)", condition)
    quiet = re.search(r" after (?:you sit|sitting) quietly for ([0-9]+(?:\.[0-9]+)?) minutes?$", condition)
    if daypart:
        condition = daypart[2]
        qualifier = _BN_DAYPARTS[daypart[1]]["on"] + " মাপা "
        qualified_kinds = ("temperature",)
        observed_minute = _DAYPART_START.get(daypart[1])
    elif quiet:
        if not Decimal(quiet[1]):
            return None
        condition = condition[:quiet.start()]
        qualifier = f"{quiet[1]} মিনিট চুপচাপ বসে থাকার পর "
        qualified_kinds = ("systolic",)
    elif condition.endswith(" at any time"):
        condition = condition.removesuffix(" at any time")
        qualifier = "যেকোনো সময় "
    else:
        check_time = re.search(rf" when you (?:check|measure) it at ({_DAY_CLOCK})$", condition)
        if check_time:
            condition = condition[:check_time.start()]
            observed_minute, clock_text = _clock_time(check_time[1], "at")
            if clock_text is None:
                return None
            qualifier = clock_text + " মাপা "
            qualified_kinds = ("temperature", "systolic")

    clock_window = _COLLECTION_CLOCKS.search(condition)
    clock_interval = ""
    if clock_window:
        if clock_window.end() != len(condition):
            return None
        clock_interval = _collection_clock_range(clock_window)
        if not clock_interval:
            return None
        observed_minute = _clock_time(clock_window["end_clock"], "bare")[0]
        condition = condition[:clock_window.start()].rstrip()
    window = _COLLECTION_WINDOW.search(condition)
    if window:
        if (clock_interval or not Decimal(window["count"]) or (window["sep"] == "-" and not window["period"])
                or (window["prep"] == "for" and window.end() == len(condition))):
            return None
        condition = condition[:window.start()] + condition[window.end():]
    nominal = _NOMINAL_THRESHOLD.fullmatch(condition)
    if nominal:
        condition = f"{nominal['subject']} is {nominal['quantity']}"
    passed = re.fullmatch(rf"you (?:pass|produce) (.+ of urine(?: (?:{_LIMIT_AFTER}))?)", condition)
    if passed:
        condition = f"urine output is {passed[1]}"
    collected = _COLLECTED_VOLUME.fullmatch(condition)
    volume = collected or _VOLUME_IN_BAG.fullmatch(condition)
    if volume:
        condition = f"{volume['bag']} contains {volume['quantity']}"
    match = _THRESHOLD.fullmatch(condition)
    if not match:
        return None
    subject, verb, quantity = match["subject"].lower(), match["verb"].lower(), match["quantity"]
    kind = _measure_kind(subject)
    total = re.fullmatch(_TOTAL_OUTPUT, subject)
    bag_kind = next((key for key, (pattern, _) in _BAG_TYPES.items() if re.fullmatch(pattern, subject)), None)
    if bag_kind:
        if verb not in ("holds", "contains", "has", "collects", "has collected", "reads", "measures"):
            return None
        if bag_kind == "fluid_bag" and previous_measure in _BAG_TYPES:
            bag_kind = previous_measure
        kind = "bag" if bag_kind == "fluid_bag" and " of drainage" in quantity else bag_kind
        if " of urine" in quantity:
            kind += "_urine"
    elif re.fullmatch(_DRAIN, subject):
        if verb not in ("puts out", "produces", "collects", "has collected"):
            return None
        kind = "drain"
    elif verb in ("holds", "contains", "has", "collects", "has collected", "puts out", "produces"):
        return None
    elif total:
        if subject.endswith("urine output"):
            kind = "urine_output"
        elif subject.endswith("drain output"):
            kind = "drain"
        elif previous_measure in ("bag", "drain"):
            kind = previous_measure
        else:
            return None
    elif not kind:
        kind = previous_measure
        if re.fullmatch(_UPPER_REFERENCE, subject):
            if previous_measure not in ("blood_pressure", "systolic"):
                return None
            kind = "systolic"
        if subject.endswith(" amount") and kind not in _VOLUME_KINDS:
            return None
        if subject == "the reading" and kind is None:
            # A temperature scale uniquely identifies the legacy standalone reading form.
            kind = "temperature"
    if (qualified_kinds and kind not in qualified_kinds) or (not is_call and kind != "temperature"):
        return None
    if latest_minute is not None:
        if not qualifier and not clock_window and (kind == previous_measure or (kind == "systolic" and previous_measure == "blood_pressure")):
            observed_minute = previous_minute
        if observed_minute is not None and observed_minute > latest_minute:
            return None
    if verb == "totals" and kind not in ("drain", "urine_output") and not total:
        return None
    if (window or clock_interval) and not (total or kind in ("drain", "urine_output") or collected or verb in ("collects", "has collected")):
        return None
    if kind in _VOLUME_KINDS:
        content = "(?:fluid|urine)" if kind.endswith("_urine") or kind == "urine_output" else "(?:fluid|drainage)"
        quantity = re.sub(rf" of {content}(?= (?:{_LIMIT_AFTER})$|$)", "", quantity, count=1)

    if verb in ("equals", "exceeds", "reaches or exceeds"):
        amount = re.fullmatch(_VALUE_UNIT, quantity, re.I)
        limit = {"equals": "equal to", "exceeds": "exceeds", "reaches or exceeds": "at or above"}[verb]
    else:
        amount = _QUANTITY_BEFORE.fullmatch(quantity) or _QUANTITY_AFTER.fullmatch(quantity)
        limit = amount["limit"].lower() if amount else None
    if not amount:
        return None
    boundary = _BN_LIMIT[limit]
    if (verb == "rises" and "বেশি" not in boundary) or (verb in ("falls", "drops") and "কম" not in boundary):
        return None

    value, unit = amount["value"], amount["measure_unit"]
    unit_key = unit.strip().lower()
    if kind == "temperature" and (unit_key.startswith(("°", "degree")) or unit_key in ("c", "f", "celsius", "fahrenheit")):
        if unit_key in ("c", "f") and subject == "the reading" and previous_measure is None:
            return None
        unit = unit.upper() if unit_key.startswith("°") else "°" + unit.split()[-1][0].upper()
    elif kind == "systolic" and unit_key.replace(" ", "") == "mmhg":
        unit = " mmHg"
    elif kind in _VOLUME_KINDS and (unit_key == "ml" or unit_key.startswith("millilit")):
        unit = " mL"
    else:
        return None
    interval = clock_interval + " " if clock_interval else ""
    if window:
        period = "ঘণ্টায়" if window["unit"].startswith("hour") else "মিনিটে"
        span = window["span"] or ""
        prefix = "গত " if span.startswith("the ") else ""
        if "any" in span:
            prefix = "যেকোনো "
        if "rolling" in span:
            prefix += "চলমান "
        if window["period"] and ("any" in span or "rolling" in span):
            period = "ঘণ্টার সময়কালে" if window["unit"].startswith("hour") else "মিনিটের সময়কালে"
        interval = f"{prefix}{window['count']} {period} "
    measured = _BN_MEASURE[kind]
    if total:
        measured = measured.replace("পরিমাণ", "মোট পরিমাণ")
    return f"{qualifier}{measured} {interval}{value}{unit}{boundary} হলে"


def _bengali_call_clock(timing):
    first, relation, middle, point, hour, minutes, meridiem, last = _CALL_CLOCK.fullmatch(timing).groups()
    days = [day for day in (first, middle, last) if day]
    if len(days) > 1 or (middle and relation == "at"):
        return None
    day = {"today": "আজ ", "tomorrow": "আগামীকাল "}.get(days[0], "সেদিন ") if days else ""
    if last and last.endswith("morning"):
        if point in ("noon", "midday") or meridiem == "p":
            return None
        clock = (hour + (minutes or "")) if meridiem else point
        if int(clock.split(":")[0]) not in _CLOCK_HOURS["morning"]:
            return None
        hours, _, minutes = clock.partition(":")
        minute = int(hours) * 60 + int(minutes or 0)
        wording = "সকাল " + clock + {"by": "টার মধ্যে", "before": "টার আগে", "at": "টায়"}[relation]
    else:
        minute, wording = _clock_time(point, relation)
        if wording is None:
            return None
    # An unqualified clock or tomorrow's deadline need not be on the reading day.
    latest = None
    if days and days[0] != "tomorrow":
        latest = minute - 1 if relation == "before" else minute
    return day + wording, latest


def _bengali_conditional(line, previous_measure, previous_minute):
    drain_topic = re.match(rf"for ({_DRAIN}), (?={_CALL_VERB} )", line, re.I)
    if drain_topic:
        line = line[drain_topic.end():]
    start = re.match(r"(?:if|when|for) ", line, re.I)
    if start:
        parts = re.split(rf",\s*|\s+(?=(?:then )?(?:{_LEADING_TIMING} )?{_CALL_VERB} )",
                         line[start.end():], maxsplit=1, flags=re.I)
        if len(parts) != 2:
            return None
        condition, action = parts
    else:
        declarative = re.fullmatch(r"(.+?) (?:means (?:that )?you should|is your cue to) (.+)", line, re.I)
        if declarative:
            condition, action = declarative.groups()
            if not _NOMINAL_THRESHOLD.fullmatch(condition):
                return None
        else:
            parts = re.split(r",?\s+(?:if|when|for)\s+", line, maxsplit=1, flags=re.I)
            if len(parts) != 2:
                return None
            action, condition = parts
    if drain_topic:
        # The topic supplies the subject only for an explicitly collected volume.
        collection = re.fullmatch(r"(.+?) (?:collects|is collected)( (?:in|over|during|between|from) .+)?", condition, re.I)
        if not collection:
            return None
        condition = f"{drain_topic[1]} collects {collection[1]}{collection[2] or ''}"
    action = re.sub(rf"^(?:then )?(?:you should )?(?:please )?(?=(?:{_CALL_TIME},? )?{_CALL_VERB} )",
                    "", action.strip(), flags=re.I)
    action_key = action.lower()
    latest_minute = None
    translated_action = _BN_ACTION.get(action_key)
    if translated_action is not None and not re.search(r"(?:^|\s)if\s", line, re.I):
        return None
    if translated_action is None:
        call = _CALL.fullmatch(action)
        if not call:
            return None
        times = [call[position].lower() for position in ("first", "middle", "last") if call[position]]
        if len(times) > 1:
            return None
        timing = ""
        if times and times[0].startswith("within "):
            count, unit, anchor = re.fullmatch(_RELATIVE_CALL, times[0]).groups()
            if not Decimal(count):
                return None
            period = "ঘণ্টার" if unit.startswith("hour") else "মিনিটের"
            timing = ("মাপার সময় থেকে " if anchor else "") + f"{count} {period} মধ্যে "
        elif times and times[0] in _BN_CALL_TIMING:
            timing = _BN_CALL_TIMING[times[0]] + " "
        elif times:
            clock = _bengali_call_clock(times[0])
            if clock is None:
                return None
            clock_text, latest_minute = clock
            timing = clock_text + " "
        possessive = "আপনার " if (call["article"] or "").lower() == "your" else ""
        if call["person"]:
            if call["person"].lower() in _NON_NAMES:
                return None
            title = "নার্স" if call["title"] == "Nurse" else "ডাক্তার"
            recipient = f"{title} {call['person']}-কে"
        elif call["name"]:
            name = call["name"]
            words = re.findall(r"[a-z]+", name.lower())
            words.extend(word.lower() for word in re.findall(r"[A-Z]?[a-z]+", name))
            if _NON_SERVICE_NAMES.intersection(words):
                return None
            service = call["service"].lower()
            recipient = name + " " + ("দলকে" if service == "team" else _BN_RECIPIENT[service])
            if call["staff"] or call["staff_after"]:
                if not service.endswith("clinic") or (call["staff"] and call["staff_after"]):
                    return None
                staff = (call["staff"] or call["staff_after"]).strip().lower()
                if call["staff"] and possessive:
                    recipient += " থাকা " + possessive + _BN_RECIPIENT[staff]
                    possessive = ""
                else:
                    recipient += "র " + _BN_RECIPIENT[staff]
        else:
            recipient = _BN_RECIPIENT[call["recipient"].lower()]
        translated_action = f"{timing}{possessive}{recipient} ফোন করুন"
    condition = condition.strip().lower()
    trigger = _BN_CONDITION.get(condition)
    if trigger is None:
        trigger = _bengali_threshold(condition, previous_measure, action_key not in _BN_ACTION,
                                    latest_minute, previous_minute)
        if trigger is None:
            return None
    elif action_key not in _BN_ACTION and action_key not in _SYMPTOM_CALLS:
        return None
    # Each clause keeps its own values when Bengali moves the trigger before the call.
    if (sorted(_NUMBERS.findall(condition)) != sorted(_NUMBERS.findall(trigger))
            or _NUMBERS.findall(action) != _NUMBERS.findall(translated_action)):
        return None
    return f"{trigger} {translated_action}।"


_DAILY_FREQUENCIES_BY_INTERVAL = {24: "once daily", 12: "twice daily", 8: "three times daily", 6: "four times daily"}


def _discharge_instructions(text, language):
    markers = list(re.finditer(r"(?:^|(?<=\n)|(?<=\r)|(?<=\.,))[ \t]*([0-9]+)[.)][ \t]+", text))
    if (len(markers) > 1 and not text[:markers[0].start()].strip()
            and [int(marker[1]) for marker in markers] == list(range(1, len(markers) + 1))):
        text = "\n".join(text[marker.end():markers[index + 1].start() if index + 1 < len(markers) else len(text)]
                         .rstrip().removesuffix(",") for index, marker in enumerate(markers))
    sentence_end = r"(?<!\bDr\.)(?<=\.)[ \t]+"
    if language == "bn":
        # A dotted meridiem can end a sentence or precede its condition, day, or action.
        continuation = r"(?-i:if|when|for|today|tomorrow|that|and|to|call|phone|telephone|ring|the|your|Dr|Nurse)\b"
        sentence_end = rf"(?!(?<=[ap]\.m\.)[ \t]+{continuation})" + sentence_end
    text = text.strip()
    medication_ends = {match.end() for match in re.finditer(
        r"\b(?:p\.o\.|p\.r\.n\.|q\.d\.|[bt]\.i\.d\.|q\.i\.d\.|q\.[0-9]+h\.)", text, re.I)}
    sentences, start = [], 0
    for boundary in re.finditer(rf"{sentence_end}|\r\n?|\n", text, re.I):
        # Keep dotted medication words intact unless a new explicit instruction follows.
        if (boundary.start() in medication_ends and "\n" not in boundary[0] and "\r" not in boundary[0]
                and not re.match(r"(?:Take|Use|Keep|Maintain|Rest|Return|Follow|Visit|No|Do|He|She|The patient|You|Can)\b",
                                 text[boundary.end():], re.I)):
            continue
        sentences.append(text[start:boundary.start()])
        start = boundary.end()
    sentences.append(text[start:])
    if language == "bn" and ";" in text:
        conditional_break = rf";[ \t]*(?=(?:if|when) |(?:{_LEADING_TIMING} )?{_CALL_VERB} [^;]*? (?:if|when) )"
        sentences = [part for line in sentences for part in re.split(conditional_break, line, flags=re.I)]
    lines = []
    for sentence in sentences:
        # Do not detach an independent-looking clause from a condition that could scope over it.
        parts = ([sentence] if re.search(r"\b(?:if|unless|when|except|until)\b", sentence, re.I) else
                 re.split(r";[ \t]*(?:however,[ \t]*)?(?=\S)", sentence, flags=re.I))
        for line in parts:
            if not line.strip():
                continue
            line = line.strip().removesuffix(".").rstrip()
            line = re.sub(r"^(?:the patient|he|she) (?:(?:is|was) (?:discharged with instructions|instructed) to "
                          r"|needs to |(?:is|was) instructed that )", "", line, count=1, flags=re.I)
            combined = f"{lines[-1]}. {line}" if lines else ""
            if (lines and re.fullmatch(r"No driving for [0-9]+ to [0-9]+ (?:days?|weeks?)", lines[-1], re.I)
                    and rewrite_narrative(combined, language) is not None):
                lines[-1] = combined
            else:
                lines.append(line)
    return lines


def _medication_issue(match, scheduled_doses, language):
    medicine = match["medicine"]
    if medicine.casefold() in NON_MEDICINE_WORDS:
        return ("ওষুধের নাম স্পষ্ট নয়। চিকিৎসককে দিয়ে মূল নির্দেশটি যাচাই করান।" if language == "bn" else
                "The medicine name is unclear. A clinician must confirm the source instruction.")
    fields = match.groupdict()
    has_strength = "strength" in match.re.groupindex
    quantity = Decimal(match["strength"] if has_strength else match["dose"])
    duration_days = int(Decimal(fields["duration"])) if "duration" in fields else None
    if fields.get("unit", "").lower().startswith("week"):
        duration_days *= 7
    frequency = match["frequency"].lower()
    if frequency.startswith("every "):
        interval = Decimal(frequency.split()[1])
        # The schedules can overlap. Keep the source wording when rendering a verified dose.
        frequency = _DAILY_FREQUENCIES_BY_INTERVAL.get(interval, interval)
    if not quantity or duration_days == 0 or frequency == 0:
        return (f"{medicine}-এর মাত্রা, ওষুধের শক্তি, ব্যবধান বা মেয়াদ শূন্য লেখা আছে। চিকিৎসককে দিয়ে নির্দেশটি যাচাই করান।"
                if language == "bn" else
                f"The dose, strength, interval or duration for {medicine} is zero. A clinician must confirm the instruction.")
    entries = scheduled_doses.setdefault(medicine.casefold(), {})
    if "course" in entries:
        return (f"{medicine}-এর আলাদা নির্দেশগুলোর ডোজ ও সময়সূচি চিকিৎসককে দিয়ে যাচাই করান।"
                if language == "bn" else
                f"A clinician must reconcile the dose and schedule in the separate instructions for {medicine}.")
    if "meal_minutes" in fields or "meal" in entries:
        if "meal_minutes" in fields and not int(fields["meal_minutes"]):
            return (f"{medicine}-এর খাবারের সঙ্গে ওষুধ নেওয়ার সময়ের ব্যবধান শূন্য লেখা আছে। চিকিৎসককে দিয়ে নির্দেশটি যাচাই করান।"
                    if language == "bn" else
                    f"The meal timing interval for {medicine} is zero. A clinician must confirm the instruction.")
        specification = (fields["form"].lower(), quantity, frequency, int(fields["meal_minutes"]),
                         fields["meal_relation"].lower(), fields["meal"].lower()) if "meal_minutes" in fields else None
        # An unspecified course cannot safely be combined with another regimen for the same medicine.
        if specification is None or (entries and entries.get("meal") != specification):
            return (f"{medicine}-এর একাধিক নির্দেশে মাত্রা ও খাবারের সঙ্গে ওষুধ নেওয়ার সময়সূচি যাচাই করতে হবে।"
                    if language == "bn" else
                    f"A clinician must reconcile the dose and meal schedule in the instructions for {medicine}.")
        entries["meal"] = specification
        return None
    if has_strength or "strength" in entries:
        # A product strength does not specify how many tablets/capsules to administer.
        specification = (match["formulation"].lower(), match["strength_unit"].strip(), quantity,
                         frequency, duration_days) if has_strength else None
        if not has_strength or (entries and entries.get("strength") != specification):
            return (f"{medicine}-এর একাধিক নির্দেশে ওষুধের শক্তি, ধরন, পরিমাণ বা সময়সূচি যাচাই করতে হবে।"
                    if language == "bn" else
                    f"A clinician must reconcile the strength, form, quantity and schedule in the instructions for {medicine}.")
        entries["strength"] = specification
        return None
    form = match["form"].lower().removesuffix("s")
    daily_frequencies = set(_DAILY_FREQUENCIES_BY_INTERVAL.values())
    if frequency in daily_frequencies or isinstance(frequency, Decimal):
        # No supported start-time marker lets this parser prove these daily regimens are sequential.
        if any(isinstance(previous, tuple) and len(previous) == 3 and previous[0] == form
               and (previous[1] in daily_frequencies or isinstance(previous[1], Decimal))
               and previous[1] != frequency for previous in entries):
            return (f"{medicine}-এর নির্দেশে ভিন্ন সময়সূচি আছে, যা একসঙ্গে মিলে যেতে পারে। চিকিৎসককে দিয়ে যাচাই করান।"
                    if language == "bn" else
                    f"The instructions for {medicine} specify different schedules that may overlap. "
                    "A clinician must confirm them.")
    regimen = (form, frequency, duration_days)
    if entries.setdefault(regimen, quantity) != quantity:
        return (f"একই মেয়াদে {medicine}-এর দুটি ভিন্ন ডোজ লেখা আছে এবং সময়সূচি মিলে যেতে পারে। চিকিৎসককে দিয়ে ডোজ যাচাই করান।"
                if language == "bn" else
                f"Two different doses of {medicine} have overlapping schedules for the same duration. "
                "A clinician must confirm the dose.")
    return None


def rewrite_discharge(text: str, language: str) -> dict:
    """Rewrite every supported instruction and keep unrecognized notes for review."""
    if not _valid_text(text):
        return _result("", "invalid", issues=("Enter 1–5000 characters of synthetic discharge instructions.",))
    if language not in ("en", "bn"):
        return _result(text, "invalid", issues=("Choose English or Bengali.",))
    if _unsafe_source(text):
        return _advice_refusal(text, language)
    original_lines = _discharge_instructions(text, language)
    outputs, issues = [], []
    scheduled_doses = {}
    previous_measure = None
    previous_minute = None
    for index, line in enumerate(original_lines, 1):
        output = None
        for pattern, template in _INSTRUCTIONS[language]:
            match = pattern.fullmatch(line)
            if match:
                if "period" in pattern.groupindex and match["period"].isdigit() and not int(match["period"]):
                    break
                if "medicine" in pattern.groupindex:
                    issue = _medication_issue(match, scheduled_doses, language)
                    if issue:
                        issues.append(issue)
                fields = _bengali_fields(match) if language == "bn" else match.groupdict()
                if fields is not None:
                    if language == "en" and "limb" in fields:
                        words = {"swelling": "swell", "numbness": "feel numb"}
                        fields["limb_warning"] = "your " + fields["limb"].lower() + "s " + words[fields["limb_first"].lower()]
                        if fields["limb_second"]:
                            fields["limb_warning"] += " " + fields["limb_conjunction"].lower() + " " + words[fields["limb_second"].lower()]
                        if fields["emergency_destination"].lower() == "casualty room":
                            fields["emergency_destination"] = "emergency room"
                    if language == "en" and "symptom_verb" in fields:
                        fields["symptom_verb"] = "develop" if fields["symptom_verb"].lower() in ("develop", "develops") else "have"
                    output = template.format(**fields)
                    if _NUMBERS.findall(line) != _NUMBERS.findall(output):
                        output = None
                break
        else:
            output = rewrite_narrative(line, language)
            if output is None:
                course = rewrite_medication_course(line, language)
                if course is not None:
                    entries = scheduled_doses.setdefault(course["medicine"], {})
                    if entries and entries != {"course": course["signature"]}:
                        issues.append("একই ওষুধের আলাদা কোর্সগুলো চিকিৎসককে দিয়ে যাচাই করান।" if language == "bn" else
                                      "A clinician must reconcile separate courses for the same medicine.")
                    entries["course"] = course["signature"]
                    output = course["output"]
            if output is None and language == "bn":
                output = _bengali_conditional(line, previous_measure, previous_minute)
        previous_measure = None
        previous_minute = None
        if output:
            outputs.append(output)
            if match is not None and "measured" in match.re.groupindex:
                previous_measure = _measure_kind(match["measured"])
            elif match is not None and "bp_check" in match.re.groupindex:
                previous_measure = "blood_pressure"
            elif match is not None and "start_clock" in match.re.groupindex:
                previous_measure = "drain_total"
            if previous_measure:
                previous_minute = _previous_measurement_minute(match)
        else:
            issues.append(f"{index} নম্বর নির্দেশটির পুরো অর্থ নিশ্চিত করতে চিকিৎসকের পর্যালোচনা দরকার।" if language == "bn"
                          else f"Instruction {index} needs manual review. Its full content could not be safely rewritten.")
    if issues:
        return _result(text, "needs_review", issues=issues, language=language)
    return _result(text, "draft", "\n".join(outputs), language=language)
