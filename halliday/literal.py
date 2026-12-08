"""Literal evaluative constructions, comparison dimensions, and evidence for discourse relations."""
from __future__ import annotations

import re

# Semantic dimensions are deliberately coarse; unknown adjectives remain unspecified.
DIMENSIONS = {
    "appearance":"ugly beautiful pretty attractive unattractive handsome gorgeous elegant hideous plain stylish",
    "usability":"intuitive confusing usable easy difficult awkward cumbersome practical useful useless helpful unhelpful inconvenient convenient user-friendly",
    "reliability":"reliable unreliable dependable fragile sturdy durable flimsy robust broken defective faulty stable unstable safe unsafe dangerous dependable trustworthy",
    "cost":"affordable overpriced expensive inexpensive costly economical cheap pricey reasonable",
    "speed":"fast slow quick sluggish responsive unresponsive speedy laggy",
    "sound":"noisy quiet silent loud",
    "conduct":"kind cruel honest dishonest considerate rude thoughtful reckless despicable conscientious decent fair unfair",
    "comfort":"comfortable uncomfortable painful pleasant unpleasant",
}
DIMENSION = {w:d for d,words in DIMENSIONS.items() for w in words.split()}
# Contextual polarity is licensed by the surrounding construction. Event-based readings are identified separately.
POSITIVE = "sensible helpful safe sturdy robust solid responsive portable lightweight painless straightforward smooth speedy flawless superb handy clear crisp comfortable convenient quiet intuitive satisfactory efficient versatile sleek quick fast silent functional sturdy repairable usable clean bright"
NEGATIVE = "crude fragile unsafe unhelpful sluggish noisy laggy unresponsive bulky buggy broken faulty unstable misleading awkward cumbersome unsatisfactory steep overpriced slow flimsy unreliable frustrating blurry dim grainy cramped uncomfortable inconvenient confusing unusable painful"
PHRASES = {
    "waste of time":("negative","cost"), "waste of money":("negative","cost"),
    "worth the effort":("positive","value"), "worth the money":("positive","value"),
    "worth every penny":("positive","value"), "piece of junk":("negative","quality"),
    "leave much to be desired":("negative","quality"), "let me down":("negative","quality"),
    "easy to use":("positive","usability"), "hard to use":("negative","usability"),
    "difficult to use":("negative","usability"), "user friendly":("positive","usability"),
}
FAILURES = {"malfunction","overheat","crash","freeze","jam","fail"}
DEVICES = set("screen display keyboard key trackpad touchpad mouse drive disk computer laptop pc machine tablet device application app program software system battery hinge fan motor engine switch lid frame cable adapter charger connection speaker interface controller port pad".split())
DURATION = {"life","runtime","duration","charge"}
CONTRAST = re.compile(r"\b(?:but|yet|however|whereas|although|nevertheless)\b",re.I)
TEMPORAL = re.compile(r"\b(?:now|today|later|eventually|afterwards?|formerly|initially|previously|formerly|by (?:then|monday|tuesday|wednesday|thursday|friday|saturday|sunday)|used to|at first|no longer)\b",re.I)
REVISION = re.compile(r"\b(?:reconsider\w*|revis\w* (?:my|our|his|her|their) (?:view|opinion|verdict)|changed? (?:my|our|his|her|their) mind|was wrong|were wrong|proved|misjudged|on reflection|on second thought)\b",re.I)
STATE = re.compile(r"\b(?:became|become|turned into|grew|after (?:the |a |its |our |their )?(?:repair|update|redesign|upgrade|replacement|overhaul|renovation|refit|revision|cleaning|patch)\w*)\b",re.I)
BELIEF = re.compile(r"\b(?:thought|assumed|believed|expected|used to think|considered|regarded|found|once called)\b",re.I)


def constructions(tokens: list[dict], children: dict, text: str) -> dict:
    """Identify nonoverlapping multiword expressions plus narrowly licensed event readings."""
    matches={}
    forms=[t["text"].casefold() for t in tokens]
    lemmas=[t["lemma"].casefold() for t in tokens]
    for i,t in enumerate(tokens):
        for phrase,(polarity,dimension) in PHRASES.items():
            words=phrase.split()
            n=len(words)
            if (forms[i:i+n]==words or lemmas[i:i+n]==words) and not any(
                text[a["end"]:b["start"]].strip() for a,b in zip(tokens[i:i+n-1],tokens[i+1:i+n])):
                matches[t["start"]]=(tokens[i+n-1]["end"],polarity,dimension,"construction")
                break
        if t["pos"]!="VERB":
            continue
        deps=children[t["start"]]
        subj=next((x for x in deps if x["dep"]=="nsubj"),None)
        if subj and subj["lemma"].casefold() in DEVICES:
            if lemmas[i] in FAILURES:
                matches[t["start"]]=(t["end"],"negative","reliability","event_candidate")
            if lemmas[i]=="work" and any(x["dep"]=="neg" for x in deps):
                matches[t["start"]]=(t["end"],"positive","reliability","event_candidate")
            if lemmas[i] in {"work","run","perform"} and forms[i+1:i+2] in (["well"],["smoothly"],["perfectly"],["poorly"]):
                sign="negative" if forms[i+1]=="poorly" else "positive"
                matches[t["start"]]=(tokens[i+1]["end"],sign,"performance","construction")
    return matches


def discourse_relation(old: dict, new: dict, text: str) -> dict | None:
    """Classify a pair already aligned for entity, source and opposing asserted orientations."""
    left,right=old["span"],new["span"]
    between=text[left[1]:right[0]]
    # Bound prior context at a sentence boundary so a different speaker's earlier belief is not inherited.
    start=max(text.rfind(ch,0,left[0]) for ch in ".!?\n")+1
    before=text[start:left[0]]
    revised=REVISION.search(between)
    state=STATE.search(between)
    temporal=TEMPORAL.search(between)
    contrast=CONTRAST.search(between)
    different=old.get("dimension") and new.get("dimension") and old["dimension"]!=new["dimension"]
    origin=left[1]
    if revised:
        kind,marker="holder_revision",revised
    elif state and not different:
        kind,marker="state_change",state
    elif not different and temporal and BELIEF.search(before):
        kind,marker="holder_revision",temporal
    elif different and contrast and old["sentence"]==new["sentence"]:
        kind,marker="coexisting",contrast
    elif not different and temporal:
        kind,marker="temporal_contrast",temporal
    elif not different and BELIEF.search(before) and contrast:
        kind,marker="holder_revision",contrast
    else:
        return None
    return {"from":old["id"],"to":new["id"],"from_span":left,"to_span":right,
            "holder":new["holder"]["key"],"target":new["target"]["key"],
            "cue":marker.group(),"cue_span":[origin+marker.start(),origin+marker.end()],
            "direction":old["polarity"]+"_to_"+new["polarity"],"relation_type":kind,"status":"candidate"}


def link(mentions: list[dict], text: str, window: int) -> list[dict]:
    """Use document-local history and return both change edges and simultaneous contrasts."""
    latest,edges={},[]
    for m in mentions:
        if m["commitment"]!="asserted":
            continue
        for target in m.get("targets",[m["target"]]):
            if not target or not target.get("key"):
                continue
            key=(m.get("passage"),target["key"],m["holder"]["key"])
            prior=latest.get(key)
            if prior and m["sentence_index"]-prior["sentence_index"]<=window and prior["polarity"]!=m["polarity"]:
                edge=discourse_relation(prior,{**m,"target":target},text)
                if edge:
                    edges.append(edge)
            latest[key]=m
    return edges
