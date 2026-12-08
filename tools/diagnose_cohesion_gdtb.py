"""Exploratory recall breakdown by gold sentence scope; never modify the scored reference or predictions."""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from urllib.request import urlopen

from evaluate_cohesion import GUM_REV, summarize


def sentence_map(folder: Path, rawfile: Path) -> list[tuple[int,int,int]]:
    """Align the UD token stream with original standoff text, checking every token."""
    path=folder/(rawfile.stem+".conllu")
    if not path.exists():
        url=f"https://raw.githubusercontent.com/amir-zeldes/gum/{GUM_REV}/dep/{path.name}"
        path.write_bytes(urlopen(url,timeout=60).read())
    text=rawfile.read_bytes().decode("utf8")
    tokens=list(re.finditer(r"\S+",text))
    refs=[]
    sentence=0
    for line in path.read_text("utf8").splitlines():
        if line.startswith("# sent_id"):
            sentence+=1
        if line and line.split("\t",1)[0].isdigit():
            form=line.split("\t")[1]
            token=tokens[len(refs)]
            if token.group()!=form:
                raise ValueError(f"UD and raw tokens differ at {rawfile.stem}: {form} / {token.group()}")
            refs.append((token.start(),token.end(),sentence))
    if len(tokens)!=len(refs) or not sentence:
        raise ValueError(f"Incomplete UD alignment: {rawfile.stem}")
    return refs


def spans(value: str) -> tuple:
    """Convert a semicolon-separated set of standoff ranges."""
    return tuple(tuple(map(int,block.split(".."))) for block in value.split(";"))


def main() -> None:
    """Group only anchored references, comparing all three systems on identical gold items."""
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache",type=Path)
    p.add_argument("results",type=Path)
    args=p.parse_args()
    models=("base","list","context")
    predictions={}
    keep= {model:[0,0,0] for model in models}
    for model in models:
        docs=json.loads((args.results/(model+"-gdtb.json")).read_text("utf8"))["documents"]
        for row in docs:
            predictions[model,row["id"]]={tuple(map(tuple,cue)) for cue in row["predicted_markers"]}
            if not row["unanchored_explicit_rows"]:
                keep[model]=[a+b for a,b in zip(keep[model],row["counts"]["marker"])]
    totals={}
    for f in sorted(args.cache.glob("*.raw")):
        mapping=sentence_map(args.cache,f)
        def sentences(field):
            return {s for a,b,s in mapping for left,right in spans(field) if left<b and a<right}
        scopes={}
        for line in f.with_suffix(".gold").read_text("utf8").splitlines():
            x=line.split("|")
            if x[0]!="Explicit" or not x[1]:
                continue
            left,right=sentences(x[14]),sentences(x[20])
            kind=("cross" if left and right and left.isdisjoint(right) else
                  "within" if len(left|right)==1 and left and right else "mixed")
            scopes.setdefault(spans(x[1]),set()).add(kind)
        for cue,kinds in scopes.items():
            scope=next(iter(kinds)) if len(kinds)==1 else "mixed"
            row=totals.setdefault(f.stem.split("_")[1],{}).setdefault(scope,Counter())
            row["gold"]+=1
            for model in models:
                row[model]+=int(cue in predictions[model,f.stem])
    result={"gold_scope_hit_counts":totals,"leave_artist_out":{m:summarize(v) for m,v in keep.items()}}
    (args.results/"scope-diagnostic.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf8",newline="\n")
    print(result)


if __name__=="__main__":
    main()
