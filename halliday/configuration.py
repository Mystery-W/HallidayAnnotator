"""Validate JSON configuration before parsing; invalid dictionaries never silently alter the analysis."""
from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from .common import catalogue, STATUSES
from .appraisal_systems import network, path

DEFAULT = {"model": "en_core_web_sm", "chunk_chars": 20000, "speaker_labels": True,
           "cohesion_window": 8, "lexical_relations": [], "process_lexicon": {}, "register": {},
           "prosody": [], "systems": [], "statuses": [], "review": [], "token_rules": [],
           "source_sha256": None, "pronunciations": False, "appraisal_lexicon": {}, "appraisal_window": 3,
           "appraisal_systems": ["attitude", "engagement", "graduation"], "appraisal_review":[]}


def span_ok(span, size: int) -> bool:
    """Accept half-open Unicode offsets into the exact unmodified source string."""
    return (isinstance(span, (list, tuple)) and len(span) == 2 and
            all(type(x) is int for x in span) and 0 <= span[0] < span[1] <= size)


def config_for(raw: Mapping | None, size: int) -> dict:
    """Merge supplied settings with independent defaults, checking cross-references and spans."""
    if raw is not None and not isinstance(raw, Mapping):
        raise ValueError("Configuration must be a JSON object.")
    raw = dict(raw or {})
    bad = raw.keys() - DEFAULT.keys()
    if bad:
        raise ValueError(f"Unknown config keys: {sorted(bad)}")
    cfg = {**deepcopy(DEFAULT), **deepcopy(raw)}
    for key in ("chunk_chars", "cohesion_window", "appraisal_window"):
        if type(cfg[key]) is not int or cfg[key] < (256 if key == "chunk_chars" else 1):
            raise ValueError(f"Invalid {key}")
    if not isinstance(cfg["model"],str) or not cfg["model"] or type(cfg["speaker_labels"]) is not bool:
        raise ValueError("Expected model name and boolean speaker_labels.")
    codes = catalogue()
    branches = cfg["appraisal_systems"]
    if not isinstance(branches, list) or any(x not in ("attitude","engagement","graduation") for x in branches):
        raise ValueError("appraisal_systems expects attitude, engagement or graduation.")
    reviews=cfg["appraisal_review"]
    if not isinstance(reviews,list):
        raise ValueError("appraisal_review expects a list.")
    for row in reviews:
        if (not isinstance(row,dict) or not isinstance(row.get("feature"),str) or row["feature"] not in network()
                or not span_ok(row.get("span"),size)
                or not all(isinstance(row.get(k),str) and row[k].strip() for k in ("quote","evidence"))):
            raise ValueError("appraisal_review requires a feature ID, span, exact quote and evidence.")
    custom = cfg["appraisal_lexicon"]
    if not isinstance(custom,dict):
        raise ValueError("appraisal_lexicon must be an object keyed by lemma.")
    for word,item in custom.items():
        if (not isinstance(word,str) or not word.strip() or not isinstance(item,dict)
                or set(item)-{"pos","polarity","type","subtype"} or item.get("pos") not in ("ADJ","VERB","NOUN","ADV")
                or item.get("polarity") not in ("positive","negative","exclude")
                or item.get("type","attitude") not in ("attitude","affect","judgement","appreciation")):
            raise ValueError(f"Invalid appraisal_lexicon entry {word!r}")
        if "subtype" in item:
            sub = item["subtype"]
            if (not isinstance(sub,str) or sub not in network() or item.get("type") not in
                    ("affect","judgement","appreciation") or item["type"] not in path(sub)):
                raise ValueError(f"Invalid appraisal subtype for {word!r}")
    cfg["appraisal_lexicon"]={k.strip().casefold():v.copy() for k,v in custom.items()}
    if type(cfg["pronunciations"]) is not bool:
        raise ValueError("pronunciations must be a boolean.")
    families = {c.split("-")[0] for c in codes}
    for key, possible in (("systems", families), ("statuses", STATUSES)):
        if not isinstance(cfg[key],list) or any(x not in possible for x in cfg[key]):
            raise ValueError(f"Invalid {key}; allowed: {sorted(possible)}")
    allowed_processes = {f"F-{n:03}" for n in range(1,7)}
    if not isinstance(cfg["process_lexicon"],dict):
        raise ValueError("process_lexicon must map a lemma to a ranked list of process codes.")
    for lemma, values in cfg["process_lexicon"].items():
        if not isinstance(lemma,str) or not lemma.strip() or not isinstance(values,list) or not values or any(x not in allowed_processes for x in values):
            raise ValueError(f"Invalid process_lexicon entry {lemma!r}")
    cfg["process_lexicon"] = {k.strip().lower():v for k,v in cfg["process_lexicon"].items()}
    if not isinstance(cfg["lexical_relations"],list) or any(
            not isinstance(row,(list,tuple)) or len(row)!=3 or not all(isinstance(v,str) and v.strip() for v in row)
            or row[2] not in {f"P-{n:03}" for n in range(2,9)} for row in cfg["lexical_relations"]):
        raise ValueError("lexical_relations expects triples of two lemmas and a P-002 through P-008 relation.")
    if not isinstance(cfg["register"],dict):
        raise ValueError("register must be a dictionary.")
    for key in ("review","prosody","token_rules"):
        if not isinstance(cfg[key],list) or not all(isinstance(row,dict) for row in cfg[key]):
            raise ValueError(f"{key} must be a list of objects")
    for row in cfg["review"]:
        if row.get("code") not in codes or not span_ok(row.get("span"),size) or not row.get("evidence"):
            raise ValueError("review requires a known code, valid span and evidence.")
    for row in cfg["prosody"]:
        if not span_ok([row.get("start"),row.get("end")],size) or row.get("tone") not in (1,2,3,4,5,13,53):
            raise ValueError("prosody requires a valid tone-group range and tone (1–5, 13, 53).")
        for key in ("tonic","given","new"):
            if key in row and (not span_ok(row[key],size) or row[key][0]<row["start"] or row[key][1]>row["end"]):
                raise ValueError(f"Prosodic span {key} must be inside its tone group.")
    for rule in cfg["token_rules"]:
        if rule.get("code") not in codes or not rule.get("evidence") or not isinstance(rule.get("pattern"), list) or not rule["pattern"]:
            raise ValueError("A token rule requires code, evidence and a nonempty pattern.")
        if any(not isinstance(p,dict) or not p or p.keys()-{"text","lemma","pos","tag","dep"} or
               not all(isinstance(v,str) for v in p.values()) for p in rule["pattern"]):
            raise ValueError("Use token conditions text, lemma, pos, tag or dep with string values.")
    return cfg
