"""Orchestrate rank-based analysis and document-wide discourse relations."""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from . import __version__, architecture, experiential, interpersonal, discourse, book_features, semantics, phonology
from .common import catalogue
from .configuration import config_for
from .parsing import parse
from . import appraisal


def clause_checks(unit: dict) -> dict:
    """Report applicability apart from labels. Inspect unfiltered spans so hiding a row never implies absence."""
    rows = unit["annotations"]
    minor = any(a["code"] == "C-030" for a in rows)
    freedom = next((a.get("value") for a in rows if a["code"] == "D-027"), None)
    checks = {}
    for code in ("D-027", "D-028", "D-029"):
        choice = next((a for a in rows if a["code"] == code and a.get("value")), None)
        if choice:
            checks[code] = {"state":"selected", "value":choice["value"], "status":choice["status"]}
        elif minor or code == "D-028" and freedom == "free":
            checks[code] = {"state":"not_applicable", "reason":"minor_clause" if minor else "free_clause"}
        else:
            checks[code] = {"state":"undetermined"}
    addresses = [a for a in rows if a["code"] == "D-021"]
    checks["D-021"] = {"state":"detected" if addresses else "not_detected", "count":len(addresses),
                       "spans":[[a["start"],a["end"]] for a in addresses]}
    return checks


def annotate(text: str, config: dict | None = None) -> dict:
    """Analyze the complete text. Parser batches share one coordinate system and discourse history."""
    if not isinstance(text,str):
        raise TypeError("text must be a Unicode string")
    cfg = config_for(config,len(text))
    doc = {"schema_version":"1.0", "software_version":__version__, "id":"document",
           "language":"en", "text":text,"start":0,"end":len(text),
           "source_sha256":hashlib.sha256(text.encode("utf-8")).hexdigest(),
           "config_sha256":hashlib.sha256(json.dumps(cfg,ensure_ascii=False,sort_keys=True).encode()).hexdigest(),
           "configuration":cfg, "passages":[], "sentences":[], "units":[], "relations":[],
           "annotations":[], "warnings":[]}
    if cfg["source_sha256"] and doc["source_sha256"] != cfg["source_sha256"]:
        raise ValueError("The supplied profile belongs to a different source text (SHA-256 mismatch).")
    parse(doc,cfg)
    experiential.analyze(doc,cfg)
    interpersonal.analyze(doc,cfg)
    discourse.analyze(doc,cfg)
    architecture.enrich(doc,cfg)
    semantics.realization_network(doc)
    if cfg["appraisal_systems"] and (not cfg["systems"] or "E" in cfg["systems"]):
        candidates = not cfg["statuses"] or "candidate" in cfg["statuses"]
        reviews = appraisal.reviewed(doc,cfg) if not cfg["statuses"] or "observed" in cfg["statuses"] else []
        if candidates or reviews:
            layer = appraisal.analyze(doc,cfg) if candidates else appraisal.empty_layer(cfg)
            layer["reviews"] = reviews
            doc["appraisal"] = layer

    def selected(row: dict) -> bool:
        """Apply selection filters after inference so upstream evidence survives downstream analysis."""
        return ((not cfg["systems"] or row["code"].split("-")[0] in cfg["systems"])
                and (not cfg["statuses"] or row["status"] in cfg["statuses"]))

    counts = Counter()
    families = sorted({code.split("-")[0] for code in catalogue()})
    doc["output_scope"] = {
        "selected_families": cfg["systems"] or families,
        "disabled_families": sorted(set(families) - set(cfg["systems"] or families)),
        "status_filter": cfg["statuses"], "prosody_supplied": bool(cfg["prosody"]),
        "pronunciation_dictionary_requested": cfg["pronunciations"],
    }
    for container in [doc,*doc["units"]]:
        if container is not doc and container.get("kind") == "clause" and not cfg["statuses"] and (
                not cfg["systems"] or "D" in cfg["systems"]):
            container["checks"] = clause_checks(container)
        container["annotations"]=[a for a in container["annotations"] if selected(a)]
        for row in container["annotations"]:
            row["owner_id"] = container["id"]
        counts.update(a["status"] for a in container["annotations"])
    # Taxis, projection and reference have simultaneous axes. Keep one relation edge, even
    # when the user selects only an accompanying axis (e.g. K in reported locution L).
    kept=[]
    for relation in doc["relations"]:
        axes={key:value for key,value in relation.items()
              if key!="code" and isinstance(value,str) and value in catalogue()}
        relation["axis_codes"]=axes
        if selected(relation) or any(selected({"code":c,"status":relation["status"]}) for c in axes.values()):
            kept.append(relation)
    doc["relations"]=kept
    if cfg["systems"] or cfg["statuses"]:
        def shows(code: str, status: str = "candidate") -> bool:
            """Auxiliary views obey the same active family/status selection as annotation rows."""
            return selected({"code":code,"status":status})
        visible={r["id"] for r in kept}
        for r in kept:
            if r.get("parent_relation_id") and r["parent_relation_id"] not in visible:
                r["parent_relation_id"]=None
        for item in doc.get("clause_complexes",[]):
            item["relation_ids"]=[i for i in item["relation_ids"] if i in visible]
        doc["clause_complexes"]=[c for c in doc.get("clause_complexes",[]) if shows("K-001") and c["relation_ids"]]
        if not shows("P-009"):
            doc.pop("lexical_chains",None)
        if not shows("Q-029"):
            doc.pop("discourse_metrics",None)
            doc.pop("realization_network",None)
        if not (shows("P-010") or shows("N-001")):
            doc.pop("cohesion_profile",None)
        elif "cohesion_profile" in doc:
            doc["cohesion_profile"]["relation_counts"]=dict(Counter(r.get("layer","") for r in kept
                if r["code"].startswith(("N-","O-","P-"))))
    counts.update(r["status"] for r in doc["relations"])
    book_features.extend(doc)
    if cfg["systems"] or (cfg["statuses"] and "candidate" not in cfg["statuses"]):
        doc.pop("book_features",None)
    architecture.hierarchy(doc)
    phonology.analyze(doc,cfg)
    rank_counts = Counter(u["rank_status"] for u in doc["units"])
    excluded = sum(rank_counts[k] for k in ("group_complex_member","conjunctive_expression","rank_undetermined"))
    doc["summary"]={"characters":len(text),"passages":len(doc["passages"]),"sentences":len(doc["sentences"]),
                    "clause_candidates":len(doc["units"])-excluded,
                    "ranking_verbal_clauses":sum(discourse.is_ranking_verbal(u) for u in doc["units"]),
                    "embedded_clauses":rank_counts["embedded"]+rank_counts["embedding_candidate"],
                    "rank_undetermined":rank_counts["rank_undetermined"],"relations":len(doc["relations"]),
                    "records_by_status":dict(counts),"catalogue_entries":len(catalogue())}
    return doc
