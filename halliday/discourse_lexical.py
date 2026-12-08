"""Bounded, sense-aware lexical-cohesion proposal and chain construction (§9.6).

Princeton WordNet 3.0 supplies lexical-semantic hypotheses, including ambiguous
senses. Its index is bundled, so processing does not require a network service.
Exact lemma repetition is separated from sense-dependent candidate relations.
"""
from __future__ import annotations

from collections import defaultdict, deque
from contextlib import closing
from functools import lru_cache
import json
import gzip
from pathlib import Path
import sqlite3

from .discourse_structure import Record, relation, span

POS = {"NOUN":"n", "PROPN":"n", "VERB":"v", "ADJ":"a", "ADV":"r"}
SKIP = set("be have do get very too also then so such only just really there here well now more all much else little first other next even".split())
# Direct shared parents like entity or person are too general to establish
# a useful candidate lexical set. Direct kind-of links are still considered.
GENERIC = {"n00001740","n00001930","n00002137","n00002684","n00003553",
           "n00007846","n00021939","n00020827","n00023100","n00024720"}


@lru_cache(maxsize=1)
def statistics() -> tuple[dict,dict,int]:
    """Load precomputed WordNet example co-occurrences and lexical derivation pointers."""
    resource=Path(__file__).with_name("data")/"discourse-statistics.json.gz"
    with gzip.open(resource,"rt",encoding="utf-8") as stream:
        data=json.load(stream)
    pairs={tuple((a,b)):(freq,pmi) for a,b,freq,pmi in data["pairs"]}
    return pairs,data["derivations"],data["example_entries"]


class Connections:
    """Join supporting token occurrences into chains without discarding edge types."""

    def __init__(self) -> None:
        self.roots: dict[int,int] = {}

    def find(self, item: int) -> int:
        """Find a canonical occurrence and compress the path on subsequent visits."""
        self.roots.setdefault(item,item)
        current=item
        while self.roots[current]!=current:
            self.roots[current]=self.roots[self.roots[current]]
            current=self.roots[current]
        return current

    def join(self, a: int, b: int) -> None:
        """Link two attested spans; evidence quality remains visible on their edge."""
        x,y=self.find(a),self.find(b)
        if x!=y:
            self.roots[max(x,y)]=min(x,y)


def _related(a: tuple, b: tuple, lemma_a: str, lemma_b: str) -> tuple[str,str] | None:
    """Compare the two leading senses, preferring direct over sibling relations."""
    sa, ha, wa, oa = a
    sb, hb, wb, ob = b
    if lemma_b in oa or lemma_a in ob: return "P-003","opposed lexical senses"
    if sa & sb: return "P-002","shared synset"
    if sa & hb or sb & ha: return "P-004","direct hypernym/hyponym"
    if sa & wb or sb & wa: return "P-006","direct whole/member/part"
    if (wa & wb)-GENERIC: return "P-007","shared whole"
    if (ha & hb)-GENERIC: return "P-005","shared direct superordinate"
    return None


def lexical(doc: Record, units: list[Record], config: Record) -> None:
    """Link recurrence across the document; search near co-text for other pairs.

    A new token may link to the closest supporting token per relation type.
    The sliding window and cap of 160 content tokens constrain computation in
    long, unpunctuated input. A nearest previous repeated lemma can be remote.
    """
    dbpath=Path(__file__).with_name("data")/"discourse-wordnet.sqlite3"
    named: dict[frozenset[str],str] = {}
    for a,b,code in config.get("lexical_relations",[]):
        if code not in {"P-002","P-003","P-004","P-005","P-006","P-007","P-008"}:
            raise ValueError(f"Unsupported lexical pair code: {code}")
        named[frozenset((a.lower(),b.lower()))]=code
    window=int(config.get("cohesion_window",8))
    if window<1:
        raise ValueError("cohesion_window must be positive")
    chains=Connections()
    records: dict[int,tuple[Record,Record]]={}
    previous: dict[tuple[str,str],tuple[Record,Record]]={}
    history: deque=deque(maxlen=160)
    empty=tuple(frozenset() for _ in range(4))
    ordered=sorted(((t["start"],u,t) for u in units for t in u["tokens"]
                    if t["pos"] in POS and t["lemma"].lower() not in SKIP),key=lambda row:row[0])
    pairs,_,entries=statistics()
    with closing(sqlite3.connect(dbpath.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        @lru_cache(maxsize=4096)
        def features(lemma: str, pos: str) -> tuple:
            """Load only visited lemmas from an immutable resource, keeping memory bounded."""
            row=db.execute("SELECT features FROM lex WHERE lemma=? AND pos=?", (lemma,pos)).fetchone()
            return tuple(frozenset(x) for x in json.loads(row[0])) if row else empty

        unit_order={u["id"]:i for i,u in enumerate(units)}
        for _,u,t in ordered:
            lemma=t["lemma"].lower()
            pos=POS[t["pos"]]
            key=(lemma,pos)
            past=previous.get(key)
            if past and past[0]["id"]!=u["id"]:
                a,b=past
                relation(doc,"P-001",a,u,"Matching lemma and lexical POS across clause units.",
                         "lexical_cohesion",source_span=span(b),target_span=span(t),
                         status="observed",lemma=lemma)
                records[b["start"]]=a,b
                records[t["start"]]=u,t
                chains.join(b["start"],t["start"])
            current = features(lemma,pos) if t["pos"]!="PROPN" else empty
            seen=set()
            for u0,t0,old in reversed(history):
                if u["id"]==u0["id"] or abs(unit_order[u["id"]]-unit_order[u0["id"]])>window:
                    continue
                before=t0["lemma"].lower()
                if before==lemma: continue
                given=named.get(frozenset((before,lemma))) if named else None
                hit=(given,"custom lexical relation") if given else _related(current,old,lemma,before)
                counts=None
                if not hit and "P-008" not in seen:
                    counts=pairs.get(tuple(sorted((t["text"].lower(),t0["text"].lower()))))
                    if counts:
                        hit=("P-008",f"Associated in {counts[0]} of {entries} WordNet usage-example entries (PMI {counts[1]})")
                if not hit or hit[0] in seen: continue
                code,reason=hit
                seen.add(code)
                relation(doc,code,u0,u,reason+"; token senses and relevance require contextual checking.",
                         "lexical_cohesion",source_span=span(t0),target_span=span(t),
                         resource="user" if given else "Princeton WordNet 3.0")
                records[t0["start"]]=u0,t0
                records[t["start"]]=u,t
                chains.join(t0["start"],t["start"])
            previous[key]=u,t
            history.append((u,t,current))
    bundles=defaultdict(list)
    for index in sorted(chains.roots):
        u,t=records[index]
        bundles[chains.find(index)].append({"unit":u["id"],"span":span(t),"lemma":t["lemma"]})
    doc["lexical_chains"]=[{"id":f"chain{i}","code":"P-009","status":"candidate","members":members}
                           for i,members in enumerate(bundles.values(),1)]
