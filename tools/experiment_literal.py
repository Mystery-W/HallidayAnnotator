"""Reproduce the paired literal-appraisal experiment with either frozen checkout."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

from evaluate_appraisal import GOLD_HASH, cases, prediction, score

NEW_HASH = "efec2ed73b4efb83b47c697114d800149c558118884afa80362a6e975ba7248c"
RELATIONS = {"state_change", "holder_revision", "coexisting"}


def digest(data: bytes) -> str:
    """Use the same digest for selecting documents and verifying source bytes."""
    return hashlib.sha256(data).hexdigest()


def external(path: Path, exclude: Path):
    """Deduplicate before sampling. XML order breaks ties among identical strings."""
    if digest(path.read_bytes()) != NEW_HASH or digest(exclude.read_bytes()) != GOLD_HASH:
        raise ValueError("Unexpected source XML checksums")
    def key(row):
        return " ".join(row.findtext("text").casefold().split())
    seen = {key(row) for row in ET.parse(exclude).getroot().findall("sentence")}
    candidates = {}
    for row in ET.parse(path).getroot().findall("sentence"):
        canonical = key(row)
        if canonical not in seen:
            candidates.setdefault(canonical, row)
    order = sorted(candidates, key=lambda s: digest(("ifg03|" + s).encode()))
    for canonical in order[:600]:
        row = candidates[canonical]
        signed = {(int(x.get("from")), int(x.get("to")), x.get("polarity"))
                  for x in row.findall("./aspectTerms/aspectTerm") if x.get("polarity") in {"positive", "negative"}}
        yield row.get("id"), row.findtext("text"), {"signed_aspect":signed, "aspect":{r[:2] for r in signed}}, None


def anchors(text: str, anchor) -> tuple[int, int]:
    """A string must occur once. Repeated anchors carry their zero-based occurrence."""
    word, occurrence = (anchor, None) if isinstance(anchor, str) else anchor
    found = list(re.finditer(r"(?<!\w)" + re.escape(word) + r"(?!\w)", text))
    if occurrence is None and len(found) != 1:
        raise ValueError(f"Ambiguous or absent anchor {anchor!r} in {text}")
    return found[occurrence or 0].span()


def passages(path: Path):
    """Align references once; keep structured oracle inputs separate from raw-text inference."""
    for row in json.loads(path.read_text("utf8")):
        text = row["text"]
        gold = {k:set() for k in ("signed_expression","expression_target_head","negation","change","typed")}
        for m in row["mentions"]:
            m["span"] = anchors(text, m["expression"])
            gold["signed_expression"].add((*m["span"], m["polarity"]))
            for target in m["targets"]:
                gold["expression_target_head"].add((*m["span"], *anchors(text, target)))
            if m.get("negator"):
                gold["negation"].add((*anchors(text, m["negator"]), *m["span"]))
        for a,b,kind in row["relations"]:
            assert kind in RELATIONS
            pair = (*row["mentions"][a]["span"], *row["mentions"][b]["span"])
            gold["typed"].add((*pair, kind))
            if kind != "coexisting":
                gold["change"].add(pair)
        yield row["id"], text, gold, row["mentions"]


def full(view: dict) -> dict:
    """Export all explicit primary and coordinated targets without double counting."""
    pred = prediction(view)
    pairs = [(m,t) for m in view["mentions"] for t in m.get("targets",[m["target"]]) if t]
    pred["aspect"] = {tuple(t["span"]) for m,t in pairs}
    pred["signed_aspect"] = {(*t["span"],m["polarity"]) for m,t in pairs}
    pred["expression_target_head"] = {(*m["span"],*t["head_span"]) for m,t in pairs}
    pred["typed"] = {(*c["from_span"], *c["to_span"], c.get("relation_type","untyped"))
                     for c in view["changes"] + view.get("contrasts",[])}
    return pred


def old_links(items: list, sentences: list, cues: set, window: int) -> list:
    """Replay the v0.2 cue gate with reference mentions replacing detected mentions."""
    history, edges = [], []
    for m in items:
        si = m["sentence_index"]
        history = [o for o in history if si-o["sentence_index"] <= window]
        floor = history[-1]["span"][1] if history and history[-1]["sentence_index"] == si else -1
        cue = any(floor <= t["start"] < m["span"][0] and t["lemma"].lower() in cues for t in sentences[si].tokens)
        prior = next((o for o in reversed(history) if o["target"] == m["target"] and o["holder"] == m["holder"]
                      and o["commitment"] == "asserted"), None)
        if cue and prior and m["commitment"] == "asserted" and prior["polarity"] != m["polarity"]:
            edges.append({"from_span":prior["span"],"to_span":m["span"],"relation_type":"untyped"})
        history.append(m)
    return edges


def oracle(doc: dict, references: list, app, literal, window: int) -> dict:
    """Intervene on gold expression spans, then separately on gold participants and polarity."""
    units = {u["id"]:u for u in doc["units"]}
    sentences = [app.Sentence([units[i] for i in s["clause_ids"]],doc["text"]) for s in doc["sentences"]]
    items = []
    pred = {k:set() for k in ("expression_target_head","negation","change","typed")}
    for index,m in enumerate(references):
        left,right = m["span"]
        # Infer the syntactic head within the gold span from the system's own parser.
        si,sentence = next((i,s) for i,s in enumerate(sentences) if left in s.by)
        tokens = [t for t in sentence.tokens if left <= t["start"] < right]
        token = next((t for t in tokens if t["head"] == t["start"] or not left <= t["head"] < right), tokens[0])
        frame = None
        if literal:
            frames = literal.constructions(sentence.tokens,sentence.children,doc["text"])
            if left in frames and frames[left][0] == right:
                frame,token = frames[left],sentence.by[left]
        entry = app.lookup(token,{})
        kind = entry[1] if entry else "attitude"
        chain = sentence.chain(token)
        args = [token,chain,kind]
        head = sentence.target(*args,bool(frame)) if literal else sentence.target(*args)
        targets = sentence.targets(head,token) if literal else [sentence.entity(head)]
        for t in targets:
            if t:
                pred["expression_target_head"].add((left,right,*t["head_span"]))
        for cue in sentence.scope(token,chain)[0]:
            pred["negation"].add((*cue,left,right))
        entities = [{"key":entity} for entity in m["entities"]]
        dimension = frame[2] if frame else literal.DIMENSION.get(token["lemma"].casefold()) if literal else None
        items.append({"id":index,"span":[left,right],"sentence_index":si,"sentence":si,
                      "passage":doc["sentences"][si]["passage_id"],"dimension":dimension,
                      "target":entities[0],"targets":entities,"holder":{"key":m["holder"]},
                      "commitment":m["commitment"],"polarity":m["polarity"]})
    edges = literal.link(items,doc["text"],window) if literal else old_links(items,sentences,app.CUES,window)
    for edge in edges:
        pair = (*edge["from_span"],*edge["to_span"])
        pred["typed"].add((*pair,edge["relation_type"]))
        if edge["relation_type"] != "coexisting":
            pred["change"].add(pair)
    return pred


def main() -> None:
    """Score in a fresh interpreter and retain per-document counts and discourse errors."""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--engine",required=True,type=Path)
    p.add_argument("--data",required=True,type=Path)
    p.add_argument("--mode",choices=["external","passages","development"],required=True)
    p.add_argument("--exclude",type=Path)
    p.add_argument("--out",required=True,type=Path)
    args = p.parse_args()
    sys.path.insert(0,str(args.engine.resolve()))
    from halliday import annotate, appraisal, __version__
    from halliday.configuration import DEFAULT
    literal = getattr(appraisal,"literal",None)
    if args.mode == "external":
        stream = external(args.data,args.exclude)
    elif args.mode == "development":
        stream = ((i,t,g,None) for i,t,g in cases(args.data))
    else:
        stream = passages(args.data)
    totals, rows = {}, []
    for ident,text,gold,references in stream:
        doc = annotate(text,{"pronunciations":False})
        pred = full(doc["appraisal"])
        if references is not None:
            hint = oracle(doc,references,appraisal,literal,DEFAULT["appraisal_window"])
            for key,v in hint.items():
                pred["oracle_"+key] = v
                gold["oracle_"+key] = gold[key]
        counts,errors = {},{}
        for key,g in gold.items():
            correctly_found = pred[key] & g
            extra,missing = pred[key]-g,g-pred[key]
            n = [len(correctly_found),len(extra),len(missing)]
            totals[key] = [a+b for a,b in zip(totals.get(key,[0,0,0]),n)]
            counts[key] = n
            if references is not None and (extra or missing):
                errors[key] = {"extra":sorted(extra),"missing":sorted(missing)}
        rows.append({"id":ident,"counts":counts,**({"errors":errors} if errors else {})})
    metrics = {k:score(v) for k,v in totals.items()}
    report = {"engine":__version__,"mode":args.mode,"n":len(rows),"source_sha256":digest(args.data.read_bytes()),
              "ids_sha256":digest("\n".join(r["id"] for r in rows).encode()),"metrics":metrics,"by_document":rows}
    args.out.write_text(json.dumps(report,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf8",newline="\n")
    print(len(rows), json.dumps(metrics))


if __name__ == "__main__":
    main()
