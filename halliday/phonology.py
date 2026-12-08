"""Word-level US English pronunciation candidates, distinct from observed running speech and intonation."""
from __future__ import annotations

import gzip
import re
from functools import lru_cache
from .common import DATA


@lru_cache(maxsize=1)
def pronunciations() -> dict[str,list[str]]:
    """Index the bundled CMUdict; variant numbers denote alternate readings, without probability ranking."""
    dictionary={}
    with gzip.open(DATA/"cmudict.dict.gz","rt",encoding="utf-8") as source:
        for line in source:
            parts=line.split("#",1)[0].strip().split()
            if len(parts)<2:
                continue
            word=re.sub(r"\(\d+\)$","",parts[0])
            dictionary.setdefault(word,[]).append(" ".join(parts[1:]))
    return dictionary


def analyze(doc: dict, cfg: dict) -> None:
    """Export pronunciation once per distinct form, linking tokens by case-folded spelling.

    Lexical stress and vowel counts describe dictionary pronunciations. An utterance's
    foot boundaries, tonic prominence, tone and rhythmic reduction require separate evidence.
    """
    if not cfg["pronunciations"] or (cfg["systems"] and "A" not in cfg["systems"]):
        return
    if cfg["statuses"] and "candidate" not in cfg["statuses"]:
        return
    lexicon=pronunciations()
    seen={}
    for unit in doc["units"]:
        for token in unit["tokens"]:
            form=token["text"].lower().replace("’","'")
            if form not in lexicon:
                continue
            if form not in seen:
                readings=[]
                for value in lexicon[form]:
                    stress=[int(s) for s in re.findall(r"[012]",value)]
                    readings.append({"arpabet":value,"lexical_stresses":stress,"syllable_count":len(stress)})
                seen[form]=readings
            token["pronunciation_key"]=form
    doc["lexical_phonology"]={"code":"A-023","status":"candidate","variety":"US English citation forms",
                              "resource":"CMUdict","entries":seen}

