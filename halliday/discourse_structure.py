"""Clauses, embedding, projection and group complexes (IFG4, Chapters 7–8).

Dependency arcs establish a potential domain. Function is determined separately
from clause markers, head semantics, finiteness, punctuation and co-text.
Every structural edge points from governing/primary to dependent/secondary;
temporal, causal, and participant roles are explicitly stored when supported.
"""
from __future__ import annotations

from bisect import bisect_left
from collections import defaultdict
import re
from typing import Any

from .common import add, edge
from .discourse_inventory import (CLAUSE_MARKERS, EXPANSION_NOUNS, FACTIVE, FACT_NOUNS,
                                  HEAD_CODE, MARKER_ALTERNATIVES, PERCEIVE, PROJECTION_NOUNS,
                                  SAY, THINK)

Record = dict[str, Any]


def words(unit: Record) -> list[Record]:
    """Select lexical/grammatical tokens and skip quote and punctuation tokens."""
    return [t for t in unit["tokens"] if t["pos"] not in {"PUNCT", "SPACE"}
            and any(c.isalnum() for c in t["text"])]


def surface(tokens: list[Record]) -> str:
    """Render lower-case token forms for sequence tests without losing offsets."""
    return " ".join(t["text"].lower() for t in tokens)


def span(item: Record) -> list[int]:
    """Return the absolute half-open envelope of a unit or token."""
    return [item["start"], item["end"]]


def by_length(inventory: dict[str, str]) -> list[tuple[list[str], str]]:
    """Index longer markers first so a subtype can outrank its short prefix."""
    cues = [(phrase.split(), code) for code, forms in inventory.items() for phrase in forms.split("|")]
    return sorted(cues, key=lambda item: -len(item[0]))


CLAUSE_CUES = by_length(CLAUSE_MARKERS)
EXPLANATION = re.compile(
    r"(?:;|—|,)\s*(?P<marker>that is to say|that is|in other words|for example|for instance|"
    r"more precisely|to be precise|or rather|instead)\b(?:,\s*|\s+)", re.IGNORECASE)


def prefix(tokens: list[Record], cues: list[tuple[list[str], str]]) -> tuple[str, str, list[int]] | None:
    """Return the longest initial marker with its actual source span."""
    forms = [t["text"].lower() for t in tokens[:9]]
    for marker, code in cues:
        if forms[:len(marker)] == marker:
            return code, " ".join(marker), [tokens[0]["start"], tokens[len(marker)-1]["end"]]
    return None


def root_of(unit: Record) -> Record:
    """Find the parser's clause root; tolerate units supplied by custom backends."""
    for token in unit["tokens"]:
        if token["start"] == unit.get("root_start"):
            return token
    return next((t for t in unit["tokens"] if t["pos"] in {"VERB", "AUX"}), unit["tokens"][0])


def relation(doc: Record, code: str, a: Record, b: Record, reason: str,
             layer: str, **fields: Any) -> None:
    """Record one typed edge including both role-bearing spans and its evidence."""
    status = fields.pop("status", "candidate")
    fields.setdefault("source_span", span(a))
    fields.setdefault("target_span", span(b))
    edge(doc, code, a["id"], b["id"], reason, status=status, layer=layer, **fields)


def _nexus(doc: Record, parent: Record, child: Record, code: str, taxis: str,
           family: str, evidence: str, **attrs: Any) -> None:
    """Keep interdependency and logico-semantic type independently queryable."""
    # Ch. 7 §7.6 distinguishes progressive, regressive and enclosed
    # realizations. Ignore punctuation assigned to a parent by the parser.
    parent_words=words(parent)
    child_words=words(child)
    if parent_words and child_words:
        if child_words[-1]["end"] <= parent_words[0]["start"]:
            order="secondary_then_primary"
        elif parent_words[-1]["end"] <= child_words[0]["start"]:
            order="primary_then_secondary"
        elif parent_words[0]["start"]<child_words[0]["start"] and parent_words[-1]["end"]>child_words[-1]["end"]:
            order="secondary_enclosed_in_primary"
        else:
            order="interleaved_or_shared_scope"
        attrs["linear_sequence"]=order
        attrs["sequence_reference"]="IFG4 §7.6"
    relation(doc, code, parent, child, evidence, attrs.pop("relation_layer","clause_nexus"),
             taxis=taxis, taxis_code="K-003" if taxis == "parataxis" else "K-004",
             family=family, primary=parent["id"], secondary=child["id"],
             parent_nexus_child=parent.get("parent_clause_id") and parent["id"], **attrs)


