"""Document-level grammar of complexing, cohesion and realization (IFG4 §§7–10).

Runs after experiential/interpersonal analysis. Co-text is retained across
paragraphs and turns. Reference targets, modality and unpacked metaphors carry
their evidential status. UNK targets are never invented for exophoric items.
"""
from __future__ import annotations

from collections import Counter, defaultdict, deque
from bisect import bisect_right

from .common import add
from .discourse_inventory import NOMINALS, QUALITIES, SAY, THINK
from .message_inventory import expanded
from .discourse_lexical import lexical, statistics
from .discourse_structure import Record, by_length, prefix, relation, root_of, span, structure, surface, words

MESSAGE_CUES=by_length(expanded())
PERSONAL=set("i me my mine we us our ours you your yours he him his she her hers it its they them their theirs".split())
POINTERS=set("this that these those".split())
FIRST_SECOND=set("i me my mine we us our ours you your yours".split())
HUMAN_PRONOUNS=set("he him his she her hers".split())
EMBEDDED={"embedding_candidate","embedded","group_complex_member","conjunctive_expression"}


def _message(doc: Record, old: Record, new: Record) -> None:
    """Link successive messages when an overt initial conjunctive Adjunct is present."""
    tokens=words(new)
    cue=prefix(tokens,MESSAGE_CUES)
    if not cue:
        return
    code,marker,area=cue
    if marker=="so" and len(tokens)>1 and (tokens[1]["tag"]=="MD" or tokens[1]["lemma"] in {"be","do","have"}):
        return
    low=surface(tokens)
    orient="undetermined"
    if code in {"N-004","N-005","N-006","N-007","N-009","N-010","N-011","N-040","N-041"} or marker in {"moreover","furthermore"}:
        orient="N-003"
    elif code in {"N-019","N-021","N-022","N-023","N-024","N-026","N-027","N-028"}:
        orient="N-003" if any(v in low.split() for v in {"consider","argue","recall","discuss","examine"}) else "N-002"
    relation(doc,code,old,new,"Initial connective with an available preceding message: "+marker,
             "message_conjunction",marker_span=area,orientation_candidate=orient,cohesion_code="N-001",
             source_role="prior message",target_role="continuing message")


def _ellipsis(doc: Record, old: Record, new: Record) -> None:
    """Identify recoverable fragments/substitutes, preserving the source instead of supplying words."""
    prev=words(old)
    tokens=words(new)
    if not prev or not tokens: return
    prior=surface(prev)
    form=surface(tokens)
    question=any(t["text"]=="?" for t in old["tokens"]) or any(t["tag"] in {"WP","WRB","WDT"} for t in prev[:1])
    changed=old.get("speaker") and new.get("speaker") and old["speaker"]!=new["speaker"]
    same_sentence=old.get("sentence_id")==new.get("sentence_id")
    responding=question and (changed or not same_sentence)
    lemmas=[t["lemma"].lower() for t in tokens]
    verbal=[t for t in tokens if t["pos"] in {"AUX","VERB"} or t["tag"]=="MD"]
    remnant=(len(verbal)==1 and (verbal[0]["lemma"].lower() in {"be","have","do"} or verbal[0]["tag"]=="MD")
             and any(t["dep"].startswith("nsubj") for t in tokens)
             and not any(t["dep"] in {"dobj","obj","attr","acomp","ccomp","xcomp","oprd","prep"} for t in tokens))
    source=span(old)
    code=None
    if form in {"yes","no","yep","yeah","nope"} and responding:
        code="O-014"
    elif len(tokens)>=2 and tokens[-1]["lemma"].lower() in {"so","not"} and set(lemmas[:-1]) & {"think","suppose","believe","hope","guess","say","expect"}:
        code="O-019"
    elif len(tokens)>=3 and tokens[0]["text"].lower() in {"so","neither","nor"} and (tokens[1]["pos"]=="AUX" or tokens[1]["lemma"]=="do"):
        code="O-020"
    elif any(a=="do" and b=="so" for a,b in zip(lemmas,lemmas[1:])):
        code="O-021"
    elif responding:
        if form.startswith(("why not","not me","not him","not her")): code="O-018"
        elif remnant or not any(t["pos"]=="VERB" for t in tokens):
            if remnant and any((t["pos"] in {"ADV","NOUN"} and t["dep"] in {"advmod","npadvmod"} and t["dep"]!="neg")
                               or t["text"].lower() in {"tomorrow","yesterday","tonight","today","later"} for t in tokens):
                code="O-017"
            elif remnant: code="O-015"
            elif len(tokens)<=6 and (prev[0]["tag"] in {"WP","WRB","WDT"} or tokens[0]["tag"] in {"WP","WRB","WDT"}): code="O-016"
    elif remnant:
        if any(t["pos"]=="VERB" for t in prev): code="O-024"
    if code:
        relation(doc,code,new,old,"Residual form and recoverable adjacent source: "+form,
                 "ellipsis_substitution",target_span=source,actual=form,source_wording=prior,
                 recovery_code="O-025")


