"""Build the English verb lexical priors from the licensed NLTK WordNet 3.0 archive.

The build step needs an explicitly selected empty output directory. The installed
annotator reads only the bundled TSV and never downloads or modifies corpora.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
from zipfile import ZipFile


def build(archive: Path, out: Path) -> None:
    """Preserve distinct lexicographer file identifiers in WordNet's sense order."""
    out.mkdir(parents=True, exist_ok=True)
    names = ["wordnet_verbs.tsv", "wordnet_verb_exceptions.tsv", "WORDNET-LICENSE.txt"]
    if any((out / name).exists() for name in names):
        raise FileExistsError("Existing WordNet outputs. Choose a fresh directory.")
    with ZipFile(archive) as z:
        def rows(name: str) -> list[str]:
            """The original WordNet files use ASCII and indent license headers."""
            return z.read("wordnet/" + name).decode("ascii").splitlines()
        lexfile = {r[:8]: r[9:11] for r in rows("data.verb") if r[:1].isdigit()}
        entries = []
        for line in rows("index.verb"):
            if not line or line.startswith(" "):
                continue
            parts = line.split()
            lemma, count = parts[0].replace("_", " "), int(parts[2])
            senses = parts[-count:]
            ordered = ",".join(dict.fromkeys(lexfile[s] for s in senses))
            entries.append(f"{lemma}\t{count}\t{ordered}\n")
        (out / names[0]).write_text("lemma\tsense_count\tlexfiles\n" + "".join(entries),
                                   encoding="utf-8", newline="\n")
        exceptions = [r.split() for r in rows("verb.exc") if r.strip()]
        (out / names[1]).write_text("form\tlemmas\n" + "".join(
            f"{p[0]}\t{','.join(p[1:])}\n" for p in exceptions), encoding="utf-8", newline="\n")
        (out / names[2]).write_bytes(z.read("wordnet/LICENSE"))
    print(f"{len(entries)} verb entries; {len(exceptions)} exception rows")
    print("Archive SHA-256:", hashlib.sha256(archive.read_bytes()).hexdigest())


def main() -> None:
    """Run the offline reproducible build with two explicit paths."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build(args.archive, args.output)


if __name__ == "__main__":
    main()
