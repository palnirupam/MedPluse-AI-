"""Bounded source-preserving medication wording; no dose calculation."""

import re
from decimal import Decimal

NON_MEDICINE_WORDS = frozenset((
    "a an the your his her their our my this that these those one two three four half another each whole "
    "no not if unless when whenever without never neither only except until after before then and or nor "
    "take swallow use stop give avoid continue hold withhold reduce increase decrease restart resume "
    "change skip omit discontinue delay wait do cannot must may can should once twice daily every"
).split())

_NUMBER = r"[0-9]+(?:\.[0-9]+)?"
_FREQUENCY = (rf"(?:once|twice|three times|four times) daily|daily|(?:[0-9]+ times) (?:a day|daily)"
              rf"|every {_NUMBER} hours?|q\.[0-9]+h\.?|q\.d\.?|b\.i\.d\.?|t\.i\.d\.?|q\.i\.d\.?")
_SYMPTOMS = {"pain": "ব্যথা", "cough": "কাশি", "wheeze": "শ্বাসে সাঁ সাঁ শব্দ", "nausea": "বমি বমি ভাব"}
_SYMPTOM = "(?:" + "|".join(_SYMPTOMS) + ")"
_PRN = rf"(?:as needed|p\.r\.n\.?)(?: (?:for )?{_SYMPTOM}(?: (?:or|and) {_SYMPTOM})?)?"
_STAGE = re.compile(
    rf"(?:(?P<dose>{_NUMBER}) (?P<form>mg|mcg|g|mL|tablets?|capsules?|puffs?) ?)?"
    r"(?:(?P<route>p\.?o\.?|by mouth|orally) )?"
    rf"(?:(?P<frequency>{_FREQUENCY})|on day (?P<day>[0-9]+))?"
    r"(?: for (?P<duration>[0-9]+) (?P<more>more )?(?P<period>days?|weeks?))?"
    rf"(?: ?(?P<prn>{_PRN}))?", re.I)
_DAILY = {
    "daily": ("daily", "প্রতিদিন"), "q.d": ("daily", "প্রতিদিন"),
    "once daily": ("once daily", "দিনে একবার"),
    "twice daily": ("twice daily", "দিনে দুবার"), "b.i.d": ("twice daily", "দিনে দুবার"),
    "three times daily": ("three times daily", "দিনে তিনবার"), "t.i.d": ("three times daily", "দিনে তিনবার"),
    "four times daily": ("four times daily", "দিনে চারবার"), "q.i.d": ("four times daily", "দিনে চারবার"),
}


def _frequency(value, language):
    key = value.lower().rstrip(".")
    if key in _DAILY:
        return _DAILY[key][language == "bn"]
    interval = re.fullmatch(rf"(?:every ({_NUMBER}) hours?|q\.([0-9]+)h)", key)
    if interval:
        count = interval[1] or interval[2]
        if not Decimal(count):
            return None
        return f"{count} ঘণ্টা অন্তর" if language == "bn" else f"every {count} hours"
    times = re.fullmatch(r"([0-9]+) times (?:a day|daily)", key)
    if times and int(times[1]):
        return f"দিনে {times[1]} বার" if language == "bn" else value
    return None


def _as_needed(value, language):
    if language == "en":
        return re.sub(r"^p\.r\.n\.?", "as needed for" if not re.search(r"\bfor\b", value) and
                      re.search(rf" {_SYMPTOM}", value) else "as needed", value, flags=re.I)
    condition = re.sub(r"^(?:as needed|p\.r\.n\.?)(?: for)? ?", "", value, flags=re.I)
    if not condition:
        return "প্রয়োজনে"
    parts = re.split(r" (or|and) ", condition.lower())
    return "".join({"or": " বা ", "and": " ও "}.get(p, _SYMPTOMS.get(p, p)) for p in parts) + " হলে প্রয়োজনে"


def rewrite_medication_course(line, language):
    """Render only complete typed schedules; unknown words invalidate the whole course."""
    if language not in ("en", "bn") or not isinstance(line, str):
        return None
    source = line.strip().removesuffix(".")
    medicine = re.fullmatch(r"(?:(?:Take|Use) )?(?P<name>[A-Za-z][A-Za-z-]{1,40}) (?P<body>.+)", source, re.I)
    if not medicine or medicine["name"].lower() in NON_MEDICINE_WORDS:
        return None
    # shortcut: only explicit then transitions are sequential; comma-only schedules require review.
    steps = re.split(r",?\s+(?:and )?then\s+", medicine["body"], flags=re.I)
    outputs, signature = [], []
    previous_form = None
    for index, step in enumerate(steps):
        match = _STAGE.fullmatch(step)
        if not match or (index == 0 and match["dose"] is None):
            return None
        fields = match.groupdict()
        if not (fields["frequency"] or fields["day"] or fields["prn"]):
            return None
        if any(fields[key] is not None and not Decimal(fields[key]) for key in ("dose", "duration", "day")):
            return None
        if fields["more"] and index == 0:
            return None
        if fields["day"] and fields["duration"]:
            return None
        if fields["day"] and index:
            return None
        form = (fields["form"] or previous_form).lower().removesuffix("s")
        if (form == "puff" and fields["route"]) or (previous_form and form != previous_form):
            return None
        previous_form = form
        if index < len(steps) - 1 and not (fields["duration"] or fields["day"]):
            return None
        if fields["frequency"]:
            frequency = _frequency(fields["frequency"], language)
            if frequency is None:
                return None
        else:
            frequency = ""
        words = [medicine["name"]] if index == 0 else ["Then" if language == "en" else "তারপর"]
        if fields["dose"]:
            form = fields["form"]
            if language == "bn":
                form = {"tablet": "ট্যাবলেট", "capsule": "ক্যাপসুল", "puff": "পাফ"}.get(form.lower().removesuffix("s"), form)
            words.extend((fields["dose"], form))
        else:
            words.append("use the same dose" if language == "en" else "একই ডোজ")
        if fields["route"]:
            words.append("by mouth" if language == "en" else "মুখে")
        if frequency:
            words.append(frequency)
        if fields["day"]:
            words.append(f"on day {fields['day']}" if language == "en" else f"{fields['day']} নম্বর দিনে")
        if fields["duration"]:
            if language == "en":
                words.append(f"for {fields['duration']} {fields['more'] or ''}{fields['period']}")
            else:
                period = "দিন" if fields["period"].lower().startswith("day") else "সপ্তাহ"
                words.append(f"{'আরও ' if fields['more'] else ''}{fields['duration']} {period} ধরে")
        if fields["prn"]:
            words.append(_as_needed(fields["prn"], language))
        if language == "bn":
            # Place the inherited-dose reference after its condition for natural Bengali.
            if fields["dose"] is None:
                words.remove("একই ডোজ")
                words.append("একই ডোজ")
            words.append("নিন")
        outputs.append(" ".join(words) + ("." if language == "en" else "।"))
        signature.append(tuple((key, value.lower() if value else None) for key, value in fields.items()))
    output = " ".join(outputs)
    if re.findall(_NUMBER, source) != re.findall(_NUMBER, output):
        return None
    return {"medicine": medicine["name"].casefold(), "output": output, "signature": tuple(signature)}