def _antecedents(pron: Record, current: Record, history: deque, window: int, order: int) -> list:
    """Rank preceding nominal heads by person/number cues, subject salience and recency.

    Candidates describe local textual evidence only. Number agreement is weak
    for singular they and proper names need not designate people.
    """
    form=pron["text"].lower()
    plural=form in {"they","their","theirs","them","these","those"}
    scored=[]
    for old_index,u,t in reversed(history):
        if t["end"]>pron["start"] or abs(order-old_index)>window: continue
        number=t.get("morph",{}).get("Number","")
        human=(t.get("ent_type")=="PERSON" or t["lemma"].lower() in {
            "student","teacher","woman","man","scientist","doctor","engineer","child","speaker","patient","worker","visitor"})
        if form in HUMAN_PRONOUNS and not (human or t["pos"]=="PROPN"): continue
        if form in {"it","its"} and (human or number=="Plur"): continue
        if not plural and number=="Plur" and form in HUMAN_PRONOUNS: continue
        preference=2*int(t["dep"].startswith("nsubj"))+2*int(form in HUMAN_PRONOUNS and human)
        if plural and number=="Plur": preference+=3
        scored.append((preference-max(0,order-old_index),t["start"],u,t))
    scored.sort(key=lambda r:(r[0],r[1]),reverse=True)
    return scored[:3]


