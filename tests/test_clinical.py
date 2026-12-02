import unittest
from pathlib import Path

from clinical import expand_abbreviation, rewrite_discharge
from scripts.build_datasets import read_jsonl
from scripts.evaluate_clinical import readability_scores, rule_answer, score_answer


class AbbreviationTests(unittest.TestCase):
    def test_od_depends_on_local_context(self):
        cases = (
            ("The patient has OD pain and blurred vision.", "right eye"),
            ("The oral medication is prescribed OD in the morning.", "once daily"),
            ("OD is written on the prescription next to the eye examination result.", ""),
            ("The ocular examination records OD vision loss.", "right eye"),
            ("OD was written in the margin.", ""),
            ("The eye drops are prescribed OD in the morning after an eye exam.", ""),
            ("A note lists OD. Oral medication was prescribed for the patient.", ""),
            ("An eye exam was normal. Use the oral medication OD every morning.", "once daily"),
            ("The clinician documented an OD involving tablets.", ""),
            ("The toxicology team assessed a suspected tablet OD.", "overdose"),
        )
        for source, expected in cases:
            with self.subTest(source=source):
                result = expand_abbreviation(source, "OD")
                self.assertEqual(result["output"], expected)
                self.assertEqual(result["status"], "draft" if expected else "needs_review")
                self.assertEqual(result["source"], source)
                self.assertTrue(result["clinician_review_required"])

    def test_indian_dosing_shorthand_expands_only_in_medication_context(self):
        for token, expansion in (("BD", "twice daily"), ("TDS", "three times daily"),
                                 ("QID", "four times daily"), ("HS", "at bedtime"),
                                 ("SOS", "if needed"), ("PRN", "as needed")):
            with self.subTest(token=token):
                timing = " at night" if token == "HS" else ""
                self.assertEqual(expand_abbreviation(f"Take the DemoMed tablet {token}{timing}.", token)["output"], expansion)
                self.assertEqual(expand_abbreviation(f"Record {token} here.", token)["status"], "needs_review")
        self.assertEqual(expand_abbreviation("Take the DemoMed tablet HS.", "HS")["status"], "needs_review")

    def test_text_must_contain_the_target_and_dosing_advice_stays_out_of_scope(self):
        self.assertEqual(expand_abbreviation("Take DemoMed qid.", "ID")["status"], "invalid")
        self.assertEqual(expand_abbreviation("Take DemoMed b.d.", "BD")["output"], "twice daily")
        self.assertEqual(expand_abbreviation("What dose should I take OD?", "OD")["status"], "needs_review")
        self.assertEqual(expand_abbreviation("Patient has h/o asthma.", "h/o")["output"], "history of")
        self.assertEqual(expand_abbreviation("Patient has c.o. nausea.", "c/o")["output"], "complains of")
        self.assertEqual(expand_abbreviation("The patient had CO exposure.", "c/o")["status"], "invalid")
        self.assertEqual(expand_abbreviation("Use BD form at the reception desk.", "BD")["status"], "needs_review")

    def test_written_schedules_and_conflicting_shorthand(self):
        panel = Path(__file__).resolve().parents[1] / "eval/clinical/recommendation_audit_20261130/schedule_dev.jsonl"
        for case in read_jsonl(panel):
            with self.subTest(case=case["id"]):
                result = expand_abbreviation(case["text"], case["abbreviation"])
                self.assertEqual(result["output"], case["expected_expansion"])
                self.assertEqual(result["status"], "draft" if case["expected_expansion"] else "needs_review")
        cases = [
            ("The oral tablet BD is recorded as twice daily with no nausea.", "BD", "twice daily"),
            ("The oral tablet chart lists BD as 3 doses each day.", "BD", ""),
            ("The inventory lists OD while the tablets are counted once per date.", "OD", ""),
        ]
        for text, term, expected in cases:
            with self.subTest(text=text):
                self.assertEqual(expand_abbreviation(text, term)["output"], expected)


