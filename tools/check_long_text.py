"""Exercise full-document analysis across parser boundaries using concatenated authored material."""
from __future__ import annotations
import argparse
import sys
import time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from halliday import annotate
from halliday.io import input_text, save


def measure() -> dict:
    """Compare exact final character position and count observed links crossing the synthetic parser cuts."""
    base=[input_text(p) for p in sorted((ROOT/"examples").glob("*.txt"))[:12]]
    passage=" ".join(x.strip().replace("\n"," ") for x in base)
    text=(passage+" ")*18
    start=time.perf_counter()
    doc=annotate(text,{"chunk_chars":16000,"speaker_labels":False})
    bounds=[w["offset"] for w in doc["warnings"] if w["type"]=="parse_chunk_boundary"]
    units={u["id"]:u for u in doc["units"]}
    crossings=0
    for r in doc["relations"]:
        left,right=sorted([units[r["source"]],units[r["target"]]],key=lambda u:u["start"])
        crossings+=any(left["end"]<=b<=right["start"] for b in bounds)
    last=max(t["end"] for u in units.values() for t in u["tokens"])
    if last!=len(text.rstrip()) or not crossings:
        raise RuntimeError("Lost the last token or all cross-boundary links.")
    return {"construction":"18 repetitions of the first 12 authored texts flattened into one paragraph",
            "characters":len(text),"whitespace_tokens":len(text.split()),"elapsed_seconds":round(time.perf_counter()-start,2),
            "clause_candidates":doc["summary"]["clause_candidates"],"relations":len(doc["relations"]),"parser_boundaries":len(bounds),
            "crossing_relations":crossings,"last_token_end":last,"last_nonwhitespace_end":len(text.rstrip())}


def main() -> None:
    """Save a new measurement to an explicit destination."""
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--overwrite",action="store_true")
    args=p.parse_args()
    report=measure()
    save(args.out,report,"json",args.overwrite)
    print(report)


if __name__=="__main__":
    main()
