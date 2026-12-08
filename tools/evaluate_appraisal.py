"""Evaluate two frozen software checkouts on SemEval XML or project-held-out complete passages."""
from __future__ import annotations
import argparse
import hashlib
import json
import sys
from pathlib import Path
from xml.etree import ElementTree

OLD_NEG = {"awful","terrible","outrageous","ridiculous","appalling","dreadful","disappointing"}
GOLD_HASH="aa3a30c9dd7e0eacf9b69e898eb4118a36c1b4f391a30a08dfc41a38d8b8745b"


def old_view(doc: dict) -> dict:
    """Grant v0.1.0 target and polarity guesses using only its actual J-010 detections."""
    ms=[]
    for u in doc["units"]:
        tokens={t["start"]:t for t in u["tokens"]}
        for a in u["annotations"]:
            if a["code"]!="J-010":
                continue
            t=next((t for t in tokens.values() if a["start"]<=t["start"]<a["end"] and t["dep"]=="amod"),None)
            if not t:
                continue
            head=tokens.get(t["head"])
            if not head:
                continue
            start=head["start"]
            for c in sorted(tokens.values(),key=lambda x:-x["start"]):
                if c["head"]==head["start"] and c["dep"] in {"compound","flat"} and c["end"]<=start and not doc["text"][c["end"]:start].strip():
                    start=c["start"]
            ms.append({"span":[t["start"],t["end"]],"target":{"span":[start,head["end"]],"head_span":[head["start"],head["end"]]},
                       "polarity":"negative" if t["text"].lower() in OLD_NEG else "positive","negators":[]})
    return {"mentions":ms,"changes":[]}


def prediction(view: dict) -> dict[str,set]:
    """Each unit is counted once per task and discourse. No gold span is given to the engine."""
    ms=view["mentions"]
    return {
        "aspect":{tuple(m["target"]["span"]) for m in ms if m["target"]},
        "signed_aspect":{(*m["target"]["span"],m["polarity"]) for m in ms if m["target"]},
        "signed_expression":{(*m["span"],m["polarity"]) for m in ms},
        "expression_target_head":{(*m["span"],*m["target"]["head_span"]) for m in ms if m["target"]},
        "negation":{(*n,*m["span"]) for m in ms for n in m["negators"]},
        "change":{(*c["from_span"],*c["to_span"]) for c in view["changes"]},
    }


def cases(path: Path):
    """Read fixed human benchmark targets, or resolve exact span anchors in the held-out discourse file."""
    if path.suffix==".xml":
        if hashlib.sha256(path.read_bytes()).hexdigest()!=GOLD_HASH:
            raise ValueError("Unexpected benchmark checksum")
        for row in ElementTree.parse(path).getroot().findall("sentence"):
            refs={(int(a.get("from")),int(a.get("to")),a.get("polarity")) for a in row.findall("./aspectTerms/aspectTerm")
                  if a.get("polarity") in {"positive","negative"}}
            yield row.get("id"),row.findtext("text"),{"signed_aspect":refs,"aspect":{x[:2] for x in refs}}
        return
    for d in json.loads(path.read_text("utf8")):
        text=d["text"]
        def anchor(value):
            """Use a unique literal, or a literal plus explicit zero-based occurrence."""
            term,occ=(value,0) if isinstance(value,str) else value
            starts=[i for i in range(len(text)) if text.startswith(term,i)
                    and (i==0 or not text[i-1].isalnum()) and (i+len(term)==len(text) or not text[i+len(term)].isalnum())]
            if isinstance(value,str) and len(starts)!=1:
                raise ValueError(f"Ambiguous anchor {term!r} in {d['id']}")
            return starts[occ],starts[occ]+len(term)
        gold={k:set() for k in ("signed_expression","expression_target_head","negation","change")}
        for word,polarity,target,neg in d["mentions"]:
            w=anchor(word)
            gold["signed_expression"].add((*w,polarity))
            if target: gold["expression_target_head"].add((*w,*anchor(target)))
            if neg: gold["negation"].add((*anchor(neg),*w))
        for before,after in d["changes"]:
            gold["change"].add((*anchor(before),*anchor(after)))
        yield d["id"],text,gold


def score(counts: list[int]) -> dict:
    """Micro P/R/F1 from exact spans. A zero denominator yields zero for this comparison."""
    tp,fp,fn=counts
    return {"tp":tp,"fp":fp,"fn":fn,"precision":round(tp/max(1,tp+fp),4),"recall":round(tp/max(1,tp+fn),4),
            "f1":round(2*tp/max(1,2*tp+fp+fn),4)}


def main() -> None:
    """Run the selected checkout in a fresh interpreter; retain per-document counts without corpus text."""
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--engine",required=True,type=Path)
    p.add_argument("--data",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    args=p.parse_args()
    sys.path.insert(0,str(args.engine.resolve()))
    from halliday import annotate,__version__
    totals,rows={},[]
    for ident,text,gold in cases(args.data):
        doc=annotate(text,{"pronunciations":False})
        view=doc["appraisal"] if "appraisal" in doc else old_view(doc)
        pred=prediction(view)
        row={}
        for task,g in gold.items():
            q=pred[task]
            n=[len(g&q),len(q-g),len(g-q)]
            totals[task]=[a+b for a,b in zip(totals.get(task,[0,0,0]),n)]
            row[task]=n
        rows.append({"id":ident,"counts":row})
    output={"version":__version__,"n":len(rows),"data_sha256":hashlib.sha256(args.data.read_bytes()).hexdigest(),
            "metrics":{k:score(v) for k,v in totals.items()},"by_document":rows}
    args.output.write_text(json.dumps(output,ensure_ascii=False,indent=1)+"\n",encoding="utf8")
    print(output["n"],output["metrics"])


if __name__=="__main__":
    main()

