import unittest

from clinical import rewrite_discharge


class BengaliDeadlineGapTests(unittest.TestCase):
    reading = "Check your temperature at 9:10 tonight. "
    call = "If it is above 38.3 degrees Celsius, call the ward "

    def test_today_in_each_supported_position_checks_the_reading_time(self):
        for deadline in ("before 09:00 today", "today before 09:00", "before today at 09:00",
                         "before 9:10 pm today"):
            with self.subTest(deadline=deadline):
                note = self.reading + self.call + deadline + "."
                result = rewrite_discharge(note, "bn")
                self.assertEqual((result["status"], result["output"], result["source"]),
                                 ("needs_review", "", note))

    def test_deadline_checks_the_timed_condition_or_its_measurement(self):
        for source in (
            "If your temperature is above 38 C when you check it at 4 pm, call the ward by today at 10 am.",
            "Check your temperature tonight. " + self.call + "before 09:00 today.",
            "Check your temperature this evening. " + self.call + "by 09:00 today.",
            "If an afternoon temperature reading is over 38 C, call the ward before noon today.",
            "If an evening temperature reading is over 38 C, call the ward at noon today.",
        ):
            with self.subTest(source=source):
                result = rewrite_discharge(source, "bn")
                self.assertEqual((result["status"], result["output"]), ("needs_review", ""))

    def test_later_and_inclusive_deadlines_preserve_their_wording(self):
        for deadline, expected in (
            ("by 21:10 today", "আজ 21:10-এর মধ্যে"),
            ("today at 21:10", "আজ 21:10-এ"),
            ("before today at 21:11", "আজ 21:11-এর আগে"),
            ("before 09:00 tomorrow", "আগামীকাল 09:00-এর আগে"),
            ("before 09:00", "09:00-এর আগে"),
        ):
            with self.subTest(deadline=deadline):
                result = rewrite_discharge(self.reading + self.call + deadline + ".", "bn")
                self.assertEqual(result["status"], "draft")
                self.assertIn(expected, result["output"])

    def test_time_from_another_measurement_is_not_the_deadline_anchor(self):
        note = ("Check your temperature at 9:10 tonight. "
                "If the top number of your blood pressure is over 141 mmHg, call the ward before 09:00 today.")
        self.assertEqual(rewrite_discharge(note, "bn")["status"], "draft")
