"""Audit IFG4 Theme boundaries in development tables or a separate later inspection.

Supply the local fourth-edition PDF or its UTF-8 pdftotext -layout extraction.
No copyrighted example text is distributed. The result uses row identifiers,
character offsets and predicted clause counts. No tuning or training occurs.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from halliday import annotate


def layout(path: Path) -> str:
    """Extract only the relevant chapter pages in memory. Accept a local layout text as well."""
    if path.suffix.lower() == ".pdf":
        proc = subprocess.run(["pdftotext","-f","112","-l","126","-layout","-enc","UTF-8",
                               str(path.resolve()),"-"],capture_output=True,check=True)
        return proc.stdout.decode("utf8")
    return path.read_text(encoding="utf-8-sig")


def figure_rows(source: str, ident: str, heading: str, cols: int, n: int) -> list[tuple[str,int,str,str]]:
    """Read one figure ending with a labelled Theme/Rheme header and caption."""
    figure_end = re.search(r"Fig\. "+ident.split()[1]+r"\s+Theme in",source)
    if not figure_end:
        raise ValueError(f"Cannot locate {ident}.")
    lines = source[:figure_end.start()].rstrip().splitlines()
    if heading not in lines[-1]:
        raise ValueError(f"Unexpected column headings in {ident}.")
    data = []
    for i,line in enumerate(lines[-n-1:-1],1):
        words = re.split(r"\s{2,}",line.strip())
        if len(words) not in {cols,cols-1}:
            raise ValueError(f"Unexpected column layout in {ident} row {i}.")
        theme = " ".join(words[:cols-1])
        sentence = " ".join(words)
        if len(words) == cols and words[-1].startswith(("’s ","'s ")):
            sentence = theme + words[-1]
        data.append((ident,i,theme,sentence))
    return data


def examples(source: str, sample: str = "development") -> list[tuple[str,int,str,str]]:
    """Extract all consecutive rows mechanically, preserving case and lexical punctuation.

    Table 3-1 explicitly marks the boundary with #. Figures 3-8/3-10 have
    separate fixed-width Theme and Rheme columns; 3-8 splits Theme in two.
    """
    if sample == "additional":
        return (figure_rows(source,"Fig 3-6","Theme",2,2) +
                figure_rows(source,"Fig 3-7","Theme",2,5))
    data = []
    table = re.search(r"Table 3-1 Examples of Theme in declarative clause\..*?Function\d*\s+Class\s+Clause example\r?\n([\s\S]+?)\r?\n\s*\r?\n",
                      source, re.S)
    if not table:
        raise ValueError("Cannot locate Table 3-1; use the supplied PDF with pdftotext -layout.")
    table_lines = table[1].splitlines()
    column = table_lines[0].index("I #")
    pairs = []
    for line in table_lines:
        body = line[column:].strip()
        if "#" in body:
            left,right = body.split("#",1)
            pairs.append([left.strip(),right.strip()])
        elif body and pairs:
            pairs[-1][1] += " "+body
    for i,(a,b) in enumerate(pairs,1):
        sentence = re.sub(r"\s+", " ", (a+" "+b).replace("[[","").replace("]]","")).strip()
        data.append(("Table 3-1",i,a,sentence))
    for ident,heading,cols,n in (("Fig 3-8","Theme (1)",3,6),("Fig 3-10","Theme                   Rheme",2,12)):
        data.extend(figure_rows(source,ident,heading,cols,n))
    if len(data) != 32:
        raise ValueError(f"Expected 32 examples but found {len(data)}; inspect extraction first.")
    return data


def evaluate(data: list[tuple[str,int,str,str]]) -> dict:
    """Require exactly one matrix clause and exactly one equal Theme span.

    Embedded clause annotations cannot earn a hit on a matrix gold Theme.
    A discontinuous proposal must match token membership as well as endpoints.
    """
    results = []
    totals: dict[str,Counter] = defaultdict(Counter)
    for section,index,theme,text in data:
        d = annotate(text)
        roots = [u for u in d["units"] if not u["parent_clause_id"]]
        spans = [a.get("segments", [[a["start"],a["end"]]]) for u in roots for a in u["annotations"] if a["code"] == "C-001"]
        expected = [[0,len(theme)]]
        match = len(roots) == 1 and spans == [expected]
        totals[section]["total"] += 1
        totals[section]["exact"] += int(match)
        results.append(dict(source=section,row=index,expected=expected,predicted=spans,roots=len(roots),match=match))
    return {"parser":d["parser"],"software":d["software_version"],"groups":dict(totals),"rows":results}


def main() -> None:
    """Emit a JSON report on stdout for inspection or explicit local redirection."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("--sample",choices=["development","additional"],default="development")
    args = parser.parse_args()
    print(json.dumps(evaluate(examples(layout(args.source),args.sample)),indent=2,ensure_ascii=False))


if __name__ == "__main__":
    main()
