"""Clause-level FREEDOM and POLARITY, using local evidence and coordination context."""
from __future__ import annotations

import re
from ._ifg_groups import Clause, NEGATIVE, SUBJECT, Token, form


def freedom_of(unit: dict, units: dict[str, dict], source: str) -> str | None:
    """Follow the coordination host; an overtly quoted clause can have its own mood."""
    if unit.get("rank_status") == "rank_undetermined":
        return None
    if unit.get("infinitive_analysis", {}).get("rank") in {"purpose","projection","embedded"}:
        return "bound"
    seen = set()
    while unit["relation_hint"] == "conj":
        if any(t["dep"] == "mark" and t["head"] == unit["root_start"] for t in unit["tokens"]):
            return "bound"
        parent = units.get(unit.get("parent_clause_id"))
        if not parent or parent["id"] in seen:
            return None
        seen.add(parent["id"])
        unit = parent
    dep = unit["relation_hint"]
    if dep == "ccomp":
        first = next((t for t in unit["tokens"] if t["pos"] != "PUNCT"), None)
        if first and re.search(r"""["“‘]\s*$""", source[max(0, first["start"]-8):first["start"]]):
            return "free"
    if dep in {"root","parataxis"}:
        return "free"
    if dep in {"advcl","relcl","acl","acl:relcl","csubj","csubjpass","xcomp","ccomp","pcomp"}:
        return "bound"
    return None


def polarity_of(c: Clause) -> tuple[str | None, list[Token], str]:
    """Locate negative predicates or quantified arguments; conflicting scopes remain open."""
    cues, uncertain = [], []
    predicates = {t["start"] for t in c.verbs}
    for i, t in enumerate(c.words):
        w = form(t)
        head = c.by_start.get(t["head"])
        following = form(c.words[i+1]) if i+1 < len(c.words) else ""
        if w in {"not","n't"} and following in {"only","just","merely"}:
            continue
        if w in NEGATIVE | {"seldom","rarely","nowhere","hardly","scarcely"}:
            if head and head["start"] in predicates:
                cues.append(t)
            elif t["dep"] == "neg":
                uncertain.append(t)
        elif w in {"no","nobody","nothing","none","neither"}:
            nominal = head if t["dep"] in {"det","predet"} else t
            if w == "no" and following == "longer" and head and head["head"] in predicates:
                cues.append(t)
            elif nominal and nominal["dep"] in SUBJECT | {"dobj","obj","attr","dative"} and nominal["head"] in predicates:
                cues.append(t)
            elif w == "no" and t["dep"] == "det" and head and head["dep"] == "pobj":
                prep = c.by_start.get(head["head"])
                pattern = (form(prep),head["lemma"].lower()) if prep else None
                if prep and prep["head"] in predicates and pattern in {
                        ("under","circumstance"),("at","point"),("by","mean"),("by","means"),("at","time"),("in","way")}:
                    cues.append(t)
                else:
                    uncertain.append(t)
    if uncertain or len(cues) > 1:
        return None, cues + uncertain, "Multiple negators or uncertain scope; review the local construction."
    if cues:
        return "negative", cues, "Negative operator, adverb or quantified clause argument (§4.5)."
    return "positive", [c.finite or c.event], "Affirmative predicate; no clause-scoped negative identified."
