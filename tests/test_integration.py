import json
import unittest
from unittest import mock

import _path  # noqa: F401
import tatva_core as core


class EndToEndTests(unittest.TestCase):
    def test_ocr_text_to_json_report_with_mocked_classifier(self):
        ocr = ("Serving size 40 g\nEnergy 180 kcal\nProtein 12 g\nTotal Fat 6 g\n"
               "Saturated Fat 2 g\nTotal Carbohydrate 20 g\nTotal Sugars 3 g\nIncludes 1 g Added Sugars\n"
               "Dietary Fiber 4 g\nSodium 120 mg")
        values, notes = core.extract_nutrients_with_notes(ocr)
        with mock.patch("tatva_core._load_classifier", side_effect=RuntimeError("no weights")):
            report = core.analyze_nutrition(values, "Oats, milk, sodium nitrite (INS 250)")
        payload = json.loads(json.dumps(report))
        self.assertFalse(payload["ml"]["available"])
        self.assertFalse(payload["scores_provisional"])
        self.assertEqual([m["key"] for m in payload["ingredient_screen"]["cancer"]], ["sodium_nitrite"])
        self.assertEqual(payload["nutrients"]["trans_fat"], None)
        # A label without a carbohydrate line must be flagged, not scored as zero.
        without_carbs = core.analyze_nutrition({**values, "carbs": None})
        self.assertTrue(without_carbs["scores_provisional"])
        self.assertIn("Carbohydrates", without_carbs["missing"])   # never reported, so never zero


if __name__ == "__main__":
    unittest.main()