def _group_code(governor: Record, root: Record, parent: Record, child: Record) -> str | None:
    """Distinguish aspect, control and separate-subject patterns at verbal group rank."""
    lemma = governor["lemma"].lower()
    tokens = words(child)
    if not tokens:
        return None
    region = [t for t in words(parent) + tokens if governor["end"] <= t["start"] < root["start"]]
    forms = {t["text"].lower() for t in region}
    has_object = any(t["dep"] in {"dobj","obj","iobj","dative","nsubj","nsubjpass"}
                     and t["pos"] in {"NOUN","PROPN","PRON"} for t in region)
    ing = root["tag"] == "VBG" or root["text"].lower().endswith("ing")
    inf = "to" in forms or root["tag"] == "VB"
    if not (ing or inf or root["tag"] == "VBN"):
        return None
    if lemma == "be":
        if forms & {"able","unable"}: return "M-016"
        if "afraid" in forms: return "M-034"
    if lemma == "say" and any(t["dep"] in {"auxpass","aux:pass"} for t in parent["tokens"]):
        return "M-039"
    if lemma in {"keep","start","stop"} and has_object and ing: return "M-024"
    if lemma == "require" and has_object: return "M-026"
    if lemma == "help" and has_object: return "M-025"
    if lemma == "get" and has_object: return "M-027"
    if lemma in {"make","have","let","force","allow","permit","teach","enable","encourage","remind","oblige"} and not has_object:
        return None
    if lemma == "try" and ing: return "M-021"
    if lemma == "know" and {"how","to"} <= forms: return "M-016"
    if lemma == "take" and not (ing and "to" in forms): return None
    if lemma == "turn" and "out" not in forms: return None
    if lemma == "go" and not (ing and "on" in forms): return None
    if lemma == "carry" and not (ing and "on" in forms): return None
    if (lemma=="stop" and not ing) or (lemma in {"forget","remember","regret"} and ing):
        return None
    if lemma in {"begin","end"} and ("by" in forms or "up" in forms): return "M-018"
    if lemma in {"ask","tell","demand","order","expect","want","prefer","wish"} and has_object:
        return None
    return HEAD_CODE.get(lemma)


def _projection(doc: Record, a: Record, b: Record, governor: Record,
                child_head: Record, tokens: list[Record], direct: bool, **fields) -> bool:
    """Select only licensed speech/cognition predicates; facts and acts enter elsewhere."""
    lemma = governor["lemma"].lower()
    if lemma not in SAY | THINK and not fields.get("quote_frame"):
        return False
    idea = lemma in THINK and lemma not in SAY
    code = ("L-007" if direct else "L-008") if idea else ("L-005" if direct else "L-006")
    has_subject = any("subj" in t["dep"] for t in tokens)
    proposal = (not has_subject and child_head["tag"]=="VB" and
                (direct or lemma in {"tell","want","ask","order","instruct","urge","advise","wish"}))
    mood = "L-010" if proposal else "L-009"
    fields.setdefault("source_span",span(governor))
    _nexus(doc, a, b, code, "parataxis" if direct else "hypotaxis", "projection",
           f"{lemma} introduces {'quoted' if direct else 'reported'} content with its own predicate.",
           projection_level="L-002" if idea else "L-001", projection_mode="L-003" if direct else "L-004",
           projected_speech_function=mood, **fields,
           alternatives=["L-014"] if lemma in {"know","remember","forget"} else [])
    if not direct and governor["tag"]=="VBD" and any(t["tag"]=="VBD" or t["text"].lower() in {"could","would"} for t in tokens):
        add(b, "L-018", b["start"], b["end"], "Past reporting frame and past/modal form permit a shifted deictic perspective; original wording is unavailable.", "candidate")
    return True