def _reference(doc: Record, units: list[Record], config: Record) -> None:
    """Recover referential candidates at token level; co-text is traversed in source order."""
    history=deque(maxlen=100)
    determiner_heads={}
    indexed={u["id"]:i for i,u in enumerate(units)}
    entries=sorted(((t["start"],u,t) for u in units for t in u["tokens"]),key=lambda row:row[0])
    by_offset={i:(u,t) for i,u,t in entries}
    children=defaultdict(list)
    for _,_,token in entries:
        if token["head"]!=token["start"]:
            children[token["head"]].append(token)
    for _,u,t in entries:
        lemma=t["lemma"].lower()
        form=t["text"].lower()
        if form in {"same","identical","similar","similarly","different","another","other","else","more","fewer","less"} or t["tag"] in {"JJR","RBR"}:
            code="O-011"
            if form in {"same","identical"}: code="O-007"
            elif form in {"similar","similarly"}: code="O-008"
            elif form in {"different","another","other","else"}: code="O-009"
            elif form in {"more","fewer","less"} and t["head"] in by_offset and by_offset[t["head"]][1]["pos"] in {"NOUN","PROPN"}: code="O-010"
            add(u,code,*span(t),"Comparative form; its standard of comparison may be implicit.","candidate")
        if form=="the" and t["dep"]=="det":
            determiner_heads[t["head"]]=t
        if form in {"one","ones"} and (t["tag"] in {"NN","NNS","PRP"} or
            any(m["dep"] in {"det","amod"} for m in children[t["start"]])):
            near=next(((a,b) for j,a,b in reversed(history) if b["lemma"].lower()!="one" and
                       indexed[u["id"]]-j<=config.get("cohesion_window",8)),None)
            if near:
                relation(doc,"O-022",u,near[0],"Nominal one/ones with potential previously supplied head.",
                         "ellipsis_substitution",source_span=span(t),target_span=span(near[1]))
        if t["tag"]=="CD" and t["dep"] not in {"nummod","npadvmod","quantmod"} and any(
                m["dep"] in {"det","amod"} for m in children[t["start"]]):
            near=next(((a,b) for j,a,b in reversed(history) if b.get("morph",{}).get("Number")=="Plur"
                       and indexed[u["id"]]-j<=config.get("cohesion_window",8)),None)
            if near:
                relation(doc,"O-023",u,near[0],"Determined or modified numeral stands without a nominal head; prior plural noun offers a recovery.",
                         "ellipsis_substitution",source_span=span(t),target_span=span(near[1]))
        if t["pos"] in {"NOUN","PROPN"}:
            if t["start"] in determiner_heads:
                det=determiner_heads.pop(t["start"])
                old=next(((a,b) for j,a,b in reversed(history) if b["lemma"].lower()==lemma and
                          abs(indexed[u["id"]]-j)<=config.get("cohesion_window",8)),None)
                if old:
                    relation(doc,"O-002",u,old[0],"Definite determiner reintroduces a previously attested noun lemma.",
                             "reference",source_span=[det["start"],t["end"]],target_span=span(old[1]),form_code="O-005")
                elif lemma in {"sun","moon","earth","pope","equator"}:
                    add(u,"O-013",det["start"],t["end"],"Definite expression with a culturally or locally shared unique referent candidate.","candidate")
            history.append((indexed[u["id"]],u,t))
        if form in {"here","there","then","now"} and t["dep"] not in {"expl","expletive"}:
            add(u,"O-006",*span(t),"Spatial/temporal deictic; text and situation are competing anchors.","candidate")
        personal=form in PERSONAL and t["dep"] not in {"expl","expletive"}
        demonstrative=form in POINTERS and t["pos"] in {"DET","PRON"} and t["dep"] not in {"mark","relcl"}
        if not (personal or demonstrative): continue
        if t["tag"] in {"WDT","WP","WP$"}: continue
        # Weather/time/extraposition it has no discourse entity to recover.
        if form=="it" and t["head"] in by_offset:
            ut,ht=by_offset[t["head"]]
            if ht["lemma"].lower() in {"rain","snow","drizzle","hail","thunder"} or (
                ht["lemma"].lower()=="be" and any(x["text"].lower() in {"likely","possible","necessary","unfortunate","important","true"} for x in ut["tokens"])):
                continue
        kind="O-004" if personal else "O-005"
        add(u,kind,*span(t),"Overt personal or demonstrative reference form.","observed")
        if form in FIRST_SECOND:
            a=add(u,"O-001",*span(t),"Speech-role indexical; extratextual referent is not recovered from grammar alone.","candidate")
            if form in {"i","me","my","mine"} and u.get("speaker"): a["speaker_anchor"]=u["speaker"]
            continue
        if demonstrative and t["dep"]=="det": continue
        antecedents=_antecedents(t,u,history,config.get("cohesion_window",8),indexed[u["id"]])
        if antecedents:
            _,_,anchor,head=antecedents[0]
            relation(doc,"O-002",u,anchor,"Ranked prior nominal head; discourse or exophoric readings may compete.",
                     "reference",source_span=span(t),target_span=span(head),form_code=kind,
                     competing_targets=[{"unit":a["id"],"span":span(h)} for _,_,a,h in antecedents[1:]])
        elif form not in {"that"}:
            add(u,"O-001",*span(t),"No compatible overt antecedent found in search window. Situational anchoring is one possibility.","undetermined")


