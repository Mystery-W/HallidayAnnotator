"""Index IFG4's typeset figure/table captions from a locally supplied fourth-edition PDF.

The index contains bibliographic locations. It does not bundle the book. Optional
private preview images are generated in an external working folder specified by the user.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import fitz

HERE=Path(__file__).resolve().parent
CAPTION=re.compile(r"^\s*(Fig\.?|Table)\s*(\d{1,2})\s*[-–]\s*(\d+)\b[.:]?\s*(.*)",re.I)
# Pages of chosen figures/tables make primary evidence available even before a reader attaches their PDF.
PREVIEWS={"t1-4","t2-7","f3-12","t3-2","f4-1","t4-10","t4-14","f4-26","f5-4","f5-41","t5-12",
          "f6-19","t6-15","f7-3","t7-17","t8-1","f9-3","t9-6","t10-8","t10-9","f4-25","f5-10","f5-16","f5-17","f6-2","f7-19","f8-15","f4-23","f4-24"}


def index(pdf: Path, cache: Path) -> dict:
    """Use caption fonts and layout blocks to distinguish headings from mentions in prose."""
    doc=fitz.open(pdf)
    output={}
    cache.mkdir(parents=True,exist_ok=True)
    for idx,page in enumerate(doc):
        for block in page.get_text("dict",flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)["blocks"]:
            lines=block.get("lines",[])
            for j,line in enumerate(lines):
                spans=line["spans"]
                title="".join(x["text"] for x in spans).strip()
                match=CAPTION.match(title)
                if not match or "FranklinGothic" not in spans[0]["font"]:
                    continue
                kind,chapter,number,title=match.groups()
                prefix="t" if kind.lower()=="table" else "f"
                key=f"{prefix}{chapter}-{number}"
                for continuation in lines[j+1:]:
                    parts=continuation["spans"]
                    more="".join(x["text"] for x in parts).strip()
                    if CAPTION.match(more) or not more or not all("FranklinGothic" in x["font"] for x in parts):
                        break
                    if len(title)>230 or max(x["size"] for x in parts)<9 or abs(continuation["bbox"][1]-line["bbox"][1])>38:
                        break
                    title+=" "+more
                title=" ".join(title.split())
                if key not in output:
                    output[key]={"id":key,"title":title,"page":idx+1,"pages":[idx+1],"chapter":int(chapter)}
                elif idx+1 not in output[key]["pages"] and re.search(r"cont[’'i.dn]",title,re.I):
                    output[key]["pages"].append(idx+1)
    # The rotated caption continues on a separate line in this edition.
    output["f4-24"]["title"]="Systems of MODAL ASSESSMENT (PROPOSITIONAL ASSESSMENT, SPEECH-FUNCTIONAL ASSESSMENT, MOOD ASSESSMENT & DEICTICITY: modal) in relation to MOOD and other interpersonal systems of the clause"
    for key in PREVIEWS:
        if key not in output:
            raise ValueError(f"Missing reference {key}")
        p=output[key]["page"]
        image=cache/f"page-{p}.jpg"
        page=doc[p-1]
        # In the print edition many full-page networks run across a rotated page.
        weights={}
        for block in page.get_text("dict",flags=fitz.TEXTFLAGS_TEXT)["blocks"]:
            for line in block.get("lines",[]):
                direction=tuple(line["dir"])
                weights[direction]=weights.get(direction,0)+sum(len(span["text"]) for span in line["spans"])
        orientation=max(weights,key=weights.get)
        angle=90 if orientation==(0,-1) else -90 if orientation==(0,1) else 0
        page.get_pixmap(matrix=fitz.Matrix(1.7,1.7).prerotate(angle),alpha=False).save(image,jpg_quality=76)
    return dict(sorted(output.items(),key=lambda kv:(kv[1]["chapter"],kv[0][0],int(kv[0].split("-")[1]))))


def main() -> None:
    """Write a UTF-8 caption index; source pages and preview cache stay local."""
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf",type=Path)
    p.add_argument("cache",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    data=index(args.pdf,args.cache)
    args.output.write_text(json.dumps(data,ensure_ascii=False,indent=1)+"\n",encoding="utf8",newline="\n")
    print("Indexed",len(data),"captions")


if __name__=="__main__":
    main()
