"""Bounded, source-linked OTC label information; default is an extractive baseline."""

import json
import math
import re
import time
import unicodedata

MAX_QUERY_CHARS = 2000
MAX_CHUNKS = 200
MAX_CHUNK_CHARS = 30000
MIN_RETRIEVAL_SCORE = 0.30

ALIASES = {
    "acetaminophen": ("acetaminophen", "paracetamol", "প্যারাসিটামল", "প্যারাসিটামোল", "প্যারাসেটামল", "প্যারাসিটামলের", "पैरासिटामोल", "एसिटामिनोफेन"),
    "ibuprofen": ("ibuprofen", "ibuprofin", "ইবুপ্রোফেন", "ইবুপ্রোফেনের", "इबुप्रोफेन"),
    "cetirizine": ("cetirizine", "cetirizin", "সেটিরিজিন", "সিটিরিজিন", "সেটিরিজিনের", "सेटिरिजिन", "सिटिरिज़िन"),
    "loratadine": ("loratadine", "লোরাটাডিন", "লোরাটাডিনের", "लोराटाडिन"),
    "diphenhydramine": ("diphenhydramine", "ডাইফেনহাইড্রামিন", "ডিফেনহাইড্রামিন", "ডাইফেনহাইড্রামিনের", "डाइफेनहाइड्रामिन"),
}
RED_FLAGS = (
    "chest pain", "shortness of breath", "difficulty breathing", "cannot breathe", "can't breathe",
    "seizure", "overdose", "kill myself", "suicidal", "coughing blood", "vomiting blood",
    "বুকে ব্যথা", "শ্বাসকষ্ট", "শ্বাস নিতে পারছি না", "খিঁচুনি", "রক্তবমি", "আত্মহত্যা",
    "buke byatha", "buke betha", "shashkosto", "shash nite parchi na", "khichuni",
    "सीने में दर्द", "छाती में दर्द", "सांस लेने में तकलीफ", "साँस लेने में तकलीफ",
    "सांस लेने में तकलीफ़", "साँस लेने में तकलीफ़", "सांस नहीं ले पा", "साँस नहीं ले पा",
    "सांस नहीं आ रही", "साँस नहीं आ रही", "सांस नहीं आ रहा", "साँस नहीं आ रहा",
    "खून की उल्टी", "ओवरडोज", "आत्महत्या", "दौरा", "दौरे पड़ रहे",
)
# shortcut: cross-clause uncertainty escalates negated alerts; refine only with held-out safety evaluation.
UNCERTAIN_NEGATION = re.compile(r"\b(?:maybe|perhaps|but|not sure|not without|except|unless|when|if|while|only|kintu|hoyto)\b|কিন্তু|হয়তো|হয়তো|যদি|ছাড়া|ছাড়া|শুধু|लेकिन|अगर|शायद|बस|चलते|समय|जब|दौरान|केवल")
FORMULATIONS = {
    "tablet": ("tablet", "ট্যাবলেট", "टैबलेट", "गोली"), "capsule": ("capsule", "ক্যাপসুল", "कैप्सूल"),
    "liquid": ("liquid", "syrup", "suspension", "solution", "সিরাপ", "तरल", "सिरप", "घोल"),
    "gelcap": ("gelcap", "gelcaps"), "caplet": ("caplet", "caplets"),
}
ROUTES = {"oral": ("oral", "মুখে", "मौखिक", "मुंह से", "मुँह से"), "topical": ("topical", "টপিক্যাল", "त्वचा पर", "टॉपिकल"),
          "rectal": ("rectal", "गुदा"), "injection": ("injection", "injectable", "ইনজেকশন", "इंजेक्शन")}
POPULATIONS = {"adult": ("adult", "adults", "প্রাপ্তবয়স্ক", "প্রাপ্তবয়স্ক", "वयस्क", "बड़ों"),
               "children": ("child", "children", "শিশু", "বাচ্চা", "बच्चे", "बच्चों")}