def structure(doc: Record, units: list[Record], quoted_pairs: set | None = None) -> None:
    """Analyse each parser-linked pair once, keeping group/embedded edges outside taxis."""
    by_id = {u["id"]:u for u in units}
    all_tokens = {t["start"]:t for u in units for t in u["tokens"]}
    text = doc["text"]
    bridges=_parenthetical_links(doc,units)
    bridges.update(quoted_pairs or ())
    def member_span(starts: list[int]) -> list[int]:
        """Endpoints stay within one host but identify different verbal groups."""
        return [starts[0], all_tokens[starts[-1]]["end"]]
    for child in units:
        for group in child.get("verbal_complexes", []):
            if not group["code"]:
                continue
            relation(doc, group["code"], child, child, group["evidence"], "verbal_group_complex",
                     source_span=member_span(group["primary_words"]), target_span=member_span(group["secondary_words"]),
                     source_words=group["primary_words"], target_words=group["secondary_words"],
                     taxis="parataxis" if group["code"]=="M-006" else "hypotaxis")
        _nominal_groups(doc, child)
        parent = by_id.get(child.get("parent_clause_id"))
        if parent is None or not child["tokens"] or not parent["tokens"]:
            continue
        if child.get("rank_status")=="conjunctive_expression" or parent.get("rank_status")=="conjunctive_expression":
            continue
        if frozenset((parent["id"],child["id"])) in bridges:
            continue
        root = root_of(child)
        parent_root = root_of(parent)
        host = all_tokens.get(root["head"], parent_root)
        host_form = host["lemma"].lower()
        tokens = words(child)
        if not tokens:
            continue
        first = tokens[0]["text"].lower()
        parent_tokens = words(parent)
        dep = child.get("relation_hint","").lower()
        decision = child.get("infinitive_analysis")
        if decision:
            code, rank, reason = decision["code"], decision["rank"], decision["evidence"]
            if rank == "purpose":
                _nexus(doc,parent,child,code,"hypotaxis","enhancement",reason,
                       source_role="action",target_role="purpose",marker_span=decision["marker_span"])
            elif rank == "embedded":
                relation(doc,code,parent,child,reason,"embedding",source_span=span(host),host_span=span(host))
            elif rank == "projection":
                _nexus(doc,parent,child,code,"hypotaxis","projection",reason,
                       projection_level="L-002" if code=="L-008" else "L-001",projection_mode="L-004",
                       projected_speech_function="L-010",source_span=span(host))
            continue
        if dep in {"relcl","acl:relcl","acl","csubj","csubjpass","csubj:pass"} or host["pos"] in {"NOUN","PROPN"} and first == "that" and dep=="ccomp":
            nondef = (dep in {"relcl","acl:relcl"} and first in {"which","who","whom","whose","where"}
                      and text[max(0,tokens[0]["start"]-8):tokens[0]["start"]].rstrip().endswith(","))
            if nondef:
                child["rank_status"]="ranking"
                _nexus(doc,parent,child,"K-015","hypotaxis","elaboration",
                       "Delimited supplementary relative with explicit relative item; punctuation is a written cue.")
            else:
                code = "K-034"
                if first=="that" and host_form in FACT_NOUNS: code="L-014"
                elif first=="that" and host_form in PROJECTION_NOUNS: code="L-013"
                elif dep.startswith("csubj"): code="L-016" if first=="that" else "K-035"
                elif host_form in EXPANSION_NOUNS and first in {"where","when","why","how"}: code="K-036"
                elif host_form in EXPANSION_NOUNS: code="K-037"
                child["rank_status"]="embedded"
                relation(doc,code,parent,child,"Clause attached to nominal host or occupying a participant position.",
                         "embedding",host_span=span(host), source_span=span(host))
            continue
        if dep in {"xcomp","ccomp","pcomp","advcl","oprd"}:
            # Controlled verbal groups can be represented by a parser as separate
            # clause nodes. Preserve these nodes while assigning a group-rank edge.
            group = _group_code(parent_root,root,parent,child)
            bare_to=first=="to" and not any(t["dep"].startswith("nsubj") for t in tokens)
            if group and (dep!="advcl" or root["tag"]=="VBG" and group in {"M-009","M-018","M-021","M-024"}
                          or bare_to and group in {"M-012","M-013","M-014","M-015","M-019","M-020","M-022","M-031"}):
                child["rank_status"]="group_complex_member"
                relation(doc,group,parent,child,
                         f"{parent_root['lemma']} with subordinate {root['text']} supports a verbal group complex.",
                         "verbal_group_complex",source_span=span(parent_root),target_span=span(root),
                         taxis="hypotaxis",alternative_analysis="nonfinite dependent clause")
                continue
        if dep in {"ccomp","xcomp","parataxis","advcl","attr","oprd","pcomp"}:
            glemma=parent_root["lemma"].lower()
            if glemma in FACTIVE or (glemma in PERCEIVE and root["tag"] in {"VBG","VB"}):
                code="L-015" if glemma in FACTIVE else "K-038"
                child["rank_status"]="embedded"
                relation(doc,code,parent,child,"Factive or perceptive predicate with content/event complement.",
                         "embedding",source_span=span(parent_root))
                continue
            if glemma=="be" and first=="that" and any(t["lemma"] in {"unfortunate","true","odd","strange","fortunate","remarkable"} for t in parent_tokens):
                child["rank_status"]="embedded"
                relation(doc,"L-016",parent,child,"Evaluative attribute with extraposed fact.", "embedding")
                continue
            punct = text[max(0,tokens[0]["start"]-6):tokens[0]["start"]]
            marked = any(c in punct for c in '"“‘') or any(t["text"] in {'“','"','‘'} for t in child["tokens"][:2])
            # Delimited quotations are resolved document-wide before this loop.
            # An isolated or competing quote marker is insufficient for either mode.
            direct = False
            if (root["start"]<parent_root["start"] and not any("subj" in t["dep"] for t in tokens)
                and root["tag"]=="VB" and first==root["text"].lower()):
                direct=True
            if not marked and (dep in {"ccomp","xcomp","parataxis"} or direct) and _projection(doc,parent,child,parent_root,root,tokens,direct):
                continue
        cue = prefix(tokens,CLAUSE_CUES)
        if dep=="pcomp" and host["pos"] in {"ADP","SCONJ"}:
            cue=prefix([host]+tokens,CLAUSE_CUES) or cue
        if not cue and dep=="conj":
            # Some parsers attach the conjunction to the governing clause.
            cc = [t for t in parent["tokens"] if t["dep"]=="cc" and t["end"] <= tokens[0]["start"]
                  and not text[t["end"]:tokens[0]["start"]].strip()]
            cue=prefix(cc[-1:],CLAUSE_CUES)
        if dep not in {"conj","advcl","parataxis","pcomp"}:
            continue
        taxis="parataxis" if dep in {"conj","parataxis"} else "hypotaxis"
        if cue:
            code, mark, cue_span = cue
            alternatives=MARKER_ALTERNATIVES.get(mark,[])
            if mark=="so that" and not any(t["tag"]=="MD" for t in tokens):
                code, alternatives="K-030",["K-029"]
            if mark=="but" and any(t["dep"]=="neg" for t in parent_tokens) and any(t["text"].lower()=="instead" for t in tokens):
                code, alternatives="K-019",["K-018"]
            family = "elaboration" if code in {"K-012","K-013","K-014","K-015"} else (
                "extension" if 16 <= int(code[2:]) <= 21 else "enhancement")
            roles = {"K-028": ("effect","reason"),"K-029":("action","purpose"),
                     "K-030":("cause","result"),"K-031":("consequence","condition"),
                     "K-032":("consequence","negative condition")}.get(code,("primary","secondary"))
            _nexus(doc,parent,child,code,taxis,family,"Clause attachment and explicit marker: "+mark,
                   marker_span=cue_span,alternatives=alternatives,source_role=roles[0],target_role=roles[1])
            if dep=="conj" and not any("subj" in t["dep"] for t in tokens):
                relation(doc,"M-006",parent,child,"Coordination without an overt second subject permits group-rank analysis.",
                         "alternative_group_analysis",source_span=span(parent_root),target_span=span(root))
        else:
            _nexus(doc,parent,child,"K-002",taxis,"undetermined",
                   "Linked predicates without a sufficient overt logico-semantic discriminator.",
                   status="undetermined")
            if dep=="conj" and not any("subj" in t["dep"] for t in tokens):
                relation(doc,"M-006",parent,child,"Coordinated predicates share an overt subject; group rank is an alternative.",
                         "alternative_group_analysis",source_span=span(parent_root),target_span=span(root))


