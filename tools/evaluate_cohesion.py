"""Reproduce the explicit cohesion ablation on complete documents using any frozen checkout."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from urllib.request import Request, urlopen

GUM_REV = "1d999e5a0327ecb83015007774f6a9be23ecbc41"
BASE = f"https://raw.githubusercontent.com/amir-zeldes/gum/{GUM_REV}/rst/gdtb/pdtb"
GENRES = ("conversation","news")


def fetch(directory: Path) -> None:
    """Fetch only the preregistered files. A corrupt cached file can be replaced manually."""
    url = f"https://api.github.com/repos/amir-zeldes/gum/git/trees/{GUM_REV}?recursive=1"
    tree = json.loads(urlopen(Request(url,headers={"User-Agent":"IFG-research"}),timeout=60).read())
    if tree.get("truncated"):
        raise ValueError("Incomplete upstream file listing")
    directory.mkdir(parents=True,exist_ok=True)
    for genre in GENRES:
        docs = sorted(x["path"].split("/")[-1] for x in tree["tree"]
                      if x["path"].startswith(f"rst/gdtb/pdtb/gold/00/GUM_{genre}_"))[:4]
        if len(docs)!=4:
            raise ValueError("Expected four whole documents per genre")
        for name in docs:
            for kind in ("gold","raw"):
                url = f"{BASE}/{kind}/00/{name}"
                output = directory/(name+"."+kind)
                if not output.exists():
                    data = urlopen(Request(url,headers={"User-Agent":"IFG-research"}),timeout=60).read()
                    output.write_bytes(data)


def literal_span(text: str, snippet: str) -> tuple[int,int]:
    """Anchor each authored reference uniquely before scoring to detect annotation errors."""
    starts = [m.start() for m in re.finditer(re.escape(snippet),text)]
    if len(starts)!=1:
        raise ValueError(f"Non-unique anchor {snippet!r} in {text!r}")
    return starts[0],starts[0]+len(snippet)


def facts(text: str, edges: list) -> dict[str,set]:
    """Represent each argument by all lexical token offsets minus the cue; punctuation is ignored."""
    result = {k:set() for k in ("marker","typed","arguments","joint")}
    for signals,code,source,target in edges:
        cue = tuple(tuple(s) for s in signals)
        def positions(area):
            return tuple(area[0]+m.start() for m in re.finditer(r"\w+",text[slice(*area)])
                         if not any(a<=area[0]+m.start()<b for a,b in cue))
        roles = (positions(source),positions(target))
        result["marker"].add(cue)
        result["typed"].add((cue,code))
        result["arguments"].add((cue,*roles))
        result["joint"].add((cue,code,*roles))
    return result


def authored(path: Path):
    """Read whole passages and their frozen character-anchored IFG references."""
    for d in json.loads(path.read_text("utf8")):
        text=d["text"]
        edges=[([literal_span(text,m) for m in markers],code,literal_span(text,a),literal_span(text,b))
               for markers,code,a,b in d["edges"]]
        yield d["id"],d["genre"],text,facts(text,edges),{}


def corpus(directory: Path):
    """Decode original raw bytes without newline translation; preserve standoff offsets."""
    for genre in GENRES:
        paths = sorted(directory.glob(f"GUM_{genre}_*.raw"))
        if len(paths)!=4:
            raise ValueError("Run --fetch in a dedicated cache with four documents per genre")
        for path in paths:
            raw = path.read_bytes()
            text = raw.decode("utf8")
            gold = path.with_suffix(".gold").read_bytes()
            cues = set()
            unanchored = 0
            for line in gold.decode("utf8").splitlines():
                fields=line.split("|")
                if fields[0]=="Explicit":
                    # Some official Explicit rows only name a connective and
                    # give an insertion point, with no surface span to score.
                    if not fields[1]:
                        unanchored+=1
                        continue
                    spans=tuple(tuple(map(int,part.split(".."))) for part in fields[1].split(";"))
                    if any(not (0<=a<b<=len(text)) for a,b in spans):
                        raise ValueError(f"Invalid offset in {path.stem}")
                    cues.add(spans)
            yield path.stem,genre,text,{"marker":cues},{"raw":hashlib.sha256(raw).hexdigest(),
                "gold":hashlib.sha256(gold).hexdigest(),"unanchored_explicit_rows":unanchored}


def summarize(n: list[int]) -> dict:
    """Micro-average exact, set-based TP, FP and FN."""
    t,p,f=n
    return {"tp":t,"fp":p,"fn":f,"P":round(t/max(1,t+p),4),"R":round(t/max(1,t+f),4),
            "F1":round(2*t/max(1,2*t+p+f),4)}


def main() -> None:
    """Cache the public reference or score one version in a fresh Python process."""
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fetch",type=Path)
    p.add_argument("--engine",type=Path)
    p.add_argument("--data",type=Path)
    p.add_argument("--out",type=Path)
    args=p.parse_args()
    if args.fetch:
        fetch(args.fetch)
        return
    if not all((args.engine,args.data,args.out)):
        p.error("supply --fetch DIR or --engine DIR --data FILE_OR_DIR --out JSON")
    sys.path.insert(0,str(args.engine.resolve()))
    from halliday import annotate, __version__
    external=args.data.is_dir()
    totals=defaultdict(lambda:defaultdict(lambda:[0,0,0]))
    rows=[]
    for ident,genre,text,gold,hashes in (corpus(args.data) if external else authored(args.data)):
        record=annotate(text,{"pronunciations":False})
        links=[r for r in record["relations"] if r.get("layer")=="message_conjunction"]
        pred=facts(text,[(r.get("marker_spans",[r["marker_span"]]),r["code"],r["source_span"],r["target_span"]) for r in links])
        errors,counts={},{}
        for name,g in gold.items():
            extra,missing=pred[name]-g,g-pred[name]
            n=[len(pred[name]&g),len(extra),len(missing)]
            counts[name]=n
            if (extra or missing) and not external:
                errors[name]={"extra":sorted(extra),"missing":sorted(missing)}
            for group in ("all",genre):
                totals[group][name]=[a+b for a,b in zip(totals[group][name],n)]
        rows.append({"id":ident,"genre":genre,"counts":counts,"predicted_markers":sorted(pred["marker"]),
                     **({"errors":errors} if errors else {}),**hashes})
    result={"version":__version__,"documents":rows,"metrics":{g:{k:summarize(v) for k,v in d.items()} for g,d in totals.items()}}
    args.out.write_text(json.dumps(result,indent=1)+"\n",encoding="utf8",newline="\n")
    print(json.dumps(result["metrics"]))


if __name__=="__main__":
    main()
