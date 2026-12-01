import unittest
from unittest import mock

import _path  # noqa: F401  (adds project root to sys.path)
import tatva_core as core


def _filled(**overrides):
    values = {key: None for key, _, _ in core.NUTRIENTS}
    values.update({"serving_size": 40, "calories": 180, "protein": 12, "carbs": 20,
                   "sugar": 3, "added_sugar": 1, "fat": 6, "saturated_fat": 2,
                   "trans_fat": 0, "sodium": 120, "fiber": 4})
    values.update(overrides)
    return values


class ParserTests(unittest.TestCase):
    def test_clean_label_parses_every_field(self):
        text = ("Serving size 30 g\nEnergy 120 kcal\nProtein 4 g\nTotal Fat 3 g\n"
                "Saturated Fat 1 g\nTrans Fat 0 g\nTotal Carbohydrate 20 g\nTotal Sugars 6 g\n"
                "Includes 5 g Added Sugars\nDietary Fiber 3 g\nSodium 180 mg")
        values = core.extract_nutrients(text)
        self.assertEqual(values["serving_size"], 30)
        self.assertEqual(values["calories"], 120)
        self.assertEqual(values["added_sugar"], 5)
        self.assertEqual(values["sugar"], 6)
        self.assertEqual(values["trans_fat"], 0)   # an explicit zero is kept as zero
        self.assertEqual(values["sodium"], 180)

    def test_missing_values_are_none_not_zero(self):
        values = core.extract_nutrients("Energy 180 kcal\nSodium 120 mg")
        self.assertEqual(values["calories"], 180)
        self.assertIsNone(values["protein"])
        self.assertIsNone(values["fiber"])
        self.assertIsNone(values["serving_size"])

    def test_kj_and_kcal_on_one_line_yield_kcal_without_warning(self):
        values, notes = core.extract_nutrients_with_notes("Energy 754 kJ / 180 kcal\nProtein 12 g")
        self.assertEqual(values["calories"], 180)
        self.assertEqual(notes, [])

    def test_kj_only_is_converted(self):
        values, notes = core.extract_nutrients_with_notes("Energy 418 kJ")
        self.assertAlmostEqual(values["calories"], 418 / 4.184, places=1)
        self.assertTrue(any("kJ" in n for n in notes))

    def test_thousands_separator_is_not_read_as_decimal(self):
        self.assertEqual(core.extract_nutrients("Sodium 1,200 mg")["sodium"], 1200)

    def test_sodium_in_grams_is_converted_to_mg(self):
        self.assertEqual(core.extract_nutrients("Sodium 0.5 g")["sodium"], 500)

    def test_salt_is_converted_to_sodium(self):
        self.assertEqual(core.extract_nutrients("Salt 1.2 g")["sodium"], 480)

    def test_monounsaturated_fat_is_not_total_fat(self):
        self.assertEqual(core.extract_nutrients("Monounsaturated fat 4 g\nTotal fat 6 g")["fat"], 6)

    def test_multiple_values_on_one_line_are_flagged(self):
        _, notes = core.extract_nutrients_with_notes("Energy 500 kcal 150 kcal")
        self.assertTrue(notes)

    def test_serving_size_detected(self):
        self.assertEqual(core.extract_nutrients("Serving size: 45 g")["serving_size"], 45)


class ScoringTests(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch("tatva_core.predict_nutriscore",
                             return_value={"available": False, "reason": "test"})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_scores_are_bounded_and_complete(self):
        result = core.analyze_nutrition(_filled(), "oats, milk, cocoa")
        self.assertEqual(set(result["scores"]), {"muscle_gain", "weight_loss", "overall"})
        self.assertTrue(all(0 <= v <= 100 for v in result["scores"].values()))

    def test_extreme_inputs_stay_bounded(self):
        extreme = _filled(calories=5000, protein=500, sugar=900, added_sugar=900, sodium=99999, fat=900, saturated_fat=900, trans_fat=99, fiber=500, carbs=900)
        scores = core.analyze_nutrition(extreme)["scores"]
        self.assertTrue(all(0 <= v <= 100 for v in scores.values()))

    def test_missing_inputs_mark_scores_provisional(self):
        result = core.analyze_nutrition(_filled(protein=None, fiber=None))
        self.assertTrue(result["scores_provisional"])
        self.assertIn("Protein", result["missing"])
        self.assertIn("Dietary fibre", result["missing"])

    def test_complete_inputs_are_not_provisional(self):
        self.assertFalse(core.analyze_nutrition(_filled())["scores_provisional"])

    def test_missing_serving_is_assumed_and_reported(self):
        result = core.analyze_nutrition(_filled(serving_size=None))
        self.assertTrue(result["serving_size_assumed"])
        self.assertEqual(result["serving_size_g"], 100.0)

    def test_missing_added_sugar_falls_back_to_total_but_explicit_zero_does_not(self):
        missing = core.analyze_nutrition(_filled(added_sugar=None, sugar=20))["scores"]["overall"]
        explicit_zero = core.analyze_nutrition(_filled(added_sugar=0, sugar=20))["scores"]["overall"]
        self.assertGreater(explicit_zero, missing)

    def test_verdicts(self):
        self.assertEqual(core.verdict_for_score(90)[0], "Excellent alignment")
        self.assertEqual(core.verdict_for_score(10)[0], "Very low alignment")


class ClassifierGuardTests(unittest.TestCase):
    def test_incomplete_input_never_reaches_classifier(self):
        with mock.patch("tatva_core._load_classifier") as loader:
            result = core.predict_nutriscore(_filled(fiber=None))
        loader.assert_not_called()
        self.assertFalse(result["available"])
        self.assertIn("missing", result["reason"])

    def test_download_failure_gives_graceful_fallback(self):
        core._CLASSIFIER = None
        core._CLASSIFIER_ERROR = None
        with mock.patch("tatva_core._download_model", side_effect=RuntimeError("offline")):
            result = core.predict_nutriscore(_filled())
        core._CLASSIFIER_ERROR = None
        self.assertFalse(result["available"])
        self.assertIn("offline", result["reason"])

    def test_feature_order_follows_saved_model(self):
        captured = {}

        class FakeModel:
            classes_ = ["A", "B"]

            def predict(self, frame):
                captured["columns"] = list(frame.columns)
                return ["B"]

            def predict_proba(self, frame):
                return [[0.25, 0.75]]

        reversed_features = list(reversed(core.FEATURES))
        with mock.patch("tatva_core._load_classifier", return_value=(FakeModel(), reversed_features)):
            result = core.predict_nutriscore(_filled(serving_size=100))
        self.assertEqual(captured["columns"], reversed_features)
        self.assertEqual(result["grade"], "B")
        self.assertEqual(result["probabilities"], {"A": 25.0, "B": 75.0})

    def test_per_100g_conversion(self):
        captured = {}

        class FakeModel:
            classes_ = ["A"]

            def predict(self, frame):
                captured["row"] = frame.iloc[0].to_dict()
                return ["A"]

        with mock.patch("tatva_core._load_classifier", return_value=(FakeModel(), core.FEATURES)):
            core.predict_nutriscore(_filled(serving_size=40, calories=180))
        self.assertAlmostEqual(captured["row"]["energy-kcal_100g"], 450.0)


if __name__ == "__main__":
    unittest.main()
