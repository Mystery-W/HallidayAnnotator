"""Rank decisions for English infinitival predicates before assigning clause IDs.

IFG4 §§7.4, 8.5–8.8. The inventory supplies possible verbal-group heads.
Dependency attachment, intervening participants and explicit constructions
determine which reading is licensed in the sentence.
"""
from __future__ import annotations

from spacy.tokens import Span, Token
from .discourse_inventory import HEAD_CODE, PROJECTION_NOUNS


PASSIVE_MODULATORS = {"allow":"M-028", "permit":"M-028", "require":"M-026",
                      "force":"M-026", "oblige":"M-027", "enable":"M-025"}
PURPOSE_HEADS = set("stop pause hurry call contact phone visit travel walk fly drive send meet wait leave gather return".split())
EVALUATIVE = set("important necessary essential possible impossible easy hard difficult expensive useful wise safe rare unusual".split())
PROJECTING = set("ask tell instruct order advise urge want wish expect prefer".split())


def verbal_members(head: Token) -> list[Token]:
    """Return discontinuous group evidence without including subjects, objects or adjuncts."""
    members = [head, *(t for t in head.children if t.dep_ in {"aux","auxpass","aux:pass","prt","neg"})]
    if head.pos_ == "ADJ" and head.head.lemma_ == "be":
        members.extend([head.head, *(t for t in head.head.children if t.dep_ in {"aux","neg"})])
    return sorted(members, key=lambda t:t.i)


def classify(root: Token, sent: Span, offset: int) -> dict | None:
    """Return a ranked hypothesis with source offsets, or None for other constructions."""
    marker = next((t for t in root.children if t.tag_ == "TO" and t.lower_ == "to"), None)
    if marker is None or root == root.head or root.pos_ not in {"VERB","AUX"}:
        return None
    head, dep = root.head, root.dep_
    lemma = head.lemma_.lower()
    before = list(root.doc[max(sent.start,marker.i-3):marker.i])
    prior = [t.lower_ for t in before]
    subjects = [t for t in root.children if "subj" in t.dep_]
    objects = [t for t in head.children if t.dep_ in {"dobj","obj","iobj","dative"} and head.i<t.i<root.i]
    passive = any(t.dep_ in {"auxpass","aux:pass","nsubjpass","nsubj:pass"} for t in head.children)
    def result(rank: str, code: str | None, evidence: str, marker_start: Token = marker) -> dict:
        """Keep exact functional heads and marker apart from the complete constituent."""
        return {"rank":rank, "code":code, "evidence":evidence, "head_lemma":lemma,
                "head_start":offset+head.idx,"event_start":offset+root.idx,
                "marker_span":[offset+marker_start.idx,offset+marker.idx+len(marker)]}

    prefix = before[:-1] if prior[-1:] == ["not"] else before
    if [t.lower_ for t in prefix[-2:]] in (["in","order"],["so","as"]):
        return result("purpose","K-029","Explicit purpose marker (§7.4).",prefix[-2])
    if prior[-1:] == ["only"] and root.i > head.i:
        return result("undetermined",None,"Only to may introduce an unexpected outcome or a restricted purpose.")
    if (dep == "advcl" and root.lemma_ == "be" and any(
            t.lemma_ in {"honest","frank","precise","fair"} and t.i+1<sent.end
            and root.doc[t.i+1].text in {",","—"} for t in root.children)):
        return result("undetermined",None,"Possible comment on the speech act; a purpose reading needs contextual support.")
    if dep.startswith("csubj"):
        return result("embedded","K-035","The infinitival clause occupies the Subject position.")
    matrix = head.head if head.pos_ == "ADJ" else head
    if matrix.lemma_ == "be" and any(t.lower_ == "it" and "subj" in t.dep_ for t in matrix.children) and (
            lemma in EVALUATIVE or any(t.lemma_ in EVALUATIVE for t in matrix.children)):
        return result("embedded","K-035","Extraposed infinitival Subject after evaluative it + BE.")
    if head.pos_ in {"NOUN","PROPN"} and dep in {"acl","relcl","acl:relcl"}:
        code = "L-013" if lemma in PROJECTION_NOUNS or lemma == "decision" else "K-034"
        return result("embedded",code,"The infinitive qualifies a nominal head or supplies its projected content.")
    if lemma == "be" and dep in {"xcomp","attr","ccomp"} and any(
            t.dep_.startswith("csubj") or "subj" in t.dep_ and t.lemma_ in {"goal","purpose","aim","plan","task","job"}
            for t in head.children):
        return result("embedded","K-035","The infinitival clause fills a participant slot in a relational clause.")
    if dep not in {"xcomp","ccomp","advcl","oprd","pcomp"}:
        return result("undetermined",None,"Insufficient attachment evidence for an infinitival rank.")
    if root.i < head.i and dep == "advcl":
        return result("purpose","K-029","Preposed infinitival adjunct, with a separate matrix action.")
    if lemma in PROJECTING and (objects or subjects):
        return result("projection","L-008" if lemma in {"want","wish","expect","prefer"} else "L-006",
                      "A distinct addressee or subject realizes the participant in the projected proposal.")
    if dep == "xcomp" and not (objects or subjects) and (
            lemma == "have" or lemma == "use" and head.tag_ == "VBD" and not passive):
        choice = result("group",None,"Modal have to or habitual used to operates within the verbal group (§8.5).")
        return {**choice,"construction":"single_verbal_group"}
    if lemma == "suppose" and passive and dep == "xcomp":
        return result("group",None,"Passive be supposed to + Event licenses a modulated verbal group reading (§8.8).")
    if lemma in PURPOSE_HEADS and dep in {"advcl","xcomp"} and not subjects:
        return result("purpose","K-029","Action or pause followed by an infinitive giving its purpose.")
    code = HEAD_CODE.get(lemma)
    if passive and lemma in PASSIVE_MODULATORS:
        code = PASSIVE_MODULATORS[lemma]
    elif lemma in {"allow","permit","enable","force","require","oblige","encourage","teach","remind"} and not (subjects or objects):
        code = None
    # These heads license only particular multiword constructions or forms (Ch. 8).
    if lemma in {"go","carry","take","keep","finish","avoid","practise","practice","risk"}:
        code = None
    if lemma == "turn" and not any(t.lower_=="out" for t in head.children):
        code = None
    if lemma == "get":
        code = "M-027" if objects or subjects else None
    if objects and lemma not in PASSIVE_MODULATORS.keys() | {"make","get","have","let","help","teach","remind","encourage"}:
        code = None
    if lemma == "come" and root.lemma_ not in {"know","see","understand","realize","believe","appreciate"}:
        code = None
    if lemma == "be":
        adjective = next((t for t in head.children if t.dep_=="acomp" and t.lemma_ in {"able","unable","afraid"}),None)
        if adjective:
            code = HEAD_CODE[adjective.lemma_]
    if code and (not subjects or lemma in PASSIVE_MODULATORS or lemma in {"make","get","teach","encourage"}):
        return result("group",code,"Licensed verbal-group construction, with form and participant checks (IFG4 Ch. 8).")
    if dep == "advcl" and not subjects and head.pos_=="VERB" and lemma not in {"be","get","prove","live"}:
        return result("purpose","K-029","Postposed infinitival adjunct; purpose is a contextual candidate.")
    return result("undetermined",None,"Complement, purpose or other non-finite reading requires context.")
