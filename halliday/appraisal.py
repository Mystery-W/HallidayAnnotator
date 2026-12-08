"""Evidence-linked English appraisal candidates. This extension has its own schema, outside the IFG codebook."""
from __future__ import annotations

import json
from collections import defaultdict
from functools import lru_cache
from .common import DATA

# Conservative single-sense overrides, including familiar predicates and attitudinal nouns.
# Other adjectives retain the generic category "attitude" when the subtype is not supported.
SEEDS = {
    ("ADJ","positive","appreciation"): "good great amazing excellent lovely beautiful wonderful magnificent brilliant fascinating effective reliable durable useful efficient elegant impressive clear superb delicious delightful practical intuitive outstanding affordable worthwhile appealing enjoyable exceptional",
    ("ADJ","negative","appreciation"): "bad poor awful terrible ugly outrageous ridiculous appalling dreadful disappointing inadequate useless inefficient unreliable unpleasant clumsy flimsy defective inconvenient disappointing tedious confusing hideous mediocre impractical worthless inaccurate ineffective inferior cumbersome uncomfortable",
    ("ADJ","positive","judgement"): "kind honest brave diligent considerate thoughtful dependable generous capable fair loyal patient competent courageous trustworthy ethical compassionate sincere respectful wise skillful skilful responsible",
    ("ADJ","negative","judgement"): "despicable cruel dishonest cowardly reckless lazy selfish deceitful careless incompetent arrogant rude disloyal foolish irresponsible unethical unjust corrupt vicious contemptible thoughtless disrespectful",
    ("ADJ","positive","affect"): "happy delighted grateful pleased relieved satisfied proud glad contented excited fond hopeful cheerful",
    ("ADJ","negative","affect"): "unhappy frustrated worried anxious sad angry afraid terrified disgusted ashamed disappointed miserable nervous distressed resentful furious dismayed",
    ("VERB","positive","affect"): "like love adore enjoy appreciate admire cherish relish treasure",
    ("VERB","negative","affect"): "dislike hate detest despise resent loathe dread fear regret",
    ("NOUN","positive","judgement"): "hero saint genius",
    ("NOUN","negative","judgement"): "bastard coward liar fraud bully scoundrel villain hypocrite idiot",
    ("NOUN","positive","appreciation"): "masterpiece triumph delight",
    ("NOUN","negative","appreciation"): "disaster disappointment fiasco mess failure disgrace",
}
SUBJECT = {"nsubj","nsubjpass","csubj"}
OBJECT = {"dobj","obj","nsubjpass"}
REPORT = {"say","think","believe","find","feel","claim","call","describe","consider","regard","judge","report","argue","deem","expect","assume"}
CUES = {"but","yet","however","instead","now","later","eventually","actually","nevertheless","afterward","afterwards","today","finally","reconsider"}
NOMINAL = {"NOUN","PROPN","PRON"}
NEG = {"not","n't","never","no"}
DEGREE = {"very","really","so","such","rather","extremely","quite","slightly","hardly","barely","too","more","less","most","least","particularly","absolutely"}
PERSON = {"man","woman","person","guy","boy","girl","fellow","bastard","liar","coward","hero","idiot","bully"}
SINGULAR_PRONOUNS = {"it","this","that","he","she","him","her"}


@lru_cache(maxsize=1)
def lexicon() -> dict:
    """Index typed polarity priors once. Source and coarse attitude type accompany every match."""
    terms = json.loads((DATA/"appraisal_adjectives.json").read_text("utf8"))["terms"]
    mapping = {(w,"ADJ"):(p,"attitude","pattern") for w,p in terms.items()}
    for (pos,polarity,kind), words in SEEDS.items():
        mapping.update({(w,pos):(polarity,kind,"project") for w in words.split()})
    return mapping


def lookup(token: dict, custom: dict) -> tuple | None:
    """Lookup by lemma or actual spelling and POS. User entries override exactly that lexical category."""
    for word in dict.fromkeys([token["lemma"].casefold(), token["text"].casefold()]):
        item = custom.get(word)
        if item and item["pos"] == token["pos"]:
            return None if item["polarity"]=="exclude" else (item["polarity"],item.get("type","attitude"),"user")
        entry = lexicon().get((word,token["pos"]))
        if entry:
            return entry
    return None


def span(t: dict) -> list[int]:
    """Half-open absolute Unicode coordinates."""
    return [t["start"], t["end"]]


