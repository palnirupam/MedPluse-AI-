"""Bounded non-medication narrative instructions for the clinical source guard."""

import re

_NUMBER = r"[1-9][0-9]*(?:\.[0-9]+)?"
_DURATION = r"(?P<duration>[1-9][0-9]*) (?P<unit>hours?|days?|weeks?)"
_SUBJECT = r"(?:(?:he|she|the patient) (?:will|should|must|is to) )?"
_DRIVING = re.compile(
    r"No driving for (?P<start>[1-9][0-9]*) to (?P<end>[1-9][0-9]*) (?P<unit>days?|weeks?)\. "
    r"(?:he|she|the patient|you) must be able to stop in an emergency and be off "
    r"(?P<medicine>narcotic pain medicine|narcotic meds|narcotics)(?: before driving)?"
    r"(?P<activity>, no strenuous activity, but (?:he|she|the patient) needs to maintain mobility)?", re.I)
_MOBILITY_ENGLISH = "Do not do strenuous activity, but keep moving around."
_MOBILITY_BENGALI = "কঠিন পরিশ্রমের কাজ করবেন না, তবে চলাফেরা চালিয়ে যান।"
_FORMATS = (
    (rf"{_SUBJECT}maintain (?P<diet>bariatric clear liquids|clear liquids) at home, "
     rf"goal (?P<quantity>{_NUMBER}) (?P<fluid_unit>ounces?) per day",
     "At home, continue {diet}. Aim for {quantity} {fluid_unit} each day.",
     "বাড়িতে {diet} চালিয়ে যান। প্রতিদিন {quantity} {fluid_unit} নেওয়ার লক্ষ্য রাখুন।"),
    (rf"{_SUBJECT}maintain activity at home, but no heavy lifting or straining",
     "Stay active at home, but do not lift heavy things or strain.",
     "বাড়িতে চলাফেরা করুন, তবে ভারী জিনিস তুলবেন না বা জোর খাটাবেন না।"),
    (rf"{_SUBJECT}not engage in any strenuous activity, but maintain mobility",
     _MOBILITY_ENGLISH, _MOBILITY_BENGALI),
    (r"(?:(?:you|he|she|the patient) )?(?:can|may) shower starting (?P<start>today|tomorrow)",
     "You may shower starting {start}.", "{start} থেকে গোসল করতে পারেন।"),
    (r"(?P<review_kind>drain site care and wound care|wound care) reviewed",
     "{review_kind} has been reviewed.", "{review_kind} নিয়ে আলোচনা করা হয়েছে।"),
    (rf"(?P<liquid>clear liquid|liquid) diet (?:x|for ){_DURATION}, "
     r"then advance to pureed and soft as tolerated",
     "Have a {liquid} diet for {duration} {unit}. Then move to pureed and soft foods as much as you can tolerate.",
     "{duration} {unit} {liquid} খাবার খান। তারপর যতটা সহ্য হয় ততটা পিউরি করা ও নরম খাবার শুরু করুন।"),
    (rf"Clear liquid diet (?:x|for ){_DURATION} and (?P<diet_subject>he|she) can return to "
     r"(?:his|her) (?P<diet_plan>Medifast|(?-i:[A-Z][A-Za-z]{1,39}) diet), (?P=diet_subject) may shower",
     "Have a clear liquid diet for {duration} {unit}. Then you may return to your {diet_plan}. "
     "You may shower.",
     "{duration} {unit} স্বচ্ছ তরল খাবার খান। তারপর আপনার {diet_plan} খাদ্যতালিকায় ফিরতে পারেন। "
     "গোসল করতে পারেন।"),
    (r"(?:No heavy lifting, greater than |(?:(?:he|she|the patient) (?:is not to|must not)|not) "
     r"(?:engage in any )?heavy lifting greater than )"
     rf"(?P<weight>{_NUMBER}) (?P<weight_unit>pounds?|kg) (?:x|for ){_DURATION}",
     "Do not lift heavy things weighing more than {weight} {weight_unit} for {duration} {unit}.",
     "{weight} {weight_unit}-এর বেশি ওজনের ভারী জিনিস {duration} {unit} তুলবেন না।"),
    (r"Keep (?:the|your|his|her) (?P<wound>wounds?|incisions?) (?P<care>clean and dry|dry and clean|clean|dry)",
     "Keep your {wound} {care}.", "আপনার {wound} {care} রাখুন।"),
    (rf"(?:To )?follow[- ]?up in my office in {_DURATION} for postoperative evaluation",
     "See your clinician in their office in {duration} {unit} for a check after surgery.",
     "অস্ত্রোপচারের পর পরীক্ষা করাতে {duration} {unit} পরে চিকিৎসকের চেম্বারে যান।"),
    (r"(?:he|she|the patient) can resume (?:his|her|your|the) medications per med rec sheets",
     "You may restart your medicines as listed on the medication reconciliation sheets.",
     "ওষুধের সমন্বয় তালিকার পাতাগুলোতে যেভাবে লেখা আছে সেভাবে আপনার ওষুধ আবার শুরু করতে পারেন।"),
    (r"resume (?:his|her|your|the) medications per med rec sheets",
     "Restart your medicines as listed on the medication reconciliation sheets.",
     "ওষুধের সমন্বয় তালিকার পাতাগুলোতে যেভাবে লেখা আছে সেভাবে আপনার ওষুধ আবার শুরু করুন।"),
)
_FORMATS = [(re.compile(pattern, re.I), english, bengali) for pattern, english, bengali in _FORMATS]
_BENGALI = {
    "bariatric clear liquids": "ব্যারিয়াট্রিক স্বচ্ছ তরল খাবার", "clear liquids": "স্বচ্ছ তরল খাবার",
    "clear liquid": "স্বচ্ছ তরল", "liquid": "তরল", "today": "আজ", "tomorrow": "আগামীকাল",
    "hour": "ঘণ্টা", "hours": "ঘণ্টা", "day": "দিন", "days": "দিন", "week": "সপ্তাহ", "weeks": "সপ্তাহ",
    "drain site care and wound care": "ড্রেন বসানোর জায়গা ও ক্ষতের যত্ন", "wound care": "ক্ষতের যত্ন",
    "wound": "ক্ষত", "wounds": "ক্ষতগুলো", "incision": "কাটা জায়গা", "incisions": "কাটা জায়গাগুলো",
    "clean and dry": "পরিষ্কার ও শুকনো", "dry and clean": "শুকনো ও পরিষ্কার", "clean": "পরিষ্কার", "dry": "শুকনো",
}
_ENGLISH = {"drain site care and wound care": "Care of the drain site and wound", "wound care": "Wound care"}
_NUMBERS = re.compile(r"\d+(?:[.,]\d+)?")


