"""Public API regressions for source-coordinate integrity, customization, cross-rank links and file safety."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

from halliday import annotate
from halliday.common import catalogue
from halliday.io import input_text, save
from halliday.configuration import config_for


class ContractTest(unittest.TestCase):
    """Test machine-checkable invariants independently of contextual linguistic adjudication."""

    def test_rank_and_input(self):
        """Dialogue labels, CR/LF and Unicode must not displace the token evidence or its head."""
        source="Ana: Élodie read the note that the editor sent.\r\nBo: Where did she find it?\r\n"
        doc=annotate(source)
        self.assertEqual(doc["text"],source)
        self.assertEqual([p["speaker"] for p in doc["passages"]],["Ana","Bo"])
        parents={u["id"] for u in doc["units"]}
        starts={t["start"] for u in doc["units"] for t in u["tokens"]}
        for u in doc["units"]:
            self.assertTrue(u["parent_clause_id"] is None or u["parent_clause_id"] in parents)
            for t in u["tokens"]:
                self.assertEqual(source[t["start"]:t["end"]],t["text"])
                self.assertIn(t["head"],starts)
            for a in u["annotations"]:
                self.assertIn(a["code"],catalogue())
                self.assertTrue(0<=a["start"]<=a["end"]<=len(source))
        for r in doc["relations"]:
            self.assertIn(r["source"],parents)
            self.assertIn(r["target"],parents)
        self.assertTrue(any(u["relation_hint"] in {"relcl","acl"} and u["parent_clause_id"]
                            for u in doc["units"]))
        self.assertEqual(doc["hierarchy"][0]["kind"],"turn")

    def test_configuration(self):
        """User-supplied lexical readings and text-pattern candidates work through the public entry point."""
        doc=annotate("They glaze the tiles.",{"process_lexicon":{"glaze":["F-005"]},
            "token_rules":[{"code":"B-006","pattern":[{"lemma":"tile"}],"evidence":"Collection study terminology"}]})
        items=[a for u in doc["units"] for a in u["annotations"]]
        self.assertTrue(any(a["code"]=="F-005" for a in items))
        self.assertTrue(any(a.get("origin")=="user_rule" for a in items))
        with self.assertRaises(ValueError):
            config_for({"systems":["UNKNOWN"]},10)
        with self.assertRaises(ValueError):
            annotate("Different text",{"source_sha256":"wrong"})

    def test_filters_and_external_evidence(self):
        """Restrict output without disabling the upstream analysis on which a selection depends."""
        doc=annotate("Maya said that the ferry stopped.",{"systems":["K"],"statuses":["candidate"]})
        self.assertTrue(all(a["code"].startswith("K-") and a["status"]=="candidate"
                            for owner in [doc,*doc["units"]] for a in owner["annotations"]))
        self.assertTrue(any("K-004" in e["axis_codes"].values() for e in doc["relations"]))
        ordinary=annotate("Maya stopped.")
        self.assertFalse(any(a["code"].startswith("R-") for a in ordinary["annotations"]))
        oral=annotate("Maya stopped.",{"prosody":[{"start":0,"end":13,"tone":1,"basis":"illustration","tonic":[5,12]}]})
        self.assertTrue(any(a["code"]=="R-001" and a["status"]=="candidate" for a in oral["annotations"]))

    def test_long_and_empty(self):
        """Multiple chunks must retain document identity and valid offsets, including very long unbroken strings."""
        for text in ("","   ","...","X"*1500,("A bell rang. "*70)+"The bell stopped."):
            with self.subTest(length=len(text)):
                doc=annotate(text,{"chunk_chars":256})
                self.assertEqual(doc["summary"]["characters"],len(text))
                if len(text)>256:
                    self.assertTrue(any(w["type"]=="parse_chunk_boundary" for w in doc["warnings"]))
                if not text.strip():
                    self.assertEqual(doc["units"],[])

    def test_files(self):
        """Original characters, including control characters in XML values, must survive export."""
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"复核 目录"/"样本.xml"
            obj={"text":"甲\r\n乙\u0001","items":[1,True,None]}
            save(path,obj,"xml")
            self.assertEqual(ET.parse(path).find("text").get("encoding"),"base64-utf8")
            with self.assertRaises(FileExistsError):
                save(path,obj,"xml")
            json_path=path.with_suffix(".json")
            save(json_path,obj,"json")
            self.assertEqual(json.loads(input_text(json_path)),obj)

    def test_script_and_lexical_readings(self):
        """The English pipeline retains out-of-script paragraphs and distinguishes lexical from utterance stress."""
        self.assertNotIn("lexical_phonology", annotate("I read the note."))
        doc=annotate("中文段落。\n\nI read the note.", {"pronunciations":True})
        self.assertTrue(any(w["type"]=="outside_english_script" for w in doc["warnings"]))
        self.assertEqual(doc["passages"][0]["sentence_ids"],[])
        self.assertGreaterEqual(len(doc["lexical_phonology"]["entries"]["read"]),2)
        self.assertFalse(any(a["code"].startswith("R-") for a in doc["annotations"]))


if __name__=="__main__":
    unittest.main()
