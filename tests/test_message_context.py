"""Regression cases for grammatical and positional contrasts in the public API."""
import unittest

from halliday import annotate


def messages(text: str) -> list[dict]:
    """Select just N-system links so that clause relations stay independently testable."""
    return [r for r in annotate(text,{"pronunciations":False})["relations"] if r.get("layer")=="message_conjunction"]


class MessageContextTest(unittest.TestCase):
    """Check positions, nonconnective uses, discontinuous signals, and source scope."""
    def test_however(self):
        for ending in ("However, the fan kept running.","The fan, however, kept running.","The fan kept running, however."):
            with self.subTest(ending=ending):
                self.assertEqual([r["code"] for r in messages("The motor stopped. "+ending)],["N-015"])
        self.assertFalse(messages("The motor stopped. However hard we tried, it would not restart."))

    def test_correlative(self):
        text="On the one hand, the cabin is cheap. Sam took notes. On the other hand, the cabin is cold."
        row,=messages(text)
        self.assertEqual([text[slice(*s)] for s in row["marker_spans"]],["On the one hand","On the other hand"])
        self.assertIn("cheap",text[slice(*row["source_span"])])

    def test_still(self):
        self.assertFalse(messages("The motor stopped. The fan is still spinning."))
        self.assertEqual(messages("The motor stopped. Still, the fan is spinning.")[0]["code"],"N-039")


if __name__=="__main__":
    unittest.main()
