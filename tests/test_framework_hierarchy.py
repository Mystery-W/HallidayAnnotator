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
