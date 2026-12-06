
import unittest
from unittest.mock import patch

from app.services import toxicity_model as tm


class TestTranslationRegression(unittest.TestCase):

    def test_roman_marathi_detection(self):
        self.assertTrue(tm.is_roman_marathi("mala madat kara"))
        self.assertTrue(tm.is_roman_marathi("tu kasa ahes"))

    def test_roman_marathi_language_detection(self):
        self.assertEqual(tm.detect_language("mala madat kara"), "Marathi")
        self.assertEqual(tm.detect_language("tu kasa ahes"), "Marathi")

    def test_known_marathi_phrase_translation(self):
        processed, language, success = tm.translate_to_english(
            "tu kasa ahes"
        )
        self.assertEqual(processed, "how are you")
        self.assertEqual(language, "Marathi")
        self.assertTrue(success)

    def test_devanagari_marathi_translation_success(self):
        original = "तू खूप छान काम केले आहेस."
        expected = "You've done a great job."

        with patch.object(
            tm,
            "translate_marathi_to_english",
            return_value=(expected, True),
        ) as mock_translate:
            processed, language, success = tm.translate_to_english(original)

        self.assertEqual(processed, expected)
        self.assertEqual(language, "Marathi")
        self.assertTrue(success)
        mock_translate.assert_called_once_with(original)

    def test_devanagari_marathi_translation_failure(self):
        original = "तू खूप छान काम केले आहेस."

        with patch.object(
            tm,
            "translate_marathi_to_english",
            return_value=(original, False),
        ):
            processed, language, success = tm.translate_to_english(original)

        self.assertEqual(processed, original)
        self.assertEqual(language, "Marathi")
        self.assertFalse(success)

    def test_english_passthrough(self):
        text = "Thank you for helping me today."
        processed, language, success = tm.translate_to_english(text)

        self.assertEqual(processed, text)
        self.assertEqual(language, "English")
        self.assertTrue(success)

    def test_failed_translation_returns_needs_review(self):
        with patch.object(
            tm,
            "translate_to_english",
            return_value=("mala madat kara", "Marathi", False),
        ):
            result = tm.analyze_toxicity("mala madat kara")

        self.assertEqual(result["prediction"], "Needs Review")
        self.assertEqual(result["risk_level"], "unknown")
        self.assertIsNone(result["is_harmful"])
        self.assertTrue(result["translation_failed"])

    def test_unsupported_language_fails_safely(self):
        samples = [
            ("मेरा नाम सीमा है।", "Hindi"),
            ("আমার নাম রাহুল।", "Bengali"),
            ("میرا نام علی ہے۔", "Urdu"),
        ]

        for text, expected_language in samples:
            with self.subTest(language=expected_language):
                processed, language, success = tm.translate_to_english(text)

                self.assertEqual(language, expected_language)
                self.assertFalse(success)
                self.assertEqual(processed, text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
