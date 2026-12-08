"""Selected original-book distinctions beyond the workbook's terminal labels (IFG4 §§2.1, 4.2, 6.2)."""
from __future__ import annotations
from collections import Counter, defaultdict
import re

TAG=re.compile(r"""(?:,|—)\s*((?:am|are|is|was|were|have|has|had|can|could|do|does|did|will|would|should|may|might|must|shall)(?:n['’]t)?\s+(?:I|you|he|she|it|we|they|there)(?:\s+not)?)\s*\?""",re.I)


def extend(doc: dict) -> None:
    """Keep source-traceable book features distinct from stable codes in the supplied project codebook."""
    features=[]
    for s in doc["sentences"]:
        for m in TAG.finditer(doc["text"][s["start"]:s["end"]]):
            features.append({"feature":"mood_tag","span":[s["start"]+m.start(1),s["start"]+m.end(1)],
                             "sentence_id":s["id"],"status":"candidate","reference":"IFG4 §4.2, pp. 139–150",
                             "evidence":"Clause-final operator and pronominal Subject in a tag construction."})
    for u in doc["units"]:
        for token in u["tokens"]:
            lex=token["lemma"].casefold()
            if lex not in {"each","every","both","together","individually","separately"}:
                continue
            value="distributive" if lex in {"each","every","individually","separately"} else "collective_candidate"
            features.append({"feature":"plurality_construal","value":value,"span":[token["start"],token["end"]],
                             "unit_id":u["id"],"status":"candidate","reference":"IFG4 §2.1, Fig. 2-4, pp. 62–63",
                             "evidence":"Overt quantifier or adverb; agreement and contextual scope require inspection."})
    doc["book_features"]=features
    # Count selections separately by family/status. Linked constituents, clause choices and edges use different units.
    local=defaultdict(Counter)
    for u in doc["units"]:
        for a in u["annotations"]:
            local[a["code"].split("-")[0]][a["status"]]+=1
    doc["system_profile"]={family:dict(counts) for family,counts in sorted(local.items())}
