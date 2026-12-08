"""End-to-end contrast tests for IFG structural and cohesive relations.

Run with an existing Python environment containing spaCy and en_core_web_sm.
Expected outcomes describe contrasts, direction and evidence policy independent
of the feature inventory. These are diagnostic examples, not corpus accuracy.
"""
from __future__ import annotations
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from halliday import annotate


class DiscourseTests(unittest.TestCase):
    """Exercise the public annotation API with English whole-text contexts."""

    def test_preposed_reason_and_separate_message(self) -> None:
        text="Because the cable broke, the lamp failed. Therefore, we replaced it."
        doc=annotate(text)
        units={u["id"]:u for u in doc["units"]}
        cause=next(r for r in doc["relations"] if r["code"]=="K-028")
        source=units[cause["source"]]
        target=units[cause["target"]]
        self.assertIn("failed",[t["text"] for t in source["tokens"]])
        self.assertIn("broke",[t["text"] for t in target["tokens"]])
        self.assertEqual(cause["target_role"],"reason")
        self.assertGreater(source["root_start"],target["root_start"])
        self.assertEqual(cause["taxis"],"hypotaxis")
        conj=next(r for r in doc["relations"] if r["code"]=="N-033")
        self.assertEqual(text[slice(*conj["marker_span"])],"Therefore")
        self.assertNotIn("taxis",conj)

    def test_embedded_relative_is_separate_from_taxis(self) -> None:
        doc=annotate("The sensor that we calibrated failed.")
        embedded=next(r for r in doc["relations"] if r["code"]=="K-034")
        self.assertEqual(embedded["layer"],"embedding")
        self.assertFalse(any(r.get("layer")=="clause_nexus" and r["target"]==embedded["target"]
                             for r in doc["relations"]))
        self.assertEqual(doc["discourse_metrics"]["ranking_clause_candidates"],1)

    def test_parser_conflict_exposes_missing_denominator(self) -> None:
        doc=annotate("The mirror that Nora polished belonged to the station.")
        if doc["discourse_metrics"]["ranking_clause_candidates"]==0:
            self.assertIsNone(doc["discourse_metrics"]["lexical_density"])
            self.assertTrue(any("finite-tagged Subject" in str(w) for w in doc["warnings"]))

    def test_content_vs_controlled_group(self) -> None:
        doc=annotate("Maya said that the cable was dry. She managed to mend the plug.")
        codes={r["code"]:r for r in doc["relations"]}
        self.assertEqual(codes["L-006"]["projection_level"],"L-001")
        self.assertEqual(codes["M-015"]["layer"],"verbal_group_complex")

    def test_response_ellipsis_and_full_lexical_have(self) -> None:
        yes=annotate("Tutor: Has the bell rung?\nNell: It has.")
        self.assertTrue(any(r["code"]=="O-015" for r in yes["relations"]))
        full=annotate("Tutor: Has the clock stopped?\nNell: It has a battery.")
        self.assertFalse(any(r["code"]=="O-015" for r in full["relations"]))

    def test_custom_lexical_pair_and_unpacked_missing_participants(self) -> None:
        doc=annotate("The ribbon frayed. The dial cracked. Rapid expansion occurred.",
                     {"lexical_relations":[["ribbon","dial","P-008"]]})
        self.assertTrue(any(r["code"]=="P-008" and r.get("resource")=="user" for r in doc["relations"]))
        matches=[a for u in doc["units"] for a in u["annotations"] if a["code"]=="Q-023"]
        self.assertTrue(any(a["unpacking"]["predicate"]=="expand" and not a["unpacking"]["expressed_arguments"]
                            for a in matches))


if __name__=="__main__":
    unittest.main()
