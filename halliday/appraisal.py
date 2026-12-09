"""Evidence-linked English appraisal candidates. This extension has its own schema, outside the IFG codebook."""
from __future__ import annotations

import json
from collections import defaultdict
from functools import lru_cache
from .common import DATA
from . import literal, appraisal_systems
from .appraisal_vocabulary import NOUN_READINGS, PREDICATIVE_NOUNS, STANCE_VERBS

# Conservative single-sense overrides, including familiar predicates and attitudinal nouns.
# Other adjectives retain the generic category "attitude" when the subtype is not supported.
SEEDS = {
    ("ADJ","positive","attitude"): "clever",
    ("ADV","negative","appreciation"): "disappointingly",
    ("VERB","positive","attitude"): "praise commend",
    ("VERB","negative","attitude"): "condemn denounce",
    ("ADJ","positive","appreciation"): "good great amazing excellent lovely beautiful wonderful magnificent brilliant fascinating effective reliable durable useful efficient elegant impressive clear superb delicious delightful practical intuitive outstanding affordable worthwhile appealing enjoyable exceptional harmonious lucid captivating innovative",
    ("ADJ","negative","appreciation"): "bad poor awful terrible ugly outrageous ridiculous appalling dreadful disappointing inadequate useless inefficient unreliable unpleasant clumsy flimsy defective inconvenient disappointing tedious confusing hideous mediocre impractical worthless inaccurate ineffective inferior cumbersome uncomfortable",
    ("ADJ","positive","judgement"): "kind honest brave diligent considerate thoughtful dependable generous capable fair loyal patient competent courageous trustworthy ethical compassionate sincere respectful wise skillful skilful responsible",
    ("ADJ","negative","judgement"): "despicable cruel dishonest cowardly reckless lazy selfish deceitful careless incompetent arrogant rude disloyal foolish irresponsible unethical unjust corrupt vicious contemptible thoughtless disrespectful",
    ("ADJ","positive","affect"): "happy delighted grateful pleased relieved satisfied proud glad contented excited fond hopeful cheerful eager",
    ("ADJ","negative","affect"): "unhappy frustrated worried anxious sad angry afraid terrified disgusted ashamed disappointed miserable nervous distressed resentful furious dismayed reluctant",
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
    for lemma, (kind, _, polarity) in NOUN_READINGS.items():
        mapping[lemma, "NOUN"] = (polarity, kind, "project")
    for polarity, words in (("positive",literal.POSITIVE),("negative",literal.NEGATIVE)):
        for word in words.split():
            mapping.setdefault((word,"ADJ"),(polarity,"appreciation","literal"))
    return mapping


def lookup(token: dict, custom: dict) -> tuple | None:
    """Lookup by lemma or actual spelling and POS. User entries override exactly that lexical category."""
    for word in dict.fromkeys([token["lemma"].casefold(), token["text"].casefold()]):
        item = custom.get(word)
        if item and item["pos"] == token["pos"]:
            return None if item["polarity"]=="exclude" else (item["polarity"],item.get("type","attitude"),"user")
        if word in {"many","few","numerous","countless"} and token["dep"] in {"det","amod","nummod"}:
            return None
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

    def target(self,t: dict,chain: list[dict],kind: str, construction: bool=False) -> dict | None:
        """Resolve an appraised object from modification, affect verb objects or predication."""
        head=chain[1] if len(chain)>1 else t
        if t["pos"] == "NOUN" and not construction:
            if t["dep"] == "appos" and head["pos"] in NOMINAL:
                return head
            if t["dep"] in {"nsubj","nsubjpass","dobj","obj","vocative","ROOT","pobj"}:
                if not (t["dep"] == "pobj" and head["lemma"] == "as"):
                    return t
        if t["pos"]=="VERB":
            return self.child(t,SUBJECT if construction else OBJECT)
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
            if ancestor["dep"] in {"acl","amod"} and ancestor["start"]!=t["start"]:
                noun=self.by.get(ancestor["head"])
                if noun and noun["pos"] in NOMINAL:
                    return noun
            if ancestor["lemma"].lower() in {"find","call","consider","deem","make","describe","regard"}:
                obj=self.child(ancestor,OBJECT)
                if obj:
                    return obj
            if ancestor["lemma"].lower() in {"dismiss","label","rate","judge","praise","criticize","blame"} and ancestor is not t:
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

    def targets(self,head: dict | None,t: dict) -> list[dict]:
        """An evaluation predicated of a coordinated subject applies to each nominal conjunct."""
        if not head:
            return []
        result=[self.entity(head)]
        if head["dep"] in SUBJECT and t["dep"]!="amod":
            pending=list(self.children[head["start"]])
            while pending:
                c=pending.pop(0)
                if c["dep"]=="conj" and c["pos"] in NOMINAL:
                    result.append(self.entity(c))
                    pending.extend(self.children[c["start"]])
        return result

    def scope(self,t: dict,chain: list[dict]) -> tuple[list, list, str]:
        """Attach negators to the expression through its local predicate or NP, stopping at clause/conj boundaries."""
        governors=[]
        for ancestor in chain:
            governors.append(ancestor)
            if t["pos"] == "NOUN" and t["dep"] in {"nsubj","dobj","obj","appos"}:
                break
            if t["dep"]=="amod" and ancestor["pos"] in NOMINAL and ancestor["dep"] not in {"attr","oprd"}:
                break
            if ancestor["pos"] in {"VERB","AUX"} or ancestor["dep"] in {"conj","ccomp","advcl","relcl","xcomp"}:
                break
        # "not slow or unreliable" shares a negative predicate. Adversative
        # coordination ("not slow but unreliable") starts a separate scope.
        if t["dep"]=="conj" and len(chain)>1:
            first=chain[1]
            gap=self.text[first["end"]:t["start"]].casefold().split()
            if "or" in gap or "nor" in gap:
                for a in chain[1:]:
                    governors.append(a)
                    if a["pos"] in {"VERB","AUX"} or a["dep"] in {"ccomp","advcl","relcl"}:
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
            if a not in governors and self.is_report(a) and any(x["dep"]=="neg" for x in children):
                commitment="negated_attribution"
        return list(cues.values()),list(modifiers.values()),commitment

    def holder(self,t: dict,chain: list[dict],speaker: str | None,kind: str) -> dict:
        """Attribute a proposition to its nearest reporting predicate or the current voice."""
        base={"key":speaker.casefold() if speaker else "@narrator","text":speaker or "narrator","span":None}
        for a in chain:
            experiencer = kind=="affect" and (a is t and a["pos"]=="VERB" or
                           t["dep"]=="acomp" and t["head"]==a["start"])
            if self.is_report(a) or experiencer:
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

    def is_report(self, token: dict) -> bool:
        """Extend attribution to new stance verbs when their complement supplies a proposition."""
        lemma = token["lemma"].lower()
        return lemma in REPORT or (lemma in STANCE_VERBS and bool(self.child(token, {"ccomp"})))

    def licenses_noun(self, token: dict) -> bool:
        """Restrict common descriptive senses and exclude a few identifiable uses of a word as a label."""
        lemma = token["lemma"].lower()
        children = self.children[token["start"]]
        head = self.by.get(token["head"], token)
        if lemma == "fool" and (any(c["lemma"].lower() in {"fruit","raspberry","gooseberry","strawberry","court","april"}
                                    for c in children) or head["lemma"].lower() in {"gold","day","errand"}):
            return False
        if head["lemma"].lower() in {"word","term","noun","spelling","label"} and token["dep"] in {"appos","compound"}:
            return False
        if lemma in PREDICATIVE_NOUNS:
            return token["dep"] in {"attr","oprd","appos"} or (token["dep"] == "pobj" and head["lemma"] == "as")
        return True


def empty_layer(config: dict) -> dict:
    """Supply the same schema for automatically annotated and human-only outputs."""
    return {"version":"1.2","systems":config["appraisal_systems"],"mentions":[],"resources":[],
            "changes":[],"contrasts":[],"reviews":[]}


def reviewed(doc: dict, config: dict) -> list[dict]:
    """Anchor supplied readings to exact quotations; preserve multi-sentence interpretations."""
    result=[]
    for row in config["appraisal_review"]:
        a,b=row["span"]
        if doc["text"][a:b]!=row["quote"]:
            raise ValueError("appraisal_review.quote does not match the source span.")
        route=appraisal_systems.path(row["feature"])
        if route[1] not in config["appraisal_systems"]:
            continue
        sentences=[s["id"] for s in doc["sentences"] if s["start"]<b and a<s["end"]]
        if not sentences:
            raise ValueError("appraisal_review must overlap analyzed discourse.")
        result.append({"id":f"review{len(result)+1}","feature":row["feature"],"path":route,
                       "system":route[1],"span":[a,b],"expression":row["quote"],"sentences":sentences,
                       "evidence":row["evidence"],"origin":"human_review","status":"observed"})
    return result


def analyze(doc: dict,config: dict) -> dict:
    """Create explicit opinion mentions and licensed directional changes within a bounded discourse window."""
    mentions=[]
    resources=[]
    branches=config["appraisal_systems"]
    units={u["id"]:u for u in doc["units"]}
    quotes=defaultdict(list)
    for relation in doc["relations"]:
        if relation.get("quote_frame") and relation.get("projector"):
            for uid in relation["quoted_clause_ids"]:
                quotes[uid].append(relation)
    # Keep history bounded by sentence distance; prohibit accidental cross-paragraph pronoun carryover.
    history=[]
    last_subjects=set()
    last_passage=None
    for si,s in enumerate(doc["sentences"]):
        sent=Sentence([units[c] for c in s["clause_ids"]],doc["text"])
        resources.extend(appraisal_systems.resources(sent,s,branches))
        if "attitude" not in branches:
            continue
        if s["passage_id"]!=last_passage:
            last_subjects=set()
        last_passage=s["passage_id"]
        history=[m for m in history if si-m["sentence_index"]<=config["appraisal_window"]]
        recent_subjects=set()
        sentence_mentions=[]
        frames=literal.constructions(sent.tokens,sent.children,doc["text"])
        occupied=-1
        for t in sent.tokens:
            if t["dep"] in SUBJECT and t["pos"] in {"NOUN","PROPN"}:
                recent_subjects.add(sent.entity(t)["key"])
            if t["start"]<occupied:
                continue
            custom=config["appraisal_lexicon"]
            frame=frames.get(t["start"])
            override=custom.get(t["lemma"].casefold()) or custom.get(t["text"].casefold())
            if override and override["pos"]==t["pos"]:
                frame=None
            end=t["end"]
            dimension=literal.DIMENSION.get(t["lemma"].casefold())
            if frame:
                end,sign,dimension,source=frame
                entry=(sign,"appreciation",source)
            else:
                entry=lookup(t,custom)
            if not entry:
                continue
            polarity,kind,origin=entry
            noun_reading = NOUN_READINGS.get(t["lemma"].lower()) if t["pos"] == "NOUN" and origin == "project" else None
            if noun_reading and not sent.licenses_noun(t):
                continue
            if (origin!="user" and t["dep"]=="amod" and t["lemma"] in {"true","real"}
                    and sent.by[t["head"]]["lemma"].lower() in appraisal_systems.CATEGORY):
                continue
            chain=sent.chain(t)
            if t["pos"]=="VERB" and not frame and not sent.child(t,OBJECT):
                continue
            head=sent.target(t,chain,kind,bool(frame))
            targets=sent.targets(head,t)
            target=targets[0] if targets else None
            if not override and t["lemma"]=="clever" and head:
                human=head["ent_type"]=="PERSON" or head["lemma"].lower() in PERSON|{"i","we","you","they","he","she"}
                kind="judgement" if human else "appreciation"
            if not override and t["lemma"] in {"praise","commend","condemn","denounce"} and head:
                if head["ent_type"]=="PERSON" or head["lemma"].lower() in PERSON | {"curator","teacher","editor","nurse","driver","worker","colleague"}:
                    kind="judgement"
            # Duration adjectives require an overt duration target; ordinary physical size is unresolved.
            if not override and t["lemma"] in {"long","short"} and (not head or head["lemma"] not in literal.DURATION):
                continue
            occupied=end
            speaker=sent.owner[t["start"]].get("speaker")
            holder=sent.holder(t,chain,speaker,kind)
            if not override and t["lemma"] in {"praise","commend","condemn","denounce"}:
                sayer=sent.child(t,{"nsubj"})
                if sayer:
                    holder=sent.entity(sayer)
            # A named dialogue turn and a reported voice may differ. Use the innermost
            # delimited frame only for evaluations without a more local viewpoint.
            frames_here=[r for r in quotes.get(sent.owner[t["start"]]["id"],())
                         if r["target_span"][0]<=t["start"]<r["target_span"][1]]
            if frames_here and (holder.get("span") is None or holder.get("text","").casefold() in {"i","we"}):
                frame_here=min(frames_here,key=lambda r:r["target_span"][1]-r["target_span"][0])
                person=frame_here["projector"]
                holder={**person,"key":person["text"].casefold(),"basis":"quoted voice","projection_id":frame_here["id"]}
            prior_voice=[o for o in history if o["passage"]==s["passage_id"] and si-o["sentence_index"]==1]
            prior_keys={o["holder"]["key"] for o in prior_voice}
            if holder["key"]=="@narrator" and len(prior_keys)==1 and "we@@narrator" in prior_keys and not holder["span"]:
                holder={**holder,"key":"we@@narrator","basis":"continuing collective voice"}
            elif holder["key"] in {"she","he"}:
                names={o["holder"]["key"] for o in prior_voice if o["holder"].get("pos")=="PROPN"}
                if len(names)==1 and not (last_subjects-names-{o["target"]["key"] for o in prior_voice if o["target"]}):
                    holder={**holder,"key":next(iter(names)),"basis":"one preceding named viewpoint holder"}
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
            m={"id":f"op{len(mentions)+1}","clause":sent.owner[t["start"]]["id"],"sentence":s["id"],
               "sentence_index":si,"passage":s["passage_id"],"span":[t["start"],end],"expression":doc["text"][t["start"]:end],
               "dimension":dimension,"targets":targets,"expression_head_span":span(t),
               "type":kind,"base_polarity":polarity,"polarity":effective,"negators":neg,
               "reading":("denied_"+polarity if neg else "lexically_expressed"),
               "scope_span":[min([t["start"]]+[r[0] for r in neg]),end],
               "degree":[{"text":x["text"],"span":span(x)} for x in mods],"target":target,"holder":holder,
               "attribution_negators":[span(x) for a in chain if commit=="negated_attribution" and
                                      sent.is_report(a) for x in sent.children[a["start"]] if x["dep"]=="neg"],
               "commitment":commit,"lexicon":origin,"status":"candidate"}
            feature=appraisal_systems.attitude_feature(kind,t["lemma"].lower(),override if origin=="user" else None)
            if noun_reading:
                feature = noun_reading[1]
            m.update(feature=feature,path=appraisal_systems.path(feature),
                     realisation="invoked" if origin=="event_candidate" else "inscribed")
            if t["pos"]=="ADV" and t["dep"]=="advmod" and sent.by[t["head"]]["pos"] in {"VERB","AUX"}:
                m.update(target_clause=m["clause"],target=None,targets=[])
            mentions.append(m)
            sentence_mentions.append(m)
        history.extend(sentence_mentions)
        last_subjects=recent_subjects
    edges=literal.link(mentions,doc["text"],config["appraisal_window"])
    for i, resource in enumerate(resources,1):
        resource["id"]=f"ar{i}"
    return {**empty_layer(config),"resources":resources,"mentions":mentions,"changes":[e for e in edges if e["relation_type"]!="coexisting"],
            "contrasts":[e for e in edges if e["relation_type"]=="coexisting"]}