class Sentence:
    """Index the whole sentence so that a clausal complement can inherit a reporting source."""
    def __init__(self, units: list[dict], text: str) -> None:
        self.tokens = sorted((t for u in units for t in u["tokens"]),key=lambda t:t["start"])
        self.by = {t["start"]:t for t in self.tokens}
        self.owner = {t["start"]:u for u in units for t in u["tokens"]}
        self.children = defaultdict(list)
        for t in self.tokens:
            if t["head"] != t["start"]:
                self.children[t["head"]].append(t)
        self.text = text

    def chain(self,t: dict) -> list[dict]:
        """Follow governors with a cycle guard; retain evaluative head first."""
        result,seen = [],set()
        while t and t["start"] not in seen:
            result.append(t)
            seen.add(t["start"])
            t=self.by.get(t["head"])
        return result

    def child(self,t: dict,deps: set[str]) -> dict | None:
        """Return the first direct dependent that realizes one of the requested functions."""
        return next((x for x in self.children[t["start"]] if x["dep"] in deps),None)

    def entity(self,t: dict | None) -> dict | None:
        """Keep the head separately; the lexical target span includes adjacent noun compounds."""
        if not t:
            return None
        start=t["start"]
        for c in reversed(self.children[t["start"]]):
            if c["dep"] in {"compound","flat"} and c["end"]<=start and not self.text[c["end"]:start].strip():
                start=c["start"]
        label=self.text[start:t["end"]]
        qualifiers=[x["text"].casefold() for x in self.children[t["start"]]
                    if x["dep"] in {"poss","nummod"} or x["lemma"] in {"first","second","third","other","another"}]
        return {"span":[start,t["end"]],"head_span":span(t),"text":label,
                "key":" ".join([*qualifiers,label.casefold()]),"pos":t["pos"]}

    def target(self,t: dict,chain: list[dict],kind: str) -> dict | None:
        """Resolve an appraised object from modification, affect verb objects or predication."""
        head=chain[1] if len(chain)>1 else t
        if t["pos"]=="VERB":
            return self.child(t,OBJECT)
        if t["dep"]=="amod" and head["pos"] in NOMINAL:
            if head["lemma"].lower() not in PERSON or head["dep"] not in {"attr","pobj","oprd"}:
                return head
        if t["dep"] in {"ccomp","oprd","xcomp"} and head["lemma"].lower() in {"find","call","deem","consider"}:
            # Small-model analyses sometimes attach the nominal object to its predicative adjective.
            nominal=self.child(t,SUBJECT|{"compound"})
            if nominal:
                return nominal
        # An affective experiencer ('I am fond of X') and the thing appraised differ.
        if kind=="affect":
            for prep in self.children[t["start"]]:
                if prep["lemma"] in {"with","of","about","by","at"}:
                    obj=self.child(prep,{"pobj"})
                    if obj:
                        return obj
            if t["dep"] in {"acomp","attr","ROOT"}:
                return None
        for ancestor in chain:
            if ancestor["dep"]=="relcl":
                return self.by.get(ancestor["head"])
            if ancestor["lemma"].lower() in {"find","call","consider","deem","make","describe","regard"}:
                obj=self.child(ancestor,OBJECT)
                if obj:
                    return obj
            # object + adjectival complement may be analyzed as a small clause.
            subj=self.child(ancestor,SUBJECT)
            if subj:
                return subj
            if ancestor["dep"] in {"ccomp","advcl"}:
                break
        return None

    def scope(self,t: dict,chain: list[dict]) -> tuple[list, list, str]:
        """Attach negators to the expression through its local predicate or NP, stopping at clause/conj boundaries."""
        governors=[]
        for ancestor in chain:
            governors.append(ancestor)
            if t["dep"]=="amod" and ancestor["pos"] in NOMINAL and ancestor["dep"] not in {"attr","oprd"}:
                break
            if ancestor["pos"] in {"VERB","AUX"} or ancestor["dep"] in {"conj","ccomp","advcl","relcl","xcomp"}:
                break
        cues={}; modifiers={}
        for governor in governors:
            for c in self.children[governor["start"]]:
                w=c["text"].lower().replace("’","'")
                if w=="longer" and c["start"]<t["start"]:
                    no=next((x for x in self.children[c["start"]] if x["text"].casefold()=="no"),None)
                    if no:
                        cues[no["start"]]=span(no)
                if w in NEG and c["start"]<t["end"] and c["dep"] in {"neg","advmod","det","preconj"}:
                    rest=self.text[c["end"]:c["end"]+32].lstrip().lower()
                    if w in {"not","n't"} and rest.split()[:1] in (["only"],["just"],["merely"]):
                        continue
                    cues[c["start"]]=span(c)
                if w in DEGREE and c["start"]<=t["start"] and c["dep"] in {"advmod","amod","predet"}:
                    modifiers[c["start"]]=c
        commitment="asserted"
        if any(x["text"]=="?" for x in self.tokens):
            commitment="question"
        for a in chain:
            children=self.children[a["start"]]
            if any(x["lemma"].lower() in {"if","unless","might","could","may","would","maybe","perhaps"} for x in children):
                commitment="conditional_or_modal"
            if any(x["dep"]=="advcl" and any(y["lemma"] in {"if","unless"} for y in self.children[x["start"]]) for x in children):
                commitment="conditional_or_modal"
            if a not in governors and a["lemma"].lower() in REPORT and any(x["dep"]=="neg" for x in children):
                commitment="negated_attribution"
        return list(cues.values()),list(modifiers.values()),commitment

    def holder(self,t: dict,chain: list[dict],speaker: str | None,kind: str) -> dict:
        """Attribute a proposition to its nearest reporting predicate or the current voice."""
        base={"key":speaker.casefold() if speaker else "@narrator","text":speaker or "narrator","span":None}
        for a in chain:
            experiencer = kind=="affect" and (a is t and a["pos"]=="VERB" or
                           t["dep"]=="acomp" and t["head"]==a["start"])
            if a["lemma"].lower() in REPORT or experiencer:
                subj=self.child(a,SUBJECT)
                if not subj and a["dep"]=="xcomp":
                    parent=self.by.get(a["head"])
                    subj=self.child(parent,SUBJECT) if parent else None
                if subj:
                    obj=self.entity(subj)
                    if subj["lemma"].lower() in {"i","we"}:
                        obj["key"]=base["key"] if subj["lemma"].lower()=="i" else "we@"+base["key"]
                    return obj
        return base