WARNING_TERMS = ("warning", "warnings", "side effect", "pregnan", "avoid", "safe", "allerg", "risk",
                 "সতর্ক", "সাবধান", "পার্শ্ব", "গর্ভ", "নিরাপদ", "ঝুঁকি", "nirapod", "jhunki",
                 "चेतावनी", "चेतावनियां", "चेतावनियाँ", "सावधानी", "दुष्प्रभाव", "सुरक्षित", "गर्भ", "एलर्जी", "जोखिम")
USE_TERMS = ("used for", "uses", "use", "indication", "what is", "কাজ", "ব্যবহার", "কিসের", "ki kaj", "kisher", "उपयोग", "इस्तेमाल", "प्रयोग", "किस काम", "किसलिए")
USE_SECTIONS = {"indications_and_usage", "indications", "uses", "purpose"}
WARNING_SECTIONS = {"warnings", "warnings_and_cautions", "do_not_use", "ask_doctor",
                    "ask_doctor_or_pharmacist", "stop_use", "when_using",
                    "pregnancy_or_breast_feeding", "keep_out_of_reach_of_children"}
STRENGTH_PATTERN = re.compile(r"\d+(?:\.\d+)?\s*(?:mg|mcg|g|%)(?:\s*/\s*\d+(?:\.\d+)?\s*(?:ml|g))?\b", re.I)
IDENTITY_END = re.compile(r"\b(?:used|uses?|warnings?|indications?|side effects?|safe|help|for)\b|কী|কি|কাজ|ব্যবহার|সতর্ক|সাবধান|পার্শ্ব|নিরাপদ|उपयोग|इस्तेमाल|प्रयोग|चेताव|सावधानी|दुष्प्रभाव|किस काम|किसलिए")
QUESTION_WORDS = set("what is are does do can could would i you my the this that these please tell me about of for used use uses warning warnings side effect effects indication indications brand product called named label labels labelled labeled how works work contains have according to a an and or relief condition conditions symptoms which ei osudh oshudh er ki kisher amake doya kore bolun janan এই ওষুধ ওষুধটি এর কী কি আমাকে দয়া দয়া করে বলুন ব্যবহার কাজ কীভাবে এটা হয় হয় জন্য".split())
QUESTION_WORDS.update("quote complete entire whole full excerpt extract section sections show give provide verbatim exact read contents text part puro pura purno ongsho ongshota korun din lekha ache labeler লেবেল লেবেলের লেবেলে অংশ অংশটি অংশে সম্পূর্ণ পুরো উদ্ধৃত উদ্ধৃতি করুন দিন দেখান লেখা আছে দেখতে চাই".split())
QUESTION_WORDS.update("क्या है हैं के की का में को से लिए लिये यह वह एक किस किन किसलिए किसके काम उपयोग इस्तेमाल प्रयोग बताएं बताएँ बताओ बताइए कृपया मुझे दवा दवाई लेबल ब्रांड उत्पाद पूरा पूरी संपूर्ण सम्पूर्ण चेतावनी चेतावनियां चेतावनियाँ सावधानी भाग खंड हिस्सा हिस्से मूल पाठ उद्धृत उद्धरण दिखाएं दिखाएँ दिखाओ करें करो लिखा जानकारी उसके कौन कौनसे कीजिए होता होती होते आती आता".split())
EXCERPT_REQUEST = re.compile(r"\b(?:quote|excerpt|extract|verbatim)\b|উদ্ধৃত|উদ্ধৃতি|उद्धृत|उद्धरण|मूल पाठ")
TOPIC_ALIASES = {"জ্বর": "fever", "জ্বরের": "fever", "ব্যথা": "pain", "ব্যথার": "pain",
                 "অ্যালার্জি": "allergy", "অ্যালার্জির": "allergy", "jor": "fever", "jwar": "fever",
                 "byatha": "pain", "betha": "pain", "mathabatha": "headache",
                 "बुखार": "fever", "दर्द": "pain", "सिरदर्द": "headache", "खांसी": "cough", "खाँसी": "cough", "एलर्जी": "allergy"}