def _nominal_groups(doc: Record, unit: Record) -> None:
    """Use same-unit dependency arcs for apposition and nonclausal coordination."""
    toks = unit["tokens"]
    by_start = {t["start"]:t for t in toks}
    children=defaultdict(list)
    for token in toks:
        if token["start"]!=token["head"]: children[token["head"]].append(token)

    def group_span(head: Record) -> list[int]:
        """Extend a head through its direct modifiers and PP complements, excluding other conjuncts."""
        pending=[head]
        visited={}
        admitted={"det","predet","poss","nummod","compound","amod","advmod","pobj","case","quantmod"}
        while pending:
            current=pending.pop()
            if current["start"] in visited: continue
            visited[current["start"]]=current
            pending.extend(t for t in children[current["start"]] if t["dep"] in admitted)
        return [min(visited),max(t["end"] for t in visited.values())]
    for t in toks:
        h=by_start.get(t["head"])
        if not h or h is t or t["dep"] not in {"conj","appos"} or t["pos"] in {"VERB","AUX","PUNCT"} or h["pos"] in {"VERB","AUX","PUNCT"}:
            continue
        between=[w["text"].lower() for w in toks if h["end"]<=w["start"]<t["start"]]
        if t["dep"]=="appos":
            code="M-004" if h["lemma"].lower() in PROJECTION_NOUNS and any(q in between for q in {'"','“'}) else "M-001"
        elif "hence" in between or "therefore" in between: code="M-003"
        elif t["pos"] in {"ADV","ADP"}: code="M-005"
        else: code="M-002"
        relation(doc,code,unit,unit,"Same-clause apposition/coordination of nonverbal group heads.",
                 "group_complex",source_span=group_span(h),target_span=group_span(t),taxis="parataxis",
                 source_head=span(h),target_head=span(t))
    for i,t in enumerate(toks):
        if t["text"].lower()=="from":
            end=next((w for w in toks[i+1:] if w["text"].lower() in {"until","to","through"}),None)
            if end:
                add(unit,"M-008",t["start"],end["end"],"Paired prepositions introduce a bounded path; temporal/spatial interpretation depends on their complements.","candidate")
        if t["text"].lower()=="with" and i>0 and toks[i-1]["text"]=="," and t["head"] in by_start:
            h=by_start[t["head"]]
            if h["pos"] in {"NOUN","PROPN"}:
                relation(doc,"M-007",unit,unit,"Comma-delimited with-phrase supplements a nominal head; narrower qualification is also possible.",
                         "group_complex",source_span=group_span(h),target_span=group_span(t),taxis="hypotaxis")


