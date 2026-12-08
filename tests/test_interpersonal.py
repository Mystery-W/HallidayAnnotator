"""Regression checks for rank, information evidence, and serial-tense realization.

Run from the package root with:
    python -m unittest discover -s tests -p test_interpersonal.py
The tests use the installed English dependency model; they never download one.
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from halliday.interpersonal import analyze
from halliday.parsing import parse

ROOT = Path(__file__).resolve().parents[1]


def process(text: str, cfg: dict | None = None) -> dict:
    """Run the same parser and interpersonal stage used by the public pipeline."""
    d = dict(text=text, units=[], passages=[], sentences=[], relations=[], warnings=[], annotations=[])
    parse(d, dict(speaker_labels=True, chunk_chars=20000, model="en_core_web_sm"))
    analyze(d, cfg or {})
    return d


def fixture(prefix: str) -> dict:
    """Read exact file bytes so authored profile spans keep CR/LF coordinates."""
    example = next((ROOT / "examples").glob(prefix + "_*.txt"))
    profile = ROOT / "profiles" / (example.stem + ".json")
    return process(example.read_bytes().decode("utf-8"), json.loads(profile.read_text(encoding="utf-8")))


class FunctionalGrammarTests(unittest.TestCase):
    """Assertions refer to linguistic output rather than counts of all annotations."""

    def test_terms_of_address_and_thematic_position(self) -> None:
        """Score exact spans and status across positions and ordinary titles."""
        samples = [
            ("Mia, close the door.", "Mia", True),
            ("Well, Mia close the door.", "Mia", True),
            ("Doctor Smith, please sit down.", "Doctor Smith", True),
            ("Mum you're late.", "Mum", True),
            ("Can you, Mia, close the door?", "Mia", False),
            ("Can, sir, you hear me?", "sir", True),
            ("Come here, my dear friend.", "my dear friend", False),
            ("Wait, Dr. Green.", "Dr. Green", False),
            ("Yes, sir.", "sir", False), ("Mia!", "Mia", False),
            ("You there!", "You there", False),
        ]
        for text, name, thematic in samples:
            with self.subTest(text=text):
                rows=[a for u in process(text)["units"] for a in u["annotations"]]
                for code, spans in (("D-021",[name]),("C-010",[name] if thematic else [])):
                    hits=[a for a in rows if a["code"]==code]
                    self.assertEqual([text[a["start"]:a["end"]] for a in hits],spans)
                    self.assertTrue(all(a["status"]=="candidate" for a in hits))
                if text in {"Mia!","You there!","Yes, sir."}:
                    self.assertTrue(any(a["code"]=="C-030" for a in rows))
                    self.assertFalse(any(a["code"]=="C-001" for a in rows))
                if text.startswith("Can you"):
                    subject=[text[a["start"]:a["end"]] for a in rows if a["code"]=="D-012"]
                    self.assertEqual(subject,["you"])
                    address=text.index(name)
                    for a in rows:
                        if a["code"] in {"D-011","D-012","D-014","D-016","C-003"}:
                            spans=a.get("segments",[[a["start"],a["end"]]])
                            self.assertFalse(any(start<=address<end for start,end in spans))

    def test_non_address_nominal_groups(self) -> None:
        """Protect subjects, reported names, locations, apposition and short answers."""
        for text in ("Mia closes the door.", "Mia, the pilot, left.", "I thanked John.",
                     "The doctor, tired, went home.", "London, we have a problem.",
                     "London, Ontario, is cold.", "In Paris, we met.", "Mia, she left early.",
                     "Mia and John wait here every day.", "A: Who called?\nB: Mia!"):
            with self.subTest(text=text):
                rows=[a for u in process(text)["units"] for a in u["annotations"]]
                self.assertFalse(any(a["code"] in {"D-021","C-010"} for a in rows))

    def test_serial_tense(self) -> None:
        """All 36 constructions occur in the three connected clock rehearsals."""
        for offset, prefix in enumerate(("29", "30", "31")):
            with self.subTest(prefix=prefix):
                d = fixture(prefix)
                series = {a["code"] for u in d["units"] for a in u["annotations"]}
                for n in range(offset*12+1, offset*12+13):
                    self.assertIn(f"JT-{n:03}",series)

    def test_hypothetical_readings(self) -> None:
        """A fictional score licenses candidate tones/KEY; plain text licenses none."""
        d = fixture("33")
        tone = [a for a in d["annotations"] if a["code"].startswith("R-")]
        self.assertEqual({a["code"] for a in tone}, {f"R-{i:03}" for i in range(1,22)})
        self.assertTrue(all(a["status"] == "candidate" for a in tone))
        plain = process("Did you take the key?")
        self.assertFalse(any(a["code"].startswith("R-") for a in plain["annotations"]))

    def test_reference_theme(self) -> None:
        """WH groups, embedded subjects and projection have different span ownership."""
        d = process("Why did the bell ring? What we need is time. Mia said that the key was missing.")
        def spans(code: str) -> set[str]:
            """Return source realizations for a single coded category."""
            return {d["text"][a["start"]:a["end"]] for u in d["units"] for a in u["annotations"] if a["code"] == code}
        self.assertIn("Why did the bell ring?",spans("D-024"))
        self.assertIn("Why",spans("C-001"))
        self.assertIn("What we need",spans("C-001"))
        self.assertIn("said",spans("C-002"))

    def test_adjunct_only_turn(self) -> None:
        """A detached lexical marker can consume an entire syntactic fragment."""
        d = process("Reporter: Did they sign?\nEditor: In fact.\nReporter: Strictly speaking.")
        self.assertTrue(d["units"])
        self.assertTrue(all(0 <= a["start"] < a["end"] <= len(d["text"]) for u in d["units"] for a in u["annotations"]))

    def test_noncanonical_themes(self) -> None:
        """Parallel realizations following IFG4 Figs 2-13/14 must distinguish Subject from Theme."""
        pairs = [
            ("This compass my sister was given by the captain.", "This compass", "my sister"),
            ("My sister was given this compass by the captain.", "My sister", "My sister"),
            ("This compass the captain gave to my sister.", "This compass", "the captain"),
            ("By the captain my sister was given this compass.", "By the captain", "my sister"),
            ("To whom did the nurse give the tray?", "To whom", "the nurse"),
        ]
        for sentence,theme,subject in pairs:
            with self.subTest(sentence=sentence):
                doc = process(sentence)
                rows = doc["units"][0]["annotations"]
                for code,value in (("C-001", theme),("D-012",subject)):
                    self.assertEqual([sentence[a["start"]:a["end"]] for a in rows if a["code"] == code],[value])
                if sentence.startswith("To whom"):
                    self.assertIn("D-024", {a["code"] for a in rows})

    def test_imperatives_across_layers(self) -> None:
        """Hortative, emphatic, addressed, and permissive constructions with fresh wording."""
        from halliday import annotate
        cases = [
            ("Let's repair the banister.","Let's",1),
            ("Don't let’s repeat the vote.","Don't let’s",1),
            ("Let us repair the banister.","Let us",1),
            ("Let me paint the gate.","Let me",1),
            ("Do bring the basket.","Do bring",1),
            ("Don't you spill the ink!","Don't you",1),
            ("Well Mara carry the spare rope.","Well Mara carry",1),
            ("They let us repair the gate.","They",2),
            ("Let them inspect the pump.","Let",2),
        ]
        for sentence,theme,units in cases:
            with self.subTest(sentence=sentence):
                doc = annotate(sentence)
                self.assertEqual(len(doc["units"]),units)
                root = next(u for u in doc["units"] if u["parent_clause_id"] is None)
                selected = next(a for a in root["annotations"] if a["code"] == "C-001")
                self.assertEqual(sentence[selected["start"]:selected["end"]],theme)
                if sentence.startswith("Let's repair"):
                    self.assertTrue(any(a["code"] == "F-001" and sentence[a["start"]:a["end"]] == "repair"
                                        for a in root["annotations"]))
                    self.assertFalse(any(r["code"].startswith(("K-","L-","M-")) for r in doc["relations"]))
                if sentence.startswith("They let"):
                    self.assertTrue(any(r["code"].startswith("M-") for r in doc["relations"]))
                if sentence.startswith("Let us"):
                    self.assertEqual(root["imperative_let"]["alternative"],"permission")


if __name__ == "__main__":
    unittest.main()
