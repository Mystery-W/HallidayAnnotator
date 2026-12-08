"""Locate explicit cohesive signals in whole sentences and retain their clause endpoints."""
from __future__ import annotations

import re
from collections import defaultdict

from .discourse_structure import Record, relation, words
from .message_inventory import AMBIGUOUS, PAIRS, expanded


def _index() -> dict:
    """Index token sequences by first form for linear scanning with bounded alternatives."""
    inventory = defaultdict(list)
    for code, forms in expanded().items():
        for form in forms.split("|"):
            # spaCy separates contracted auxiliaries; permit the actual contiguous spelling.
            parts = form.replace("what's","what 's").split()
            inventory[parts[0]].append((parts,form,code))
    for options in inventory.values():
        options.sort(key=lambda entry:-len(entry[0]))
    return inventory


INDEX = _index()
# Integrated adverbials with comparatively restricted discourse uses. Terms such
# as still, then, now and however require stronger positional evidence below.
INTEGRATED = set("therefore thus nevertheless nonetheless consequently moreover furthermore thereby accordingly".split())
GUARDED = {"that is","i mean","briefly","here","there","now","still","though","at least","soon",
           "at once","at this point","later","elsewhere","previously","finally","actually","eventually",
           "ultimately","overall","first","next","then","for one thing","that said"}
PUNCT = re.compile(r"^\s*[,;:—–]")
TERMINAL = re.compile(r"""^\s*[\s.!?'"”’)]*$""")


def _forms(tokens: list[dict], start: int, parts: list[str], text: str) -> bool:
    """Match consecutive surface forms; forbid accidental matches through punctuation."""
    block = tokens[start:start+len(parts)]
    return (len(block)==len(parts) and all(t["text"].casefold()==p for t,p in zip(block,parts))
            and all(not text[a["end"]:b["start"]].strip() for a,b in zip(block,block[1:])))


def _licensed(form: str, block: list, i: int, end: int, raw: str, bounds: tuple) -> bool:
    """Use syntactic and punctuation evidence to distinguish a connective from a homograph."""
    first,last = block[i],block[end-1]
    next_token = block[end] if end<len(block) else {}
    left = raw[block[i-1]["end"] if i else bounds[0]:first["start"]].strip()
    after = raw[last["end"]:bounds[1]]
    detached = bool(PUNCT.match(after))
    final = bool(TERMINAL.match(after))
    if i and not (left and left[-1] in ",;:—–") and form not in INTEGRATED:
        return False
    if form=="however" and next_token.get("pos") in {"ADJ","ADV"} and not detached:
        return False
    if form=="so" and (next_token.get("tag")=="MD" or next_token.get("lemma") in {"be","do","have"}
                       or next_token.get("pos") in {"ADJ","ADV"}):
        return False
    if form=="for" and (first["pos"]=="ADP" or first["dep"]=="prep"):
        return False
    if form in GUARDED and not (detached or final):
        return False
    if form=="at least" and next_token.get("pos")=="NUM":
        return False
    if form in {"and","or","but","yet","nor","neither"} and i:
        return False
    if i and form not in INTEGRATED and not (detached or final or ";" in left):
        return False
    return len(block)>end-i


def _classify(code: str, form: str, tokens: list, i: int, end: int, previous: dict) -> str:
    """Resolve narrow readings with overt lexical or constructional evidence."""
    if form=="thus":
        if tokens[i]["dep"] in {"advmod","npadvmod"} and end<len(tokens) and tokens[end]["tag"]=="VBG":
            return "N-032"
        if any(t["lemma"].lower() in {"example","illustrate","instance"} for t in words(previous)):
            return "N-005"
    if form=="then" and any(t["lemma"].lower() in {"if","suppose","assume"} for t in words(previous)):
        return "N-037"
    return code