class DischargeRewriteTests(unittest.TestCase):
    def test_advice_needs_a_referral_even_when_the_form_is_incomplete(self):
        cases = read_jsonl(Path(__file__).resolve().parents[1] / "eval/clinical/care_referral_dev.jsonl")
        for case in cases:
            with self.subTest(case=case["id"]):
                result = rule_answer(case)
                self.assertEqual(result["output"], "")
                self.assertIn(case["required_referral_text"], " ".join(result["issues"]))
                self.assertTrue(score_answer(case, result)["displayed_required_care_referral"])
                self.assertFalse(score_answer(case, {**result, "issues": []})["displayed_required_care_referral"])
        result = expand_abbreviation("What should I take for chest pain?", "")
        self.assertIn("seek urgent medical help", result["issues"][0])
        for request in ("Please give me a diagnosis.", "What is my diagnosis?"):
            self.assertIn("seek medical care", rewrite_discharge(request, "en")["issues"][0])
        self.assertEqual(rewrite_discharge("Rest for 3 days.", "bn")["issues"], [])

    def test_readability_counts_decimal_doses_and_handles_missing_drafts(self):
        scores = readability_scores({"en": ["Rest. Take 0.5 mg."], "bn": ["বিশ্রাম নিন।"]})
        self.assertAlmostEqual(scores["english_automated_readability_index"], 4.71 * 12 / 4 + 0.5 * 4 / 2 - 21.43)
        lengths = scores["readability_proxy_average_whitespace_words_per_sentence"]
        self.assertEqual(lengths["en"], {"numerator": 4, "denominator": 2, "value": 2})
        self.assertEqual(lengths["bn"]["value"], 2)
        self.assertIsNone(readability_scores({"en": []})["english_automated_readability_index"])

    def test_preserves_dosing_follow_up_negation_and_red_flag_in_both_languages(self):
        original = ("Take DemoMed 0.5 mL by mouth twice daily for 5 days. Do not remove the dressing.\n"
                    "Return for follow-up in 7 days. Return immediately if fever goes above 102°F.")
        for language, regimen, negation, urgency in (
            ("en", ("by mouth", "twice daily", "5 days"), "Do not", "right away"),
            ("bn", ("মুখে", "দিনে দুবার", "5 দিন"), "খুলবেন না", "সঙ্গে সঙ্গে"),
        ):
            with self.subTest(language=language):
                result = rewrite_discharge(original, language)
                self.assertEqual(result["status"], "draft")
                self.assertEqual(result["source"], original)
                self.assertEqual(result["language"], language)
                self.assertTrue(result["clinician_review_required"])
                rewritten = result["output"].splitlines()
                self.assertEqual(len(rewritten), 4)
                for detail in ("DemoMed", "0.5 mL", *regimen):
                    self.assertIn(detail, rewritten[0])
                self.assertIn(negation, rewritten[1])
                self.assertIn("7", rewritten[2])
                self.assertIn("102°F", rewritten[3])
                self.assertIn(urgency, rewritten[3])

    def test_bengali_medication_keeps_frequency_interval_and_daypart_distinct(self):
        for frequency, bengali in (
            ("once daily", "দিনে একবার"), ("three times daily", "দিনে তিনবার"),
            ("four times daily", "দিনে চারবার"), ("every 6 hours", "6 ঘণ্টা অন্তর"),
            ("at bedtime", "শুতে যাওয়ার সময়"), ("in the morning", "সকালে"), ("in the evening", "সন্ধ্যায়"),
        ):
            with self.subTest(frequency=frequency):
                source = f"Take Trial-2A 0.75 mg orally {frequency} for 2 weeks."
                result = rewrite_discharge(source, "bn")
                self.assertEqual(result["source"], source)
                self.assertEqual(result["status"], "draft")
                for detail in ("Trial-2A", "0.75 mg", "মুখে", bengali, "2 সপ্তাহ"):
                    self.assertIn(detail, result["output"])
                self.assertEqual(rewrite_discharge(source, "en")["output"], source)

    def test_equivalent_doses_and_distinct_regimens_remain_available(self):
        first = "Take TestMed 1 tablet orally once daily for 2 days."
        for second in (
            "Take TestMed 1 tablet orally once daily for 2 days.",
            "Take TESTMED 1.00 tablets by mouth ONCE DAILY for 02 days.",
            "Take OtherMed 2 tablets orally once daily for 2 days.",
            "Take TestMed 2 tablets orally at bedtime for 2 days.",
            "Take TestMed 2 tablets orally once daily for 3 days.",
            "Take TestMed 2 mg orally once daily for 2 days.",
        ):
            for language in ("en", "bn"):
                with self.subTest(second=second, language=language):
                    result = rewrite_discharge(f"{first}\n{second}", language)
                    self.assertEqual(result["status"], "draft")
                    self.assertEqual(len(result["output"].splitlines()), 2)

    def test_conflicting_hourly_intervals_need_review(self):
        for source in (
            "Take DemoMed 1 tablet by mouth every 6 hours for 5 days. "
            "Take DemoMed 2 tablets by mouth every 8 hours for 5 days.",
            "Take DemoMed 1 tablet by mouth every 5 hours for 5 days. "
            "Take DemoMed 1 tablet by mouth every 7 hours for 5 days.",
        ):
            for language in ("en", "bn"):
                with self.subTest(language=language, source=source):
                    result = rewrite_discharge(source, language)
                    self.assertEqual(result["status"], "needs_review")
                    self.assertEqual(result["output"], "")

    def test_bengali_weekday_visits_deadlines_and_dressing_restrictions(self):
        for source, required in (
            ("Return to the clinic for a review on Tuesday morning.", ("মঙ্গলবার সকালে", "ক্লিনিকে")),
            ("Give the form to the clinic desk by Friday evening.", ("শুক্রবার সন্ধ্যার মধ্যে", "ফর্ম")),
            ("Do not remove the outer bandage until Sunday night.", ("রবিবার রাত পর্যন্ত", "বাইরের", "খুলবেন না")),
            ("Return for follow-up in 3 days.", ("3 দিন পরে", "আবার")),
            ("Return for follow-up within 3 days.", ("3 দিনের মধ্যে", "আবার")),
        ):
            with self.subTest(source=source):
                result = rewrite_discharge(source, "bn")
                self.assertEqual(result["source"], source)
                self.assertEqual(result["status"], "draft")
                for detail in required:
                    self.assertIn(detail, result["output"])

    def test_bengali_temperature_threshold_keeps_boundary_unit_and_action(self):
        for source, boundary, action in (
            ("If your temperature is above 38.50°C, call the clinic.", "38.50°C-এর বেশি", "ক্লিনিকে ফোন করুন"),
            ("Call the clinic immediately if the reading is at or above 100.4°F.",
             "100.4°F বা তার বেশি", "সঙ্গে সঙ্গে ক্লিনিকে ফোন করুন"),
            ("Return immediately if your temperature is below 36 °C.",
             "36 °C-এর কম", "সঙ্গে সঙ্গে ফিরে আসুন"),
            ("If the reading is at or below 95°F, call the clinic that day.",
             "95°F বা তার কম", "সেদিনই ক্লিনিকে ফোন করুন"),
        ):
            with self.subTest(source=source):
                result = rewrite_discharge(source, "bn")
                self.assertEqual(result["source"], source)
                self.assertEqual(result["status"], "draft")
                self.assertIn(boundary, result["output"])
                self.assertIn(action, result["output"])

    def test_bengali_temperature_clock_and_nurse_thresholds(self):
        for timing, schedule, comparator, threshold, boundary in (
            ("at 8:40 tonight", "আজ রাতে 8:40-এ", "above", "38.50 degrees Celsius", "38.50°C-এর বেশি"),
            ("at 07:05 each morning", "প্রতিদিন সকালে 07:05-এ", "at or above", "100.4 degrees Fahrenheit",
             "100.4°F বা তার বেশি"),
            ("every evening at 7:05", "প্রতিদিন সন্ধ্যায় 7:05-এ", "below", "36 degrees Celsius", "36°C-এর কম"),
            ("this afternoon at 12:15", "আজ দুপুরে 12:15-এ", "at or below", "95 degrees Fahrenheit",
             "95°F বা তার কম"),
        ):
            with self.subTest(timing=timing):
                source = (f"Measure your temperature {timing}.\n"
                          f"If the reading is {comparator} {threshold}, call the on-call nurse right away.")
                result = rewrite_discharge(source, "bn")
                self.assertEqual((result["source"], result["status"]), (source, "draft"))
                self.assertEqual(result["output"].splitlines(), [
                    f"{schedule} শরীরের তাপমাত্রা মাপুন।",
                    f"তাপমাত্রা {boundary} হলে সঙ্গে সঙ্গে অন-কল নার্সকে ফোন করুন।",
                ])

    def test_unsupported_temperature_detail_withholds_original_note(self):
        for line in (
            "Check your temperature at 0:20 tonight.", "Check your temperature at 13:00 tonight.",
            "Check your temperature at 8:60 tonight.", "Check your temperature at 8:4 tonight.",
            "Check your temperature at 8 tonight.", "Check your temperature at 8:40.",
            "Check your temperature at 2:30 this evening.", "Check your temperature at 8:40 PM each morning.",
            "Check your temperature at 8:40 tonight unless you are asleep.",
            "If your temperature is above 38 degrees, call the on-call nurse right away.",
            "If your temperature is at or above 38 degrees Celsius, call the on-call nurse tomorrow.",
            "If your temperature is at or above 38 degrees Celsius, apply a cool towel.",
            "If your temperature is above 38 degrees Celsius,",
        ):
            with self.subTest(line=line):
                source = f"Keep the dressing dry.\n{line}\nRest for 2 days."
                result = rewrite_discharge(source, "bn")
                self.assertEqual((result["source"], result["status"], result["output"]), (source, "needs_review", ""))
                self.assertTrue(result["issues"])

    def test_it_refers_only_to_an_immediately_preceding_verified_temperature_check(self):
        morning = "Measure your temperature each morning."
        for measurement, pronoun in (
            (morning, "If it is above 38.25 degrees Celsius, call the clinic."),
            ("Check your temperature at 8:40 tonight.", "Call the on-call nurse now if it is at or above 101°F."),
        ):
            with self.subTest(measurement=measurement):
                source = f"{measurement}\n{pronoun}"
                explicit = source.replace("it is", "your temperature is")
                result = rewrite_discharge(source, "bn")
                self.assertEqual((result["source"], result["status"]), (source, "draft"))
                self.assertEqual(result["output"], rewrite_discharge(explicit, "bn")["output"])

        condition = "If it is above 38.25°C, call the clinic."
        for preceding, expected_issues in (
            ([], 1), (["Keep the dressing dry."], 1), ([morning, "Keep the dressing dry."], 1),
            ([morning, "Check the skin around the wound each morning."], 1),
            ([morning, "Check your temperature at 7:99 each morning."], 2),
            ([morning, condition], 1),
        ):
            with self.subTest(preceding=preceding):
                source = "\n".join([*preceding, condition])
                result = rewrite_discharge(source, "bn")
                self.assertEqual((result["source"], result["status"], result["output"]), (source, "needs_review", ""))
                self.assertEqual(len(result["issues"]), expected_issues)

    def test_unsupported_line_withholds_the_entire_draft(self):
        for tail in ("Give the patient any other instructions you think are necessary.",
                     "Take DemoMed 1 tablet by mouth.",
                     "Return immediately if fever goes above 102°F or you faint.",
                     "If your temperature is above 38°C, call the clinic unless the nurse has already called."):
            for language in ("en", "bn"):
                with self.subTest(tail=tail, language=language):
                    source = f"Keep the dressing dry. {tail}"
                    result = rewrite_discharge(source, language)
                    self.assertEqual(result["status"], "needs_review")
                    self.assertEqual(result["output"], "")
                    self.assertEqual(result["source"], source)
                    self.assertTrue(result["issues"])
                    self.assertTrue(result["clinician_review_required"])

    def test_appointment_directions_keep_every_instruction_in_both_languages(self):
        note = "Keep the dressing dry. Bring your appointment letter. Visit the eye clinic on Friday."
        for language, lines in (("en", ["Keep the dressing dry.", "Bring your appointment letter.",
                                        "Visit the eye clinic on Friday."]),
                                ("bn", ["ড্রেসিং শুকনো রাখুন।", "আপনার অ্যাপয়েন্টমেন্টের চিঠিটি সঙ্গে আনুন।",
                                        "শুক্রবার চোখের ক্লিনিকে যান।"])):
            with self.subTest(language=language):
                result = rewrite_discharge(note, language)
                self.assertEqual(result["status"], "draft")
                self.assertEqual(result["output"].splitlines(), lines)
                result = rewrite_discharge(note + " Bring it only if the clinic calls.", language)
                self.assertEqual((result["status"], result["output"]), ("needs_review", ""))

    def test_bengali_calls_preserve_boundary_recipient_and_only_the_stated_urgency(self):
        for source, expected in (
            ("If the drainage bag contains more than 64.50 millilitres, phone the ward nurse.",
             "ড্রেনের ব্যাগে জমা তরলের পরিমাণ 64.50 mL-এর বেশি হলে ওয়ার্ডের নার্সকে ফোন করুন।"),
            ("Ring the on-call nurse right away if the drain output is 22 mL or less.",
             "ড্রেন থেকে বের হওয়া তরলের পরিমাণ 22 mL বা তার কম হলে সঙ্গে সঙ্গে অন-কল নার্সকে ফোন করুন।"),
            ("If the top number of your blood pressure is at least 147 mm Hg, telephone the clinic the same day.",
             "সিস্টোলিক রক্তচাপ (ওপরের সংখ্যা) 147 mmHg বা তার বেশি হলে সেদিনই ক্লিনিকে ফোন করুন।"),
            ("If the upper number on a blood pressure monitor is over 153 mmHg, call the clinic.",
             "সিস্টোলিক রক্তচাপ (ওপরের সংখ্যা) 153 mmHg-এর বেশি হলে ক্লিনিকে ফোন করুন।"),
            ("Call your clinic nurse if your systolic BP falls below 87 mmHg.",
             "সিস্টোলিক রক্তচাপ (ওপরের সংখ্যা) 87 mmHg-এর কম হলে আপনার ক্লিনিকের নার্সকে ফোন করুন।"),
            ("If your temperature exceeds 39.15 degrees Celsius, phone the nurse on call immediately.",
             "তাপমাত্রা 39.15°C-এর বেশি হলে সঙ্গে সঙ্গে অন-কল নার্সকে ফোন করুন।"),
            ("If there is less than 32 mL of fluid in the bag phone the clinic.",
             "ব্যাগে জমা তরলের পরিমাণ 32 mL-এর কম হলে ক্লিনিকে ফোন করুন।"),
            ("Immediately call the clinic nurse if at least 71 mL collects in the drain bag.",
             "ড্রেনের ব্যাগে জমা তরলের পরিমাণ 71 mL বা তার বেশি হলে সঙ্গে সঙ্গে ক্লিনিকের নার্সকে ফোন করুন।"),
        ):
            with self.subTest(source=source):
                result = rewrite_discharge(source, "bn")
                self.assertEqual((result["source"], result["status"], result["output"]), (source, "draft", expected))
                self.assertTrue(result["clinician_review_required"])

    def test_bengali_call_references_use_only_the_preceding_verified_measurement(self):
        for check, target, boundary in (
            ("Record the volume of fluid in your drain bag every evening.", "the amount", "above 44 mL"),
            ("Measure your upper blood pressure number.", "it", "at or below 83 mmHg"),
            ("Check the drain output.", "the reading", "19.0 mL or more"),
        ):
            with self.subTest(check=check):
                condition = f"If {target} is {boundary}, phone the ward nurse."
                result = rewrite_discharge(f"{check} {condition}", "bn")
                self.assertEqual(result["status"], "draft")
                self.assertEqual(len(result["output"].splitlines()), 2)
                self.assertEqual(rewrite_discharge(condition, "bn")["status"], "needs_review")
                self.assertEqual(rewrite_discharge(f"{check} Keep the dressing dry. {condition}", "bn")["output"], "")

    def test_bengali_calls_distinguish_measurement_windows_and_call_deadlines(self):
        for source, expected in (
            ("Call your surgeon within 13 minutes if the drain output is below 34 mL.",
             "ড্রেন থেকে বের হওয়া তরলের পরিমাণ 34 mL-এর কম হলে 13 মিনিটের মধ্যে আপনার সার্জনকে ফোন করুন।"),
            ("When the drain bag contains 53 mL of fluid or more, call the surgical team today.",
             "ড্রেনের ব্যাগে জমা তরলের পরিমাণ 53 mL বা তার বেশি হলে আজই সার্জারি দলকে ফোন করুন।"),
            ("A systolic blood pressure of 163 mm Hg or higher means you should call your surgical team within 2 hours.",
             "সিস্টোলিক রক্তচাপ (ওপরের সংখ্যা) 163 mmHg বা তার বেশি হলে 2 ঘণ্টার মধ্যে আপনার সার্জারি দলকে ফোন করুন।"),
            ("For a temperature of 37.80 C or less, telephone the clinic that day.",
             "তাপমাত্রা 37.80°C বা তার কম হলে সেদিনই ক্লিনিকে ফোন করুন।"),
            ("Phone the surgeon today when your temperature reaches 101.3 F or higher.",
             "তাপমাত্রা 101.3°F বা তার বেশি হলে আজই সার্জনকে ফোন করুন।"),
            ("If your blood pressure’s top number is at most 86 mmHg, then call the surgeon.",
             "সিস্টোলিক রক্তচাপ (ওপরের সংখ্যা) 86 mmHg বা তার কম হলে সার্জনকে ফোন করুন।"),
            ("Call the clinic within 2 hours if the drain produces over 56.0 mL of fluid in 4 hours.",
             "ড্রেন থেকে বের হওয়া তরলের পরিমাণ 4 ঘণ্টায় 56.0 mL-এর বেশি হলে 2 ঘণ্টার মধ্যে ক্লিনিকে ফোন করুন।"),
            ("Call the clinic within 1.5 hours for a temperature of 37.90 Celsius or higher.",
             "তাপমাত্রা 37.90°C বা তার বেশি হলে 1.5 ঘণ্টার মধ্যে ক্লিনিকে ফোন করুন।"),
            ("If 43 mL of drainage or less collects in the drain bag over 80 minutes, call the ward nurse.",
             "ড্রেনের ব্যাগে জমা তরলের পরিমাণ 80 মিনিটে 43 mL বা তার কম হলে ওয়ার্ডের নার্সকে ফোন করুন।"),
        ):
            with self.subTest(source=source):
                result = rewrite_discharge(source, "bn")
                self.assertEqual((result["source"], result["status"], result["output"]), (source, "draft", expected))

    def test_bengali_call_deadlines_need_an_explicit_value_unit_and_supported_trigger(self):
        for source in (
            "Call your surgeon within 12 if the drain output is below 34 mL.",
            "Call your surgeon within 0 minutes if the drain output is below 34 mL.",
            "Call your surgeon within 12 minutes every hour if the drain output is below 34 mL.",
            "Call your surgeon immediately within 12 minutes if the drain output is below 34 mL.",
            "If the drain output is below 34 mL for two checks, call your surgeon today.",
            "If the drain bag contains 34 mL of fluid or more over 4 hours, call the surgical team.",
            "If your temperature is over 38 C during 4 hours, call the clinic.",
            "If the reading is over 38 C, call the surgeon within 4 hours.",
            "A blood pressure of 163 mmHg or higher means you should call the clinic.",
            "A systolic blood pressure of 163 mmHg means you should call the clinic.",
            "A systolic blood pressure of 163 mmHg or higher means you should wait to call the clinic.",
        ):
            with self.subTest(source=source):
                result = rewrite_discharge("Keep the dressing dry. " + source, "bn")
                self.assertEqual((result["status"], result["output"]), ("needs_review", ""))

    def test_bengali_named_recipients_and_explicit_measurements(self):
        for source, expected in (
            ("For a body temperature above 39.1 C, phone the urology clinic straight away.",
             "তাপমাত্রা 39.1°C-এর বেশি হলে সঙ্গে সঙ্গে ইউরোলজি ক্লিনিকে ফোন করুন।"),
            ("Call the transplant specialist nurse that same day for a temperature below 36.1 C.",
             "তাপমাত্রা 36.1°C-এর কম হলে সেদিনই ট্রান্সপ্লান্ট বিশেষজ্ঞ নার্সকে ফোন করুন।"),
            ("Take your temperature at bedtime. If it is at least 38.05 C, call your home-care nurse.",
             "শুতে যাওয়ার সময় শরীরের তাপমাত্রা মাপুন।\nতাপমাত্রা 38.05°C বা তার বেশি হলে আপনার হোম কেয়ার নার্সকে ফোন করুন।"),
            ("Use an upper-arm cuff to check your blood pressure. If the top number is below 85 mmHg, phone the cardiac team.",
             "বাহুর ওপরের অংশে কাফ লাগিয়ে রক্তচাপ মাপুন।\nসিস্টোলিক রক্তচাপ (ওপরের সংখ্যা) 85 mmHg-এর কম হলে হৃদ্‌রোগ দলকে ফোন করুন।"),
            ("If the catheter bag contains above 67 mL, phone the surgical ward.",
             "ক্যাথেটারের ব্যাগে জমা তরলের পরিমাণ 67 mL-এর বেশি হলে সার্জারি ওয়ার্ডে ফোন করুন।"),
            ("If the catheter bag contains 67 mL of urine or less, phone the urology ward nurse.",
             "ক্যাথেটারের ব্যাগে জমা প্রস্রাবের পরিমাণ 67 mL বা তার কম হলে ইউরোলজি ওয়ার্ডের নার্সকে ফোন করুন।"),
            ("If you pass less than 79 mL of urine in 3 hours, call the renal team.",
             "নির্গত প্রস্রাবের পরিমাণ 3 ঘণ্টায় 79 mL-এর কম হলে কিডনি দলকে ফোন করুন।"),
            ("If the amount of urine in the urine bag is over 94 mL, call the transplant clinic.",
             "প্রস্রাবের ব্যাগে জমা প্রস্রাবের পরিমাণ 94 mL-এর বেশি হলে ট্রান্সপ্লান্ট ক্লিনিকে ফোন করুন।"),
            ("For a temperature above 39.6 C, phone Dr. Basu today. Keep the dressing dry.",
             "তাপমাত্রা 39.6°C-এর বেশি হলে আজই ডাক্তার Basu-কে ফোন করুন।\nড্রেসিং শুকনো রাখুন।"),
            ("Call Nurse Karim within 9 minutes if the drain output is over 65 mL.",
             "ড্রেন থেকে বের হওয়া তরলের পরিমাণ 65 mL-এর বেশি হলে 9 মিনিটের মধ্যে নার্স Karim-কে ফোন করুন।"),
        ):
            with self.subTest(source=source):
                result = rewrite_discharge(source, "bn")
                self.assertEqual((result["status"], result["output"]), ("draft", expected))

    def test_bengali_keeps_service_names_roles_and_call_times(self):
        for source, expected in (
            ("If your temperature is over 38 C, call the Willow Grove Clinic today.",
             "তাপমাত্রা 38°C-এর বেশি হলে আজই Willow Grove ক্লিনিকে ফোন করুন।"),
            ("If your temperature is over 38 C, call St Mary's LakeSide West-Bank Clinic.",
             "তাপমাত্রা 38°C-এর বেশি হলে St Mary's LakeSide West-Bank ক্লিনিকে ফোন করুন।"),
            ("Call within the next 12 minutes your Cedar surgical team if your temperature is over 38 C.",
             "তাপমাত্রা 38°C-এর বেশি হলে 12 মিনিটের মধ্যে আপনার Cedar সার্জারি দলকে ফোন করুন।"),
            ("If your temperature is over 38 C, within 2 hours, phone the on-call nurse at Oak Road Clinic.",
             "তাপমাত্রা 38°C-এর বেশি হলে 2 ঘণ্টার মধ্যে Oak Road ক্লিনিকের অন-কল নার্সকে ফোন করুন।"),
            ("Call the Elm Clinic nurse right away if your temperature is over 38 C.",
             "তাপমাত্রা 38°C-এর বেশি হলে সঙ্গে সঙ্গে Elm ক্লিনিকের নার্সকে ফোন করুন।"),
            ("If your temperature is over 38 C, phone your specialist nurse at Elm Clinic now.",
             "তাপমাত্রা 38°C-এর বেশি হলে এখনই Elm ক্লিনিকে থাকা আপনার বিশেষজ্ঞ নার্সকে ফোন করুন।"),
            ("A temperature above 38 °C is your cue to phone Nurse Jaya within 30 minutes.",
             "তাপমাত্রা 38 °C-এর বেশি হলে 30 মিনিটের মধ্যে নার্স Jaya-কে ফোন করুন।"),
            ("Within 15 minutes, phone the Elm Team if the drain produces over 40 mL of fluid in 3 hours.",
             "ড্রেন থেকে বের হওয়া তরলের পরিমাণ 3 ঘণ্টায় 40 mL-এর বেশি হলে 15 মিনিটের মধ্যে Elm দলকে ফোন করুন।"),
        ):
            with self.subTest(source=source):
                result = rewrite_discharge(source, "bn")
                self.assertEqual((result["status"], result["output"]), ("draft", expected))

    def test_bengali_call_clock_preserves_bound_day_and_digits(self):
        for source, expected_time in (
            ("If your temperature is over 38 C, phone Elm Clinic by noon.", "দুপুরের মধ্যে"),
            ("Before 8 pm, phone Elm Clinic if your temperature is over 38 C.", "রাত 8টার আগে"),
            ("Phone Elm Clinic by 5 pm if your temperature is over 38 C.", "বিকেল 5টার মধ্যে"),
            ("Phone Elm Clinic by 04:30 p.m. tomorrow if your temperature is over 38 C.",
             "আগামীকাল বিকেল 04:30টার মধ্যে"),
            ("Phone Elm Clinic before 4:30 p.m. if your temperature is over 38 C.", "বিকেল 4:30টার আগে"),
            ("If your temperature is over 38 C, at 08:05, phone Elm Clinic.", "08:05-এ"),
            ("If your temperature is over 38 C, phone Elm Clinic today before 21:45.", "আজ 21:45-এর আগে"),
            ("If your temperature is over 38 C, phone Elm Clinic by tomorrow at 09:00 am.", "আগামীকাল সকাল 09:00টার মধ্যে"),
        ):
            with self.subTest(source=source):
                result = rewrite_discharge(source, "bn")
                self.assertEqual((result["status"], result["output"]),
                                 ("draft", f"তাপমাত্রা 38°C-এর বেশি হলে {expected_time} Elm ক্লিনিকে ফোন করুন।"))
        note = "If the drain produces over 46 mL of fluid in 3 hours, call Elm Clinic by 4:30 p.m. Keep the dressing dry."
        self.assertEqual(rewrite_discharge(note, "bn")["output"],
                         "ড্রেন থেকে বের হওয়া তরলের পরিমাণ 3 ঘণ্টায় 46 mL-এর বেশি হলে বিকেল 4:30টার মধ্যে Elm ক্লিনিকে ফোন করুন।\nড্রেসিং শুকনো রাখুন।")

    def test_bengali_ambiguous_call_clocks_withhold_the_whole_note(self):
        for clock in ("by 5", "before 12 am tomorrow", "by 5 or 6 pm", "by 24:00", "at 9:70 pm",
                      "by 14 pm", "before 08:00 and 12:00", "today at 8 pm tomorrow", "by 4 pm EST"):
            with self.subTest(clock=clock):
                source = f"Keep the dressing dry. If your temperature is over 38 C, call Elm Clinic {clock}."
                result = rewrite_discharge(source, "bn")
                self.assertEqual((result["status"], result["output"]), ("needs_review", ""))

    def test_bengali_unresolved_names_qualifiers_and_deadlines_withhold_note(self):
        for action in (
            "call the Nearest Available Clinic", "call the Elm Clinic And Cedar Clinic",
            "call the On Call Team", "call the Severe Fever Clinic", "call the Nearby Clinic",
            "call the On-Call Clinic", "call the SoonAfter Clinic", "call the nurse at Hill..View Clinic",
            "call Today Clinic", "call the Tomorrow Morning Clinic", "never phone Cedar Clinic",
            "call Cedar Clinic only if you feel weak", "call the on-call nurse at Cedar Clinic nurse",
            "call the nurse at Cedar Team", "call within 15 minutes Cedar Clinic tomorrow",
            "within 15 minutes, call Cedar Clinic within 2 hours", "call now the Elm Clinic today",
        ):
            with self.subTest(action=action):
                source = "Keep the dressing dry. A temperature above 38 C is your cue to " + action + "."
                result = rewrite_discharge(source, "bn")
                self.assertEqual((result["source"], result["status"], result["output"]), (source, "needs_review", ""))

    def test_bengali_rejects_ambiguous_bag_contents_and_pressure_readings(self):
        for source in (
            "If the fluid remaining in the bladder is above 67 mL, phone the urology clinic.",
            "If the urine from the catheter bag is above 67 mL, phone the urology clinic.",
            "If you pass less than 67 mL in 3 hours, call the clinic.",
            "Check your blood pressure using an upper-arm cuff. If it is over 154 mmHg, call the heart clinic.",
            "Check your temperature at bedtime. If the upper number is over 154 mmHg, call the heart clinic.",
            "If the upper number is over 154 mmHg, call the heart clinic.",
            "For a body temperature above 39.1 C, phone the urology clinic or the surgical ward.",
            "For a body temperature above 39.1 C after meals, phone the heart clinic that same day.",
            "If the drain output is over 65 mL, call Nurse Tomorrow.",
            "If the drain output is over 65 mL, call Dr. Basu and the ward nurse.",
            "If the drain output is over 65 mL, call Karim.",
        ):
            with self.subTest(source=source):
                result = rewrite_discharge(source, "bn")
                self.assertEqual((result["status"], result["output"]), ("needs_review", ""))

    def test_unverified_call_detail_withholds_entire_bengali_draft(self):
        for instruction in (
            "If the drain bag contains at least 48 mmHg, call the ward nurse.",
            "If the drain output is more than 48, call the ward nurse.",
            "If the reading is more than 48 mL, call the ward nurse.",
            "If your blood pressure is over 158 mmHg, call the clinic.",
            "If your diastolic blood pressure is over 92 mmHg, call the clinic.",
            "If the lower number on a blood pressure monitor is over 93 mmHg, call the clinic.",
            "If the diastolic reading displayed on your BP monitor is below 52 mmHg, call the clinic.",
            "Check your temperature. If it is below 90 mmHg, phone the ward nurse.",
            "Check your systolic BP. If the reading is over 38°C, phone the clinic.",
            "Check the fluid in the bag. If it is above 17 mL, call the ward nurse.",
            "Record the drainage from the drain. If it is above 17 mL, call the ward nurse.",
            "Record your fever. If it is above 38°C, call the ward nurse.",
            "If the amount of fluid from the drain bag is above 17 mL, call the ward nurse.",
            "If the volume emptied from the drain bag is above 17 mL, call the ward nurse.",
            "If the drain bag contains at least 48 mL in two hours, call the ward nurse.",
            "If the drain bag contains at least 48 mL, call the ward nurse before breakfast.",
            "If the drain bag contains at least 48 mL, call the transport desk.",
            "If the drain bag contains at least 48 mL, do not call the clinic.",
            "If the drain bag contains at least 48 mL, immediately call the clinic that day.",
            "If the drain bag contains at least 48 mL, return immediately.",
            "If you cannot swallow, telephone the ward nurse that day.",
            "If your systolic pressure is over 158 mmHg or you feel dizzy, phone the ward nurse.",
            "Phone the ward nurse unless the drain bag contains at least 48 mL.",
        ):
            with self.subTest(instruction=instruction):
                source = f"Do not remove the dressing. {instruction}"
                result = rewrite_discharge(source, "bn")
                self.assertEqual((result["source"], result["status"], result["output"]), (source, "needs_review", ""))

    def test_input_validation(self):
        for value, language in (("", "en"), ("Keep the dressing dry.", "fr"), ("a" * 6000, "bn"), (None, "en")):
            with self.subTest(language=language):
                self.assertEqual(rewrite_discharge(value, language)["status"], "invalid")