def _metaphor(doc: Record, unit: Record) -> None:
    """Track shifts with interpretable evidence and keep participant gaps unresolved."""
    tokens=words(unit)
    if not tokens: return
    text=surface(tokens)
    lemmas=[t["lemma"].lower() for t in tokens]
    parent_root=root_of(unit)
    anchor=parent_root["lemma"].lower()
    nominal=[]
    _,derivations,_=statistics()
    dependents=defaultdict(list)
    for token in tokens:
        if token["start"]!=token["head"]:
            dependents[token["head"]].append(token)
    for t,lem in zip(tokens,lemmas):
        if t["pos"] not in {"NOUN","PROPN"} and not (t["tag"]=="VBG" and t["dep"] in {"nsubj","pobj","dobj"}):
            continue
        key=lem if lem in NOMINALS or lem in QUALITIES else t["text"].lower()
        alternates=[]
        if key in NOMINALS or key in QUALITIES:
            quality=key in QUALITIES
            base=(QUALITIES if quality else NOMINALS)[key]
        else:
            candidates=derivations.get(key,[])
            if not candidates or not any(mod["dep"] in {"poss","amod"} or mod["text"].lower()=="of"
                                          for mod in dependents[t["start"]]):
                continue
            pos,base=candidates[0]
            quality=pos=="a"
            alternates=candidates[1:]
        # Contextual grounds: nominal syntactic role and determiner, modifiers,
        # a dependent of-phrase, or another figure in the causal construction.
        if t["dep"] not in {"nsubj","nsubjpass","dobj","obj","pobj","attr","ROOT","conj","compound","appos"}: continue
        code="Q-024" if quality else "Q-023"
        a=add(unit,code,*span(t),"Nominal realization with a related "+("quality" if quality else "process")+"; a congruent reading is a hypothesis.","candidate")
        a.update(congruent_predicate=base,participant_reconstruction="unspecified",related_codes=["Q-002","Q-005","Q-016"])
        arguments=[]
        for dependent in dependents[t["start"]]:
            if dependent["dep"]=="poss":
                arguments.append({"grammatical_role":"possessor","span":span(dependent),"semantic_role":"open"})
            if dependent["text"].lower()=="of":
                arguments.extend({"grammatical_role":"of_complement","span":span(obj),"semantic_role":"open"}
                                 for obj in dependents[dependent["start"]] if obj["dep"] in {"pobj","obj"})
        a["unpacking"]={"code":"Q-031","source_level":"quality" if quality else "figure",
                        "target_level":"nominal group","predicate":base,"expressed_arguments":arguments,
                        "unexpressed_arguments":"unresolved","status":"candidate"}
        if alternates:
            a["other_derivational_bases"]=alternates
        nominal.append((t,base))
        for mod in dependents[t["start"]]:
            if mod["dep"]=="poss" or mod["tag"]=="PRP$":
                add(unit,"Q-025",*span(mod),"Possessive modifies a nominalized figure; Actor vs affected participant remains open.","candidate")
            elif mod["text"].isdigit() and len(mod["text"])==4:
                add(unit,"Q-026",*span(mod),"Year modifies an event nominal; possible time-to-Classifier shift.","candidate")
            elif mod["text"].lower() in {"through","following"}:
                add(unit,"Q-021",*span(t),"Causal/temporal qualifier may relate figures inside the nominal group.","candidate")
    if nominal and anchor in {"cause","produce","trigger","induce","lead","result","entail","prove"}:
        if any(t["start"]<parent_root["start"] for t,_ in nominal) and any(t["start"]>parent_root["end"] for t,_ in nominal):
            ann=add(unit,"Q-019",*span(parent_root),"A causal predicate connects two event/quality nominals.","candidate")
            ann.update(related_codes=["Q-003","Q-006","Q-016","Q-031"],
                       congruent_predicates=[base for _,base in nominal],link="cause or inference",
                       omitted_participants="unresolved")
    if nominal and anchor in {"occur","happen","take"}:
        add(unit,"Q-022",*span(parent_root),"Event nominal combined with occurrence predicate; congruent figure can use the event verb.","candidate")
    if nominal and anchor in SAY|{"regret","describe"} and any(t["dep"] in {"dobj","obj","pobj"} for t,_ in nominal):
        add(unit,"Q-018",*span(parent_root),"Communication or affect predicate takes a nominalized content candidate.","candidate")
    if nominal and any(p in text for p in ("because of ","due to ","as a result of ","owing to ")):
        add(unit,"Q-017",*span(unit),"Causal preposition with an event nominal makes a circumstantial reading available.","candidate")
    if nominal and "cause of " in text:
        add(unit,"Q-020",*span(unit),"Causal relation is realized by nominal cause with of-complement.","candidate")
    if any(t["text"].lower()=="according" for t in tokens) and "to" in lemmas:
        add(unit,"Q-007",*span(unit),"Attribution is realized by a source phrase.","candidate")
    if "i" in lemmas and anchor in {"think","believe","suppose","guess","reckon"} and parent_root["tag"] in {"VBP","VB"}:
        if any(t["text"].lower()=="i" and t["dep"].startswith("nsubj") for t in tokens):
            a=add(unit,"Q-010",*span(parent_root),"First-person present cognition frame; modal reading competes with literal sensing.","candidate",["L-008"])
            a["related_codes"]=["L-017","Q-015"]
    if anchor=="be" and any(t["text"].lower()=="it" for t in tokens):
        for t in tokens:
            if t["lemma"].lower() in {"likely","unlikely","possible","probable","certain","necessary","obvious"}:
                add(unit,"Q-011",*span(t),"Impersonal evaluative frame supports explicit modal orientation.","candidate")
    for t in tokens:
        if t["tag"]=="MD" and t["lemma"].lower() in {"must","may","might","should","could"}:
            add(unit,"Q-008",*span(t),"Modal finite supports an implicit subjective reading.","candidate")
        if t["lemma"].lower() in {"probably","possibly","certainly","usually","occasionally","normally"}:
            add(unit,"Q-009",*span(t),"Modal or usuality Adjunct supports implicit objective orientation.","candidate")
    if len(tokens)>2 and tokens[0]["text"].lower() in {"could","can","would","will"} and tokens[1]["text"].lower()=="you":
        ann=add(unit,"Q-013",*span(unit),"Second-person interrogative can solicit action; ability/willingness enquiry remains possible.","candidate")
        ann["competing_reading"]="literal information question"
    if len(tokens)>2 and tokens[0]["text"].lower()=="you" and tokens[1]["text"].lower() in {"must","should"}:
        add(unit,"Q-014",*span(unit),"Declarative obligation may function as a proposal directed to the interlocutor.","candidate")


