"""Rebuild the adjective resource from Pattern's PDDL English subjectivity XML."""
from __future__ import annotations
import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean
from xml.etree import ElementTree


def build(source: Path) -> dict:
    """Collapse senses to a cautious prior, excluding neutral, mixed and weak evidence."""
    senses = defaultdict(list)
    for entry in ElementTree.parse(source).getroot().findall("word"):
        term = entry.get("form", "").casefold()
        if entry.get("pos") == "JJ" and term.isalpha():
            senses[term].append((float(entry.attrib["polarity"]), float(entry.attrib["subjectivity"])))
    terms = {}
    for term, rows in sorted(senses.items()):
        scores = [p for p, _ in rows]
        strong = {p > 0 for p in scores if abs(p) >= .25}
        polarity = mean(scores)
        if len(strong) == 1 and abs(polarity) >= .30 and mean(s for _, s in rows) >= .45:
            terms[term] = "positive" if polarity > 0 else "negative"
    return {"source":"Pattern English subjectivity lexicon 1.3 (TextBlob 0.18.0.post0), PDDL",
            "source_sha256":hashlib.sha256(source.read_bytes()).hexdigest(), "terms":terms}


def main() -> None:
    """Write portable JSON without requiring TextBlob at runtime."""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("xml", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    args.output.write_text(json.dumps(build(args.xml), indent=1, ensure_ascii=False)+"\n", encoding="utf8")


if __name__ == "__main__":
    main()

