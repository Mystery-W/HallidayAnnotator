"""Link delimited direct quotations to a nearby reporting frame (IFG4 §7.5.1).

Character offsets cross written sentence/paragraph boundaries. A fresh labelled
turn ends a search. The quoted block and its member clauses remain addressable
independently of the reporting clause and of the grammatical-complex count.
"""
from __future__ import annotations

from bisect import bisect_left, bisect_right
import re

from .discourse_inventory import SAY, THINK
from .discourse_structure import Record, _projection, root_of, span, words


QUOTE_ONLY = {"praise","commend","scold","rebuke","reassure","chide","cheer","congratulate",
              "yell","exclaim","snap","murmur","stammer","respond","retort"}
PERSON_NOUNS = {"curator","child","boy","girl","teacher","friend","visitor","student","patient",
                "team","audience","crowd","group","crew","colleague","editor","reader","class"}
MARKS = re.compile("[“”‘’\u0022\u0027]")


def quotation_spans(text: str, start: int, end: int):
    """Yield matched delimiters, excluding apostrophes inside words and unclosed spans."""
    stack = []
    closing = {"“":"”","‘":"’",'"':'"',"'":"'"}
    for match in MARKS.finditer(text,start,end):
        i, char = match.start(), match.group()
        previous = text[i-1] if i>start else ""
        following = text[i+1] if i+1<end else ""
        if char in {"'","’"} and previous.isalnum() and following.isalnum():
            continue
        if stack and char==stack[-1][0] and (char not in {"'",'"'} or not following.isalnum()):
            _, left = stack.pop()
            yield left,i+1
        elif char in closing and not previous.isalnum() and following and not following.isspace():
            stack.append((closing[char],i))


def attach_quotations(doc: Record, units: list[Record]) -> set[frozenset[str]]:
    """Pair each quoted block with an adjacent eligible verb and record exact evidence.

    Prefer a licensed dependency attachment when both flanks contain a frame.
    For ambiguous competing speakers, leave the document-level link unresolved.
    """
    text = doc["text"]
    if not MARKS.search(text):
        return set()
    ordered = sorted(units,key=lambda u:u["root_start"])
    anchors = [u["root_start"] for u in ordered]
    lex = sorted((t for u in units for t in words(u)),key=lambda t:t["start"])
    starts = [t["start"] for t in lex]
    si = {s["id"]:i for i,s in enumerate(doc["sentences"])}
    passages = {s["id"]:s["passage_id"] for s in doc["sentences"]}
    turn_starts = [p["start"] for p in doc["passages"] if p["kind"]=="turn"]
    domains = sorted({0,*turn_starts,len(text)})
    pairs = set()

    def frame(index, left, right, before, adjacent):
        """Check the nearest external clause and the words between it and the delimiter."""
        if not 0<=index<len(ordered):
            return None
        u = ordered[index]
        g = root_of(u)
        if g["pos"]!="VERB" or g["lemma"].lower() not in SAY|THINK|QUOTE_ONLY:
            return None
        if abs(si[u["sentence_id"]]-si[adjacent["sentence_id"]])>1:
            return None
        a,b = (g["end"],left) if before else (right,g["start"])
        if bisect_right(turn_starts,a)!=bisect_right(turn_starts,b) or MARKS.search(text,a,b):
            return None
        gap = lex[bisect_left(starts,a):bisect_left(starts,b)]
        # A reporting frame may contain its recipient or, after a quote, its subject.
        # Names of works, quoted labels and intervening content clauses are poor evidence.
        if len(gap)>9:
            return None
        for t in gap:
            if t["pos"] in {"DET","ADJ","ADV","PROPN","PRON"} or t["lemma"].lower() in PERSON_NOUNS|{"to","at"}:
                continue
            if not before and t["dep"] in {"aux","auxpass","neg"}:
                continue
            return None
        if before and any(t["lemma"].lower() in {"nothing","something","everything"} for t in gap):
            return None
        return u

    for start,end in zip(domains,domains[1:]):
        for left,right in quotation_spans(text,start,end):
            lo,hi = bisect_right(anchors,left),bisect_left(anchors,right-1)
            members = ordered[lo:hi]
            if not members:
                continue
            heads = [u for u in members if root_of(u)["pos"] in {"VERB","AUX"}
                     and (any("subj" in t["dep"] and left<t["start"]<right for t in u["tokens"])
                          or root_of(u)["tag"]=="VB")]
            if not heads:
                continue
            member_ids={v["id"] for v in members}
            first = next((u for u in heads if u.get("parent_clause_id") not in member_ids),heads[0])
            candidates = [f for f in (frame(lo-1,left,right,True,members[0]),
                                       frame(hi,left,right,False,members[-1])) if f]
            if len(candidates)==2:
                candidates=[f for f in candidates if first.get("parent_clause_id")==f["id"] or
                            f.get("parent_clause_id")==first["id"]]
            if len(candidates)!=1:
                continue
            host=candidates[0]
            governor=root_of(host)
            content=lex[bisect_right(starts,left):bisect_left(starts,right-1)]
            if not content:
                continue
            # Give the entire utterance one link, including further sentences inside its marks.
            sentence_ids=list(dict.fromkeys(u["sentence_id"] for u in members))
            crosses=any(s!=host["sentence_id"] for s in sentence_ids)
            fields={"quotation_span":[left,right],"target_span":[left+1,right-1],
                    "quoted_clause_ids":[u["id"] for u in members],"quoted_sentence_ids":sentence_ids,
                    "cross_sentence":crosses,"cross_passage":any(passages[s]!=passages[host["sentence_id"]] for s in sentence_ids),
                    "quote_frame":"paired_delimiters","source_span":span(governor)}
            if governor["lemma"].lower() in QUOTE_ONLY:
                fields["alternative_analysis"]="The speech act is followed by an illustrative quotation; the verb alone does not select a projected clause."
            subject=next((t for t in words(host) if t["dep"]=="nsubj" and t["head"]==governor["start"]),None)
            if subject:
                fields["projector"]={"text":subject["text"],"span":span(subject)}
            if crosses:
                fields["relation_layer"]="discourse_projection"
            _projection(doc,host,first,governor,root_of(first),words(first),True,**fields)
            pairs.update(frozenset((host["id"],u["id"])) for u in members)
    return pairs
