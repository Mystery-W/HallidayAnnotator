"""Derive cross-rank views from real annotation spans; the underlying token sequence stays authoritative."""
from __future__ import annotations
from collections import defaultdict
from bisect import bisect_left
from .common import add

GROUP_LABELS = {"J-001":"nominal_group", "J-039":"adverbial_group", "J-040":"conjunction_group",
                "J-041":"preposition_group", "J-042":"prepositional_phrase"}
ROLE_FAMILIES = {"C-003":"textual","D-012":"interpersonal", **{f"G-{i:03}":"experiential" for i in range(1,27)}}


def morphology(t: dict) -> dict:
    """Describe surface exponents only when spelling and the POS tag license a visible suffix."""
    word = t["text"].lower()
    suffixes = {"VBD":("ed",), "VBN":("ed",), "VBG":("ing",), "NNS":("s",), "VBZ":("s",),
                "JJR":("er",),"JJS":("est",)}
    suffix = next((s for s in suffixes.get(t["tag"],()) if word.endswith(s)
                   and word != t["lemma"].lower() and len(word)>len(s)), None)
    out = {"features":t["morph"]}
    if suffix is not None:
        out["surface_suffix"] = {"start":t["end"]-len(suffix),"end":t["end"],"form":suffix,
                                 "status":"candidate"}
    return out


def enrich(doc: dict, cfg: dict) -> None:
    """Create rank and metafunction views, preserving evidence ownership for user rules and human reviews."""
    for unit in doc["units"]:
        tokens = unit["tokens"]
        starts = [t["start"] for t in tokens]
        for t in tokens:
            t["morphology"] = morphology(t)
        for rule in cfg["token_rules"]:
            width = len(rule["pattern"])
            for i in range(len(tokens)-width+1):
                group = tokens[i:i+width]
                if any(doc["text"][a["end"]:b["start"]].strip() for a,b in zip(group,group[1:])):
                    continue
                if all(all(str(t[k]).casefold()==v.casefold() for k,v in pat.items())
                       for t,pat in zip(group,rule["pattern"])):
                    add(unit,rule["code"],group[0]["start"],group[-1]["end"],rule["evidence"],"candidate")["origin"]="user_rule"
        groups, roles = {}, defaultdict(list)
        for a in unit["annotations"]:
            bounds = a["start"], a["end"]
            kind = GROUP_LABELS.get(a["code"])
            if kind:
                groups[(kind, *bounds)] = {"kind":kind,"start":bounds[0],"end":bounds[1],
                                       "word_starts":starts[bisect_left(starts,bounds[0]):bisect_left(starts,bounds[1])]}
            if a["code"] in ROLE_FAMILIES:
                roles[bounds].append(a["code"])
        # Mood elements may fuse with Predicator. Construct the verbal group from overt operators and Event.
        root = unit["root_start"]
        verbal = [t for t in tokens if (t["start"]==root and t["pos"] in {"AUX","VERB"})
                  or (t["dep"] in {"aux","auxpass","prt"} and t["head"]==root)]
        if verbal:
            groups["verbal",root]={"kind":"verbal_group_core","start":verbal[0]["start"],"end":verbal[-1]["end"],
                                   "word_starts":[t["start"] for t in verbal],"status":"candidate"}
        for link in unit.get("verbal_complexes", []):
            members = sorted(set(link["primary_words"] + link["secondary_words"]))
            groups["complex",link["event_start"]] = {
                "kind":link.get("construction","verbal_group_complex"), "word_starts":members, "code":link["code"],
                "start":members[0], "end":tokens[bisect_left(starts,members[-1])]["end"],
                "status":"candidate","evidence":link["evidence"]}
        unit["groups"]=list(groups.values())
        for (left,right), codes in roles.items():
            if len({ROLE_FAMILIES[c] for c in codes})>1:
                add(unit,"A-019",left,right,"Same span carries roles from parallel metafunctions.")["functions"]=codes
    for review in cfg["review"]:
        a=add(doc,review["code"],*review["span"],review["evidence"],"observed")
        a.update(origin="supplied_annotation", reviewer=review.get("reviewer","unspecified"))
    doc["rank_organization"]={"passages":"passages[].sentence_ids → sentences[].clause_ids",
                              "embedding":"units[].parent_clause_id + relation_hint + relations",
                              "groups":"units[].groups[].word_starts → units[].tokens[].start",
                              "morphology":"units[].tokens[].morphology",
                              "coordinates":"Unicode code points, absolute zero-based half-open intervals"}


def hierarchy(doc: dict) -> None:
    """Expose nested navigation without copying complete annotations, dependency parses or lexical chains."""
    strands={"C":"textual","D":"interpersonal","E":"interpersonal","F":"experiential","G":"experiential",
             "H":"experiential","I":"experiential","J":"group_structure","JT":"group_structure",
             "K":"logical","L":"logical","M":"logical","N":"textual","O":"textual","P":"textual",
             "Q":"cross_stratal","R":"phonological","A":"architecture","B":"context"}
    clauses={}
    for unit in doc["units"]:
        views=defaultdict(list)
        for n,a in enumerate(unit["annotations"]):
            views[strands[a["code"].split("-")[0]]].append(n)
        clauses[unit["id"]]={"clause":unit["id"],"rank_status":unit["rank_status"],
                             "depends_on":unit["parent_clause_id"],"parallel_analyses":dict(views),
                             "groups":[{"group_index":n,"class":g["kind"],"words":g["word_starts"]}
                                       for n,g in enumerate(unit["groups"])]}
    sentences={s["id"]:{"sentence":s["id"],"clauses":[clauses[c] for c in s["clause_ids"]]}
               for s in doc["sentences"]}
    doc["hierarchy"]=[{"passage":p["id"],"kind":p["kind"],
                       "sentences":[sentences[s] for s in p["sentence_ids"]]} for p in doc["passages"]]
