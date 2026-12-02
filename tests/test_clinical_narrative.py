import unittest

from clinical_narrative import rewrite_narrative


class ClinicalNarrativeTests(unittest.TestCase):
    def test_bariatric_liquid_goal_and_independent_activity_remain_complete(self):
        source = ("She will maintain bariatric clear liquids at home, goal 72 ounces per day, "
                  "maintain activity at home, but no heavy lifting or straining")
        self.assertEqual(rewrite_narrative(source, "en"),
                         "At home, continue bariatric clear liquids. Aim for 72 ounces each day.\n"
                         "Stay active at home, but do not lift heavy things or strain.")
        self.assertEqual(rewrite_narrative(source, "bn"),
                         "বাড়িতে ব্যারিয়াট্রিক স্বচ্ছ তরল খাবার চালিয়ে যান। প্রতিদিন 72 ounces নেওয়ার লক্ষ্য রাখুন।\n"
                         "বাড়িতে চলাফেরা করুন, তবে ভারী জিনিস তুলবেন না বা জোর খাটাবেন না।")

    def test_shower_start_and_reviewed_care_do_not_invent_a_care_instruction(self):
        source = "Can shower starting tomorrow, drain site care and wound care reviewed"
        self.assertEqual(rewrite_narrative(source, "en"),
                         "You may shower starting tomorrow.\nCare of the drain site and wound has been reviewed.")
        self.assertEqual(rewrite_narrative(source, "bn"),
                         "আগামীকাল থেকে গোসল করতে পারেন।\nড্রেন বসানোর জায়গা ও ক্ষতের যত্ন নিয়ে আলোচনা করা হয়েছে।")

    def test_liquid_course_preserves_stages_duration_and_tolerance(self):
        for duration in ("3", "8"):
            source = f"Liquid diet x{duration} days, then advance to pureed and soft as tolerated"
            self.assertEqual(rewrite_narrative(source, "en"),
                             f"Have a liquid diet for {duration} days. Then move to pureed and soft foods as much as you can tolerate.")
            self.assertEqual(rewrite_narrative(source, "bn"),
                             f"{duration} দিন তরল খাবার খান। তারপর যতটা সহ্য হয় ততটা পিউরি করা ও নরম খাবার শুরু করুন।")

    def test_lifting_restriction_preserves_limit_duration_and_comparison(self):
        for source in ("No heavy lifting, greater than 12 pounds x5 weeks",
                       "He is not to engage in any heavy lifting greater than 12 pounds for 5 weeks"):
            self.assertEqual(rewrite_narrative(source, "en"),
                             "Do not lift heavy things weighing more than 12 pounds for 5 weeks.")
            self.assertEqual(rewrite_narrative(source, "bn"),
                             "12 pounds-এর বেশি ওজনের ভারী জিনিস 5 সপ্তাহ তুলবেন না।")

    def test_strenuous_activity_and_mobility_are_both_kept(self):
        source = "not engage in any strenuous activity, but maintain mobility"
        self.assertEqual(rewrite_narrative(source, "en"),
                         "Do not do strenuous activity, but keep moving around.")
        self.assertEqual(rewrite_narrative(source, "bn"),
                         "কঠিন পরিশ্রমের কাজ করবেন না, তবে চলাফেরা চালিয়ে যান।")

    def test_plural_wounds_followup_and_reference_only_medicines(self):
        cases = (
            ("keep her wounds clean and dry", "Keep your wounds clean and dry.", "আপনার ক্ষতগুলো পরিষ্কার ও শুকনো রাখুন।"),
            ("follow up in my office in 3 weeks for postoperative evaluation",
             "See your clinician in their office in 3 weeks for a check after surgery.",
             "অস্ত্রোপচারের পর পরীক্ষা করাতে 3 সপ্তাহ পরে চিকিৎসকের চেম্বারে যান।"),
            ("He can resume his medications per med rec sheets",
             "You may restart your medicines as listed on the medication reconciliation sheets.",
             "ওষুধের সমন্বয় তালিকার পাতাগুলোতে যেভাবে লেখা আছে সেভাবে আপনার ওষুধ আবার শুরু করতে পারেন।"),
            ("Resume your medications per med rec sheets",
             "Restart your medicines as listed on the medication reconciliation sheets.",
             "ওষুধের সমন্বয় তালিকার পাতাগুলোতে যেভাবে লেখা আছে সেভাবে আপনার ওষুধ আবার শুরু করুন।"),
        )
        for source, english, bengali in cases:
            with self.subTest(source=source):
                self.assertEqual(rewrite_narrative(source, "en"), english)
                self.assertEqual(rewrite_narrative(source, "bn"), bengali)

    def test_driving_needs_its_complete_linked_clearance_instruction(self):
        for source in ("No driving for 1 to 2 weeks",
                       "She must be able to stop in an emergency and be off narcotic pain medicine"):
            for language in ("en", "bn"):
                self.assertIsNone(rewrite_narrative(source, language))

    def test_complete_driving_pair_preserves_both_clearance_conditions_and_range(self):
        for subject, medicine in (("He", "narcotics"), ("She", "narcotic pain medicine"),
                                  ("The patient", "narcotic meds")):
            for ending in ("", " before driving"):
                source = (f"No driving for 3 to 6 days. {subject} must be able to stop in an emergency "
                          f"and be off {medicine}{ending}")
                with self.subTest(source=source):
                    english = rewrite_narrative(source, "en")
                    bengali = rewrite_narrative(source, "bn")
                    self.assertIsNotNone(english)
                    self.assertIsNotNone(bengali)
                    self.assertIn("Do not drive for 3 to 6 days.", english)
                    self.assertIn("stop in an emergency and not be taking", english)
                    self.assertIn("3 থেকে 6 দিন", bengali)
                    self.assertIn("জরুরি অবস্থায়", bengali)
                    self.assertIn("নিচ্ছেন না", bengali)

    def test_complete_driving_pair_can_keep_coordinated_activity_limits(self):
        source = ("No driving for 2 to 4 weeks. She must be able to stop in an emergency and be off "
                  "narcotic meds, no strenuous activity, but she needs to maintain mobility")
        for language in ("en", "bn"):
            output = rewrite_narrative(source, language)
            self.assertIsNotNone(output)
            activity = rewrite_narrative("not engage in any strenuous activity, but maintain mobility", language)
            self.assertTrue(output.endswith(activity))

    def test_named_diet_reference_retains_duration_permission_and_shower(self):
        source = "Clear liquid diet x36 hours and he can return to his SamplePlan diet, he may shower"
        self.assertEqual(rewrite_narrative(source, "en"),
                         "Have a clear liquid diet for 36 hours. Then you may return to your SamplePlan diet. "
                         "You may shower.")
        self.assertEqual(rewrite_narrative(source, "bn"),
                         "36 ঘণ্টা স্বচ্ছ তরল খাবার খান। তারপর আপনার SamplePlan খাদ্যতালিকায় ফিরতে পারেন। "
                         "গোসল করতে পারেন।")

    def test_recognized_diet_name_can_preserve_a_source_reference(self):
        source = "Clear liquid diet x84 hours and she can return to her Medifast, she may shower"
        for language in ("en", "bn"):
            output = rewrite_narrative(source, language)
            self.assertIsNotNone(output)
            self.assertIn("Medifast", output)
            self.assertIn("84", output)

    def test_driving_and_named_diet_unknowns_cannot_be_detached(self):
        sources = (
            "No driving for 6 to 3 days. He must be able to stop in an emergency and be off narcotics",
            "No driving for 0 to 3 days. He must be able to stop in an emergency and be off narcotics",
            "No driving for 3 to 6 days. He must be able to stop in an emergency or be off narcotics",
            "No driving for 3 to 6 days. He must not be able to stop in an emergency and be off narcotics",
            "No driving for 3 to 6 days. He must be able to stop in an emergency and be on narcotics",
            "No driving for 3 to 6 days. He must be able to stop in an emergency and be off narcotics unless tired",
            "No driving for 3 to 6 days. He must be able to stop in an emergency and be off narcotics and lift weights",
            "No driving for 3 to 6 days. He must be able to stop in an emergency and be off narcotic meds, "
            "no strenuous activity, but he needs to avoid mobility",
            "Clear liquid diet x36 hours or he can return to his SamplePlan, he may shower",
            "Clear liquid diet x36 hours and he cannot return to his SamplePlan, he may shower",
            "Clear liquid diet x36 hours and he can return to his SamplePlan, he may not shower",
            "Clear liquid diet x36 hours and he can return to his SamplePlan, he may shower if dry",
            "Clear liquid diet x36 hours and he can return to his SamplePlan, he may shower, start SampleMed",
            "Clear liquid diet x36 hours and he can return to his SampleMed, he may shower",
        )
        for source in sources:
            for language in ("en", "bn"):
                with self.subTest(source=source, language=language):
                    self.assertIsNone(rewrite_narrative(source, language))

    def test_unknown_conditions_negations_zero_values_and_tails_stay_unsupported(self):
        sources = (
            "Do not maintain bariatric clear liquids at home, goal 72 ounces per day",
            "Maintain bariatric clear liquids at home, goal 0 ounces per day",
            "Maintain bariatric clear liquids at home, goal 72 ounces per day unless dizzy",
            "Liquid diet x0 days, then advance to pureed and soft as tolerated",
            "Liquid diet x3 days, then advance to pureed and soft without restriction",
            "No heavy lifting, greater than 0 pounds x5 weeks",
            "No heavy lifting, greater than 12 pounds x0 weeks",
            "No heavy lifting, at least 12 pounds x5 weeks",
            "Can shower starting tomorrow if the wound is dry",
            "Cannot shower starting tomorrow",
            "Can shower starting tomorrow, take extra pain medicine",
            "Drain site care and wound care not reviewed",
            "Keep her wounds clean and dry unless bleeding",
            "Follow up in my office in 0 weeks for postoperative evaluation",
            "He can resume his medications per med rec sheets except SampleMed",
            "He can resume his medications per the new unexplained orders",
        )
        for source in sources:
            for language in ("en", "bn"):
                with self.subTest(source=source, language=language):
                    self.assertIsNone(rewrite_narrative(source, language))

    def test_invalid_language_and_empty_text_are_unsupported(self):
        self.assertIsNone(rewrite_narrative("Can shower starting tomorrow", "fr"))
        self.assertIsNone(rewrite_narrative("", "en"))


if __name__ == "__main__":
    unittest.main()
