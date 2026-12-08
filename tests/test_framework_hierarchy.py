"""Regression checks for IFG4 entry conditions in both the reader and emitted annotations."""
from __future__ import annotations

import unittest
from halliday import annotate
from halliday.common import catalogue
from tools.ifg_networks import create_maps


class HierarchyTests(unittest.TestCase):
    """Check that the catalogue, diagrams and actual clauses express the same contrasts."""

    def test_choice_paths(self):
        """A direction needs identification; a change of colour needs a transformative material clause."""
        codes = catalogue()
        self.assertIn("识别型>识别方向", codes["F-029"]["path"])
        self.assertIn("物质过程>行为类型>转化型>结果类型>详述型结果", codes["F-043"]["path"])
        self.assertIn("关系过程>关系类型 × 关系模式", codes["F-055"]["path"])
        self.assertEqual({v["path"].split(">")[0] for k,v in codes.items() if k.startswith("F-")},{"六类过程"})
        network = create_maps()["vgcomplex"]["tree"]
        taxis = network["children"][0]
        self.assertIn("M-006",taxis["children"][0]["codes"])
        self.assertNotIn("M-006",taxis["children"][1]["codes"])
        self.assertEqual([n["label"] for n in taxis["children"][1]["children"]],
                         ["非使动构式", "使动"])

    def test_clause_complex_expansion_paths(self) -> None:
        """Keep all three types under expansion and distinguish embedded clauses and recursion."""
        codes = catalogue()
        expansion = codes["K-006"]
        prefix = f"{expansion['path']}>{expansion['zh']}>扩展基本类型"
        for parent_id, numbers in (("K-008", range(12, 16)), ("K-009", range(16, 22)),
                                   ("K-010", range(22, 34))):
            parent = codes[parent_id]
            self.assertEqual(parent["path"], prefix)
            for number in numbers:
                code = f"K-{number:03d}"
                with self.subTest(code=code):
                    self.assertTrue(codes[code]["path"].startswith(f"{prefix}>{parent['zh']}>"))
        self.assertEqual(codes["K-007"]["path"], expansion["path"])
        self.assertEqual(codes["K-011"]["path"], "结构递归")
        for number in range(34, 39):
            self.assertTrue(codes[f"K-{number:03d}"]["path"].startswith("降阶／嵌入>"))

    def test_shared_labels_identify_a_single_choice_or_a_documented_intersection(self) -> None:
        """Detect a coded option whose children accidentally start under a second parent.

        L crosses level with mode. M reuses logical relations at different ranks,
        taxis values and causation choices. K reuses expansion under embedding,
        and parataxis can intersect elaboration.
        """
        branches, choices = {}, {}
        for code, row in catalogue().items():
            family = code.split("-")[0]
            for path in (row["path"], *row.get("other_paths", [])):
                parts = path.split(">")
                for depth, label in enumerate(parts, 1):
                    branches.setdefault((family, label), set()).add(tuple(parts[:depth]))
                choices.setdefault((family, row["zh"]), set()).add((*parts, row["zh"]))
        exceptions = {
            ("K", "详述"), ("K", "增强"), ("K", "并列"),
            ("L", "言辞投射"), ("L", "思想投射"),
            ("M", "延伸"), ("M", "增强"), ("M", "投射"),
        }
        remaining = {key for key in branches.keys() & choices.keys()
                     if branches[key] - choices[key]}
        self.assertEqual(remaining, exceptions)

    def test_rank_and_entry_conditions(self) -> None:
        """Guard near-synonyms, joint entries, and the special locative receptive."""
        codes = catalogue()
        def under(child: str, parent: str) -> bool:
            """Compare whole segments so similarly named choices stay distinct."""
            ancestor = codes[parent]["path"] + ">" + codes[parent]["zh"]
            path = codes[child]["path"]
            return path == ancestor or path.startswith(ancestor + ">")
        for child, parent in [("B-005","B-001"), ("C-024","C-021"), ("D-013","D-011"),
                              ("D-032","D-012"), ("I-009","I-008"), ("I-008","I-006"),
                              ("J-002","J-001"), ("J-025","J-024"), ("J-034","J-033"),
                              ("J-043","J-042"), ("L-015","L-014"), ("Q-023","Q-005")]:
            with self.subTest(child=child):
                self.assertTrue(under(child,parent))
        self.assertFalse(under("I-010","I-006"))
        self.assertNotEqual(codes["J-013"]["path"], codes["J-021"]["path"])
        self.assertEqual(codes["N-013"]["path"], codes["N-015"]["path"])
        for code in ("F-021","F-027","F-028","G-018","G-019","J-005","D-017",
                     "L-005","L-006","L-007","L-008","L-011"):
            self.assertEqual(len(codes[code]["other_paths"]),1,code)

    def test_licensed_outputs(self):
        """Retain the J-005 ID and surface spelling while recording which entry was actually used."""
        doc = annotate("Mia made a bowl. Mia painted the bowl. This bowl is red. The leader is Mia. Some cups broke.",
                       {"systems": ["F","J"]})
        units = [u["annotations"] for u in doc["units"]]
        codes = [{a["code"] for a in record} for record in units]
        self.assertTrue({"F-001","F-008"} <= codes[0])
        self.assertTrue({"F-001","F-009"} <= codes[1])
        self.assertIn("F-028",codes[2])
        self.assertIn("F-026",codes[3])
        self.assertNotIn("F-028",codes[3])
        deictics = {a["value"]: a for record in units for a in record if a["code"]=="J-005"}
        self.assertEqual(deictics["this"]["facets"]["selectivity"],"selective")
        self.assertEqual(deictics["the"]["facets"]["selectivity"],"non-selective")
        self.assertEqual(deictics["a"]["facets"]["extent"],"partial")
        self.assertEqual(deictics["some"]["facets"]["selectivity"],"undetermined")
        self.assertNotEqual(deictics["the"]["system_path"],deictics["a"]["system_path"])