def analyze(doc: Record, config: Record) -> None:
    """Enrich a parsed document in place; all decisions refer to real text or supplied evidence."""
    units=[u for u in doc["units"] if u["tokens"]]
    structure(doc,units)
    _reference(doc,units,config)
    sentences=defaultdict(list)
    for unit in units:
        sentences[unit["sentence_id"]].append(unit)
        _metaphor(doc,unit)
    old_message=None
    old_unit=None
    for group in sentences.values():
        ranked=[u for u in group if u.get("rank_status") not in EMBEDDED] or group
        first=min(ranked,key=lambda u:u["start"])
        last=max(ranked,key=lambda u:max(t["end"] for t in u["tokens"] if t["text"].strip()))
        if old_message:
            _message(doc,old_message,first)
            _extended_reference(doc,old_message,first)
            oldroot=root_of(old_message)
            current=words(first)
            if (not first.get("speaker") and oldroot["lemma"] in THINK|SAY and oldroot["tag"]=="VBD" and
                any(t["text"] in {"?","!"} for t in first["tokens"]) and
                not any(t["text"] in {'"',"“","”","‘","’"} for t in first["tokens"]) and
                any(t["text"].lower() in {"he","she","they","his","her","now","today","tomorrow"} for t in current)):
                relation(doc,"L-012",old_message,first,"Past perspective frame followed by unquoted expressive/question form with shifted-person or deictic cue.",
                         "viewpoint_candidate",competing_reading="narrator's own question or exclamation")
        old_message=last
        for u in group:
            if old_unit: _ellipsis(doc,old_unit,u)
            old_unit=u
    lexical(doc,units,config)
    _metrics(doc,units)
    _complexes(doc,units)
    _tone_sequences(doc,units,config.get("prosody",[]))
    _quoted_minor(doc,units)