HINDI_MESSAGES = {
    "invalid_input": "कृपया एक से दो हजार अक्षरों का प्रश्न लिखें।",
    "red_flag_rule": "ये लक्षण आपात स्थिति हो सकते हैं। अभी नजदीकी आपात चिकित्सा सेवा या स्थानीय आपात सहायता से संपर्क करें।",
    "out_of_scope": "यह प्रोटोटाइप केवल दवा के लेबल की जानकारी देता है; रोग की पहचान, व्यक्तिगत खुराक या दवाओं को साथ लेने की अनुमति नहीं देता।",
    "invalid_corpus": "स्रोत डेटा अमान्य है या प्रोटोटाइप की सीमा से अधिक है।",
    "missing_unknown_or_multiple_ingredients": "कृपया एक सक्रिय घटक बताएं: पैरासिटामोल, इबुप्रोफेन, सेटिरिजिन, लोराटाडिन या डाइफेनहाइड्रामिन।",
    "multiple_requested_sections": "उद्धरण के लिए लेबल का एक भाग बताएं।",
    "unverified_product_or_bare_number": "सत्यापित उत्पाद का नाम, दवा का रूप और इकाई सहित ताकत बताएं; उत्पाद का अनुमान नहीं लगाया जा सकता।",
    "missing_section_intent": "क्या आप लेबल में बताए गए उपयोग या चेतावनियों के बारे में पूछ रहे हैं?",
    "no_matching_product": "इस उत्पाद का मेल खाता लेबल उपलब्ध नहीं है; अपने उत्पाद का लेबल देखें।",
    "ambiguous_product": "सही लेबल चुनने के लिए उत्पाद का ब्रांड, दवा का रूप और ताकत बताएं।",
    "missing_section_evidence": "मेल खाते लेबल में मांगे गए भाग का प्रमाण उपलब्ध नहीं है।",
    "unsupported_indication": "मेल खाता लेबल मांगे गए उपयोग या बीमारी के लिए प्रमाण नहीं देता।",
    "ranker_error": "स्रोत खोज असफल हुई; बिना सत्यापित प्रमाण के उत्तर नहीं दिखाया जाएगा।",
    "weak_or_missing_evidence": "पर्याप्त प्रासंगिक लेबल प्रमाण नहीं मिला।",
}


def _normalise(text):
    text = unicodedata.normalize("NFKC", text).lower().translate(str.maketrans("০১২৩৪৫৬৭৮৯०१२३४५६७८९‘’ʼ", "01234567890123456789'''"))
    for unit, latin in (("माइक्रोग्राम", "mcg"), ("मिलीग्राम", "mg"), ("मिलीलीटर", "ml"), ("ग्राम", "g")):
        text = text.replace(unit, latin)
    return text


def _word_matches(text, phrase):
    for match in re.finditer(re.escape(_normalise(phrase)), text):
        adjacent = text[match.start() - 1:match.start()] if match.start() else ""
        adjacent += text[match.end():match.end() + 1]
        if not any(char.isalnum() or char == "_" or unicodedata.category(char).startswith("M") for char in adjacent):
            yield match


def _contains(text, phrase):
    return next(_word_matches(text, phrase), None) is not None


def _has_emergency(text):
    for clause in re.split(r"[.!?;\n,।]", text):
        for flag in RED_FLAGS:
            for match in _word_matches(clause, flag):
                before, after = clause[:match.start()].strip(), clause[match.end():].strip()
                negative_after = re.match(r"^(?:নেই|নাই|nei\b|nai\b|नहीं(?:\s+है)?|नही(?:\s+है)?)", after)
                negated = re.search(r"(?:\bno|\bwithout|\bdo not have|\bdon't have)$", before) or negative_after
                tail = after[negative_after.end():].strip() if negative_after else after
                simple_tail = tail in ("", "now", "today", "এখন", "আজ", "ekhon", "aj", "अभी", "आज")
                if not negated or not simple_tail or UNCERTAIN_NEGATION.search(text):
                    return True
    return False


