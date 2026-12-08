"""Derive bounded collocation and nominalization candidates from licensed WordNet 3.0.

Collocation observations count distinct synsets with a quoted usage example,
using lowercase surface forms within five alphabetic words of each other. A
pair must occur in four distinct entries and have PMI >= 4. A nominal
derivation needs an actual lexical pointer to a verb/adjective plus a suitable
noun lexicographer class. Neither resource assigns a discourse interpretation.
"""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
import gzip
import json
from math import log2
from pathlib import Path
import re
from zipfile import ZipFile

STOP=set("""a an the of in at to and or but not be is was were been being are am had has have
do did does may must would could should can will that who which what how as this these those he
she it they them his her its my their our we us i me him you your theirs itself himself herself
from with for by upon on into onto out up down over so all than some no too then else any such
there here very just only most more much many because every even about got get getting gets
like another made make might always sometimes still said says one two three during again""".split())
WORD=re.compile("[a-z]+")


def build(archive: Path, destination: Path) -> None:
    """Compute corpus association and lexical derivation data without including source passages."""
    if destination.exists(): raise FileExistsError(destination)
    singles=Counter()
    pairs=Counter()
    entries=0
    members={}
    deriv=defaultdict(set)
    targets=[]
    with ZipFile(archive) as z:
        for pos,name in (("n","noun"),("v","verb"),("a","adj"),("r","adv")):
            for raw in z.open("wordnet/data."+name):
                if raw.startswith(b" "): continue
                data,gloss=raw.decode("utf-8").split("|",1)
                row=data.split()
                offset,lexfile,count=row[0],int(row[1]),int(row[3],16)
                names=[w.split("(")[0].lower() for w in row[4:4+2*count:2]]
                members[pos+offset]=names
                cursor=4+2*count
                if pos=="n" and lexfile in {4,6,11,19,26}:
                    for i in range(int(row[cursor])):
                        symbol,offset2,p,pair=row[cursor+1+i*4:cursor+5+i*4]
                        if symbol!="+" or p not in {"v","a","s"}: continue
                        a,b=int(pair[:2],16),int(pair[2:],16)
                        if a and b and "_" not in names[a-1]:
                            k="a" if p=="s" else p
                            targets.append((names[a-1],k,k+offset2,b-1))
                examples=re.findall(r'"([^"]+)"',gloss.lower())
                if not examples: continue
                vocab,associated=set(),set()
                for example in examples:
                    tokens=WORD.findall(example)
                    for i,a in enumerate(tokens):
                        if len(a)<3 or a in STOP: continue
                        vocab.add(a)
                        for b in tokens[i+1:i+6]:
                            if len(b)>2 and b not in STOP and a!=b:
                                associated.add(tuple(sorted((a,b))))
                entries+=1
                singles.update(vocab)
                pairs.update(associated)
    table=[]
    for (a,b),count in sorted(pairs.items()):
        if count<4: continue
        pmi=log2(count*entries/(singles[a]*singles[b]))
        if pmi>=4: table.append([a,b,count,round(pmi,3)])
    for noun,p,target,index in targets:
        word=members[target][index]
        if "_" not in word:
            deriv[noun].add((p,word))
    result={"example_entries":entries,"pairs":table,"derivations":{k:sorted(v) for k,v in sorted(deriv.items())}}
    destination.write_bytes(gzip.compress(json.dumps(result,separators=(",",":"),sort_keys=True).encode(),mtime=0))


def main() -> None:
    """Rebuild the supplementary resource alongside the independently generated lexical index."""
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive",type=Path)
    cli.add_argument("destination",type=Path)
    args=cli.parse_args()
    build(args.archive,args.destination)


if __name__=="__main__":
    main()
