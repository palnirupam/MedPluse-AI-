import unittest

from clinical import rewrite_discharge


class WoundDischargeTests(unittest.TestCase):
    def test_wound_care_and_conditional_return(self):
        note = ("Keep the surgical wound clean and dry. "
                "Return to the hospital immediately if you experience high fever, severe pain, or swelling.")
        expected = {
            "en": "Keep the surgical wound clean and dry.\n"
                  "Go back to the hospital right away if you have high fever, severe pain, or swelling.",
            "bn": "অস্ত্রোপচারের ক্ষতটি পরিষ্কার ও শুকনো রাখুন।\n"
                  "উচ্চ জ্বর, তীব্র ব্যথা বা ফোলা হলে সঙ্গে সঙ্গে হাসপাতালে ফিরে আসুন।",
        }
        for language, draft in expected.items():
            with self.subTest(language=language):
                result = rewrite_discharge(note, language)
                self.assertEqual((result["status"], result["output"]), ("draft", draft))
        self.assertEqual(rewrite_discharge(expected["en"], "en")["output"], expected["en"])

    def test_specific_site_and_requested_care(self):
        for source, expected in (
            ("Keep your wound dry.", "আপনার ক্ষতটি শুকনো রাখুন।"),
            ("Maintain the surgical incision dry and clean.", "অস্ত্রোপচারের কাটার স্থানটি শুকনো ও পরিষ্কার রাখুন।"),
            ("Keep the wound clean.", "ক্ষতটি পরিষ্কার রাখুন।"),
        ):
            with self.subTest(note=source):
                self.assertEqual(rewrite_discharge(source, "bn")["output"], expected)

    def test_order_connective_severity_and_onset(self):
        for condition, expected in (
            ("if you develop swelling or severe pain", "ফোলা বা তীব্র ব্যথা দেখা দিলে"),
            ("if you have pain and swelling", "ব্যথা ও ফোলা থাকলে"),
            ("if you have a high fever", "উচ্চ জ্বর থাকলে"),
            ("if you experience swelling, fever or pain", "ফোলা, জ্বর বা ব্যথা হলে"),
            ("if you have severe pain or swelling or fever", "তীব্র ব্যথা, ফোলা বা জ্বর থাকলে"),
        ):
            for source in (f"Return to hospital at once {condition}.",
                           f"{condition.capitalize()}, return immediately to the hospital."):
                with self.subTest(note=source):
                    self.assertEqual(rewrite_discharge(source, "bn")["output"],
                                     expected + " সঙ্গে সঙ্গে হাসপাতালে ফিরে আসুন।")
                    self.assertEqual(rewrite_discharge(source, "en")["output"],
                                     f"Go back to the hospital right away {condition.replace('experience', 'have')}.")

    def test_unknown_qualifier_or_different_action_withholds_entire_note(self):
        for tail in (
            "Keep the surgical wound clean and dry until Friday.",
            "Do not keep the surgical wound dry.",
            "Keep the surgical wound clean or dry.",
            "Return to the hospital immediately if you have a high fever and severe pain or swelling.",
            "Return to the hospital immediately if you have fever, swelling.",
            "Return to the hospital immediately if you have no swelling.",
            "Return to the hospital immediately if you have persistent severe pain.",
            "Return to the hospital immediately if you have swelling only in the left leg.",
            "Return to the hospital immediately if you have high fever, severe pain, or no swelling.",
            "Return to the hospital tomorrow if you experience swelling.",
            "If you experience swelling, call the hospital immediately.",
        ):
            for language in ("en", "bn"):
                with self.subTest(tail=tail, language=language):
                    note = "Keep the dressing dry. " + tail
                    result = rewrite_discharge(note, language)
                    self.assertEqual((result["source"], result["status"], result["output"]),
                                     (note, "needs_review", ""))
