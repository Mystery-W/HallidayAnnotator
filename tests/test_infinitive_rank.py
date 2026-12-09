"""Public-entry contrasts for IFG4 Chs 7–8, including rank and denominator agreement."""
from __future__ import annotations

import unittest
from halliday import annotate


class InfinitiveRankTests(unittest.TestCase):
    """Check decisions and their coordinates across the annotated document."""

    def test_clause_and_group_realizations(self):
        samples = [
            ("Technically, we are allowed to extend the licence.", ["M-028"], 1, 0),
            ("Liz was forced to resign.", ["M-026"], 1, 0),
            ("The drivers began to try to reverse.", ["M-010","M-014"], 1, 0),
            ("I hope to return.", ["M-032"], 1, 0),
            ("We contacted the regulator to extend the licence.", ["K-029"], 2, 0),
            ("We plan to stop to rest.", ["M-031","K-029"], 2, 0),
            ("To extend the licence would cost money.", ["K-035"], 1, 1),
            ("It was expensive to renew the licence.", ["K-035"], 1, 1),
            ("The licence to operate expired.", ["K-034"], 1, 1),
            ("They asked her to leave.", ["L-006"], 2, 0),
        ]
        for source, expected, ranking, embedded in samples:
            with self.subTest(source=source):
                doc = annotate(source)
                summary = doc["summary"]
                self.assertEqual(summary["ranking_verbal_clauses"], ranking)
                self.assertEqual(doc["discourse_metrics"]["ranking_clause_candidates"], ranking)
                self.assertEqual(summary["embedded_clauses"], embedded)
                self.assertEqual(summary["clause_candidates"], ranking + embedded)
                self.assertEqual(summary["rank_undetermined"], 0)
                codes = {r["code"] for r in doc["relations"]}
                self.assertTrue(set(expected) <= codes, codes)

    def test_owned_spans_and_filters(self):
        text = "Technically, we are allowed to extend the licence."
        doc = annotate(text, {"systems":["M"]})
        self.assertEqual(len(doc["units"]), 1)
        unit = doc["units"][0]
        self.assertEqual(unit["segments"], [[0,len(text)]])
        edge = next(r for r in doc["relations"] if r["code"] == "M-028")
        self.assertEqual(edge["source"],edge["target"])
        self.assertEqual(text[slice(*edge["source_span"])], "are allowed")
        self.assertEqual(text[slice(*edge["target_span"])], "to extend")
        full = annotate(text)["units"][0]
        self.assertFalse(any(a["code"] == "D-028" for a in full["annotations"]))
        self.assertTrue(any(a["code"]=="J-024" and a.get("value")=="nonfinite"
                            and text[a["start"]:a["end"]]=="to extend" for a in full["annotations"]))

    def test_marker_ownership_and_unknown(self):
        text = "We paused in order to talk."
        doc = annotate(text)
        edge = next(r for r in doc["relations"] if r["code"] == "K-029")
        self.assertEqual(text[slice(*edge["marker_span"])], "in order to")
        dependent = next(u for u in doc["units"] if u["id"] == edge["target"])
        self.assertEqual(dependent["tokens"][0]["text"], "in")
        for sample in ("She used to dance.", "I have to work.", "She is supposed to work."):
            self.assertEqual(len(annotate(sample)["units"]), 1, sample)
        unknown = annotate("To be honest, he left.")
        self.assertEqual(unknown["summary"]["rank_undetermined"], 1)
        self.assertEqual(unknown["summary"]["clause_candidates"], 1)
        self.assertFalse(any(r["code"]=="K-029" for r in unknown["relations"]))
