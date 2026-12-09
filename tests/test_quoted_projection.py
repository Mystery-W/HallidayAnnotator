"""End-to-end quotation contrasts, including punctuation, paragraph and speaker boundaries."""
import unittest
from halliday import annotate


class QuoteProjectionTests(unittest.TestCase):
    """Verify locution/idea, exact source wording, navigation IDs and negative controls."""

    def test_user_example(self):
        source='Mr Thompson said that I was clever. In fact, he praised me "You are a clever boy."'
        d=annotate(source)
        quotes=[r for r in d["relations"] if r.get("quote_frame")]
        quote,=quotes
        self.assertEqual(quote["code"],"L-005")
        self.assertEqual(source[slice(*quote["source_span"])],"praised")
        self.assertEqual(source[slice(*quote["target_span"])],"You are a clever boy.")
        self.assertEqual(quote["projector"]["text"],"he")
        self.assertTrue(any(r["code"]=="L-006" for r in d["relations"]))
        self.assertEqual(len([r for r in d["relations"] if r["code"]=="L-005"]),1)
        term=next(m for m in d["appraisal"]["mentions"] if m["target"] and m["expression"]=="clever" and m["clause"]==quote["target"])
        self.assertEqual(term["holder"]["projection_id"],quote["id"])

    def test_extended_and_reversed(self):
        source="The editor replied.\n\n“You can stay. We will need you.”"
        d=annotate(source,{"systems":["L"]})
        r,=[r for r in d["relations"] if r.get("quote_frame")]
        self.assertTrue(r["cross_passage"] and r["cross_sentence"])
        self.assertEqual(r["quoted_sentence_ids"],["s2","s3"])
        self.assertEqual(source[slice(*r["quotation_span"])],"“You can stay. We will need you.”")
        self.assertEqual(r["layer"],"discourse_projection")
        for text,code in [('“We are ready,” Noah replied.',"L-005"),("Mia thought: ‘I won’t leave.’","L-007")]:
            with self.subTest(text=text):
                r,=[r for r in annotate(text)["relations"] if r.get("quote_frame")]
                self.assertEqual(r["code"],code)

    def test_exclusions(self):
        for source in ['He praised the curator.', 'He praised the film "I Am Sam".',
                       'She said nothing. "I can help."','She praised me. "You are right.',
                       'Ava: I told him.\nBo: "You can leave."']:
            with self.subTest(source=source):
                self.assertFalse(any(r["code"] in {"L-005","L-007"} for r in annotate(source)["relations"]))
