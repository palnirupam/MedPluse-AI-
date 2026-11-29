import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from bengali_translation import BengaliTranslator, IncompleteTranslation
from clinical import rewrite_discharge


class BengaliTranslationTests(unittest.TestCase):
    def test_displays_the_complete_matching_model_sentence_verbatim(self):
        cases = (
            ("If your temperature is above 38.25°C, call the on-call nurse immediately.",
             "যদি আপনার শরীরের তাপমাত্রা 38.25°C-এর চেয়ে বেশি হয়, তাহলে অন কল নার্সকে অবিলম্বে কল করুন।"),
            ("Call the clinic that day if your temperature is at or above 101°F.",
             "তাপমাত্রা 101°F অথবা তার বেশি হলে, সেই দিনই ক্লিনিকে ফোন করুন।"),
            ("If your temperature is below 36 °C, call the clinic.",
             "শরীরের তাপমাত্রা যদি 36 °C-এর নিচে থাকে, তবে ক্লিনিকে টেলিফোন করুন।"),
            ("If your temperature is at or below 95°F, call the on-call nurse now.",
             "তাপমাত্রা 95°F এর সমান অথবা কম হলে অনকল নার্সকে এখুনি ফোন করুন।"),
            ("If the drain bag contains more than 72.5 mL, call the ward nurse right away.",
             "যদি ড্রেনেজ ব্যাগে 72.5 mL-এর বেশি তরল থাকে, তাহলে অবিলম্বে ওয়ার্ড নার্সকে ফোন করুন।"),
            ("Call your doctor if the drain output is at most 14 mL.",
             "আপনার ডাক্তারকে কল করুন যদি ড্রেনের আউটপুট 14 mL বা তার কম হয়।"),
            ("If your systolic blood pressure is below 89 mmHg, phone the clinic nurse now.",
             "রক্তচাপের উপরের সংখ্যাটি 89 mmHg-এর চেয়ে কম হলে, ক্লিনিকের নার্সকে এখুনি কল করুন।"),
        )
        translator = BengaliTranslator()
        for source, candidate in cases:
            with self.subTest(source=source):
                translator.translate_sentences = Mock(return_value=[candidate])
                result = translator.guarded(source)
                self.assertEqual((result["output_method"], result["matched_rules"], result["output"]),
                                 ("quickmt", True, candidate))
                self.assertTrue(result["clinician_review_required"])

    def test_withholds_changed_facts_and_extra_words_even_when_every_other_fact_matches(self):
        source = "If your temperature is at or below 97.50°F, call the on-call nurse immediately."
        candidate = "যদি আপনার তাপমাত্রা 97.50°F বা তার কম হয়, তবে অবিলম্বে অন-কল নার্সকে কল করুন।"
        canonical = rewrite_discharge(source, "bn")["output"]
        translator = BengaliTranslator()
        translator.translate_sentences = Mock(return_value=[candidate])
        self.assertEqual(translator.guarded(source)["output_method"], "quickmt")
        for old, new in (
            ("তাপমাত্রা", "রক্তচাপ"), ("97.50", "97.5"), ("97.50", "9750"), ("°F", "°C"),
            ("97.50", "৯৭.৫০"), ("°F", " ডিগ্রি ফারেনহাইট"), ("°F", "°f"), ("°F", " °F"),
            ("বা তার কম", "এর কম"), ("বা তার কম", "বা তার বেশি"), ("বা তার কম", "এর বেশি"),
            ("অবিলম্বে ", ""), ("অবিলম্বে", "সেদিনই"), ("অন-কল ", ""), ("অন-কল", "ওয়ার্ডের"),
            ("কল করুন", "দেখতে যান"), ("কল করুন", "কল করবেন না"), (" হয়,", " না হয়,"),
            ("তাপমাত্রা", "temperature"), ("।", " এবং ওষুধ নিন।"), ("।", "। কল করবেন না।"),
        ):
            with self.subTest(change=(old, new)):
                translator.translate_sentences = Mock(return_value=[candidate.replace(old, new)])
                result = translator.guarded(source)
                self.assertEqual((result["output_method"], result["matched_rules"], result["output"]),
                                 ("source_template", False, canonical))

    def test_measurement_labels_recipient_qualifiers_and_units_are_required(self):
        cases = (
            ("If the drain bag contains over 73 mL, call the ward nurse.",
             "ড্রেনের ব্যাগে জমা তরলের পরিমাণ 73 mL-এর বেশি হলে ওয়ার্ডের নার্সকে কল করুন।",
             (("ড্রেনের ব্যাগে জমা তরলের পরিমাণ", "ড্রেনের আউটপুট"), ("mL", "মিলিলিটার"),
              ("mL", "mg"), ("mL", "ml"), ("ড্রেনের ব্যাগে", "আপনার ড্রেনের ব্যাগে"),
              ("ওয়ার্ডের ", ""), ("ওয়ার্ডের নার্সকে", "ওয়ার্ডে"))),
            ("Call your doctor if the drain output is above 25 mL.",
             "ড্রেনের আউটপুট 25 mL-এর বেশি হলে আপনার ডাক্তারকে কল করুন।",
             (("আপনার ", ""), ("ড্রেনের আউটপুট", "ড্রেনেজ ব্যাগে থাকা তরলের পরিমাণ"),
              ("ড্রেনের আউটপুট", "আপনার ড্রেনের আউটপুট"), ("mL", "L"))),
            ("Call the clinic nurse if your systolic blood pressure is below 90 mmHg.",
             "রক্তচাপের ওপরের সংখ্যা 90 mmHg-এর কম হলে ক্লিনিকের নার্সকে কল করুন।",
             (("রক্তচাপের ওপরের সংখ্যা", "রক্তচাপ"), ("ওপরের", "নিচের"), ("mmHg", "mL"), ("mmHg", "mm Hg"),
              ("ক্লিনিকের নার্সকে", "ক্লিনিকে"), ("ক্লিনিকের", "ওয়ার্ডের"))),
        )
        translator = BengaliTranslator()
        for source, candidate, changes in cases:
            translator.translate_sentences = Mock(return_value=[candidate])
            self.assertEqual(translator.guarded(source)["output_method"], "quickmt")
            reference = rewrite_discharge(source, "bn")["output"]
            for old, new in changes:
                with self.subTest(change=(old, new)):
                    translator.translate_sentences.return_value = [candidate.replace(old, new)]
                    result = translator.guarded(source)
                    self.assertEqual((result["output_method"], result["output"]), ("source_template", reference))

    def test_source_timing_and_all_source_instructions_remain_mandatory(self):
        source = "If your temperature is above 38°C, call the clinic."
        candidate = "তাপমাত্রা 38°C-এর বেশি হলে ক্লিনিকে কল করুন।"
        translator = BengaliTranslator()
        for note, output in ((source, candidate.replace("ক্লিনিকে", "এখনই ক্লিনিকে")),
                             ("Rest for 2 days. " + source, candidate)):
            with self.subTest(note=note):
                translator.translate_sentences = Mock(return_value=[output])
                result = translator.guarded(note)
                self.assertEqual((result["output_method"], result["output"]),
                                 ("source_template", rewrite_discharge(note, "bn")["output"]))
        translator.translate_sentences.reset_mock()
        unknown = translator.guarded(source[:-1] + " unless you feel better.")
        self.assertEqual((unknown["status"], unknown["output"]), ("needs_review", ""))
        translator.translate_sentences.assert_not_called()

    def test_call_deadlines_keep_the_number_unit_recipient_and_direction(self):
        source = "If your systolic blood pressure is above 153 mmHg, call your surgeon within 17 minutes."
        candidate = ("যদি রক্তচাপের উপরের সংখ্যা 153 mmHg-এর চেয়ে বেশি হয়, তবে "
                     "দয়া করে আপনার শল্যচিকিৎসককে 17 মিনিটের মধ্যেই কল করুন।")
        translator = BengaliTranslator()
        translator.translate_sentences = Mock(return_value=[candidate])
        self.assertEqual(translator.guarded(source)["output"], candidate)
        canonical = rewrite_discharge(source, "bn")["output"]
        for wrong in (
            candidate.replace("153 mmHg", "17 mmHg").replace("17 মিনিটের", "153 মিনিটের"),
            candidate.replace("17 মিনিটের", "17 ঘণ্টার"), candidate.replace("17 মিনিটের", "১৭ মিনিটের"),
            candidate.replace("17 মিনিটের মধ্যেই", "17 মিনিট পরে"), candidate.replace("17 মিনিটের মধ্যেই ", ""),
            candidate.replace("শল্যচিকিৎসককে", "সার্জারি দলকে"), candidate.replace("শল্যচিকিৎসককে", "চিকিৎসককে"),
            candidate.replace("আপনার ", ""), candidate.replace("দয়া করে", "সম্ভব হলে"),
        ):
            with self.subTest(wrong=wrong):
                translator.translate_sentences.return_value = [wrong]
                result = translator.guarded(source)
                self.assertEqual((result["output_method"], result["output"]), ("source_template", canonical))

    def test_today_that_day_and_hour_deadline_are_distinct(self):
        cases = (
            ("If the fluid in the bag is above 49 mL, call the surgical team today.",
             "ব্যাগে 49 mL-এর বেশি তরল থাকলে, অনুগ্রহ করে আজকেই সার্জিক্যাল টিমকে কল করুন।",
             (("আজকেই", "সেদিনই"), ("আজকেই ", ""), ("সার্জিক্যাল টিমকে", "সার্জনকে"),
              ("ব্যাগে", "ড্রেনের ব্যাগে"))),
            ("If your temperature is below 36°C, call the surgeon the same day.",
             "তাপমাত্রা 36°C-এর নিচে থাকলে শল্যচিকিৎসককে সেই দিনই ফোন করুন।",
             (("সেই দিনই", "আজই"), ("সেই দিনই", "এখনই"))),
            ("If your temperature is below 35°C, call the surgical team within 2.50 hours.",
             "তাপমাত্রা 35°C-এর কম হলে, 2.50 ঘণ্টার মধ্যেই সার্জারি দলকে কল করুন।",
             (("2.50 ঘণ্টার", "2.50 মিনিটের"), ("2.50", "2.5"), ("2.50 ঘণ্টার মধ্যেই", "2.50 ঘণ্টা পরে"),
              ("দলকে", "ক্লিনিকে"))),
        )
        translator = BengaliTranslator()
        for source, candidate, changes in cases:
            with self.subTest(source=source):
                translator.translate_sentences = Mock(return_value=[candidate])
                result = translator.guarded(source)
                self.assertEqual((result["output_method"], result["output"]), ("quickmt", candidate))
                canonical = rewrite_discharge(source, "bn")["output"]
                for old, new in changes:
                    translator.translate_sentences.return_value = [candidate.replace(old, new)]
                    result = translator.guarded(source)
                    self.assertEqual((result["output_method"], result["output"]), ("source_template", canonical))

    def test_call_paraphrase_cannot_replace_contact_instructions(self):
        source = "If your temperature is above 38°C, contact the ward immediately."
        translator = BengaliTranslator()
        translator.translate_sentences = Mock(return_value=["তাপমাত্রা 38°C-এর বেশি হলে ওয়ার্ডে অবিলম্বে কল করুন।"])
        result = translator.guarded(source)
        self.assertEqual((result["output_method"], result["output"]),
                         ("source_template", rewrite_discharge(source, "bn")["output"]))

    def test_specialty_call_requires_the_entire_source_rendered_recipient(self):
        source = "If your temperature is below 35.9°C, call your urology clinic today."
        recipient = "আপনার ইউরোলজি ক্লিনিকে"
        candidate = f"তাপমাত্রা 35.9°C-এর নিচে থাকলে, {recipient} আজ কল করুন।"
        translator = BengaliTranslator()
        translator.translate_sentences = Mock(return_value=[candidate])
        result = translator.guarded(source)
        self.assertEqual((result["output_method"], result["output"]), ("quickmt", candidate))
        canonical = rewrite_discharge(source, "bn")["output"]
        for wrong in ("আপনার ক্লিনিকে", "ইউরোলজি ক্লিনিকে", "আপনার কার্ডিওলজি ক্লিনিকে", "আপনার ইউরোলজি নার্সকে"):
            with self.subTest(recipient=wrong):
                translator.translate_sentences.return_value = [candidate.replace(recipient, wrong)]
                result = translator.guarded(source)
                self.assertEqual((result["output_method"], result["output"]), ("source_template", canonical))

    def test_whole_note_agreement_and_protected_mismatch(self):
        translator = BengaliTranslator()
        source = "Rest for 3 days. Keep the dressing dry."
        reference = rewrite_discharge(source, "bn")["output"]
        model_draft = reference.replace("\n", " ")
        for output, method in ((model_draft, "quickmt"), (reference.replace("3", "8"), "source_template"),
                               (reference.splitlines()[0], "source_template")):
            with self.subTest(output=output):
                translator.translate_sentences = Mock(return_value=[output])
                result = translator.guarded(source)
                self.assertEqual(result["output_method"], method)
                self.assertEqual(result["output"], output if method == "quickmt" else reference)
                self.assertTrue(result["clinician_review_required"])
                translator.translate_sentences.assert_called_once_with([source])

    def test_named_calls_must_match_each_instruction_and_destination_in_order(self):
        source = ("If your temperature is above 38.7°C, call the Cedar Grove Clinic today. "
                  "If your temperature is below 35.2°C, call the Hilltop Clinic immediately.")
        reference = rewrite_discharge(source, "bn")["output"]
        self.assertIn("Cedar Grove", reference)
        first, second = reference.splitlines()
        first = first.replace("ফোন করুন", "কল করুন")
        second = second.replace("ফোন করুন", "টেলিফোন করুন")
        candidate = first + " " + second
        translator = BengaliTranslator()
        translator.translate_sentences = Mock(return_value=[candidate])
        result = translator.guarded(source)
        self.assertEqual((result["output_method"], result["output"]), ("quickmt", candidate))
        for altered in (first, second + " " + first, candidate.replace("Cedar Grove", "Hilltop"),
                        candidate.replace("35.2", "35.7"), candidate.replace("আজই ", ""),
                        candidate + " ওষুধ খান।"):
            with self.subTest(output=altered):
                translator.translate_sentences.return_value = [altered]
                result = translator.guarded(source)
                self.assertEqual((result["output_method"], result["output"]), ("source_template", reference))

    def test_absolute_call_deadline_must_keep_the_clock_and_its_boundary(self):
        source = "If your temperature is over 38.4°C, call the Pine Road Clinic before 4:15 pm tomorrow."
        reference = rewrite_discharge(source, "bn")["output"]
        self.assertIn("আগামীকাল বিকেল 4:15টার আগে Pine Road ক্লিনিকে", reference)
        candidate = reference.replace("ফোন করুন", "কল করুন")
        translator = BengaliTranslator()
        translator.translate_sentences = Mock(return_value=[candidate])
        self.assertEqual(translator.guarded(source)["output_method"], "quickmt")
        for word, changed in (("আগে", "মধ্যে"), ("আগামীকাল", "আজ"), ("4:15", "4:51"), ("Pine Road", "Pine")):
            translator.translate_sentences.return_value = [candidate.replace(word, changed)]
            result = translator.guarded(source)
            self.assertEqual((result["output_method"], result["output"]), ("source_template", reference))

    def test_checks_entire_input_and_keeps_unavailable_and_incomplete_outputs_separate(self):
        translator = BengaliTranslator()
        translator.translate_sentences = Mock()
        unsupported = translator.guarded("Rest for 3 days. Carry the parcel to someone later.")
        self.assertEqual((unsupported["output_method"], unsupported["status"], unsupported["output"]),
                         ("input_check", "needs_review", ""))
        translator.translate_sentences.assert_not_called()
        translator.translate_sentences.side_effect = FileNotFoundError("weights missing")
        unavailable = translator.guarded("Rest for 3 days.")
        self.assertEqual((unavailable["candidate_status"], unavailable["output_method"], unavailable["output"]),
                         ("unavailable", "quickmt_unavailable", ""))
        translator.translate_sentences.side_effect = IncompleteTranslation("incomplete")
        incomplete = translator.guarded("Rest for 3 days.")
        self.assertEqual((incomplete["candidate_status"], incomplete["output_method"], incomplete["output"]),
                         ("invalid", "source_template", rewrite_discharge("Rest for 3 days.", "bn")["output"]))

    def test_rejects_invalid_or_overlong_inputs_before_inference(self):
        translator = BengaliTranslator()
        self.assertEqual(translator.translate_sentences([]), [])
        for bad in ("not a list", [""], [None]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                translator.translate_sentences(bad)
        engine, source = Mock(), Mock()
        source.encode.return_value = ["word"] * 513
        translator._runtime = (engine, source, Mock())
        with self.assertRaises(ValueError):
            translator.translate_sentences(["Long source"])
        engine.translate_batch.assert_not_called()

    def test_preserves_batch_order_and_rejects_partial_or_empty_translations(self):
        engine, source, target = Mock(), Mock(), Mock()
        source.encode.side_effect = lambda s, out_type: [s]
        target.decode.side_effect = " ".join
        translator = BengaliTranslator()
        translator._runtime = (engine, source, target)
        for tokens in (["unfinished"], ["</s>"], []):
            engine.translate_batch.return_value = [SimpleNamespace(hypotheses=[tokens])]
            with self.subTest(tokens=tokens), self.assertRaises(ValueError):
                translator.translate_sentences(["First"])
        engine.translate_batch.return_value = [SimpleNamespace(hypotheses=[[word, "</s>"]]) for word in ("এক", "দুই")]
        self.assertEqual(translator.translate_sentences(["First", "Second"]), ["এক", "দুই"])
        self.assertEqual(engine.translate_batch.call_args.args[0], [["First"], ["Second"]])
