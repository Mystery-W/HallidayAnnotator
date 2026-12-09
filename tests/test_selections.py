"""Regressions for clause decisions, conditional branches, multi-axis choices and text-only output."""
from __future__ import annotations

import unittest
from halliday import annotate
from halliday.common import catalogue


def rows(unit: dict, code: str) -> list[dict]:
    """Select anchored records without treating missing records as negative choices."""
    return [row for row in unit["annotations"] if row["code"] == code]


class SelectionTests(unittest.TestCase):
    """Exercise the public pipeline, including filters and full-text character coordinates."""

    def test_entry_conditions(self):
        main, dependent = annotate("Mia stayed because Leo did not call.")["units"]
        self.assertEqual(main["checks"]["D-028"]["state"], "not_applicable")
        self.assertFalse(rows(main, "D-028"))
        self.assertEqual(rows(main, "D-029")[0]["value"], "positive")
        self.assertEqual(rows(dependent, "D-027")[0]["value"], "bound")
        self.assertEqual(rows(dependent, "D-028")[0]["value"], "finite")
        self.assertEqual(rows(dependent, "D-029")[0]["value"], "negative")
        for text in ("Close the door.", "Don't close the door."):
            clause = annotate(text)["units"][0]
            self.assertTrue(rows(clause, "D-025"))
            self.assertFalse(rows(clause, "D-028"))
            self.assertEqual(rows(clause, "J-024")[0]["value"], "nonfinite")
        nonfinite = annotate("Mia stopped to rest.")["units"][-1]
        self.assertEqual(rows(nonfinite, "D-028")[0]["value"], "nonfinite")

    def test_coordination_quotation_and_scope(self):
        for text, values in [
            ("Mia stayed and Leo left.", ["free","free"]),
            ("We stayed because Sam sang and Lee danced.", ["free","bound","bound"]),
            ('She said, "I will return."', ["free","free"]),
        ]:
            with self.subTest(text=text):
                self.assertEqual([rows(u,"D-027")[0]["value"] for u in annotate(text)["units"]], values)
        for text, value in [
            ("No students arrived.", "negative"), ("We found no mistakes.", "negative"),
            ("She seldom calls.", "negative"), ("Under no circumstances should we leave.", "negative"),
            ("They not only laughed but also cried.", "positive"),
        ]:
            with self.subTest(text=text):
                self.assertEqual(rows(annotate(text)["units"][0],"D-029")[0].get("value"), value)

    def test_presence_filters_and_prosody(self):
        minor = annotate("Mia!")["units"][0]["checks"]
        self.assertEqual(minor["D-021"]["count"], 1)
        self.assertEqual(minor["D-029"]["state"], "not_applicable")
        self.assertEqual(annotate("She left.")["units"][0]["checks"]["D-021"]["state"], "not_detected")
        doc = annotate("She left.", {"systems":["F"],"pronunciations":True})
        self.assertNotIn("checks", doc["units"][0])
        self.assertIn("D", doc["output_scope"]["disabled_families"])
        self.assertIn("left", doc["lexical_phonology"]["entries"])
        oral = annotate("She left.", {"prosody":[{"tone":1,"start":0,"end":9,"new":[4,8],"basis":"illustration"}]})
        self.assertTrue(all(a["status"]=="candidate" and a["origin"]=="illustration"
                            for a in oral["annotations"] if a.get("tone_group_span")))
        self.assertTrue(rows(oral,"C-023"))

    def test_structured_values(self):
        self.assertTrue(all(a["analysis_scope"]["target"] for a in catalogue().values()))
        doc = annotate("We arrived from Sydney.")
        clause = doc["units"][0]
        place = rows(clause,"H-023")[0]
        self.assertEqual(place["facets"], {"reference":"absolute","motion":"motion","direction":"away"})
        self.assertEqual(rows(clause,"J-019")[0]["facets"], {"person":"first","number":"plural"})
        self.assertEqual(rows(doc,"Q-029")[0]["denominator"], 1)
        quality = annotate("I am tired.")["units"][0]
        self.assertEqual(rows(quality,"F-027")[0]["value"], "quality")
        self.assertEqual(rows(quality,"F-031")[0]["value"], "unassigned")
        self.assertEqual(rows(quality,"F-055")[0]["derived_from"], ["F-022","F-025"])
