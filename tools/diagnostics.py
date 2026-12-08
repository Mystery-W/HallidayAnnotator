"""Run hand-specified positive and exclusion probes through the public API and retain observed mismatches."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from halliday import annotate
from halliday.io import save


def evaluate(fixtures: Path) -> dict:
    """Match exact Unicode substrings or the existence of an edge; tests target selected facts, not complete gold texts."""
    details=[]
    for name,source,positive,negative in json.loads(fixtures.read_text(encoding="utf8")):
        d=annotate(source)
        annotated=[a for holder in [d,*d["units"]] for a in holder["annotations"]]+d["relations"]
        for expected,items in [(True,positive),(False,negative)]:
            for code,scope in items:
                hits=[a for a in annotated if a["code"]==code]
                if scope=="@edge":
                    hits=[a for a in hits if "source" in a]
                elif scope!="@any":
                    hits=[a for a in hits if "start" in a and source[a["start"]:a["end"]]==scope]
                details.append({"probe":name,"code":code,"scope":scope,"expected":expected,
                                "passed":bool(hits)==expected})
    return {"method":"Individually authored diagnostic expectations; partial assertions, not a gold corpus or an accuracy estimate.",
            "passed":sum(item["passed"] for item in details),"checks":len(details),"details":details}


def main() -> None:
    """Write results without replacing a prior evaluation unless expressly requested."""
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--overwrite",action="store_true")
    args=p.parse_args()
    result=evaluate(ROOT/"tests"/"diagnostics.json")
    save(args.out,result,"json",args.overwrite)
    print(f"{result['passed']}/{result['checks']} selected expectations met.")
    for item in result["details"]:
        if not item["passed"]:
            print(item)


if __name__=="__main__":
    main()
