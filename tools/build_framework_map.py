"""Build the offline IFG4 system-network reader with optional local book-page previews."""
from __future__ import annotations

import argparse
import base64
import json
import re
from pathlib import Path

from ifg_branches import branch_metadata
from ifg_guide import EXAMPLE_NOTES, FAMILIES, MAP_SOURCES, R_TESTS, TABLES
from ifg_networks import create_maps
from ifg_readings import DEFINITIONS, PROBES

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "tools"
WEB = ROOT / "workbench"


def referenced_sources(reference: str, sources: dict) -> list[str]:
    """Expand explicit figure/table lists and ranges without treating page or section numbers as IDs."""
    found = []
    for mark, group in re.findall(r"(图|表)\s*((?:\d+-\d+)(?:\s*[、,，–—]\s*\d+-\d+)*)", reference):
        chunks = re.split(r"\s*([、,，–—])\s*", group)
        last = None
        for i in range(0, len(chunks), 2):
            chapter, number = map(int, chunks[i].split("-"))
            start = last[1]+1 if i and chunks[i-1] in ("–","—") and last[0]==chapter else number
            for n in range(start, number+1):
                key = ("f" if mark=="图" else "t")+f"{chapter}-{n}"
                if key in sources and key not in found:
                    found.append(key)
            last = chapter,number
    return found


def diagram_links(family: str, number: int) -> list[str]:
    """Point individual options to the diagram that introduces the relevant system or model."""
    if family == "F":
        if number in (29,30):
            return ["f5-17","f5-22"]
        if number == 1 or 7 <= number <= 12 or 36 <= number <= 54:
            return ["f5-10","f5-4"]
        if number == 2 or 13 <= number <= 21:
            return ["f5-16","f5-4"]
        if number == 3 or 22 <= number <= 31 or number >=55:
            return ["f5-17","t5-12"]
        return ["f5-4"]
    if family == "E":
        if number >= 18:
            return ["f4-26","t4-10","t4-14"]
        if number <= 9:
            return ["f4-23","t10-9"]
        if number >= 11:
            return ["f4-25"]
    if family == "D" and number <= 10:
        return ["t4-2","t4-1","f4-1"]
    if family == "D" and 11 <= number <= 17:
        return ["f4-2","f4-6","t4-7"] if number==17 else ["f4-2","f4-6"]
    if family == "D" and number == 26:
        return ["f3-6","f4-17","f4-13"]
    if family == "D" and 22 <= number <= 30:
        return ["f4-13","f4-24"]
    if family == "J" and 2 <= number <= 6:
        return ["f6-2","t6-3"] if number==5 else ["f6-2"]
    if family == "K" and 34 <= number <= 38:
        return ["t7-12"]
    if family == "K" and number <= 11:
        return ["f7-3"]
    if family == "L" and number <= 11:
        return ["f7-19","t7-17","t7-18"]
    if family == "H" and number == 23:
        return ["t5-31","t5-32","t5-29"]
    if family == "I" and number == 10:
        return ["f5-42","f5-41"]
    if family == "G" and number in (18,19):
        return ["f5-17"]
    if family == "M" and 24 <= number <= 29:
        return ["f8-9","f8-11","t8-6"]
    if family == "M" and number >= 9:
        return ["f8-15"]
    return {"I":["f5-41","f5-46"],"JT":["f6-19","t6-15"],"N":["f9-3","t9-6"]}.get(family,[])


def build_entries(records: dict, sources: dict) -> dict:
    """Keep the original codebook identities; add individual context tests and checked source routes."""
    entries = {}
    for code, row in records.items():
        family, number = code.split("-")
        if family == "R":
            test = R_TESTS[int(number)-1]
        elif family == "JT":
            form = row["example"].removeprefix("It ").rstrip(".")
            test = f"在 {form} 中先定位 {form.split()[0]}，再依次读出动词组的时态形式。把所得时间关系按内层到外层读作 {row['en']}。"
        else:
            test = PROBES[code]
        refs = referenced_sources(row["reference"],sources)
        refs = list(dict.fromkeys([*diagram_links(family,int(number)),*refs]))
        if set(refs)-sources.keys():
            raise ValueError(f"Unknown source for {code}")
        entries[code] = {k:row[k] for k in ("zh","en","unit","path","example","reference","pdf_pages")}
        if row.get("other_paths"):
            entries[code]["other_paths"]=row["other_paths"]
        form = re.split(r"[；;](?=不能|不可|不要|不是|不把)", row["diagnostic"])[0]
        entries[code].update(reading=EXAMPLE_NOTES.get(code,""),definition=DEFINITIONS.get(code,row["definition"]),test=test,
                             form=form if form.strip("。") != test.strip("。") else "",refs=refs)
    return entries