def analyze(doc: dict,config: dict) -> dict:
    """Create explicit opinion mentions and licensed directional changes within a bounded discourse window."""
    mentions,changes=[],[]
    units={u["id"]:u for u in doc["units"]}
    # Keep history bounded by sentence distance; prohibit accidental cross-paragraph pronoun carryover.
    history=[]
    last_subjects=set()
    last_passage=None
    for si,s in enumerate(doc["sentences"]):
        sent=Sentence([units[c] for c in s["clause_ids"]],doc["text"])
        if s["passage_id"]!=last_passage:
            last_subjects=set()
        last_passage=s["passage_id"]
        history=[m for m in history if si-m["sentence_index"]<=config["appraisal_window"]]
        recent_subjects=set()
        sentence_mentions=[]
        for t in sent.tokens:
            if t["dep"] in SUBJECT and t["pos"] in {"NOUN","PROPN"}:
                recent_subjects.add(sent.entity(t)["key"])
            entry=lookup(t,config["appraisal_lexicon"])
            if not entry:
                continue
            polarity,kind,origin=entry
            chain=sent.chain(t)
            if t["pos"]=="VERB" and not sent.child(t,OBJECT):
                continue
            target=sent.entity(sent.target(t,chain,kind))
            speaker=sent.owner[t["start"]].get("speaker")
            holder=sent.holder(t,chain,speaker,kind)
            if target:
                key=target["key"]
                if key in {"you","i","we"}:
                    target["key"]=key+"@"+(speaker or "narrator").casefold()
                elif key in SINGULAR_PRONOUNS:
                    possible={m["target"]["key"]:m for m in history+sentence_mentions if m["target"] and
                              m["passage"]==s["passage_id"] and si-m["sentence_index"]<=1 and m["target"]["pos"] in {"NOUN","PROPN"}}
                    if len(possible)==1 and (not last_subjects or not (last_subjects-set(possible)-{holder["key"]})):
                        resolved=next(iter(possible.values()))
                        target.update(key=resolved["target"]["key"],antecedent_span=resolved["target"]["span"])
                    else:
                        target["key"]=None
            neg,mods,commit=sent.scope(t,chain)
            effective=polarity if not len(neg)%2 else {"positive":"negative","negative":"positive"}[polarity]
            if len(neg)>1:
                commit="multiple_negation"
            cue=next((x for x in reversed(sent.tokens) if x["start"]<t["start"] and
                      x["lemma"].lower() in CUES and (not sentence_mentions or x["start"]>=sentence_mentions[-1]["span"][1])),None)
            m={"id":f"op{len(mentions)+1}","clause":sent.owner[t["start"]]["id"],"sentence":s["id"],
               "sentence_index":si,"passage":s["passage_id"],"span":span(t),"expression":t["text"],
               "type":kind,"base_polarity":polarity,"polarity":effective,"negators":neg,
               "reading":("denied_"+polarity if neg else "lexically_expressed"),
               "scope_span":[min([t["start"]]+[r[0] for r in neg]),t["end"]],
               "degree":[{"text":x["text"],"span":span(x)} for x in mods],"target":target,"holder":holder,
               "commitment":commit,"lexicon":origin,"status":"candidate"}
            if cue and target and target["key"] and commit=="asserted":
                prior=next((old for old in reversed(history+sentence_mentions) if old["target"] and
                            old["target"]["key"]==target["key"] and old["holder"]["key"]==holder["key"] and
                            old["commitment"]=="asserted"),None)
                if prior and prior["polarity"]!=effective:
                    changes.append({"from":prior["id"],"to":m["id"],"from_span":prior["span"],"to_span":m["span"],
                                    "target":target["key"],"holder":holder["key"],"cue_span":span(cue),"cue":cue["text"],
                                    "direction":prior["polarity"]+"_to_"+effective,"status":"candidate"})
            mentions.append(m)
            sentence_mentions.append(m)
        history.extend(sentence_mentions)
        last_subjects=recent_subjects
    return {"version":"1.0","mentions":mentions,"changes":changes}

