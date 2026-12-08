"""Score frozen dialogue annotations by exact document character offsets and code.

Run from the checkout with python -m tools.evaluate_vocatives --texts PATH.
When --texts is omitted the evaluator obtains the three identified source texts.
The saved reference labels and baseline are never inputs to the recognizer.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen

from halliday import annotate

DATA = Path(__file__).resolve().parents[1] / "tests/data/vocatives"
Span = tuple[str, int, int]


class SceneParser(HTMLParser):
    """Recover named speech and verse-line anchors from the MIT Shakespeare edition."""

    def __init__(self) -> None:
        super().__init__()
        self.turns: list[tuple[str,list[str]]] = []
        self.name = ""
        self.content: list[str] = []

    def handle_starttag(self, tag: str, attrs: list) -> None:
        """Stage directions and navigation have no verse-line anchor."""
        if tag=="a":
            self.name = dict(attrs).get("name","")
            self.content = []

    def handle_data(self, data: str) -> None:
        """Collect characters even if the speaker is italicized or bold."""
        if self.name:
            self.content.append(data)

    def handle_endtag(self, tag: str) -> None:
        """Append a speaker or its line, in source order."""
        if tag!="a" or not self.name:
            return
        value="".join(self.content).strip()
        if self.name.startswith("speech"):
            self.turns.append((value.title(),[]))
        elif self.turns and self.name[0].isdigit() and value:
            self.turns[-1][1].append(value)
        self.name = ""


def source_text(key: str, url: str) -> str:
    """Fetch an identified edition; restore dialogue turns without injecting stage directions."""
    with urlopen(Request(url,headers={"User-Agent":"IFG-dialogue-evaluation/1.0"}),timeout=45) as response:
        source=response.read().decode("utf-8")
    if key!="conversation":
        parser=SceneParser()
        parser.feed(source)
        return "\n".join(name+": "+" ".join(lines) for name,lines in parser.turns if lines)
    block=re.search(r"^# newdoc id = GUM_conversation_lambada\s*$.*?(?=^# newdoc id = |\Z)",source,re.M|re.S)
    if not block:
        raise ValueError("GUM conversation document missing")
    turns: list[tuple[str,list[str]]] = []
    for sentence in block.group().split("\n\n"):
        line=re.search(r"^# text = (.+)",sentence,re.M)
        if not line:
            continue
        speaker=re.search(r"^# speaker = (.+)",sentence,re.M)
        name=speaker[1].replace("_"," ").title() if speaker else "Voice"
        if not turns or turns[-1][0]!=name:
            turns.append((name,[]))
        turns[-1][1].append(line[1])
    return "\n".join(name+": "+" ".join(lines) for name,lines in turns)


def locate(text: str, turn: int, value: str) -> tuple[int,int]:
    """Resolve unique reference strings inside the utterance, outside the speaker prefix."""
    lines=text.splitlines(keepends=True)
    line=lines[turn-1]
    prefix,body=line.split(": ",1)
    if body.count(value)!=1:
        raise ValueError(f"Ambiguous reference on turn {turn}: {value!r}")
    start=sum(map(len,lines[:turn-1]))+len(prefix)+2+body.index(value)
    return start,start+len(value)


def metrics(tp: int, fp: int, fn: int) -> dict:
    """Micro precision, recall and F1. An undefined denominator is reported as null."""
    return {"TP":tp,"FP":fp,"FN":fn,"precision":tp/(tp+fp) if tp+fp else None,
            "recall":tp/(tp+fn) if tp+fn else None,"F1":2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None}


def evaluate(texts: Path | None) -> dict:
    """Score both versions against one reference; retain errors for later examination."""
    ref=json.loads((DATA/"reference.json").read_text("utf8"))
    baseline=json.loads((DATA/"baseline.json").read_text("utf8"))
    totals=Counter()
    report={}
    for key,rows in ref["docs"].items():
        text=(texts/(key+".txt")).read_text("utf8") if texts else source_text(key,ref["sources"][key])
        if hashlib.sha256(text.encode()).hexdigest()!=baseline[key]["sha256"]:
            raise ValueError(f"Text differs from the frozen edition: {key}")
        gold: set[Span]=set()
        for turn,value,position in rows:
            span=locate(text,turn,value)
            gold.add(("D-021",*span))
            if position=="thematic":
                gold.add(("C-010",*span))
        masked=[locate(text,*row) for row in ref["excluded"].get(key,[])]
        doc=annotate(text,{"systems":["C","D"]})
        predictions={(a["code"],a["start"],a["end"]) for u in doc["units"] for a in u["annotations"]
                     if a["code"] in {"C-010","D-021"}}
        report[key]={}
        for version,found in (("baseline",{tuple(v) for v in baseline[key]["predictions"]}),("revised",predictions)):
            report[key][version]={}
            for code in ("D-021","C-010"):
                expected={v for v in gold if v[0]==code}
                actual={v for v in found if v[0]==code and not any(v[1]<b and a<v[2] for a,b in masked)}
                hits,extra,miss=expected&actual,actual-expected,expected-actual
                counts=(len(hits),len(extra),len(miss))
                for i,n in enumerate(counts):
                    totals[version,code,i]+=n
                report[key][version][code]=dict(metrics(*counts),errors={
                    kind:[[a,b,text[a:b]] for _,a,b in sorted(items)]
                    for kind,items in (("extra",extra),("missed",miss))})
    report["total"]={v:{c:metrics(*(totals[v,c,i] for i in range(3))) for c in ("D-021","C-010")}
                     for v in ("baseline","revised")}
    return report


def main() -> None:
    """Print summary and optionally save a UTF-8 report, including exact-span errors."""
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--texts",type=Path,help="Directory containing the three normalized UTF-8 texts")
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    report=evaluate(args.texts)
    print(json.dumps(report["total"],indent=2))
    if args.output:
        args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
        print(args.output.resolve())


if __name__ == "__main__":
    main()
