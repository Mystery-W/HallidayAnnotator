"""Build a portable read-only lexical index for the Chapter 9 candidate rules.

Run with the Princeton WordNet 3.0 corpus ZIP distributed by NLTK. Take at
most the two most frequent senses per lemma/POS, in the order of the index
files. Store direct lexical and semantic pointers only, without definitions.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path
from zipfile import ZipFile


def build(archive: Path, destination: Path) -> None:
    """Read the English WordNet source; refuse to overwrite an existing index."""
    labels = {"noun": "n", "verb": "v", "adj": "a", "adv": "r"}
    if destination.exists():
        raise FileExistsError(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(archive) as source, sqlite3.connect(destination) as db:
        words: dict[tuple[str, str], list[str]] = {}
        pointers: dict[str, tuple[list[str], list[str], list[tuple[int, str, int]]]] = {}
        members: dict[str, list[str]] = {}
        for name, pos in labels.items():
            for raw in source.open(f"wordnet/index.{name}"):
                if raw.startswith(b" "):
                    continue
                row = raw.decode("utf-8").split()
                lemma, count = row[0], int(row[2])
                if "_" not in lemma:
                    words[(lemma, pos)] = [pos + n for n in row[-count:][:2]]
            for raw in source.open(f"wordnet/data.{name}"):
                if raw.startswith(b" "):
                    continue
                row = raw.decode("utf-8").split("|", 1)[0].split()
                key, count = pos + row[0], int(row[3], 16)
                names = [w.split("(")[0].lower() for w in row[4:4 + 2 * count:2]]
                members[key] = names
                cursor = 4 + 2 * count
                hyper, whole, antonym = [], [], []
                for i in range(int(row[cursor])):
                    symbol, offset, kind, index = row[cursor + 1 + i*4:cursor + 5 + i*4]
                    target = ("a" if kind == "s" else kind) + offset
                    if symbol in {"@", "@i"}:
                        hyper.append(target)
                    elif symbol in {"#p", "#m", "#s"}:
                        whole.append(target)
                    elif symbol == "!":
                        antonym.append((int(index[:2], 16), target, int(index[2:], 16)))
                pointers[key] = hyper, whole, antonym
        db.execute("CREATE TABLE lex (lemma TEXT, pos TEXT, features TEXT, PRIMARY KEY(lemma,pos)) WITHOUT ROWID")
        for (lemma, pos), senses in words.items():
            hyper, whole, opposite = set(), set(), set()
            for sense in senses:
                ancestors, wholes, antonyms = pointers[sense]
                hyper.update(ancestors)
                whole.update(wholes)
                for source_i, target, target_i in antonyms:
                    if source_i and target_i and members[sense][source_i-1] == lemma:
                        opposite.add(members[target][target_i-1])
            data = [senses, sorted(hyper), sorted(whole), sorted(opposite)]
            db.execute("INSERT INTO lex VALUES (?,?,?)", (lemma, pos, json.dumps(data,separators=(",",":"))))
        (destination.parent / "discourse-wordnet-LICENSE.txt").write_bytes(source.read("wordnet/LICENSE"))


def main() -> None:
    """Accept explicit archive/output paths so the generator also runs on Windows."""
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", type=Path)
    cli.add_argument("destination", type=Path)
    args = cli.parse_args()
    build(args.archive, args.destination)


if __name__ == "__main__":
    main()
