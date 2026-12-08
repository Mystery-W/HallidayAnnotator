"""Development contrasts for automatic appraisal; none are evaluation passages."""
import unittest
from halliday import annotate
from halliday.appraisal import lexicon


class AppraisalTest(unittest.TestCase):
    """Check local scope, discourse identity and the effect of input settings."""
    def test_scope(self):
        doc=annotate("The couch is not only beautiful but reliable. I did not buy the wonderful vase.")
        rows={m["expression"]:m for m in doc["appraisal"]["mentions"]}
        for word in ("beautiful","reliable","wonderful"):
            self.assertEqual(rows[word]["polarity"],"positive")
            self.assertFalse(rows[word]["negators"])
        self.assertGreater(len(lexicon()),300)

    def test_revision_and_different_targets(self):
        doc=annotate("I thought the draft was awful. Now it looks good.")
        change,=doc["appraisal"]["changes"]
        self.assertEqual((change["target"],change["direction"]),("draft","negative_to_positive"))
        self.assertFalse(annotate("The engine is not awful, but the seat is uncomfortable.")["appraisal"]["changes"])
        self.assertFalse(annotate("Kim: The bridge is awful.\nNoah: But the bridge is excellent.")["appraisal"]["changes"])

    def test_profile_and_filters(self):
        cfg={"appraisal_lexicon":{"modular":{"pos":"ADJ","polarity":"positive","type":"appreciation"}}}
        doc=annotate("A modular hinge snapped.",cfg)
        m,=doc["appraisal"]["mentions"]
        self.assertEqual((m["target"]["text"],m["lexicon"]),("hinge","user"))
        self.assertTrue(any(a["code"]=="J-010" for a in doc["units"][0]["annotations"]))
        self.assertNotIn("appraisal",annotate("A wonderful tool.",{"systems":["J"]}))
        self.assertNotIn("appraisal",annotate("A wonderful tool.",{"statuses":["observed"]}))
        self.assertEqual(annotate("A wonderful tool.",{"appraisal_lexicon":{"wonderful":{"pos":"ADJ","polarity":"exclude"}}})["appraisal"]["mentions"],[])

    def test_attribution(self):
        d=annotate("Ava said the plan was horrible. Ben said the plan was wonderful.")
        self.assertEqual([m["holder"]["key"] for m in d["appraisal"]["mentions"]],["ava","ben"])
        self.assertFalse(d["appraisal"]["changes"])


if __name__=="__main__":
    unittest.main()