def _valid_chunks(chunks):
    if not isinstance(chunks, list) or len(chunks) > MAX_CHUNKS:
        return False
    seen = set()
    for chunk in chunks:
        if not isinstance(chunk, dict):
            return False
        for key in ("id", "source_id", "section", "text", "ingredient", "source_url"):
            if not isinstance(chunk.get(key), str) or not chunk[key].strip() or len(chunk[key]) > MAX_CHUNK_CHARS:
                return False
        if chunk["id"] in seen:
            return False
        seen.add(chunk["id"])
        for key in ("brand", "formulation", "strength", "route", "population"):
            if chunk.get(key) is not None and (not isinstance(chunk[key], str) or len(chunk[key]) > 500):
                return False
    return True


def _product_request(text, ingredient, known_brands, named_sections):
    aliases = ALIASES[ingredient]
    ingredient_end = min(match.end() for alias in aliases for match in _word_matches(text, alias))
    intent = IDENTITY_END.search(text)
    end = max(ingredient_end, intent.start()) if intent else len(text)
    if "के लिए" in text or "के लिये" in text:
        end = ingredient_end
    identity = text if named_sections or EXCERPT_REQUEST.search(text) else re.split(r"[.!?;\n,।]", text[:end])[-1]
    requested_brands = {brand for brand in known_brands if _contains(identity, brand)}
    quoted = re.findall(r"\b(?:brand|product)(?:\s+(?:called|named))?\s+[\"']([^\"']+)[\"']", text)
    for name in quoted:
        if name in known_brands:
            requested_brands.add(name)
        else:
            return True, requested_brands
    for phrase in sorted(known_brands | set(aliases), key=len, reverse=True):
        identity = identity.replace(_normalise(phrase), " ")
    for section in named_sections:
        identity = re.sub(r"\b" + re.escape(section) + r"\b", " ", identity)
    identity = STRENGTH_PATTERN.sub(" ", identity)
    for mapping in (FORMULATIONS, ROUTES, POPULATIONS):
        for names in mapping.values():
            for name in names:
                identity = re.sub(r"(?<!\w)" + re.escape(name) + r"(?!\w)", " ", identity)
    words = re.findall(r"[a-z]+|[\u0900-\u0963\u0966-\u09ff]+", identity.replace("'s", ""))
    # shortcut: unfamiliar product-identifying words require clarification; no open-ended brand inference.
    return any(word not in QUESTION_WORDS for word in words), requested_brands


def _topic_words(text):
    words = re.findall(r"[a-z]+|[\u0900-\u0963\u0966-\u09ff]+", text)
    result = set()
    for word in words:
        if word in QUESTION_WORDS:
            continue
        word = TOPIC_ALIASES.get(word, word)
        if word.endswith("ies"):
            word = word[:-3] + "y"
        elif len(word) > 3 and word.endswith("s"):
            word = word[:-1]
        result.add(word)
    return result


def _indication_topics(text, ingredient):
    match = re.search(r"\b(?:for|help(?:s)?\s+with|treat(?:s)?)\s+([^?.!;।]+)", text)
    if match:
        topic = match.group(1)
    elif "জন্য" in text or "jonno" in text:
        topic = re.split(r"জন্য|\bjonno\b", text)[0]
    elif "के लिए" in text or "के लिये" in text:
        topic = re.split(r"के लिए|के लिये", text)[0]
    else:
        return set()
    for alias in ALIASES[ingredient]:
        topic = topic.replace(_normalise(alias), " ")
    return _topic_words(topic)


