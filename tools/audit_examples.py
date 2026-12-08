"""Recompute coverage from ordinary annotation outputs, counting evidence origins separately."""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from halliday.common import catalogue
from halliday.io import input_text


def audit(inputs: Path, results: Path, out: Path) -> None:
    """Require one current result per source and build a code-level concordance, including zero-hit rows."""
    out.mkdir(parents=True,exist_ok=True)
    rows=defaultdict(list)
    docs=[]
    for source in sorted(inputs.rglob("*.txt")):
        relative=source.relative_to(inputs)
        d=json.loads(input_text(results/relative.with_suffix(".json")))
        if hashlib.sha256(input_text(source).encode()).hexdigest()!=d["source_sha256"]:
            raise ValueError(f"Stale annotation for {source}")
        profiles=d["configuration"]
        def linked(code, owner_id, status="candidate", origin="structured", scope=""):
            """Count an explicitly instantiated secondary feature separately from a primary record."""
            if code in catalogue():
                rows[code].append((str(relative),owner_id,origin,status,scope,""))
        for owner in [d,*d["units"]]:
            for a in owner["annotations"]:
                origin=a.get("origin","automatic")
                code=a["code"]
                if (code.startswith("R-") or code in {"D-034","C-021","C-022","C-023","C-024","C-025","C-026"}) and profiles["prosody"]:
                    origin="prosody-assisted"
                if code.startswith("B-") and profiles["register"] and "cue" not in a:
                    origin="context-profile" if a["status"]=="observed" else origin
                rows[code].append((str(relative),owner["id"],origin,a["status"],a["start"],a["end"]))
                for secondary in a.get("related_codes",[]):
                    linked(secondary,owner["id"],"candidate","related_candidate",[a["start"],a["end"]])
                unpack=a.get("unpacking",{})
                if "code" in unpack:
                    linked(unpack["code"],owner["id"],unpack.get("status","candidate"),scope=[a["start"],a["end"]])
        for r in d["relations"]:
            for code in {r["code"], *r.get("axis_codes",{}).values()}:
                rows[code].append((str(relative),r["id"],"automatic",r["status"],r.get("source_span",""),r.get("target_span","")))
        for node in d.get("clause_complexes",[])+d.get("lexical_chains",[]):
            linked(node["code"],node["id"],node["status"])
        for k in ("code","texture_code"):
            linked(d.get("cohesion_profile",{}).get(k),"cohesion_profile")
        if d.get("lexical_phonology",{}).get("entries"):
            linked("A-023","lexical_phonology")
        network=d.get("realization_network",{})
        for figure in network.get("figures",[]):
            for code in [figure["code"],figure["elements"]["code"],figure.get("realization",{}).get("code")]:
                linked(code,figure["clause"],scope=figure["segments"])
        for seq in network.get("sequences",[]):
            linked(seq["code"],seq["edge"])
        if network.get("expansion_across_domains"):
            linked("Q-006","expansion_across_domains")
        docs.append({"source":relative.as_posix(),**d["summary"]})
    cats=catalogue()
    with (out/"code_coverage.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(["code","English","中文","系统路径","source","records","automatic","context_profile",
                         "prosody_assisted","structured","related_candidate","status_counts","first_file","first_unit_or_edge","first_offsets"])
        for code,meta in cats.items():
            hits=rows[code]
            origin=Counter(r[2] for r in hits)
            states=Counter(r[3] for r in hits)
            first=hits[0] if hits else ("","","","","","")
            writer.writerow([code,meta["en"],meta["zh"],meta["path"],meta["reference"],len(hits),
                             origin["automatic"],origin["context-profile"],origin["prosody-assisted"],origin["structured"],origin["related_candidate"],
                             json.dumps(states,sort_keys=True),first[0],first[1],str(first[4:]) if hits else ""])
    hits=[c for c in cats if rows[c]]
    result={"documents":docs,"catalogue_entries":len(cats),"codes_with_records":len(hits),
            "codes_with_primary_or_axis":sum(any(r[2] in ("automatic","context-profile","prosody-assisted") for r in rows[c]) for c in hits),
            "codes_with_text_based_primary_or_axis":sum(any(r[2]=="automatic" for r in rows[c]) for c in hits),
            "missing_codes":[c for c in cats if not rows[c]],
            "family_counts":{f:{"observed_in_examples":sum(c.startswith(f+"-") for c in hits),
                                "catalogue":sum(c.startswith(f+"-") for c in cats)}
                             for f in dict.fromkeys(c.split("-")[0] for c in cats)}}
    (out/"coverage_summary.json").write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding="utf8")
    print(f"{len(docs)} source texts, {len(hits)}/{len(cats)} codes emitted. Evidence concordance: {out.resolve()}")


def main() -> None:
    """Refuse to overwrite an earlier audit by default."""
    p=argparse.ArgumentParser()
    p.add_argument("--texts",type=Path,default=ROOT/"examples")
    p.add_argument("--results",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--overwrite",action="store_true")
    a=p.parse_args()
    if not a.overwrite and any((a.out/n).exists() for n in ("code_coverage.csv","coverage_summary.json")):
        p.error("Output exists; select a new directory or use --overwrite.")
    audit(a.texts,a.results,a.out)


if __name__=="__main__":
    main()