def _extended_reference(doc: Record, prior: Record, unit: Record) -> None:
    """Point to the preceding message as an alternative to a nominal antecedent."""
    tokens=words(unit)
    if not tokens: return
    if tokens[0]["text"].lower() in {"this","that"} and tokens[0]["dep"].startswith("nsubj"):
        relation(doc,"O-012",unit,prior,"Standalone demonstrative Subject allows a prior event or proposition as referent.",
                 "extended_reference",source_span=span(tokens[0]))
    if len(tokens)>1 and tokens[0]["text"].lower() in {"this","that"} and tokens[1]["lemma"].lower() in NOMINALS:
        predicate=NOMINALS[tokens[1]["lemma"].lower()]
        source=next((t for t in words(prior) if t["lemma"].lower()==predicate and t["pos"]=="VERB"),None)
        if source:
            relation(doc,"Q-027",prior,unit,"Preceding lexical process recurs as demonstratively anchored nominal Theme candidate.",
                     "information_packaging",source_span=span(source),target_span=[tokens[0]["start"],tokens[1]["end"]])
            a=add(prior,"Q-001",*span(source),"Overt verbal predication supplies a congruent comparison for the subsequent nominal realization.","candidate")
            a["compared_with"]={"unit":unit["id"],"span":span(tokens[1])}
    oldtokens=words(prior)
    if oldtokens and oldtokens[-1]["text"].lower() in {"this","that"} and doc["text"][oldtokens[-1]["end"]:prior["end"]].lstrip().startswith(":"):
        relation(doc,"O-003",prior,unit,"Demonstrative followed by colon and explanatory message.",
                 "reference",source_span=span(oldtokens[-1]))


def _metrics(doc: Record, units: list[Record]) -> None:
    """Report approximations with reproducible denominators, including fragment policy."""
    ranked=[u for u in units if u.get("rank_status") not in EMBEDDED
            and any(t["pos"] in {"VERB","AUX"} for t in u["tokens"])]
    phrases={u["id"] for u in ranked}
    structural=[r for r in doc["relations"] if r.get("layer")=="clause_nexus"
                and r["source"] in phrases and r["target"] in phrases]
    parents={r["target"]:r["source"] for r in structural}
    heads={u["id"] for u in ranked if u["id"] not in parents}
    n=len(ranked)
    problem=[u for u in units if u.get("relation_hint")=="root" and
             not any(t["pos"] in {"VERB","AUX"} for t in u["tokens"])]
    by_parent=defaultdict(list)
    for u in units:
        by_parent[u.get("parent_clause_id")].append(u)
    for host in problem:
        if any(t["tag"] in {"VBD","VBZ","VBP"} and t["dep"].startswith("nsubj")
               for child in by_parent[host["id"]] for t in child["tokens"]):
            doc.setdefault("warnings",[]).append(
                f"{host['sentence_id']}: nominal root with a finite-tagged Subject inside its dependent. "
                "Inspect clause boundaries before interpreting density/intricacy.")
    lexical_items=sum(t["pos"] in {"NOUN","PROPN","VERB","ADJ","ADV"} for u in units for t in u["tokens"])
    doc["discourse_metrics"]={
        "ranking_clause_candidates":n,"content_word_tokens":lexical_items,
        "lexical_density":lexical_items/n if n else None,
        "ranking_complex_candidates":len(heads),"ranking_nexuses":len(structural),
        "grammatical_intricacy":n/len(heads) if heads else None,
        "counting_policy":"NOUN, PROPN, VERB, ADJ and ADV tokens divided by ranking verbal clauses; embedded clauses, group members and nonverbal fragments excluded from the denominator. Intricacy uses ranking clauses per rooted complex, including singleton complexes.",
    }
    if n:
        add(doc,"Q-029",0,len(doc["text"]),"POS-based lexical item proxy divided by ranking verbal clause candidates; see discourse_metrics.","candidate")
        add(doc,"Q-030",0,len(doc["text"]),"Ranking verbal clauses per rooted clause complex, including singletons; see discourse_metrics.","candidate")