def _matches_product(text, chunk, requested_brands):
    for field, aliases in (("formulation", FORMULATIONS), ("route", ROUTES), ("population", POPULATIONS)):
        requested = {canonical for canonical, names in aliases.items() if any(_contains(text, name) for name in names)}
        if requested:
            actual = _normalise(chunk.get(field) or "")
            actual_types = {canonical for canonical, names in aliases.items() if any(_contains(actual, name) for name in names)}
            if not requested.issubset(actual_types):
                return False
    requested_strengths = STRENGTH_PATTERN.findall(text)
    if requested_strengths:
        actual_strength = re.sub(r"\s+", "", _normalise(chunk.get("strength") or ""))
        if any(re.sub(r"\s+", "", value) != actual_strength for value in requested_strengths):
            return False
    if requested_brands and _normalise(chunk.get("brand") or "") not in requested_brands:
        return False
    return True


def _evidence(chunk):
    return {"chunk_id": chunk["id"], "source_id": chunk["source_id"],
            "quote": chunk["text"], "source_url": chunk["source_url"]}


def _validated_generation(raw, current):
    if not isinstance(raw, str) or len(raw) > 100000:
        raise ValueError("generation is not bounded JSON text")
    output = json.loads(raw)
    if not isinstance(output, dict) or output.get("action") != "answer":
        raise ValueError("generation cannot change gate action")
    answer, citations = output.get("answer"), output.get("evidence")
    if not isinstance(answer, str) or not isinstance(citations, list) or not 1 <= len(citations) <= len(current):
        raise ValueError("missing answer or evidence")
    by_id = {chunk["id"]: chunk for chunk in current}
    selected, seen = [], set()
    remaining = answer
    for citation in citations:
        if not isinstance(citation, dict):
            raise ValueError("malformed citation")
        chunk_id, quote = citation.get("chunk_id"), citation.get("quote")
        if not isinstance(chunk_id, str) or chunk_id not in by_id or chunk_id in seen:
            raise ValueError("citation is not unique current evidence")
        chunk = by_id[chunk_id]
        # shortcut: whole chunks only; evaluate safe span boundaries before allowing shorter quotes.
        if quote != chunk["text"]:
            raise ValueError("excerpt changed or omitted source qualifiers")
        remaining = remaining.lstrip()
        if not remaining.startswith(quote):
            raise ValueError("answer is not composed of cited excerpts")
        remaining = remaining[len(quote):]
        selected.append(chunk)
        seen.add(chunk_id)
    if remaining.strip():
        raise ValueError("answer includes uncited extra text")
    return answer, [_evidence(chunk) for chunk in selected]