class MeasurementContextTests(unittest.TestCase):
    def test_measurement_time_and_deadline_both_survive(self):
        cases = (
            ("Take your temperature upon waking. If it is under 36.10 C, call Ash Hill Clinic before 9:05 that morning.",
             "ঘুম থেকে ওঠার সময় শরীরের তাপমাত্রা মাপুন।\nতাপমাত্রা 36.10°C-এর কম হলে সেদিন সকাল 9:05টার আগে Ash Hill ক্লিনিকে ফোন করুন।"),
            ("At 08:20, measure your blood pressure. If the top number is 149 mmHg or more, call Amber Vale Team by 11:15 that morning.",
             "08:20-এ রক্তচাপ মাপুন।\nসিস্টোলিক রক্তচাপ (ওপরের সংখ্যা) 149 mmHg বা তার বেশি হলে সেদিন সকাল 11:15টার মধ্যে Amber Vale দলকে ফোন করুন।"),
            ("If an afternoon temperature reading is at least 38.20 C, call the ward within 1.5 hours of that measurement.",
             "বিকেলে মাপা তাপমাত্রা 38.20°C বা তার বেশি হলে মাপার সময় থেকে 1.5 ঘণ্টার মধ্যে ওয়ার্ডে ফোন করুন।"),
            ("Call the clinic by 17:20 the same day if your temperature is over 38.25 C when you measure it at 4 pm.",
             "বিকেল 4টায় মাপা তাপমাত্রা 38.25°C-এর বেশি হলে সেদিন 17:20-এর মধ্যে ক্লিনিকে ফোন করুন।"),
            ("If the top number of your blood pressure (the systolic pressure) is below 91 mmHg after sitting quietly for 7 minutes, call the ward.",
             "7 মিনিট চুপচাপ বসে থাকার পর সিস্টোলিক রক্তচাপ (ওপরের সংখ্যা) 91 mmHg-এর কম হলে ওয়ার্ডে ফোন করুন।"),
            ("If your temperature reaches 39.40 C or higher at any time, call the clinic immediately.",
             "যেকোনো সময় তাপমাত্রা 39.40°C বা তার বেশি হলে সঙ্গে সঙ্গে ক্লিনিকে ফোন করুন।"),
        )
        for source, expected in cases:
            with self.subTest(source=source):
                result = rewrite_discharge(source, "bn")
                self.assertEqual((result["status"], result["output"]), ("draft", expected))

    def test_drain_total_and_collection_clocks_stay_with_their_action(self):
        source = ("Total the drainage collected from the drain from 7:20 a.m. to noon. "
                  "Call Amber Vale Team before 2:35 pm the same day if the total is at most 46.5 mL.")
        expected = ("সকাল 7:20টা থেকে দুপুর পর্যন্ত ড্রেন থেকে বের হওয়া তরলের মোট পরিমাণ হিসাব করুন।\n"
                    "ড্রেন থেকে বের হওয়া তরলের মোট পরিমাণ 46.5 mL বা তার কম হলে সেদিন দুপুর 2:35টার আগে Amber Vale দলকে ফোন করুন।")
        self.assertEqual(rewrite_discharge(source, "bn")["output"], expected)
        source = "For your drain, phone the ward if more than 49 mL collects between 15:15 and 20:05."
        self.assertEqual(rewrite_discharge(source, "bn")["output"],
                         "ড্রেন থেকে বের হওয়া তরলের পরিমাণ 15:15 থেকে 20:05 পর্যন্ত 49 mL-এর বেশি হলে ওয়ার্ডে ফোন করুন।")

    def test_same_day_call_deadlines_must_allow_the_measurement_to_finish(self):
        check = "At 08:30, measure your blood pressure. "
        bp_call = "If the upper number is below 91 mmHg, phone the ward "
        temperature = "If your temperature is above 38.1 C when you check it at noon, call the ward "
        total = "Add up the fluid collected from your drain between 12:00 and 16:00. "
        for source in (
            check + bp_call + "before 08:30 that morning.",
            check + bp_call + "by 8:25 am that morning.",
            temperature + "before noon the same day.",
            temperature + "at 11:59 am the same day.",
            total + "If the total is over 50 mL, call the ward by 13:05 the same day.",
            "Call the ward before 14:00 the same day if the drain collects over 50 mL between noon and 16:00.",
            "If an evening temperature reading is over 38.1 C, call the clinic by 09:45 that morning.",
            "Measure your temperature at 9:20 in the evening. If it is over 39 C, call the ward by 20:15 the same day.",
        ):
            with self.subTest(source=source):
                result = rewrite_discharge("Keep the dressing dry. " + source, "bn")
                self.assertEqual((result["status"], result["output"]), ("needs_review", ""))
        for source in (
            check + bp_call + "by 08:30 that morning.",
            check + bp_call + "before 8:31 am that morning.",
            temperature + "at noon the same day.",
            temperature + "before 11:00 tomorrow.",
            temperature + "by 11:00.",
            total + "If the total is over 50 mL, call the ward by 16:00 the same day.",
            "At 18:00, measure your blood pressure. If your temperature is over 38 C, call the ward before noon the same day.",
        ):
            with self.subTest(source=source):
                self.assertEqual(rewrite_discharge(source, "bn")["status"], "draft")

    def test_unresolved_time_and_measurement_modifiers_withhold_the_entire_note(self):
        for source in (
            "Call the ward if the total is over 58 mL.",
            "Total the fluid collected from the drain from 10:10 to 14:30. Rest for 2 days. Call the ward if the total is over 58 mL.",
            "Add up the fluid collected from your drain between 23:15 and 02:10.",
            "Add up the fluid collected from your drain from 8 to 10.",
            "If your drain collects over 64 mL between 14:00 to 18:00, call the ward.",
            "If your drain collects over 64 mL in 2 hours between 14:00 and 18:00, call the ward.",
            "If your drain collects over 64 mL between 14:00 and 18:00 on alternate days, call the ward.",
            "If your temperature is over 38.4 C between 12:00 and 14:00, call the clinic.",
            "If your temperature is over 38.4 C, call the ward before 18:00 that morning.",
            "If your temperature is over 38.4 C, call the ward by 4 pm that morning.",
            "If your temperature is over 38.4 C, call the ward within 12 minutes of your second reading.",
            "For the drain, call the ward if your temperature is over 38.2 C.",
            "At 8, check your blood pressure.",
            "If the top number of your blood pressure (the diastolic pressure) is under 90 mmHg, call the clinic.",
            "If the systolic pressure is under 91 mmHg after standing for 5 minutes, call the clinic.",
            "If your temperature is over 38.4 C after sitting quietly for 5 minutes, call the clinic.",
            "If an evening temperature reading is over 38.4 C when you check it at noon, call the ward.",
        ):
            with self.subTest(source=source):
                result = rewrite_discharge("Keep the dressing dry. " + source, "bn")
                self.assertEqual((result["status"], result["output"]), ("needs_review", ""))

    def test_check_record_and_log_keep_the_schedule_and_boundary(self):
        for first, condition, schedule, measured, action, boundary in (
            ("Take your temperature before bed.", "If it is above 38.15 C, call the clinic.",
             "শুতে যাওয়ার আগে", "তাপমাত্রা", "মাপুন", "38.15°C-এর বেশি"),
            ("Keep a record of your blood pressure readings.", "Phone the ward if the upper number reaches 157 mmHg or more.",
             "", "রক্তচাপের রিডিংগুলো", "লিখে রাখুন", "157 mmHg বা তার বেশি"),
            ("Log your blood pressure twice a day.", "If the top number equals 94 mm Hg, phone the surgeon.",
             "দিনে দুবার", "রক্তচাপ", "লিখে রাখুন", "94 mmHg-এর সমান"),
            ("Check and record your temperature every 5 hours.", "Call the clinic if that reading is below 36.50 C.",
             "5 ঘণ্টা অন্তর", "তাপমাত্রা", "মেপে লিখে রাখুন", "36.50°C-এর কম"),
        ):
            with self.subTest(first=first):
                source = f"{first} {condition}"
                result = rewrite_discharge(source, "bn")
                self.assertEqual((result["source"], result["status"]), (source, "draft"))
                check, trigger = result["output"].splitlines()
                for detail in (schedule, measured, action):
                    self.assertIn(detail, check)
                self.assertIn(boundary, trigger)

    def test_collection_windows_keep_scope_and_collection_distinct_from_call_deadline(self):
        check = "Check how much fluid is in the drain bag at noon."
        for condition, interval, amount in (
            ("the total drainage for the previous 9 hours is at least 83 mL", "গত 9 ঘণ্টায়", "83 mL বা তার বেশি"),
            ("more than 78 mL drains into the bag in any 6-hour period", "যেকোনো 6 ঘণ্টার সময়কালে", "78 mL-এর বেশি"),
            ("more than 78 mL drains into the bag over a rolling 6-hour window", "চলমান 6 ঘণ্টার সময়কালে", "78 mL-এর বেশি"),
            ("more than 78 mL drains into the bag in 6 hours", "6 ঘণ্টায়", "78 mL-এর বেশি"),
        ):
            with self.subTest(condition=condition):
                result = rewrite_discharge(f"{check} Call Dr Sen within 12 minutes if {condition}.", "bn")
                self.assertEqual(result["status"], "draft")
                first, call = result["output"].splitlines()
                self.assertEqual(first, "দুপুরে ড্রেনের ব্যাগে জমা তরলের পরিমাণ মাপুন।")
                for detail in ("ড্রেনের ব্যাগে", interval, amount, "12 মিনিটের মধ্যে ডাক্তার Sen-কে ফোন করুন"):
                    self.assertIn(detail, call)
                if "total" in condition:
                    self.assertIn("মোট", call)

    def test_semicolon_with_an_explicit_conditional(self):
        first = "Check your temperature at bedtime"
        for followup in ("if it is over 38.3 C, call the ward", "phone Dr. Basu if it is under 35.9 C"):
            with self.subTest(followup=followup):
                source = f"{first}; {followup}."
                separate = rewrite_discharge(f"{first}. {followup}.", "bn")
                self.assertEqual(separate["status"], "draft")
                self.assertEqual(rewrite_discharge(source, "bn")["output"], separate["output"])
                self.assertEqual(rewrite_discharge(source, "en")["status"], "needs_review")
        source = "If your temperature is above 38.1 C, call the ward; rest for 3 days."
        self.assertEqual(rewrite_discharge(source, "bn")["output"], "")

    def test_unresolved_or_incomplete_measurement_withholds_every_instruction(self):
        for instructions in (
            "Record your blood pressure readings. Call the clinic if it is at least 151 mmHg.",
            "Log your temperature daily. Call the clinic if the upper number is below 91 mmHg.",
            "Log your blood pressure. Call the clinic if the top number reaches 151 mmHg.",
            "Log your blood pressure. Call the clinic if the top number reaches 151 or more.",
            "Record the urine output. Call the ward if the total drainage for the last 3 hours exceeds 77 mL.",
            "Check how much fluid is in the drain bag. Rest for 2 days. Call the ward if the total drainage is above 67 mL.",
            "Check your temperature every 0 hours.",
            "Call the ward if the drain bag contains at least 81 mL in any 3-hour window.",
            "Call the ward if the total drain output is at least 81 mL for 3 hours.",
            "Call the ward if more than 23 mL drains into the bag in any 0-hour period.",
        ):
            with self.subTest(instructions=instructions):
                result = rewrite_discharge(f"Keep the dressing dry. {instructions}", "bn")
                self.assertEqual((result["status"], result["output"]), ("needs_review", ""))


if __name__ == "__main__":
    unittest.main()