def _complexes(doc: Record, units: list[Record]) -> None:
    """Group nexus edges into connected clause complexes; identify links between nested nexuses.

    A dependency tree gives one candidate interpretation of the structural
    scope. All units/edges stay separately addressable, including if linear
    order is reversed. A chain of coordinates need not have semantic nesting.
    """
    nexuses=[r for r in doc["relations"] if r.get("layer")=="clause_nexus"]
    # Competing surface and dependency readings can create multiple incoming
    # edges. Use a forest for nesting and keep additional edges as alternatives
    # so a cyclic scope hypothesis never makes traversal nonterminating.
    parents={}
    components={}

    def component(node: str) -> str:
        """Locate the current component using path compression."""
        components.setdefault(node,node)
        while components[node]!=node:
            components[node]=components[components[node]]
            node=components[node]
        return node

    for r in nexuses:
        a,b=component(r["source"]),component(r["target"])
        if r["target"] in parents or a==b:
            r["scope_status"]="alternative_attachment"
        else:
            parents[r["target"]]=r
            components[b]=a
    token_units={u["id"]:u for u in units}
    buckets={}
    cached={}
    for r in nexuses:
        node=r["source"]
        path=[]
        while node in parents and node not in cached:
            path.append(node)
            node=parents[node]["source"]
        root=cached.get(node,node)
        for item in path: cached[item]=root
        if root not in buckets:
            buckets[root]={"id":"cx"+str(len(buckets)+1),"code":"K-001","root":root,
                           "unit_ids":{root},"relation_ids":[],"status":"candidate"}
        info=buckets[root]
        info["unit_ids"].update((r["source"],r["target"]))
        info["relation_ids"].append(r["id"])
        r["complex_id"]=info["id"]
        r["complex_code"]="K-001"
        r["parent_relation_id"]=parents[r["source"]]["id"] if r["source"] in parents else None
        r["rank_code"]="K-002"
        r["status_roles_code"]="K-005"
        family=r.get("family")
        family_codes={"elaboration":["K-006","K-008"],"extension":["K-006","K-009"],
                      "enhancement":["K-006","K-010"],"projection":["K-007"]}
        r["family_codes"]=family_codes.get(family,[])
        if r["family_codes"]:
            r["logic_semantic_code"]=r["family_codes"][0]
        if len(r["family_codes"])>1:
            r["expansion_subtype_code"]=r["family_codes"][1]
        if r.get("projection_level")=="L-002" and any(a["code"]=="Q-010" for a in token_units[r["source"]]["annotations"]):
            r["alternative_modal_analysis"]="L-017"
        if r["parent_relation_id"]:
            r["chaining_code"]="K-011"
    for value in buckets.values():
        value["unit_ids"]=sorted(value["unit_ids"],key=lambda id_:token_units[id_]["root_start"])
    doc["clause_complexes"]=list(buckets.values())
    # A nominalized item occurring repeatedly, once as a defined term in an
    # identifying/naming frame, supports a text-specific technicality hypothesis.
    term_uses=defaultdict(list)
    for unit in units:
        for a in unit["annotations"]:
            if a["code"] in {"Q-023","Q-024"}:
                term=doc["text"][a["start"]:a["end"]].casefold()
                term_uses[term].append((unit,a))
    for term,usages in term_uses.items():
        if len({u["id"] for u,_ in usages})<2: continue
        for u,a in usages:
            if root_of(u)["lemma"].lower() in {"call","define","mean","denote","name"}:
                add(u,"Q-028",a["start"],a["end"],"Repeated nominal term in a naming/definition frame; technical status remains contextual.","candidate")
    categories=Counter(r["layer"] for r in doc["relations"] if r.get("layer") in
                       {"lexical_cohesion","reference","ellipsis_substitution","message_conjunction","extended_reference"})
    if categories:
        doc["cohesion_profile"]={"code":"N-001","relation_counts":dict(categories),
                                "texture_code":"P-010","interpretation":"Counts describe attested/candidate ties, not discourse quality."}