def _parenthetical_links(doc: Record, units: list[Record]) -> set[frozenset[str]]:
    """Recover specifically marked clause links even when the parser reverses their heads.

    For example, a parser may attach the first independent clause as the second
    clause's ccomp. The explicit parenthetical marker and the two overt
    predicates bound a candidate reading. A separate-message analysis remains
    possible. Words inside a grammaticalized marker are excluded as predicates.
    """
    groups=defaultdict(list)
    for u in units: groups[u["sentence_id"]].append(u)
    pairs=set()
    codes={"that is":"K-012","that is to say":"K-012","in other words":"K-012",
           "for example":"K-013","for instance":"K-013","more precisely":"K-014",
           "to be precise":"K-014","or rather":"K-014","instead":"K-019"}
    for group in groups.values():
        if len(group)<2: continue
        lo=min(u["start"] for u in group)
        hi=max(u["end"] for u in group)
        ordered=sorted(group,key=lambda u:u["root_start"])
        positions=[u["root_start"] for u in ordered]
        for match in EXPLANATION.finditer(doc["text"],lo,hi):
            a,b=match.span("marker")
            left=bisect_left(positions,a)-1
            right=bisect_left(positions,b)
            if left<0 or right>=len(ordered): continue
            before,after=ordered[left],ordered[right]
            if not all(root_of(u)["pos"] in {"VERB","AUX"} and u.get("relation_hint") not in {"relcl","acl","xcomp"}
                       for u in (before,after)): continue
            mark=match.group("marker").casefold()
            code=codes[mark]
            for index in range(left+1,right):
                ordered[index]["rank_status"]="conjunctive_expression"
            _nexus(doc,before,after,code,"parataxis","extension" if code=="K-019" else "elaboration",
                   "Delimited parenthetical marker links two overt predicates in a single written sentence.",
                   marker_span=[a,b],alternative_analysis="Separate message-level conjunction if a discourse boundary is preferred.")
            pairs.add(frozenset((before["id"],after["id"])))
    return pairs
