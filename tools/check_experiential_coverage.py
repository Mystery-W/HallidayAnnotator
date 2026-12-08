"""Measure bare-lemma coverage on a pinned external corpus (no runtime model required).

Downloads English Web Treebank 2.15 train/dev/test to memory, or accepts a local
checkout. Only aggregate counts and input hashes are printed. Corpus files are
not bundled with the annotator. Re-running with a local checkout is offline.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from urllib.request import urlopen

REVISION = "4dc8e10cf32352e11ab2c46e024b19853b91546e"
BASE = f"https://raw.githubusercontent.com/UniversalDependencies/UD_English-EWT/{REVISION}/"
LEXICON = Path(__file__).resolve().parents[1] / "halliday/data/wordnet_verbs.tsv"


def load_split(split: str, directory: Path | None) -> tuple[Counter[str], str]:
    """Count one lexical verb per integer CoNLL-U word ID, skipping auxiliary tokens."""
    filename = f"en_ewt-ud-{split}.conllu"
    if directory:
        raw = (directory / filename).read_bytes()
    else:
        with urlopen(BASE + filename, timeout=90) as stream:
            raw = stream.read()
    counts: Counter[str] = Counter()
    for line in raw.decode("utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        cols = line.split("\t")
        if len(cols) != 10:
            raise ValueError(f"Invalid CoNLL-U row in {filename}.")
        if cols[0].isdigit() and cols[3] == "VERB" and cols[2] != "_":
            counts[cols[2].lower()] += 1
    if not counts:
        raise ValueError(f"No VERB records in {filename}.")
    return counts, hashlib.sha256(raw).hexdigest()


def compare(counts: Counter[str], lemmas: set[str]) -> dict:
    """Two denominators preserve the distinction between token and vocabulary coverage."""
    ranked = sorted(counts, key=lambda k: (-counts[k], k))
    matched = [k for k in ranked if k in lemmas]
    top = {}
    for n in (100, 500, 1000, 2000):
        group = ranked[:n]
        if len(group) == n:
            top[str(n)] = sum(k in lemmas for k in group)
    return {"attested_lemmas": len(counts), "matched_lemmas": len(matched),
            "verb_tokens": counts.total(), "matched_tokens": sum(counts[k] for k in matched),
            "matched_in_top_n_types": top,
            "most_frequent_unlisted": [[k, counts[k]] for k in ranked if k not in lemmas][:10]}


def main() -> None:
    """Write UTF-8 JSON to stdout; report inaccessible source data with a nonzero exit."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, help="Local directory containing the three original CoNLL-U files")
    args = parser.parse_args()
    with LEXICON.open(encoding="utf-8", newline="") as src:
        lemmas = {row["lemma"] for row in csv.DictReader(src, delimiter="\t")}
    total: Counter[str] = Counter()
    reports = {}
    for split in ("train", "dev", "test"):
        values, digest = load_split(split, args.corpus)
        reports[split] = {**compare(values, lemmas), "sha256": digest}
        total.update(values)
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps({"dataset": "UD English EWT r2.15", "revision": REVISION,
                      "lexicon_sha256": hashlib.sha256(LEXICON.read_bytes()).hexdigest(),
                      "splits": reports, "pooled": compare(total, lemmas)},
                     indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