def _quoted_minor(doc: Record, units: list[Record]) -> None:
    """Recognize quoted greetings and interjections attached to a speech predicate."""
    for u in units:
        anchor=root_of(u)
        if anchor["lemma"].lower() not in SAY: continue
        tokens=u["tokens"]
        for i,t in enumerate(tokens):
            if t["text"] not in {'"','“','‘'}: continue
            end=next((j for j in range(i+1,min(i+8,len(tokens))) if tokens[j]["text"] in {'"','”','’'}),None)
            if end is None: continue
            inside=[v for v in tokens[i+1:end] if v["pos"] not in {"PUNCT","SPACE"}]
            if surface(inside) in {"hello","good morning","good night","good evening","goodbye","hi","thanks","thank you","ouch"}:
                add(u,"L-011",inside[0]["start"],inside[-1]["end"],"Quoted formula or greeting attached to a reporting predicate.","candidate")


def _tone_sequences(doc: Record, units: list[Record], supplied: list[Record]) -> None:
    """Compare adjacent supplied tone groups with structural or cohesive dependencies (§7.7).

    A pair is usable only if its two anchors fall in separate, nonoverlapping,
    adjacent supplied groups. Tone concord and typical tone sequences are
    shown as contextual comparisons, without relabelling the syntactic edge.
    """
    if len(supplied)<2: return
    groups=sorted(supplied,key=lambda r:r["start"])
    starts=[g["start"] for g in groups]
    groups_for={}
    for u in units:
        anchor=u["root_start"]
        i=bisect_right(starts,anchor)-1
        if i>=0 and anchor<groups[i]["end"] and (i==0 or groups[i-1]["end"]<=groups[i]["start"]):
            groups_for[u["id"]]=i
    for r in doc["relations"]:
        if r.get("layer") not in {"clause_nexus","message_conjunction"}: continue
        if r["source"] not in groups_for or r["target"] not in groups_for: continue
        i,j=sorted((groups_for[r["source"]],groups_for[r["target"]]))
        if j-i!=1 or groups[i]["end"]>groups[j]["start"]: continue
        left,right=groups[i],groups[j]
        sequence=left["tone"],right["tone"]
        r["prosodic_alignment"]={
            "tone_sequence":list(sequence),"tone_group_spans":[span(left),span(right)],
            "origin":"supplied_prosody","concord":sequence[0]==sequence[1],
            "typical_sequence_association":{(1,1):"cohesive",(3,1):"paratactic",(4,1):"hypotactic"}.get(sequence),
            "reference":"IFG4 §7.7, Table 7-30",
        }