def _rewrite_driving(match: re.Match, language: str) -> str | None:
    """Keep the duration and both explicit driving conditions in one supported unit."""
    fields = match.groupdict()
    if int(fields["start"]) > int(fields["end"]):
        return None
    if language == "en":
        output = (f"Do not drive for {fields['start']} to {fields['end']} {fields['unit'].lower()}. "
                  "Before driving, you must be able to stop in an emergency and not be taking "
                  f"{fields['medicine'].lower()}.")
        activity = _MOBILITY_ENGLISH
    else:
        medicine = ("নারকোটিক ব্যথার ওষুধ" if fields["medicine"].lower() == "narcotic pain medicine"
                    else "নারকোটিক ওষুধ")
        output = (f"{fields['start']} থেকে {fields['end']} {_BENGALI[fields['unit'].lower()]} গাড়ি চালাবেন না। "
                  f"গাড়ি চালানোর আগে জরুরি অবস্থায় থামাতে পারতে হবে এবং {medicine} নিচ্ছেন না এমন অবস্থায় থাকতে হবে।")
        activity = _MOBILITY_BENGALI
    return output + ("\n" + activity if fields["activity"] else "")


def rewrite_narrative(line: str, language: str) -> str | None:
    """Return every supported clause, or withhold the entire unsupported narrative."""
    if language not in ("en", "bn") or not line.strip():
        return None
    # A condition can scope over later clauses; never detach them to obtain a partial match.
    if re.search(r"\b(?:if|unless|when|except|until)\b", line, re.I):
        return None
    driving = _DRIVING.fullmatch(line.strip().removesuffix("."))
    if driving:
        output = _rewrite_driving(driving, language)
        return output if output is not None and _NUMBERS.findall(line) == _NUMBERS.findall(output) else None
    parts = re.split(r", (?=(?:maintain activity at home|(?:drain site care and )?wound care reviewed)\b)",
                     line.strip().removesuffix("."), flags=re.I)
    outputs = []
    for part in parts:
        for pattern, english, bengali in _FORMATS:
            match = pattern.fullmatch(part)
            if match:
                fields = match.groupdict()
                replacements = _BENGALI if language == "bn" else _ENGLISH
                if "diet_plan" in fields:
                    # Unknown names need an explicit source label; never infer a product is a diet.
                    diet = re.sub(r" diet$", "", fields["diet_plan"], flags=re.I)
                    fields["diet_plan"] = diet if language == "bn" else diet + " diet"
                fields = {key: value if key == "diet_plan" else replacements.get(value.lower(), value.lower())
                          for key, value in fields.items()}
                outputs.append((bengali if language == "bn" else english).format(**fields))
                break
        else:
            return None
    output = "\n".join(outputs)
    if _NUMBERS.findall(line) == _NUMBERS.findall(output):
        return output
    return None
