"""Find English terms of address independently of thematic status (IFG4 §§3.4, 4.3.4, 4.6).

Punctuation delimits candidates. Lexical, entity and syntactic evidence decide whether the
detached group can designate a hearer. Nothing here assigns Theme or acoustic prominence.
"""
from __future__ import annotations

import re
from ._ifg_groups import Clause, Token, form


# Common address nouns can be ordinary Subjects and Complements too. The list
# only licenses a nominal reading; detachment and argument checks still apply.
_ADDRESS = frozenset("""
sir madam ma'am ma’am miss mister master mr mrs ms mx dr prof doctor professor teacher
nurse officer constable detective inspector captain chief commander lieutenant sergeant colonel
general coach judge counselor counsellor reverend father mother mum mom mummy mommy dad daddy
papa mama grandma grandpa granny uncle aunt auntie son daughter brother sister baby darling
dear dearest sweetheart honey love friend friends pal mate mates buddy kid kids child children
boy boys girl girls man men woman ladies gentlemen folks guys team class everyone everybody
colleagues students passengers crew people comrade comrades boss waiter driver
""".split())
_MODIFIERS = {"my","dear","dearest","little","old","young","good","beloved","fellow"}
_CUES = {"hey","oh","well","hello","hi","thanks","yes","no","okay","ok","right","now"}
_NONPERSON = {"GPE","LOC","FAC","ORG","DATE","TIME","EVENT","PRODUCT","LANGUAGE","NORP","WORK_OF_ART"}
_ARGUMENTS = {"dobj","obj","pobj","iobj","dative","attr","oprd","poss","compound","nmod"}
_BOUNDARY = re.compile(r"[,;:!?—–\n]")


def _address_kind(tokens: list[Token], speakers: set[str]) -> str:
    """Require a complete plausible address form; reject determiners, PPs and place entities."""
    words = [form(t).rstrip(".") for t in tokens]
    phrase = " ".join(words)
    if phrase == "you there":
        return "direct call"
    if any(t.get("ent_type") in _NONPERSON for t in tokens) and phrase not in speakers:
        return ""
    if phrase in speakers or all(t.get("ent_type") == "PERSON" for t in tokens):
        return "personal name"
    if len(tokens) == 1 and tokens[0]["dep"] == "vocative":
        return "dependency vocative"
    i = 0
    while i < len(tokens)-1 and words[i] in _MODIFIERS:
        i += 1
    core = tokens[i:]
    if words[i] in _ADDRESS and all(t["pos"] == "PROPN" for t in core[1:]):
        return "address noun or title"
    if all(t["pos"] == "PROPN" for t in core):
        return "proper name"
    return ""


def _licensed(c: Clause, start: int, end: int, kind: str, previous: dict | None) -> str:
    """Distinguish detached addressees from arguments, appositives and left-dislocated topics."""
    words = c.words
    group = words[start:end]
    before = words[start-1] if start else None
    after = words[end] if end < len(words) else None
    left_gap = c.source[before["end"]:group[0]["start"]] if before else ""
    right_gap = c.source[group[-1]["end"]:after["start"]] if after else ""
    # Never bridge material assigned to a different predicate by the parser.
    if any(ch.isalnum() for ch in left_gap + right_gap):
        return ""
    left = before is None or bool(_BOUNDARY.search(left_gap))
    right = after is None or bool(_BOUNDARY.search(right_gap))
    cue = before is not None and form(before) in _CUES
    head = next((t for t in reversed(group) if t["dep"] != "compound"), group[-1])
    if not before and not after:
        tail = c.source[group[-1]["end"]:c.unit["end"]]
        if previous and previous.get("speaker") != c.unit.get("speaker"):
            prior = c.source[previous["start"]:previous["end"]].lower().strip()
            if prior.endswith("?") and re.search(r"\b(who|whose|which|where)\b", prior):
                return ""  # A bare name can answer an identification question.
        return "independent call" if re.search(r"[!?]",tail) or kind=="dependency vocative" else ""
    if c.subject in group:
        # A pause or introductory particle plus a bare directive can make a
        # parser's putative singular Subject a vocative. Preserve declaratives.
        directive = after is not None and after is c.event and after["tag"] in {"VB","VBP"} and (
            _BOUNDARY.search(right_gap) or cue) and head["tag"] not in {"NNS","NNPS"}
        coordinated = any(t["dep"] == "conj" for t in c.children[c.subject["start"]])
        if directive and not coordinated:
            return "address before bare directive after pause or conversational cue"
        return ""
    if before is None and after and form(after) in {"he","she","it","they"}:
        return ""  # A resumptive third-person Subject supports topical dislocation.
    if head["dep"] == "appos" and before and (
            before["pos"] in {"NOUN","PROPN"} or form(before) in {"him","her","them"}):
        return ""
    if head["dep"] == "conj" and before and before["pos"] in {"PROPN","NOUN"}:
        return ""
    if kind == "proper name" and left and not cue:
        # Capitalization alone also describes locations and topicalized entities.
        directed = any(form(t) == "you" for t in words) or (
            c.event and c.event["tag"] in {"VB","VBP"} and c.subject is None)
        if not directed and head["dep"] != "vocative":
            return ""
    if left and right:
        if head["dep"] in _ARGUMENTS and before and before["pos"] in {"ADP","DET"}:
            return ""
        return "detached " + kind
    if right and cue:
        return "address after conversational cue"
    if left and after and (form(after) == "you" or cue and after is c.event and after["tag"] in {"VB","VBP"}):
        return "address before independent subject or directive"
    if head["dep"] == "vocative":
        return "explicit vocative dependency"
    if not after and before and kind == "address noun or title" and head["dep"] not in _ARGUMENTS:
        if c.event and any(form(t)=="you" for t in words[:start]):
            return "final address in second-person clause"
    return ""


def detect(c: Clause, speakers: set[str], previous: dict | None) -> list[list[Token]]:
    """Mark D-021 once per span; return ordered groups for separate clause and Theme analysis."""
    words = c.words
    groups = []
    start = 0
    while start < len(words):
        t = words[start]
        if (t["pos"] not in {"PROPN","NOUN","ADJ","PRON","DET"} and
                form(t).rstrip(".") not in _ADDRESS and t["dep"] != "vocative"):
            start += 1
            continue
        # Extend only through adjacent nominal words. A punctuation break
        # separates address groups; a fixed window bounds work on long turns.
        stop = start+1
        while stop < min(len(words),start+8):
            gap = c.source[words[stop-1]["end"]:words[stop]["start"]]
            if gap.strip() or words[stop]["pos"] not in {"PROPN","NOUN","ADJ","ADV","PRON","DET"}:
                break
            stop += 1
        for end in range(stop,start,-1):
            group = words[start:end]
            kind = _address_kind(group,speakers)
            evidence = _licensed(c,start,end,kind,previous) if kind else ""
            if not evidence:
                continue
            c.note("D-021",group,"Addressee candidate: "+evidence,"candidate")
            groups.append(group)
            c.address_starts.update(t["start"] for t in group)
            if c.subject in group:
                c.subject = None
                if c.finite is c.event and c.event and c.event["tag"] in {"VB","VBP"}:
                    c.finite = None
                for a in c.unit["annotations"]:
                    if a["code"].startswith("G-") and any(a["start"] <= t["start"] < a["end"] for t in group):
                        a.update(status="candidate",evidence=a["evidence"]+"; possible addressee")
            start=end
            break
        else:
            start += 1
    return groups