def data_uri(path: Path) -> str:
    """Embed only the requested previews so the output opens with file:// and no server."""
    mime = "image/png" if path.suffix==".png" else "image/jpeg"
    return f"data:{mime};base64,"+base64.b64encode(path.read_bytes()).decode("ascii")


def build(output: Path, preview_dir: Path | None, local_book: Path | None = None) -> None:
    """Validate cross-references before replacing the generated HTML."""
    sources=json.loads((DATA/"ifg_sources.json").read_text("utf-8"))
    records=json.loads((ROOT/"halliday/data/systems.json").read_text("utf-8"))
    entries=build_entries(records,sources)
    maps=create_maps()
    def check(node: dict) -> None:
        """Catch broken network-to-code or cross-network links at build time."""
        if set(node["codes"])-entries.keys() or (node["go"] and node["go"] not in maps):
            raise ValueError(node["label"])
        for child in node["children"]:
            check(child)
    for key, info in maps.items():
        check(info["tree"])
        info["refs"]=MAP_SOURCES[key].split()
        if set(info["refs"])-sources.keys():
            raise ValueError(info["refs"])
    branches=branch_metadata(entries,FAMILIES,maps,sources)
    media={}
    if preview_dir:
        for key, src in sources.items():
            named=preview_dir/(key+".png")
            page=preview_dir/f"page-{src['page']}.jpg"
            path=named if named.exists() else page
            if path.is_file():
                if path.name not in media:
                    media[path.name]=data_uri(path)
                src["preview"]=path.name
    data=dict(maps=maps,codes=entries,branches=branches,families=FAMILIES,sources=sources,tables=TABLES,media=media,localBook=local_book.resolve(strict=True).as_uri() if local_book else "")
    payload=json.dumps(data,ensure_ascii=False,separators=(",",":")).replace("<",r"\u003c")
    html=(WEB/"network-reader.template.html").read_text("utf-8")
    html=html.replace("/*READER_CSS*/",(WEB/"network-reader.css").read_text("utf-8"))
    html=html.replace("/*READER_JS*/",(WEB/"network-reader.js").read_text("utf-8"))
    for marker, filename in (("/*ENGLISH_CATALOG*/", "english.js"), ("/*LOCALE_JS*/", "locale.js")):
        html = html.replace(marker, (WEB / filename).read_text("utf-8"))
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(html.replace("/*READER_DATA*/",payload),encoding="utf-8",newline="\n")
    print(f"{output}: {len(maps)} networks, {len(entries)} codes, {len(sources)} sources, {len(media)} images")


def build_reference(output: Path) -> None:
    """Embed the current display catalogue in the standalone example-tree snapshot."""
    source = (WEB / "reference.html").read_text("utf-8")
    start, end = "<!-- BEGIN DISPLAY LOCALE -->", "<!-- END DISPLAY LOCALE -->"
    before, middle = source.split(start, 1)
    _, after = middle.split(end, 1)
    scripts = [(WEB / name).read_text("utf-8") for name in ("english.js", "locale.js")]
    embedded = "".join("<script>" + script + "</script>" for script in scripts)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(before + start + embedded + end + after, encoding="utf-8", newline="\n")


def main() -> None:
    """CLI for distributable metadata-only editions and local copies with selected original pages."""
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=WEB/"framework.html")
    parser.add_argument("--preview-dir",type=Path,help="Optional local preview cache from index_ifg_sources.py")
    parser.add_argument("--local-book",type=Path,help="Private offline edition: link this machine's PDF directly")
    parser.add_argument("--reference-output", type=Path, help="Also rebuild the self-contained example-tree page")
    args=parser.parse_args()
    build(args.output,args.preview_dir,args.local_book)
    if args.reference_output:
        build_reference(args.reference_output)


if __name__=="__main__":
    main()