def contextual_messages(doc: Record, groups, window: int) -> None:
    """Emit source-to-target links in textual order, including punctuation-separated messages.

    For paired indicators, look for an unused earlier opener within the configured
    window. Otherwise prefer the immediately preceding unit. IDs retain the
    existing clause contract and narrower lexical endpoint spans are explicit.
    """
    prior = []
    used_openers = set()
    raw = doc["text"]
    for group in groups:
        owners = {t["start"]:u for u in group for t in words(u)}
        tokens = sorted((t for u in group for t in words(u)),key=lambda t:t["start"])
        if not tokens:
            continue
        # A semicolon can separate messages within one parser sentence.
        breaks = [0]+[i for i in range(1,len(tokens)) if ";" in raw[tokens[i-1]["end"]:tokens[i]["start"]]]+[len(tokens)]
        for lo,hi in zip(breaks,breaks[1:]):
            block = tokens[lo:hi]
            start,stop = block[0]["start"],block[-1]["end"]
            bounds = (start,stop)
            first_owner,last_owner = owners[start],owners[block[-1]["start"]]
            source_area = [max(start,last_owner["start"]),min(stop,last_owner["end"])]
            initial = []
            for opener,_ in PAIRS.values():
                if _forms(block,0,opener.split(),raw):
                    initial.append((opener,[start,block[len(opener.split())-1]["end"]]))
            i = 0
            while prior and i<len(block):
                matched = False
                for parts,form,code in INDEX.get(block[i]["text"].casefold(),[]):
                    if not _forms(block,i,parts,raw):
                        continue
                    end = i+len(parts)
                    if not _licensed(form,block,i,end,raw,bounds):
                        # Shorter prefixes such as 'so' must not rescue a rejected longer construction.
                        break
                    cue = [block[i]["start"],block[end-1]["end"]]
                    previous,old_area,_ = prior[-1]
                    signals = [cue]
                    if form in PAIRS:
                        opener,pair_code = PAIRS[form]
                        for unit,area,starts in reversed(prior):
                            arm = next((s for f,s in starts if f==opener and s[0] not in used_openers),None)
                            if arm:
                                used_openers.add(arm[0])
                                previous,old_area,signals,code = unit,area,[arm,cue],pair_code
                                break
                    owner = owners[cue[0]]
                    target_area = [max(start,owner["start"]),min(stop,owner["end"])]
                    # A detached parenthetic can be parsed as a separate unit with no proposition.
                    if not any(t["pos"] in {"VERB","AUX"} and not cue[0]<=t["start"]<cue[1]
                               for t in block if target_area[0]<=t["start"]<target_area[1]):
                        owner = next((owners[t["start"]] for t in block if t["pos"] in {"VERB","AUX"}
                                      and not cue[0]<=t["start"]<cue[1]),first_owner)
                        target_area = [start,stop]
                    code = _classify(code,form,block,i,end,previous)
                    orient = "undetermined"
                    if code in {"N-004","N-005","N-006","N-007","N-009","N-010","N-011","N-040","N-041"} or form in {"moreover","furthermore"}:
                        orient = "N-003"
                    elif code in {"N-019","N-021","N-022","N-023","N-024","N-026","N-027","N-028"}:
                        orient = "N-003" if any(t["lemma"].lower() in {"consider","argue","recall","discuss","examine"} for t in block) else "N-002"
                    relation(doc,code,previous,owner,"Explicit message connective: "+form,"message_conjunction",
                             source_span=old_area,target_span=target_area,marker_span=cue,marker_spans=signals,
                             orientation_candidate=orient,cohesion_code="N-001",source_role="prior message",
                             target_role="continuing message",alternative_codes=[k for k in AMBIGUOUS.get(form,()) if k!=code])
                    i,matched = end,True
                    break
                if not matched:
                    i+=1
            # Keep the opening proposition for a paired retrospect even across an intervening message.
            prior.append((last_owner,source_area,initial))
            if len(prior)>window:
                prior.pop(0)
