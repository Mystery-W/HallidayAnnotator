"""End-to-end regressions for opposite participant mappings and the dictionary prior."""
from __future__ import annotations

import unittest

from halliday.engine import annotate
from halliday.experiential import lexical_priors


class ExperientialTests(unittest.TestCase):
    """Use the documented English parser and exercise the same analysis call as the CLI."""

    @classmethod
    def setUpClass(cls) -> None:
        """One document retains adjacency for contrastive voice and direction readings."""
        source = ("In the laboratory, the water was heated by Anna. "
                  "The meeting is on Monday. There is a wire. The news pleased Anna. "
                  "It is raining. We gave Anna the key. Heating caused expansion. "
                  "The small bed was slept in. We measured pressure with a sensor. "
                  "The collision made them notice the crack. The tape was removed by hand. "
                  "This compass my sister was given by the captain.")
        cls.d = annotate(source, {"systems": ["F", "G", "H", "I"]})

    def records(self, word: str, code: str) -> list[str]:
        """Read absolute spans from the JSON contract, selecting the intended governing predicate."""
        source = self.d["text"]
        return [source[a["start"]:a["end"]] for u in self.d["units"]
                if any(t["start"] == u["root_start"] and t["text"] == word for t in u["tokens"])
                for a in u["annotations"] if a["code"] == code]

    def test_voice_roles_and_location(self) -> None:
        """The passive Subject is Goal/Medium; the by-phrase supplies Actor/Agent."""
        for code, span in {"G-001":"Anna", "G-002":"the water", "I-001":"the water",
                           "I-002":"Anna", "H-004":"In the laboratory"}.items():
            self.assertIn(span, self.records("heated", code))
        self.assertNotIn("by Anna", self.records("heated", "H-006"))
        self.assertIn("by hand", self.records("removed", "H-006"))
        self.assertNotIn("hand", self.records("removed", "G-001"))
        self.assertIn("my sister", self.records("given", "G-005"))
        self.assertIn("This compass", self.records("given", "G-002"))

    def test_relation_and_existence(self) -> None:
        """The locative PP can be an Attribute; expletives acquire no experiential role."""
        self.assertIn("on Monday", self.records("is", "G-013"))
        self.assertNotIn("on Monday", self.records("is", "H-005"))
        self.assertIn("a wire", self.records("is", "G-026"))
        self.assertFalse(self.records("raining", "G-001"))
        self.assertIn("caused", self.records("caused", "F-058"))

    def test_mental_reversal_causative_and_beneficiary(self) -> None:
        """Senser may be object; causative induction and transfer have different roles."""
        self.assertIn("Anna", self.records("pleased", "G-009"))
        self.assertIn("The news", self.records("pleased", "G-010"))
        self.assertIn("Anna", self.records("gave", "G-005"))
        self.assertIn("The collision", self.records("made", "G-011"))
        self.assertIn("with a sensor", self.records("measured", "H-006"))
        self.assertIn("slept", self.records("slept", "I-010"))

    def test_override_and_wordnet(self) -> None:
        """A user's priority overrides the frame and preserves ordered alternatives."""
        d = annotate("They opened the box.", {"systems": ["F"], "process_lexicon": {
            "open": ["F-005", "F-001"]}})
        a = next(a for a in d["units"][0]["annotations"] if a["code"] == "F-005")
        self.assertEqual(a["alternatives"], ["F-001"])
        self.assertEqual(a["status"], "candidate")
        self.assertGreater(len(lexical_priors()), 11000)
        self.assertIn("give up", lexical_priors())


if __name__ == "__main__":
    unittest.main()
