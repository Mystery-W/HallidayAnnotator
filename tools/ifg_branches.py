"""Attach bilingual explanations to catalogue groups and editorial network branches.

Glossary sections select a family or network. The * section holds shared terms.
An @ before an English label marks a project reading aid. Each row holds Chinese
aliases, English, definition, and optionally an authored example and source IDs.
"""
from __future__ import annotations

import re
from pathlib import Path

GLOSSARY = Path(__file__).with_name("ifg_branch_glossary.txt")


def read_glossary() -> dict:
    """Load curated rows and reject duplicate keys, missing definitions, and malformed examples."""
    terms = {}
    scope = ""
    for number, raw in enumerate(GLOSSARY.read_text("utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            scope = line[1:-1]
            continue
        fields = line.split("|")
        if not scope or not 3 <= len(fields) <= 5:
            raise ValueError(f"Malformed glossary line {number}")
        labels, en, definition, example, refs = (fields + ["", ""])[:5]
        if not re.search("[A-Za-z]", en) or not definition.strip() or example.count("**") % 2:
            raise ValueError(f"Incomplete glossary line {number}")
        term = dict(en=en.lstrip("@"), definition=definition, editorial=en.startswith("@"))
        if example:
            term["example"] = example
        if refs:
            term["refs"] = refs.split()
        for label in labels.split("~"):
            key = (scope, label)
            if key in terms:
                raise ValueError(f"Duplicate {key} on line {number}")
            terms[key] = term
    return terms


def branch_metadata(entries: dict, families: dict, maps: dict, sources: dict) -> dict:
    """Resolve every clickable parent before delivery. Missing definitions fail the build."""
    terms = read_glossary()
    missing = set()
    # A coded choice may now open a subsystem. Use its existing entry when
    # the same family has exactly one code with that label (e.g. C-001 Theme).
    choices = {}
    for code, entry in entries.items():
        key = (code.split("-")[0], entry["zh"])
        choices.setdefault(key, []).append(entry)

    def resolve(scope: str, label: str) -> dict:
        """Prefer the current domain when a Chinese label names several concepts."""
        term = terms.get((scope, label)) or terms.get(("*", label))
        candidates = choices.get((scope, label), [])
        if term is None and len(candidates) == 1:
            entry = candidates[0]
            term = dict(en=entry["en"], definition=entry["definition"], editorial=False, refs=entry["refs"])
        if term is None:
            missing.add((scope, label))
            return {}
        if set(term.get("refs", [])) - sources.keys():
            raise ValueError(f"Unknown book reference for {scope}/{label}")
        return term

    directory = {family: {name: resolve(family, name)} for family, name in families.items()}
    for code, entry in entries.items():
        family = code.split("-")[0]
        for path in [entry["path"], *entry.get("other_paths", [])]:
            for label in re.split(r"\s*[>＞]\s*", path):
                if label not in directory[family]:
                    directory[family][label] = resolve(family, label)

    def visit(node: dict, scope: str) -> None:
        """Annotate each occurrence, since a choice may be reachable on several paths."""
        if node["children"]:
            if "gloss" not in node:
                node["gloss"] = resolve(scope, node["label"])
            for child in node["children"]:
                visit(child, scope)

    for scope, network in maps.items():
        visit(network["tree"], scope)
    if missing:
        raise ValueError("Missing branch glossary entries:\n" + "\n".join(f"{s}: {l}" for s,l in sorted(missing)))
    return directory
