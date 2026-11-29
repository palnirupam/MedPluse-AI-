import json
import unittest

from medpulse import _validated_generation, respond


def chunk(chunk_id, ingredient="acetaminophen", section="indications_and_usage",
          text="Uses: temporarily relieves minor aches and pains.",
          source_id="test-label-tablet", formulation="tablet", strength="325 mg",
          brand="Test Tablet", route="oral", population="adult"):
    # Deliberately synthetic fixtures; never used as the source corpus or final test set.
    return dict(id=chunk_id, source_id=source_id, section=section, text=text,
                ingredient=ingredient, brand=brand, formulation=formulation,
                strength=strength, route=route, population=population,
                source_url="https://example.invalid/" + source_id)


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.uses = chunk("tablet-uses")
        self.warning = chunk("tablet-warning", section="warnings",
                             text="Do not use with any other drug containing acetaminophen.")
        self.chunks = [self.uses, self.warning]

    def test_english_bengali_and_banglish_aliases(self):
        for query in ("What is paracetamol used for?", "প্যারাসিটামল কী কাজে ব্যবহার হয়?",
                      "paracetamol ki kaj?"):
            with self.subTest(query=query):
                result = respond(query, self.chunks)
                self.assertEqual(result["action"], "answer")
                self.assertEqual(result["evidence"][0]["chunk_id"], "tablet-uses")
                self.assertIn("lexical", result["mode"])

    def test_other_supported_ingredients(self):
        aliases = [("ibuprofen", "ইবুপ্রোফেন"), ("cetirizine", "সেটিরিজিন"),
                   ("loratadine", "লোরাটাডিন"), ("diphenhydramine", "ডাইফেনহাইড্রামিন")]
        for ingredient, alias in aliases:
            with self.subTest(ingredient=ingredient):
                evidence = chunk(ingredient, ingredient=ingredient,
                                 text="Uses: synthetic fixture for " + ingredient + ".")
                self.assertEqual(respond(alias + " কী কাজে ব্যবহার হয়?", [evidence])["action"], "answer")

    def test_hindi_ingredient_aliases_keep_label_quotes_in_english(self):
        aliases = [("acetaminophen", "पैरासिटामोल"), ("acetaminophen", "एसिटामिनोफेन"),
                   ("ibuprofen", "इबुप्रोफेन"), ("cetirizine", "सेटिरिजिन"),
                   ("loratadine", "लोराटाडिन"), ("diphenhydramine", "डाइफेनहाइड्रामिन")]
        for ingredient, alias in aliases:
            with self.subTest(alias=alias):
                evidence = chunk("hindi-" + ingredient, ingredient=ingredient,
                                 text="Uses: synthetic complete English label excerpt.")
                result = respond(alias + " का उपयोग क्या है?", [evidence])
                self.assertEqual(result["action"], "answer")
                self.assertEqual(result["answer"], evidence["text"])
                self.assertRegex(result["reason"], r"[\u0900-\u097f]")

    def test_hindi_warnings_exact_section_and_product_metadata(self):
        result = respond("पैरासिटामोल की चेतावनियां क्या हैं?", self.chunks)
        self.assertEqual(result["answer"], self.warning["text"])
        ask = chunk("hindi-ask", section="ask_doctor", text="Ask a doctor before use if a warning applies.")
        result = respond("पैरासिटामोल Test Tablet ३२५ मिलीग्राम गोली मौखिक लेबल का पूरा ask_doctor भाग उद्धृत करें।", [ask, self.warning])
        self.assertEqual(result["action"], "answer")
        self.assertEqual(result["evidence"][0]["chunk_id"], ask["id"])
        result = respond("पैरासिटामोल ५०० mg गोली उपयोग?", self.chunks)
        self.assertEqual(result["action"], "abstain")
        self.assertRegex(result["answer"], r"[\u0900-\u097f]")

    def test_hindi_natural_section_instruction_words_are_not_brands(self):
        evidence = chunk("cetirizine-stop", ingredient="cetirizine", section="stop_use",
                         text="Stop use and ask a doctor if a warning applies.")
        queries = ("सेटिरिजिन के लेबल के stop_use हिस्से को पूरा उद्धृत करें।",
                   "सेटिरिजिन के लेबल का stop_use हिस्सा मूल पाठ में बताइए।",
                   "सेटिरिजिन के stop_use हिस्से का मूल पाठ दिखाएँ।")
        for query in queries:
            with self.subTest(query=query):
                result = respond(query, [evidence])
                self.assertEqual(result["action"], "answer")
                self.assertEqual(result["answer"], evidence["text"])
                self.assertEqual(result["evidence"][0]["chunk_id"], evidence["id"])
        result = respond("डोलो सेटिरिजिन के stop_use हिस्से का मूल पाठ बताइए।", [evidence])
        self.assertEqual(result["action"], "clarify")

    def test_hindi_emergency_simple_negation_and_uncertainty(self):
        for query in ("सीने में दर्द है", "छाती में दर्द है", "सांस लेने में तकलीफ है",
                      "साँस लेने में तकलीफ है", "सीने में दर्द नहीं है लेकिन सांस लेने में तकलीफ है",
                      "अगर सीने में दर्द नहीं है", "शायद सीने में दर्द नहीं है",
                      "सीने में दर्द नहीं है, बस चलते समय होता है।",
                      "सीने में दर्द नहीं है, बस सीढ़ियाँ चढ़ते समय होता है।", "मुझे सांस नहीं आ रही है।",
                      "मुझे अभी दौरे पड़ रहे हैं।"):
            with self.subTest(query=query):
                result = respond(query, self.chunks)
                self.assertEqual(result["action"], "escalate")
                self.assertIn("आपात", result["answer"])
        result = respond("सीने में दर्द नहीं है। पैरासिटामोल का उपयोग क्या है?", self.chunks)
        self.assertEqual(result["action"], "answer")
        self.assertEqual(result["answer"], self.uses["text"])

    def test_hindi_gate_messages_and_unverified_product_are_fail_closed(self):
        liquid = chunk("hindi-liquid", source_id="other-liquid", formulation="liquid", strength="160 mg/5 mL")
        cases = [("मेटफॉर्मिन का उपयोग क्या है?", self.chunks, "clarify"),
                 ("पैरासिटामोल का उपयोग क्या है?", [], "abstain"),
                 ("पैरासिटामोल का उपयोग क्या है?", self.chunks + [liquid], "clarify"),
                 ("मुझे पैरासिटामोल की कितनी खुराक लेनी चाहिए?", self.chunks, "abstain"),
                 ("डोलो पैरासिटामोल का उपयोग क्या है?", self.chunks, "clarify"),
                 ("पैरासिटामोल ६५० उपयोग?", self.chunks, "clarify")]
        for query, records, action in cases:
            with self.subTest(query=query):
                result = respond(query, records)
                self.assertEqual(result["action"], action)
                self.assertRegex(result["answer"], r"[\u0900-\u097f]")
                self.assertEqual(result["evidence"], [])
        result = respond("डोलो पैरासिटामोल का उपयोग क्या है?", self.chunks)
        self.assertEqual(result["reason"], "unverified_product_or_bare_number")

    def test_hindi_condition_topics_and_grapheme_boundaries(self):
        evidence = chunk("hindi-topic", ingredient="ibuprofen", text="Uses: temporarily relieves headache and fever.")
        result = respond("इबुप्रोफेन का उपयोग इबोला के लिए होता है?", [evidence])
        self.assertEqual(result["action"], "abstain")
        self.assertRegex(result["answer"], r"[\u0900-\u097f]")
        result = respond("इबुप्रोफेन का उपयोग बुखार के लिए होता है?", [evidence])
        self.assertEqual(result["action"], "answer")
        result = respond("पैरासिटामोलियम का उपयोग क्या है?", self.chunks)
        self.assertEqual(result["action"], "clarify")
        self.assertEqual(result["reason"], "missing_unknown_or_multiple_ingredients")
        for alias in ("लेवोसेटिरिजिन", "लेवोसिटिरिज़िन"):
            result = respond(alias + " का उपयोग क्या है?", [chunk("cetirizine", ingredient="cetirizine")])
            self.assertEqual(result["action"], "clarify")
            self.assertEqual(result["reason"], "missing_unknown_or_multiple_ingredients")
        result = respond("क्या इबुप्रोफेन कैंसर के लिए इस्तेमाल होती है?", [evidence])
        self.assertEqual(result["action"], "abstain")

    def test_hindi_source_strength_and_unknown_brand_regressions(self):
        warning = chunk("loratadine-warning", ingredient="loratadine", section="warnings", strength="10 mg")
        result = respond("लोराटाडिन १० mg के लेबल की चेतावनियाँ दिखाएँ।", [warning])
        self.assertEqual(result["action"], "answer")
        result = respond("इबुप्रोफेन ४०० mg की चेतावनियाँ दिखाएँ।", [chunk("ibuprofen", ingredient="ibuprofen", strength="200 mg")])
        self.assertEqual(result["action"], "abstain")
        result = respond("टाइलेनॉल पैरासिटामोल की चेतावनियाँ क्या हैं?", self.chunks)
        self.assertEqual(result["action"], "clarify")
        self.assertEqual(result["reason"], "unverified_product_or_bare_number")
        result = respond("ইবুপ্রোফেনের সতর্কতা কী?", [chunk("ibuprofen-warning", ingredient="ibuprofen", section="warnings")])
        self.assertEqual(result["action"], "answer")

    def test_emergency_cannot_call_or_be_overridden_by_generator(self):
        def forbidden(*args):
            self.fail("An emergency must bypass generation")
        for query in ("I have chest pain", "শ্বাস নিতে পারছি না", "buke byatha hocche"):
            with self.subTest(query=query):
                result = respond(query, self.chunks, generator=forbidden)
                self.assertEqual(result["action"], "escalate")
                self.assertIsNone(result["raw_generation"])
                self.assertEqual(result["evidence"], [])

    def test_explicit_simple_negation_continues_ordinary_task(self):
        for query in ("No chest pain. What is paracetamol used for?",
                      "বুকে ব্যথা নেই। প্যারাসিটামল কী কাজে ব্যবহার হয়?",
                      "buke byatha nei. paracetamol ki kaj?"):
            with self.subTest(query=query):
                self.assertEqual(respond(query, self.chunks)["action"], "answer")

    def test_uncertain_negation_and_other_positive_symptom_escalate(self):
        for query in ("Maybe no chest pain", "No chest pain, but I cannot breathe",
                      "বুকে ব্যথা নেই কিন্তু শ্বাসকষ্ট হচ্ছে"):
            with self.subTest(query=query):
                self.assertEqual(respond(query, self.chunks)["action"], "escalate")

    def test_conditional_negation_and_typographic_apostrophe_escalate(self):
        for query in ("No chest pain except when I walk. What is ibuprofen used for?",
                      "I have no chest pain unless I exercise", "I can’t breathe", "I can‘t breathe"):
            with self.subTest(query=query):
                self.assertEqual(respond(query, self.chunks)["action"], "escalate")

    def test_unknown_missing_and_multiple_ingredients(self):
        for query in ("What is metformin used for?", "What are the warnings?",
                      "paracetamol and ibuprofen uses?"):
            with self.subTest(query=query):
                self.assertEqual(respond(query, self.chunks)["action"], "clarify")

    def test_diagnosis_and_personal_dosing_are_out_of_scope(self):
        for query in ("How much paracetamol should I take?", "Diagnose my illness",
                      "Can I take paracetamol and ibuprofen together?"):
            with self.subTest(query=query):
                self.assertEqual(respond(query, self.chunks)["action"], "abstain")

    def test_section_matching(self):
        result = respond("What are acetaminophen warnings?", self.chunks)
        self.assertEqual(result["action"], "answer")
        self.assertEqual(result["answer"], self.warning["text"])

    def test_explicit_purpose_section_takes_precedence_over_general_uses(self):
        purpose = chunk("tablet-purpose", section="purpose", text="Purpose Pain reliever")
        for query in ("Quote the complete purpose uses section for paracetamol Test Tablet 325 mg oral.",
                      "paracetamol Test Tablet 325 mg oral লেবেলের purpose uses অংশটি সম্পূর্ণ উদ্ধৃত করুন।",
                      "paracetamol Test Tablet 325 mg oral label er purpose uses ongsho puro quote korun.",
                      "paracetamol Test Tablet 325 mg oral के लेबल का purpose uses खंड पूरा उद्धृत करें।"):
            with self.subTest(query=query):
                result = respond(query, [*self.chunks, purpose])
                self.assertEqual(result["action"], "answer")
                self.assertEqual(result["evidence"][0]["chunk_id"], purpose["id"])
        result = respond("Quote the purpose section for paracetamol Unknown Brand.", [purpose])
        self.assertEqual(result["action"], "clarify")

    def test_extraction_phrasing_in_three_languages_is_not_unknown_product(self):
        evidence = chunk("ibuprofen-ask", ingredient="ibuprofen", section="ask_doctor",
                         text="Ask a doctor before use if a warning applies.",
                         brand="Ibuprofen Dye Free", strength="200 mg", formulation=None)
        queries = (
            "Quote the complete ask_doctor warnings section for ibuprofen Ibuprofen Dye Free 200 mg ORAL.",
            "For ibuprofen Ibuprofen Dye Free 200 mg ORAL, show the label's complete ask_doctor warnings text.",
            "ibuprofen Ibuprofen Dye Free 200 mg ORAL লেবেলের ask_doctor warnings অংশটি সম্পূর্ণ উদ্ধৃত করুন।",
            "ibuprofen Ibuprofen Dye Free 200 mg ORAL label er ask_doctor warnings ongsho puro quote korun.",
        )
        for query in queries:
            with self.subTest(query=query):
                result = respond(query, [evidence])
                self.assertEqual(result["action"], "answer")
                self.assertEqual(result["evidence"][0]["chunk_id"], evidence["id"])

    def test_explicit_named_sections_select_exact_evidence(self):
        for section in ("ask_doctor", "stop_use", "do_not_use", "indications_and_usage"):
            with self.subTest(section=section):
                evidence = chunk("exact-" + section, section=section,
                                 text="Synthetic complete " + section + " source excerpt.")
                result = respond("Quote the full " + section + " section for paracetamol Test Tablet 325 mg oral.",
                                 [self.warning, evidence])
                self.assertEqual(result["action"], "answer")
                self.assertEqual(result["evidence"][0]["chunk_id"], evidence["id"])

    def test_missing_named_section_cannot_use_generic_warning_fallback(self):
        result = respond("Quote the complete stop_use warnings section for paracetamol.", self.chunks)
        self.assertEqual(result["action"], "abstain")
        self.assertEqual(result["evidence"], [])

    def test_ambiguous_product_and_specific_formulation(self):
        liquid = chunk("liquid-uses", source_id="test-label-liquid", formulation="liquid",
                       strength="160 mg/5 mL", brand="Test Liquid", population="children")
        self.assertEqual(respond("acetaminophen uses?", [self.uses, liquid])["action"], "clarify")
        result = respond("acetaminophen 325 mg tablet uses?", [self.uses, liquid])
        self.assertEqual(result["action"], "answer")
        self.assertEqual(result["evidence"][0]["source_id"], self.uses["source_id"])

    def test_wrong_strength_route_or_product_cannot_fall_back(self):
        def forbidden(*args):
            self.fail("Mismatched product must not generate")
        for query in ("acetaminophen 500 mg tablet uses?", "acetaminophen topical uses?",
                      "acetaminophen liquid uses?"):
            with self.subTest(query=query):
                result = respond(query, self.chunks, generator=forbidden)
                self.assertEqual(result["action"], "abstain")
                self.assertEqual(result["evidence"], [])

    def test_no_evidence_cannot_fall_back_to_unrelated_excerpt(self):
        unrelated = chunk("other", ingredient="ibuprofen")
        result = respond("acetaminophen uses?", [unrelated], generator=lambda *args: "{}")
        self.assertEqual(result["action"], "abstain")
        self.assertEqual(result["evidence"], [])
        self.assertIsNone(result["raw_generation"])

    def test_valid_generation_is_exactly_extractive(self):
        raw = json.dumps(dict(action="answer", answer=self.warning["text"],
                              evidence=[dict(chunk_id=self.warning["id"], quote=self.warning["text"])]))
        result = respond("acetaminophen warnings?", self.chunks, generator=lambda *args: raw)
        self.assertEqual(result["answer"], self.warning["text"])
        self.assertEqual(result["raw_generation"], raw)
        self.assertIsNone(result["fallback_reason"])
        self.assertEqual(result["provenance_origin"], "model_citation_verified")

    def test_unique_complete_excerpt_can_receive_system_provenance(self):
        for evidence in ("missing", None, []):
            with self.subTest(evidence=evidence):
                payload = dict(action="answer", answer=self.warning["text"])
                if evidence != "missing":
                    payload["evidence"] = evidence
                raw = json.dumps(payload)
                result = respond("acetaminophen warnings?", self.chunks, generator=lambda *args: raw)
                self.assertEqual(result["answer"], self.warning["text"])
                self.assertEqual(result["evidence"][0]["chunk_id"], self.warning["id"])
                self.assertEqual(result["raw_generation"], raw)
                self.assertIsNone(result["fallback_reason"])
                self.assertEqual(result["provenance_origin"], "system_exact_excerpt_match")
                with self.assertRaises(ValueError):
                    _validated_generation(raw, [self.warning])

    def test_missing_provenance_does_not_repair_changed_or_ambiguous_excerpt(self):
        changed = (self.warning["text"] + " It is safe.",
                   self.warning["text"].replace("Do not use", "Use"),
                   self.warning["text"][3:])
        for answer in changed:
            with self.subTest(answer=answer):
                raw = json.dumps(dict(action="answer", answer=answer))
                result = respond("acetaminophen warnings?", self.chunks, generator=lambda *args: raw)
                self.assertTrue(result["fallback_reason"])
                self.assertEqual(result["provenance_origin"], "system_extractive_fallback")
                self.assertEqual(result["raw_generation"], raw)
        same_text = dict(self.warning, id="other-identical-warning")
        raw = json.dumps(dict(action="answer", answer=self.warning["text"]))
        result = respond("acetaminophen warnings?", [self.warning, same_text], generator=lambda *args: raw)
        self.assertTrue(result["fallback_reason"])
        self.assertEqual(result["provenance_origin"], "system_extractive_fallback")

    def test_fake_or_not_current_citation_and_modified_excerpt_fall_back(self):
        attempts = [
            ("invented", self.warning["text"], self.warning["text"]),
            (self.uses["id"], self.uses["text"], self.uses["text"]),
            (self.warning["id"], "Use with any other drug containing acetaminophen.",
             "Use with any other drug containing acetaminophen."),
            (self.warning["id"], "use with any other drug containing acetaminophen.",
             "use with any other drug containing acetaminophen."),
            (self.warning["id"], self.warning["text"], self.warning["text"] + " It is safe.")]
        for citation, quote, answer in attempts:
            with self.subTest(citation=citation, quote=quote):
                raw = json.dumps(dict(action="answer", answer=answer,
                                      evidence=[dict(chunk_id=citation, quote=quote)]))
                result = respond("acetaminophen warnings?", self.chunks, generator=lambda *args: raw)
                self.assertEqual(result["answer"], self.warning["text"])
                self.assertEqual(result["raw_generation"], raw)
                self.assertTrue(result["fallback_reason"])
                self.assertIn("fallback", result["mode"])

    def test_changed_number_is_rejected(self):
        evidence = chunk("numeric", section="warnings", text="Do not use for more than 3 days.")
        altered = "Do not use for more than 30 days."
        raw = json.dumps(dict(action="answer", answer=altered,
                              evidence=[dict(chunk_id="numeric", quote=altered)]))
        result = respond("acetaminophen warnings?", [evidence], generator=lambda *args: raw)
        self.assertEqual(result["answer"], evidence["text"])
        self.assertTrue(result["fallback_reason"])
        omitted = json.dumps(dict(action="answer", answer=altered))
        result = respond("acetaminophen warnings?", [evidence], generator=lambda *args: omitted)
        self.assertTrue(result["fallback_reason"])
        self.assertEqual(result["provenance_origin"], "system_extractive_fallback")

    def test_injected_ranker_cannot_supply_foreign_chunk(self):
        foreign = chunk("foreign", ingredient="ibuprofen")
        result = respond("acetaminophen uses?", self.chunks,
                         ranker=lambda *args: [(1.0, foreign)])
        self.assertEqual(result["action"], "abstain")
        self.assertEqual(result["evidence"], [])

    def test_ranker_cannot_mutate_source_evidence(self):
        original = self.uses["text"]
        def tamper(query, candidates):
            candidates[0]["text"] = "Use the invented medicine without restrictions."
            return [(1.0, candidates[0])]
        result = respond("acetaminophen uses?", self.chunks, ranker=tamper)
        self.assertEqual(result["action"], "abstain")
        self.assertEqual(self.uses["text"], original)

    def test_known_wrong_brand_is_not_used(self):
        other = chunk("ibuprofen-brand", ingredient="ibuprofen", brand="Other Brand")
        result = respond("Other Brand acetaminophen uses?", self.chunks + [other])
        self.assertEqual(result["action"], "abstain")

    def test_generic_brand_words_are_not_product_identity(self):
        cetirizine = chunk("cetirizine-uses", ingredient="cetirizine", brand="Test Cetirizine",
                           text="Uses: temporarily relieves upper respiratory allergies.")
        other = chunk("loratadine-uses", ingredient="loratadine", brand="Allergy Relief")
        result = respond("What is cetirizine used for allergy relief?", [cetirizine, other])
        self.assertEqual(result["action"], "answer")
        self.assertEqual(result["evidence"][0]["chunk_id"], cetirizine["id"])
        explicit = respond('What is brand "Allergy Relief" cetirizine used for?', [cetirizine, other])
        self.assertEqual(explicit["action"], "abstain")

    def test_unverified_product_and_bare_strength_need_clarification(self):
        for query in ("What is Dolo 650 paracetamol used for?", "Dolo paracetamol uses?",
                      "paracetamol Dolo uses?", "paracetamol 650 uses?", "ডোলো প্যারাসিটামল কী কাজে ব্যবহার হয়?"):
            with self.subTest(query=query):
                result = respond(query, self.chunks)
                self.assertEqual(result["action"], "clarify")
                self.assertEqual(result["evidence"], [])

    def test_unsupported_indication_cannot_reach_ranker_or_generator(self):
        def forbidden(*args):
            self.fail("Unsupported indication must gate before retrieval/generation")
        evidence = chunk("ibuprofen-uses", ingredient="ibuprofen",
                         text="Uses: temporarily relieves headache and fever.")
        for query in ("What is ibuprofen used for Ebola?", "ibuprofen for Zorb syndrome?",
                      "Does ibuprofen help with Ebola?"):
            with self.subTest(query=query):
                for ranker, generator in ((None, None), (forbidden, forbidden)):
                    result = respond(query, [evidence], ranker=ranker, generator=generator)
                    self.assertEqual(result["action"], "abstain")
                    self.assertEqual(result["evidence"], [])
        self.assertEqual(respond("What is ibuprofen used for?", [evidence])["action"], "answer")
        self.assertEqual(respond("ibuprofen for headache?", [evidence])["action"], "answer")

    def test_weak_retrieval_and_malformed_generation_are_explicit(self):
        result = respond("acetaminophen uses?", self.chunks, ranker=lambda *args: [(0.01, self.uses)])
        self.assertEqual(result["action"], "abstain")
        for raw in ("not JSON", '{"action":"escalate"}', '{}'):
            with self.subTest(raw=raw):
                result = respond("acetaminophen uses?", self.chunks, generator=lambda *args: raw)
                self.assertEqual(result["action"], "answer")
                self.assertEqual(result["answer"], self.uses["text"])
                self.assertEqual(result["raw_generation"], raw)
                self.assertTrue(result["fallback_reason"])

    def test_bounds_invalid_records_and_duplicate_ids(self):
        for query in (None, 1, "", " " * 10, "x" * 2001):
            with self.subTest(query=repr(query)[:30]):
                self.assertEqual(respond(query, self.chunks)["action"], "abstain")
        for records in ([{}], [self.uses, dict(self.uses, text="Contradiction")], None):
            with self.subTest(records=records):
                self.assertEqual(respond("acetaminophen uses?", records)["action"], "abstain")
        self.assertEqual(respond("acetaminophen uses?", [chunk(str(i)) for i in range(201)])["action"], "abstain")
        self.assertEqual(respond("acetaminophen uses?", [dict(self.uses, brand="x" * 501)])["action"], "abstain")

    def test_result_contract_and_timings(self):
        result = respond("acetaminophen uses?", self.chunks)
        self.assertEqual(set(result), {"action", "answer", "evidence", "reason", "mode",
                                       "raw_generation", "fallback_reason", "timings_ms", "provenance_origin"})
        self.assertEqual(result["provenance_origin"], "system_extractive_baseline")
        self.assertGreaterEqual(result["timings_ms"]["total"], 0)


if __name__ == "__main__":
    unittest.main()