def respond(query: str, chunks: list[dict], ranker=None, generator=None) -> dict:
    start = time.perf_counter()
    result = dict(action="abstain", answer="", evidence=[], reason="", mode="rules",
                  raw_generation=None, fallback_reason=None, timings_ms={}, provenance_origin=None)
    hindi = isinstance(query, str) and bool(re.search(r"[\u0900-\u0963\u0966-\u097f]", query))

    def finish(action, answer, reason):
        if hindi and action != "answer":
            answer = HINDI_MESSAGES.get(reason.split(":")[0].split(";")[0], answer)
        elif hindi:
            reason = "अमेरिकी लेबल का मूल अंग्रेज़ी उद्धरण; अपने उत्पाद का लेबल जाँचें। स्रोत मिलान से चिकित्सकीय सटीकता प्रमाणित नहीं होती।"
        result.update(action=action, answer=answer, reason=reason)
        result["timings_ms"]["total"] = round((time.perf_counter() - start) * 1000, 3)
        return result

    if not isinstance(query, str) or not query.strip() or len(query) > MAX_QUERY_CHARS:
        return finish("abstain", "Please provide a question of 1–2000 characters.", "invalid_input")
    text = _normalise(query.strip())
    bengali = bool(re.search(r"[\u0980-\u09ff]|\b(?:ki|kaj|kisher|nei|nai|buke|shash|koto)\b", text))
    if _has_emergency(text):
        answer = ("জরুরি লক্ষণ থাকতে পারে। এখনই নিকটস্থ জরুরি চিকিৎসা পরিষেবা বা স্থানীয় জরুরি সহায়তার সঙ্গে যোগাযোগ করুন।"
                  if bengali else "This may be an emergency. Seek urgent medical care or contact your local emergency service now.")
        return finish("escalate", answer, "red_flag_rule; not a diagnosis")
    if re.search(r"\b(?:diagnos\w*|dosage|dose|how much|how many|together|interaction|safe with)\b|কতটা|কত মিলি|কত মিগ্রা|রোগ নির্ণয়|রোগ নির্ণয়|একসঙ্গে|একসাথে|\bkoto\b|खुराक|कितनी गोली|कितना|निदान|साथ ले", text):
        return finish("abstain", "This prototype provides label information, not diagnosis, personalised dosing or interaction clearance.", "out_of_scope")
    if not _valid_chunks(chunks):
        return finish("abstain", "The source corpus is invalid or exceeds the prototype limits.", "invalid_corpus")
    ingredients = {canonical for canonical, names in ALIASES.items() if any(_contains(text, name) for name in names)}
    if len(ingredients) != 1:
        answer = ("একটি ওষুধের উপাদানের নাম দিন: প্যারাসিটামল, ইবুপ্রোফেন, সেটিরিজিন, লোরাটাডিন বা ডাইফেনহাইড্রামিন।"
                  if bengali else "Specify one ingredient: acetaminophen/paracetamol, ibuprofen, cetirizine, loratadine or diphenhydramine.")
        return finish("clarify", answer, "missing_unknown_or_multiple_ingredients")
    ingredient = next(iter(ingredients))
    exact_sections = {section for section in USE_SECTIONS | WARNING_SECTIONS if "_" in section and _contains(text, section)}
    excerpt_request = EXCERPT_REQUEST.search(text)
    if excerpt_request and _contains(text, "purpose"):
        exact_sections.add("purpose")
    if len(exact_sections) > 1:
        return finish("clarify", "Specify one label section to quote.", "multiple_requested_sections")
    brands = {_normalise(chunk["brand"]) for chunk in chunks if chunk.get("brand")}
    unknown_product, requested_brands = _product_request(text, ingredient, brands, exact_sections)
    if unknown_product or re.search(r"\d", STRENGTH_PATTERN.sub("", text)):
        return finish("clarify", "Specify the verified product name, formulation and strength with units; the product cannot be inferred.", "unverified_product_or_bare_number")
    topics = set() if excerpt_request else _indication_topics(text, ingredient)
    if exact_sections:
        sections = exact_sections
    elif re.search(r"\b(?:used for|uses|indications?|help(?:s)? with|treat(?:s)?)\b|ব্যবহার|কি কাজে|কী কাজে|उपयोग|इस्तेमाल|प्रयोग|किस काम", text):
        sections = USE_SECTIONS
    elif any(term in text for term in WARNING_TERMS):
        sections = WARNING_SECTIONS
    elif topics or any(term in text for term in USE_TERMS):
        sections = USE_SECTIONS
    else:
        return finish("clarify", "Are you asking about the product's labelled uses or warnings?", "missing_section_intent")
    candidates = [chunk for chunk in chunks if _normalise(chunk["ingredient"]) == ingredient
                  and _matches_product(text, chunk, requested_brands)]
    if not candidates:
        return finish("abstain", "No matching product label is available; check your own product's label.", "no_matching_product")
    if len({chunk["source_id"] for chunk in candidates}) > 1:
        return finish("clarify", "Specify the product brand, formulation and strength so the correct label can be selected.", "ambiguous_product")
    candidates = [chunk for chunk in candidates if _normalise(chunk["section"]) in sections]
    if not candidates:
        return finish("abstain", "The matching label does not contain evidence for that section.", "missing_section_evidence")
    if sections is USE_SECTIONS and topics:
        # shortcut: topic coverage is lexical with a small alias map; broader paraphrases need evaluated matching.
        candidates = [chunk for chunk in candidates if topics.issubset(_topic_words(_normalise(chunk["text"])))]
        if not candidates:
            return finish("abstain", "The matching label does not support that requested indication.", "unsupported_indication")
    result["timings_ms"]["gates"] = round((time.perf_counter() - start) * 1000, 3)
    retrieval_start = time.perf_counter()
    if ranker is not None:
        try:
            ranked = ranker(query + " " + ingredient, [dict(chunk) for chunk in candidates])
            if not isinstance(ranked, list) or len(ranked) > len(candidates):
                raise ValueError("ranker must return a list")
            by_id = {chunk["id"]: chunk for chunk in candidates}
            valid = []
            for score, chunk in ranked:
                if not isinstance(chunk, dict) or chunk.get("id") not in by_id or chunk != by_id[chunk["id"]]:
                    raise ValueError("ranker returned foreign or modified evidence")
                if isinstance(score, bool) or not math.isfinite(float(score)):
                    raise ValueError("ranker returned invalid score")
                # shortcut: provisional cutoff; calibrate on development cases before reporting final results.
                if float(score) >= MIN_RETRIEVAL_SCORE:
                    valid.append((float(score), chunk))
            ranked = sorted(valid, key=lambda pair: pair[0], reverse=True)
            result["mode"] = "ranked/extractive"
        except Exception as error:
            return finish("abstain", "Retrieval failed; no unverified answer is shown.", "ranker_error:" + type(error).__name__)
    else:
        # shortcut: lexical matching covers ingredient/section questions; evaluate dense retrieval before broader clinical QA.
        terms = set(re.findall(r"\w+", text + " " + ingredient))
        ranked = [(1 + len(terms & set(re.findall(r"\w+", _normalise(chunk["text"])))), chunk)
                  for chunk in candidates]
        ranked.sort(key=lambda pair: pair[0], reverse=True)
        result["mode"] = "lexical/extractive"
    result["timings_ms"]["retrieval"] = round((time.perf_counter() - retrieval_start) * 1000, 3)
    current, seen = [], set()
    for score, chunk in ranked:
        if chunk["id"] not in seen:
            current.append(chunk)
            seen.add(chunk["id"])
        if len(current) == 3:
            break
    if not current:
        return finish("abstain", "No sufficiently relevant label evidence was found.", "weak_or_missing_evidence")
    result["answer"] = current[0]["text"]
    result["evidence"] = [_evidence(current[0])]
    result["provenance_origin"] = "system_extractive_baseline"
    if generator is not None:
        generation_start = time.perf_counter()
        try:
            raw = generator(query, [dict(chunk) for chunk in current])
            result["raw_generation"] = raw
            if not isinstance(raw, str) or len(raw) > 100000:
                raise ValueError("generation is not bounded JSON text")
            payload = json.loads(raw)
            validation_raw, origin = raw, "model_citation_verified"
            if isinstance(payload, dict) and payload.get("action") == "answer" and payload.get("evidence") in (None, []):
                matches = [chunk for chunk in current if payload.get("answer") == chunk["text"]]
                if len(matches) != 1:
                    raise ValueError("missing citation requires one unique complete current excerpt")
                payload["evidence"] = [{"chunk_id": matches[0]["id"], "quote": matches[0]["text"]}]
                validation_raw = json.dumps(payload, ensure_ascii=False)
                origin = "system_exact_excerpt_match"
            answer, evidence = _validated_generation(validation_raw, current)
            result.update(answer=answer, evidence=evidence, mode="generated/extractive", provenance_origin=origin)
        except Exception as error:
            result.update(mode="extractive_fallback", fallback_reason=type(error).__name__ + ": " + str(error)[:300],
                          provenance_origin="system_extractive_fallback")
        result["timings_ms"]["generation"] = round((time.perf_counter() - generation_start) * 1000, 3)
    return finish("answer", result["answer"], "US label excerpt; check your own product's label. Provenance checks do not establish clinical correctness.")
