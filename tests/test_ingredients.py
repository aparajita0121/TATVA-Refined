import unittest

import _path  # noqa: F401
from ingredient_engine import EVIDENCE_LABELS, INGREDIENTS, match_ingredients, screen_ingredients


def _keys(text):
    return {m.record.key for m in match_ingredients(text)}


class SynonymAndCodeTests(unittest.TestCase):
    def test_ins_and_e_numbers_are_recognised(self):
        self.assertEqual(_keys("Pork, salt, INS 250"), {"sodium_nitrite"})
        self.assertEqual(_keys("Pork, salt, E250"), {"sodium_nitrite"})
        self.assertEqual(_keys("Pork, salt, e 250"), {"sodium_nitrite"})

    def test_code_letter_suffix_maps_to_caramel_class(self):
        self.assertEqual(_keys("Colour E150d"), {"caramel_colour_class_iii_iv"})

    def test_class_i_caramel_is_not_flagged(self):
        self.assertEqual(_keys("Colour E150a"), set())

    def test_names_are_case_and_punctuation_insensitive(self):
        self.assertEqual(_keys("SODIUM-NITRITE (INS250)"), {"sodium_nitrite"})

    def test_high_confidence_for_exact_and_code_matches(self):
        for match in match_ingredients("Sodium nitrite (INS 250)"):
            self.assertEqual(match.confidence, "high")

    def test_nitrate_and_nitrite_are_distinct(self):
        self.assertEqual(_keys("Sodium nitrate, sodium nitrite"), {"sodium_nitrate", "sodium_nitrite"})


class FalsePositiveTests(unittest.TestCase):
    def test_e_number_is_not_matched_inside_longer_number(self):
        self.assertEqual(_keys("Vegetable mix e2501 powder"), set())

    def test_bha_is_not_matched_inside_a_word(self):
        self.assertEqual(_keys("Bharat masala blend, salt"), set())

    def test_bpa_free_claim_does_not_flag_bpa(self):
        self.assertEqual(_keys("Packaging: BPA-free"), set())

    def test_unrelated_acids_are_not_flagged(self):
        self.assertEqual(_keys("Sodium citrate, acidity regulator"), set())
        self.assertEqual(_keys("Aspartic acid, salt"), set())

    def test_empty_and_none_inputs(self):
        self.assertEqual(match_ingredients(""), [])
        self.assertEqual(match_ingredients(None), [])


class UncertainMatchTests(unittest.TestCase):
    def test_generic_caramel_colour_is_uncertain(self):
        (match,) = match_ingredients("Caramel colour, sugar")
        self.assertEqual(match.confidence, "uncertain")
        self.assertEqual(match.method, "uncertain_alias")

    def test_ocr_confusable_spelling_is_uncertain_fuzzy(self):
        (match,) = match_ingredients("Sugar, partia11y hydrogenated soybean oil")
        self.assertEqual(match.record.key, "partially_hydrogenated_oil")
        self.assertEqual((match.method, match.confidence), ("fuzzy", "uncertain"))

    def test_near_identical_spelling_is_uncertain_fuzzy(self):
        (match,) = match_ingredients("Potasium bromate")
        self.assertEqual(match.record.key, "potassium_bromate")
        self.assertEqual(match.confidence, "uncertain")


class ScreeningTests(unittest.TestCase):
    def test_cancer_and_reproductive_are_separated(self):
        result = screen_ingredients("Pork, sodium nitrite (INS 250), partially hydrogenated oil")
        self.assertEqual([m.record.key for m in result.cancer], ["sodium_nitrite"])
        self.assertEqual([m.record.key for m in result.reproductive], ["partially_hydrogenated_oil"])

    def test_every_match_carries_evidence_and_source(self):
        result = screen_ingredients("Sodium nitrite, aspartame, titanium dioxide, bisphenol A")
        for match in list(result.cancer) + list(result.reproductive):
            data = match.to_dict()
            self.assertIn(data["evidence_level"], EVIDENCE_LABELS)
            self.assertTrue(data["source_org"])
            self.assertTrue(data["reference_hint"])
            self.assertIs(data["source_verified"], False)

    def test_serialisable(self):
        import json
        result = screen_ingredients("Sodium nitrite (INS 250)").to_dict()
        json.dumps(result)

    def test_input_present_flag(self):
        self.assertFalse(screen_ingredients("").input_present)
        self.assertTrue(screen_ingredients("water").input_present)

    def test_database_integrity(self):
        keys = [r.key for r in INGREDIENTS]
        self.assertEqual(len(keys), len(set(keys)))
        for record in INGREDIENTS:
            self.assertIn(record.evidence_level, EVIDENCE_LABELS)
            self.assertIn(record.screen, {"cancer", "reproductive"})
            self.assertTrue(record.source_org and record.reference_hint)
            self.assertFalse(record.source_verified,
                             "Records must not claim source verification in this build.")


if __name__ == "__main__":
    unittest.main()
