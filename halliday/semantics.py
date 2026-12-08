"""Relate semantic figures, elements and sequences to their lexicogrammatical realizations (IFG4 ch. 10).

Links inherit the uncertainty of the analyses from which they are built. No reconstruction
supplies an unexpressed agent, and different passages of a text need not describe the same event.
"""
from __future__ import annotations
from collections import defaultdict
from .common import add


def realization_network(doc: dict) -> None:
    """Expose actual rank shifts and role evidence instead of treating every deverbal noun as a proven metaphor."""
    figures={}
    realized=defaultdict(list)
    for u in doc["units"]:
        process=next((a for a in u["annotations"] if a["code"] in {f"F-{i:03}" for i in range(1,7)}),None)
        roles=[a for a in u["annotations"] if a["code"].startswith(("G-","H-"))]
        if not process or not roles:
            continue
        elements=[{"role":a["code"],"span":[a["start"],a["end"]],"status":a["status"]} for a in roles]
        figure={"id":"figure_"+u["id"],"code":"Q-004","clause":u["id"],"segments":u["segments"],
                "status":"candidate","process":process["code"],"process_span":[process["start"],process["end"]],
                "elements":{"code":"Q-005","items":elements}}
        figures[u["id"]]=figure
        candidates=[a for a in u["annotations"] if a["code"] in {"Q-017","Q-018","Q-019","Q-020","Q-021","Q-022","Q-023","Q-024"}]
        if not candidates and process["code"]=="F-001" and any(a["code"]=="G-001" for a in roles):
            # A process realized as a verbal group with an Actor nominal provides a positive congruent comparison.
            figure["realization"]={"code":"Q-001","status":"candidate","basis":"Process as verbal predicate; Actor as participant."}
        for a in candidates:
            if a["code"] in {"Q-017","Q-019","Q-020","Q-021"}:
                realized["logical"].append({"unit":u["id"],"code":a["code"],"span":[a["start"],a["end"]]})
        by_code={a["code"] for a in u["annotations"]}
        if "Q-013" in by_code and "D-006" in by_code and "D-023" in by_code:
            for a in u["annotations"]:
                if a["code"]=="Q-013":
                    a["cross_stratal"]={"meaning":"request for action","realization":"interrogative","status":"candidate",
                                        "alternative":"question about ability or willingness"}
    sequences=[]
    for r in doc["relations"]:
        if r.get("layer")=="clause_nexus" and r["source"] in figures and r["target"] in figures:
            sequences.append({"code":"Q-003","status":"candidate","edge":r["id"],
                              "figures":[figures[r["source"]]["id"],figures[r["target"]]["id"]]})
            if r.get("family")=="expansion":
                realized["logical"].append({"edge":r["id"],"code":r["code"],"level":"clause nexus"})
    # Realization at multiple ranks can be observed without claiming identity of the events expressed.
    domains={x.get("level","below clause nexus") for x in realized["logical"]}
    doc["realization_network"]={"figures":list(figures.values()),"sequences":sequences}
    if len(domains)>1:
        doc["realization_network"]["expansion_across_domains"]={"code":"Q-006","status":"candidate",
             "instances":realized["logical"],"basis":"Expansion candidates at more than one rank in this text."}


def theoretical_metadata() -> dict:
    """Distinguish coordinates and constraints from evidence-bearing labels on a stretch of language."""
    return {
      "A-001":"Stratification is represented by context, semantic realization, lexicogrammar and optional phonological evidence.",
      "A-002":"Each output describes one instance. A corpus distribution requires a defined sample.",
      "A-003":"Experiential selections attach process, participant, circumstance and ergative functions to a clause.",
      "A-004":"Logical selections link clauses and groups in the relations graph.",
      "A-005":"Speech roles, mood and modal assessment coexist with the experiential reading.",
      "A-006":"Theme, information structure and cohesive ties use separate scopes.",
      "A-007":"The bilingual catalogue records system choices and normalized project codes.",
      "A-008":"Constituent spans represent syntagmatic order over immutable source coordinates.",
      "A-009":"A child subcategory and its parent can both occur. Frequency denominators require a selected delicacy.",
      "A-010":"The hierarchy exposes clausal and subclausal units, with embedding represented separately.",
      "A-012":"Group records point to the actual word coordinates in each clause.",
      "A-013":"Each token has a word class and morphological features; selected surface suffixes have spans.",
      "A-015":"Clause and group complexes are represented by typed links.",
      "A-016":"Nominal-group constituents can carry distinct functions in the same group.",
      "A-017":"Modification and dependency are represented in tokens and group-complex links.",
      "A-018":"Token class and functional annotations are independent output fields.",
      "A-020":"Form, function and paradigmatic alternatives have different evidence fields; trinocular review is interpretive.",
      "A-021":"Agnation requires comparing related wordings. An unpacking is an analyst's reconstruction.",
      "A-022":"Supply tone-group spans through prosody settings.",
      "A-023":"CMUdict supplies lexical phoneme and syllable-count candidates; actual syllabification and feet in running speech require external evidence.",
      "A-024":"Tonality concerns the boundaries of information/tone units, supplied independently of clauses.",
      "A-025":"Tonicity is supplied as a tonic span, independently of a theme boundary.",
      "A-026":"Tone is supplied as an external contour category; KEY is offered as a conditional interpretation.",
      "A-027":"Textual development can be examined through ordered clauses, Theme progression and lexical chains.",
      "A-028":"Ontogenesis/phylogenesis require longitudinal or historical evidence beyond a single text.",
      "A-029":"Source offsets and group/embedding links implement boundary notation digitally.",
      "A-030":"The original theory, project code definitions and the resulting instance analyses are separately recorded.",
      "P-011":"Rhetorical structure theory is a comparative boundary in the codebook. No RST parser is asserted.",
      "Q-012":"Modal orientation alternatives have system-specific gaps (IFG4 §10.3); the program emits licensed candidates rather than a Cartesian product."
    }
