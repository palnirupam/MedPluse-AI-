"""Fresh fictional regressions from independent discharge boundary review."""

import unittest

from clinical import rewrite_discharge
from clinical_medication import rewrite_medication_course

_RESERVED_NAMES = ("No", "Not", "If", "Unless", "When", "Until", "Without", "Never", "Before", "After",
                   "The", "Your", "Take", "Use", "Stop", "Give", "Avoid", "Continue")


class ComplexDischargeAdversarialTests(unittest.TestCase):
    def test_negation_or_condition_cannot_be_invented_as_a_medicine_name(self):
        for token in _RESERVED_NAMES:
            for prefix in ("", "Take "):
                source = f"{prefix}{token} 2 tablets daily for 3 days"
                for language in ("en", "bn"):
                    with self.subTest(source=source, language=language):
                        self.assertIsNone(rewrite_medication_course(source, language))
                        result = rewrite_discharge(source, language)
                        self.assertEqual(result["status"], "needs_review")
                        self.assertEqual(result["output"], "")

    def test_legacy_explicit_route_parser_rejects_reserved_medicine_names(self):
        for token in _RESERVED_NAMES:
            for frequency in ("daily", "once daily"):
                source = f"Take {token} 2 tablets by mouth {frequency} for 3 days"
                for language in ("en", "bn"):
                    with self.subTest(source=source, language=language):
                        result = rewrite_discharge(source, language)
                        self.assertEqual(result["status"], "needs_review")
                        self.assertEqual(result["output"], "")

    def test_permission_to_resume_medicines_is_not_an_imperative(self):
        source = "He can resume his medications per med rec sheets."
        for language, permission in (("en", "may restart"), ("bn", "শুরু করতে পারেন")):
            with self.subTest(language=language):
                result = rewrite_discharge(source, language)
                self.assertEqual(result["status"], "draft")
                self.assertIn(permission, result["output"].lower())


if __name__ == "__main__":
    unittest.main()
