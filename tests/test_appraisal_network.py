"""Contrasts for the independently selectable discourse-semantic systems."""
import unittest
from xml.etree import ElementTree
from halliday import annotate
from halliday.appraisal_systems import network, path
from halliday.io import xml_node


class AppraisalNetworkTests(unittest.TestCase):
    """Check public output, source offsets, theory paths and user-supplied readings."""

    def test_three_axes_and_scope(self):
        text = "Leah: Perhaps the very useful atlas will sell.\nTrent: It is not harmonious."
        layer = annotate(text)["appraisal"]
        mentions = {m["expression"]:m for m in layer["mentions"]}
        self.assertEqual(mentions["useful"]["feature"],"valuation")
        self.assertEqual(mentions["useful"]["target"]["text"],"atlas")
        self.assertEqual(mentions["useful"]["holder"]["text"],"Leah")
        self.assertEqual(mentions["harmonious"]["feature"],"balance")
        self.assertEqual(mentions["harmonious"]["reading"],"denied_positive")
        resources = {r["feature"]:r for r in layer["resources"]}
        self.assertEqual(resources["quality_degree"]["target"]["text"],"useful")
        self.assertEqual(resources["quality_degree"]["direction"],"up")
        self.assertEqual(resources["entertain"]["expression"],"Perhaps")
        self.assertEqual(resources["deny"]["expression"],"not")
        for row in [*layer["mentions"],*layer["resources"]]:
            self.assertEqual(text[slice(*row["span"])],row["expression"])
            self.assertEqual(row["path"],path(row["feature"]))
        self.assertTrue(all(path(key)[0]=="appraisal" for key in network()))
        xml = ElementTree.tostring(xml_node("appraisal", layer))
        self.assertEqual(ElementTree.fromstring(xml).findtext(".//resources/item/feature"),"entertain")

    def test_attribution_and_factual_controls(self):
        text = "The curator said that the atlas was ready. The atlas contains many maps. I claimed a refund."
        layer = annotate(text)["appraisal"]
        acknowledgement = next(r for r in layer["resources"] if r["feature"]=="acknowledge")
        self.assertEqual(acknowledgement["source"]["text"],"curator")
        self.assertNotEqual(acknowledgement["scope_clause"],acknowledgement["clause"])
        self.assertIn("number",{r["feature"] for r in layer["resources"]})
        self.assertNotIn("many",{m["expression"] for m in layer["mentions"]})
        self.assertFalse(any(r["feature"]=="distance" for r in layer["resources"]))
        layer=annotate("They praised the curator. Disappointingly, they forecast a loss.")["appraisal"]
        praise, comment=layer["mentions"]
        self.assertEqual((praise["feature"],praise["target"]["text"],praise["holder"]["text"]),("judgement","curator","They"))
        self.assertEqual(comment["target_clause"],comment["clause"])

    def test_branch_filter_custom_category_and_manual_interpretation(self):
        source="An apology of sorts."
        layer=annotate(source,{"appraisal_systems":["graduation"]})["appraisal"]
        self.assertEqual(layer["mentions"],[])
        self.assertEqual([(r["feature"],r["direction"]) for r in layer["resources"]],[("soften","down")])
        cfg={"appraisal_lexicon":{"modular":{"pos":"ADJ","type":"appreciation","subtype":"valuation","polarity":"positive"}}}
        self.assertEqual(annotate("A modular box.",cfg)["appraisal"]["mentions"][0]["feature"],"valuation")
        cfg["appraisal_lexicon"]["modular"]["subtype"]="deny"
        with self.assertRaises(ValueError):
            annotate("A modular box.",cfg)
        review={"feature":"afford","span":[0,len(source)],"quote":source,"evidence":"Reader interprets reluctance in context."}
        cfg={"statuses":["observed"],"appraisal_review":[review]}
        reviewed=annotate(source,cfg)["appraisal"]
        self.assertEqual(reviewed["reviews"][0]["path"][-3:],["invoked","invite","afford"])
        self.assertFalse(reviewed["resources"])
        with self.assertRaises(ValueError):
            annotate("An apology OF sorts.",cfg)
        self.assertNotIn("appraisal",annotate(source,{"appraisal_systems":[]}))

    def test_evaluative_nouns(self):
        """Check explicit naming, nominal reference, inflection and negation scope."""
        cases = [
            ("You are a fool.", "fool", "capacity", "You", "lexically_expressed"),
            ("You aren't a fool.", "fool", "capacity", "You", "denied_negative"),
            ("They are fools.", "fools", "capacity", "They", "lexically_expressed"),
            ("She called him a charlatan.", "charlatan", "veracity", "him", "lexically_expressed"),
            ("They, the cowards, left.", "cowards", "tenacity", "They", "lexically_expressed"),
            ("I didn't meet a fool.", "fool", "capacity", "fool", "lexically_expressed"),
            ("The repair was a godsend.", "godsend", "valuation", "repair", "lexically_expressed"),
        ]
        for text, expression, feature, target, reading in cases:
            with self.subTest(text=text):
                row, = annotate(text)["appraisal"]["mentions"]
                self.assertEqual((row["expression"],row["feature"],row["target"]["text"],row["reading"]),
                                 (expression,feature,target,reading))
                self.assertEqual(text[slice(*row["span"])],expression)
                self.assertEqual(text[slice(*row["target"]["span"])],target)
        controls = ["They polished a gem.", "They served gooseberry fool.", "They fool us.",
                    "The word 'fool' has four letters.", "It was a fool's errand."]
        for text in controls:
            with self.subTest(text=text):
                self.assertFalse(annotate(text)["appraisal"]["mentions"])
        config = {"appraisal_lexicon":{"fool":{"pos":"NOUN","polarity":"exclude"}}}
        self.assertFalse(annotate("You are a fool.",config)["appraisal"]["mentions"])

    def test_stance_verb_frames(self):
        """Check source, propositional scope and incomplete input through the public pipeline."""
        cases = [
            ("I argue that the seal is intact.", "argue", "pronounce", "I"),
            ("We contend the seal is intact.", "contend", "pronounce", "We"),
            ("She argues that the seal is intact.", "argues", "acknowledge", "She"),
            ("I would argue that the seal is intact.", "argue", "entertain", "I"),
            ("We concede that errors remain.", "concede", "concede", "We"),
            ("The audit confirms that the figures match.", "confirms", "endorse", "audit"),
            ("They allege that the figures changed.", "allege", "distance", "They"),
        ]
        for text, expression, feature, source in cases:
            with self.subTest(text=text):
                row, = annotate(text)["appraisal"]["resources"]
                self.assertEqual((row["feature"],row["source"]["text"]),(feature,source))
                self.assertEqual(text[slice(*row["span"])],expression)
                self.assertNotEqual(row["scope_clause"],row["clause"])
        row, = annotate("I argue that")["appraisal"]["resources"]
        self.assertEqual((row["feature"],row["scope_clause"],row["scope_status"]),("pronounce",None,"incomplete"))
        controls = ["I argue about rent.", "I maintain the engine.", "I do not argue that it works.",
                    "Do I argue that it works?", "If I argue that it works, stop me.", "I insist that he leave."]
        for text in controls:
            with self.subTest(text=text):
                self.assertNotIn("pronounce", {r["feature"] for r in annotate(text)["appraisal"]["resources"]})

    def test_noun_inventory_paths(self):
        """Every noun prior resolves to a feature under its declared attitude family."""
        from halliday.appraisal_vocabulary import NOUN_READINGS, PREDICATIVE_NOUNS
        for family, feature, _ in NOUN_READINGS.values():
            self.assertIn(family,path(feature))
        self.assertFalse(PREDICATIVE_NOUNS.difference(NOUN_READINGS))
