"""English lexicogrammatical selections in IFG4 chapters 1, 3, 4 and 6.

These rules use dependencies as evidence; interpersonal meanings and semantic
scope often remain candidates. Explicit manual prosodic observations and
register metadata may be supplied in the configuration. Without annotation of
audio, ordinary punctuation alone licenses no tone, information focus or KEY.
"""
from __future__ import annotations

import re
from collections import defaultdict

from .common import add, edge
from .vocatives import detect as detect_vocatives
from .clause_choices import freedom_of, polarity_of
from ._ifg_groups import (Clause, NEGATIVE, NOMINAL, SUBJECT, Token, finiteness, form, key,
                          nominal_groups, phrase_groups, verbal_group)

# Seed realizations, not a closed inventory of the meanings these realize.
# Longest expressions are checked first. Adverb scope is always a candidate.
_EXAMPLES = {
    1: "perhaps|probably|possibly|certainly|surely|maybe|likely|definitely",
    2: "usually|generally|always|sometimes|often|rarely|seldom|frequently|occasionally|never",
    3: "required to|obliged to|supposed to|allowed to|permitted to|necessary to|have to|has to|had to",
    4: "willing to|determined to|keen to|inclined to|anxious to",
    10: "able to|capable of",
    11: "just|recently|previously|formerly|presently|soon|eventually",
    12: "already|still|yet|no longer|at last",
    13: "entirely|completely|totally|utterly|absolutely|altogether",
    14: "almost|nearly|deeply|greatly|considerably",
    15: "hardly|barely|scarcely|slightly|somewhat",
    16: "even|actually", 17: "merely|only|just",
    18: "naturally|of course", 19: "obviously|clearly|plainly|evidently",
    20: "no doubt|undoubtedly|without doubt", 21: "predictably|as expected",
    22: "surprisingly|unexpectedly|astonishingly", 23: "allegedly|reportedly|supposedly",
    24: "arguably|arguably enough", 25: "presumably|conceivably",
    26: "fortunately|luckily|thankfully", 27: "hopefully", 28: "unfortunately|unhappily|regrettably",
    29: "amusingly|funnily enough|oddly enough", 30: "importantly|significantly|crucially",
    31: "wisely|foolishly|sensibly|unwisely", 32: "rightly|wrongly|justifiably",
    33: "characteristically|typically|uncharacteristically", 34: "seriously|honestly",
    35: "admittedly|to be fair", 36: "in fact|as a matter of fact",
    37: "broadly speaking|generally speaking|on the whole", 38: "statistically|technically|legally",
    39: "frankly|to be honest|in all honesty", 40: "between you and me|confidentially",
    41: "personally|in my opinion|to my mind", 42: "strictly speaking|to be precise",
    43: "tentatively|provisionally|if i may say so",
}
_LEX: dict[str, list[tuple[tuple[str, ...], int]]] = defaultdict(list)
for _code, _entries in _EXAMPLES.items():
    for _entry in _entries.split("|"):
        _parts = tuple(_entry.split())
        _LEX[_parts[0]].append((_parts, _code))
for _bucket in _LEX.values():
    _bucket.sort(key=lambda entry: -len(entry[0]))

_WH = set("who whom whose which what when where why how".split())
_CONT = set("well oh okay ok yes no now right".split())
_CONNECT = set("however therefore nevertheless moreover furthermore consequently thus instead otherwise meanwhile besides hence similarly finally".split())
_MINOR = {"hello", "hi", "thanks", "thank you", "bye", "goodbye", "good morning", "good night",
          "okay", "ok", "yes", "no", "right", "sure", "no thanks", "yes please", "good luck", "hey"}


def _lexical_items(c: Clause) -> dict[int, tuple[int, list[Token]]]:
    """Match multiword items within a single consecutive local run of words."""
    matches = {}
    forms = [form(t) for t in c.words]
    for i, word in enumerate(forms):
        for parts, code in _LEX.get(word, ()):
            selected = c.words[i:i+len(parts)]
            if tuple(forms[i:i+len(parts)]) != parts:
                continue
            if any(c.source[a["end"]:b["start"]].strip() for a,b in zip(selected, selected[1:])):
                continue
            if len(parts) == 1 and code not in {1, 16, 17, 19} and selected[0]["pos"] not in {"ADV", "ADJ", "PART"}:
                continue
            matches[i] = (code, selected)
            break
    return matches


def _modality(c: Clause, phrases: dict, mood: str | None) -> None:
    """Represent modal type and modal value separately, retaining operator polysemy."""
    for number, ts in phrases.values():
        forms = " ".join(form(t) for t in ts)
        competing = ["E-017"] if forms == "just" else []
        c.note(key("E", number), ts, "Lexical realization; clause scope and word sense require context",
               "candidate", alternatives=competing)
        if number not in {3,4,10}:
            c.note("D-018" if number <= 17 else "D-019", ts, "Scope candidate for modal/comment Adjunct", "candidate")
        if number <= 4:
            vals = {"certainly":5, "definitely":5, "always":5, "required to":5, "obliged to":5,
                    "determined to":5, "usually":6,"probably":6, "supposed to":6,
                    "sometimes":7,"possibly":7,"perhaps":7,"permitted to":7,"allowed to":7}
            if forms in vals:
                c.note(key("E", vals[forms]), ts, "Conventional value of marked modal expression", "candidate")
    for i,t in enumerate(c.words):
        w = form(t)
        if w not in {"must","may","might","can","could","should","ought","would","will","shall"} or t["tag"] != "MD":
            continue
        subject = form(c.subject) if c.subject else ""
        next_words = [form(x) for x in c.words[i+1:i+4]]
        choices = {
            "must":([3,1],5), "should":([3,1],6), "ought":([3,1],6),
            "may":([1,3],7), "might":([1,3],7), "can":([10,3,1],7), "could":([10,1,3],7),
            "would":([4,2,1],6), "will":([4,1,2],6), "shall":([4,3],6),
        }
        types,val = choices[w]
        if w in {"must","should"} and ("have" in next_words or (subject != "you" and "be" in next_words)):
            types = [1,3]
        if w == "may" and subject == "you":
            types = [3,1]
        # Ordinary future is itself licensed; only add an interpersonal analysis
        # of WILL/SHALL when an offer, willingness, obligation, etc. has textual support.
        if w in {"will", "shall"} and not (mood == "D-023" and subject in {"i","we"} or subject in {"i","we"} and "gladly" in next_words):
            continue
        c.note(key("E", types[0]), [t], "Finite modal with context-sensitive reading", "candidate",
               alternatives=[key("E", n) for n in types[1:]])
        if types[0] != 10:
            c.note(key("E", val), [t], "Conventional value under the proposed modal reading", "candidate")
    for i,t in enumerate(c.words):
        if form(t) not in NEGATIVE:
            continue
        window = [form(x) for x in c.words[i+1:i+3]]
        if window and window[0] in {"likely","possible","necessary","obliged","required","willing"}:
            c.note("E-009", c.words[i:i+2], "Negation immediately scopes over modal expression", "candidate")
        elif any(x["tag"] == "MD" for x in c.words[:i]):
            c.note("E-008", [t], "Negation in modal clause; scope varies by modal and context", "candidate",
                   alternatives=["E-009"])


def _onset(c: Clause, phrases: dict) -> tuple[list[Token], int]:
    """Find textual and interpersonal elements before the first experiential element."""
    prefix, i = [], 0
    while i < len(c.words)-1:
        t = c.words[i]
        w = form(t)
        next_t = c.words[i+1]
        gap = c.source[t["end"]:next_t["start"]]
        if t["start"] in c.address_starts:
            prefix.append(t)
            i += 1
            continue
        if w in _WH and c.unit.get("relation_hint") in {"root","conj","parataxis"}:
            # English pipelines can classify interrogative why/when as SCONJ.
            # A matrix WH group contributes experiential and interrogative meaning.
            break
        if (t["pos"] in {"SCONJ","CCONJ"} or t["dep"] in {"cc","mark"}) and w != "to":
            code, chunk = 7, [t]
        elif w in _CONNECT:
            code, chunk = 8, [t]
            c.note("D-020", chunk, "Initial message connective", "candidate")
        elif w in _CONT and ("," in gap or t["pos"] == "INTJ"):
            code, chunk = 6, [t]
        elif i in phrases and phrases[i][0] not in {3,4,10}:
            code, chunk = 9, phrases[i][1]
        elif w == "please" and c.subject is None:
            code, chunk = 9, [t]
        else:
            break
        if i+len(chunk) >= len(c.words):
            # A whole fragment can itself be an interpersonal expression.
            # There is no following topical constituent available here.
            break
        c.note(key("C", code), chunk, "Initial textual or interpersonal Theme element", "candidate")
        prefix.extend(chunk)
        i += len(chunk)
    return prefix, i


def _fronted(c: Clause, t: Token) -> list[Token]:
    """Recover a complete initial nominal/adverbial constituent or pied-piped PP.

    The first surface word may be a determiner or degree word rather than the
    head. Ascend within that group only: an interrogative "why" attached
    directly to a predicate has no nominal head to absorb.
    """
    if t["pos"] == "ADP" or t["dep"] in {"prep","agent"}:
        return c.subtree(t)
    current, seen = t, set()
    while current["start"] not in seen:
        seen.add(current["start"])
        head = c.by_start.get(current["head"])
        if not head or head is current or head is c.event:
            break
        if (current["dep"] in {"det","poss","amod","nummod","compound","predet","quantmod"} and head["pos"] in NOMINAL or
                current["dep"] == "advmod" and head["pos"] in {"ADJ","ADV"}):
            current = head
        else:
            break
    return c.nominal(current) if current["pos"] in NOMINAL | {"ADV","ADJ"} else [t]


def _mood(c: Clause, i: int, previous: dict | None, freedom: str | None) -> str | None:
    """Select grammatical mood separately from likely exchange function."""
    first = c.words[i]
    w, rest = form(first), [form(t) for t in c.words[i+1:]]
    segment = c.source[c.unit["start"]:c.unit["end"]].rstrip()
    if freedom != "free":
        return None
    wh = w in _WH or (first["pos"] == "ADP" or first["dep"] in {"prep","agent"}) and any(form(n) in _WH for n in _fronted(c,first))
    if c.event and wh and segment.endswith("!") and (
        w == "what" and rest[:1] in (["a"], ["an"]) or w == "how" and len(rest) > 1 and c.words[i+1]["pos"] in {"ADJ","ADV"}
    ):
        code = "D-026"
    elif wh and not (w == "what" and c.subject and c.subject["dep"] == "csubj") and (
            segment.endswith("?") or c.finite and (c.subject is first or c.subject is None or c.finite["start"] < c.subject["start"])):
        code = "D-024"
    elif w == "do" and rest[:2] in (["not","you"],["n't","you"]) and not segment.endswith("?"):
        c.note("D-025",c.tokens,"Negative DO before explicit addressee; a rhetorical question can compete",
               "candidate",alternatives=["D-023"])
        return "D-025"
    elif c.subject and c.finite and c.finite["start"] < c.subject["start"]:
        # A fronted negative or locative can also trigger inversion.
        code = "D-023" if first is c.finite or segment.endswith("?") else "D-022"
    elif c.event and (c.unit.get("imperative_let") or
            c.subject is None and (c.event["tag"] == "VB" or
                                    any(a["code"] == "D-021" for a in c.unit["annotations"]) and c.event["tag"] == "VBP" or
                                    w == "do" and rest[:1] in (["not"], ["n't"]))):
        code = "D-025"
    elif c.finite:
        code = "D-022"
    else:
        return None
    c.note(code, c.tokens, "Order and realization of Subject, Finite and initial WH/Predicator")
    return code


def _theme(c: Clause, prefix: list[Token], i: int, mood: str | None,
           addresses: list[list[Token]]) -> None:
    """Implement the §3.2/3.4 boundary through the first experiential element."""
    t = c.words[i]
    if mood == "D-023" and c.subject and t is c.finite:
        c.note("C-011", [t], "Finite preceding the Subject in yes/no inversion")
        prefix = [*prefix, t]
        topic = c.nominal(c.subject)
    elif mood in {"D-024","D-026"}:
        topic = _fronted(c,t)
        c.note("C-014" if mood == "D-024" else "C-016", topic, "Initial WH or exclamative group")
    elif mood == "D-025":
        let = c.unit.get("imperative_let")
        if let:
            person = c.by_start[let["person_start"]]
            topic = [x for x in c.words[i:] if x["start"] <= person["start"]]
            evidence = "First-person imperative LET and person, including preceding polarity"
            if let["alternative"]:
                evidence += "; uncontracted form also permits a literal permission reading"
        elif c.subject and form(c.subject) == "you" and form(t) == "do" and t["start"] < c.subject["start"]:
            topic = [x for x in c.words[i:] if x["start"] <= c.subject["start"]]
            evidence = "Polarity followed by overt addressee in negative imperative"
        else:
            topic = [x for x in c.verbs if x["start"] >= t["start"]] or [t]
            topic += [x for x in c.words[i:] if form(x) in NEGATIVE and topic and x["start"] < topic[-1]["end"]]
            evidence = "Imperative Predicator, with preceding polarity if expressed"
        c.note("C-015", topic, evidence, "candidate" if let and let["alternative"] else "inferred")
    elif c.subject and c.subject["dep"] not in {"csubj","csubjpass"}:
        group = c.nominal(c.subject)
        if any(x is t for x in group):
            topic = group
        else:
            topic = _fronted(c,t)
    elif form(t) == "to" and c.event:
        topic = c.verbs
    elif c.event and not c.finite and (t is c.event or t in c.verbs):
        topic = c.verbs
    else:
        topic = _fronted(c,t)
    if not topic:
        return
    topical_start = min(t["start"] for t in topic)
    for group in addresses:
        if group[-1]["end"] <= topical_start:
            c.note("C-010",group,"Vocative before first experiential Theme","candidate")
            if group[0] not in prefix:
                prefix = [*prefix, *group]
    first, last = min(x["start"] for x in prefix+topic), max(x["end"] for x in topic)
    full = [x for x in c.tokens if first <= x["start"] < last]
    c.note("C-003", topic, "First experiential element of this clause", "candidate")
    c.note("C-001", full, "Initial stretch through first experiential element", "candidate")
    c.note("C-005" if prefix else "C-004", full, "Distinct preceding Theme constituents" if prefix else "One topical constituent", "candidate")
    if mood == "D-022" and c.subject:
        c.note("C-012" if c.subject in topic else "C-013", topic, "Compare first experiential constituent with Subject", "candidate")
    rheme = [x for x in c.tokens if x["start"] >= last]
    while rheme and rheme[0]["pos"] == "PUNCT":
        rheme.pop(0)
    while rheme and rheme[-1]["pos"] == "PUNCT":
        rheme.pop()
    if any(x["pos"] != "PUNCT" for x in rheme):
        c.note("C-002", rheme, "Remainder of clause after the whole Theme", "candidate")
    if c.unit.get("relation_hint") in {"advcl","relcl","acl","ccomp","xcomp","csubj"}:
        c.note("C-027", full, "Theme within dependent or embedded clause", "candidate")
    if c.event and not c.finite and mood != "D-025":
        c.note("C-028", full, "Non-finite thematic onset", "candidate")


def _functions(c: Clause, mood: str | None, previous: dict | None) -> None:
    """Use mood as an initial speech-function candidate and revise with an adjacent turn."""
    if mood is None or c.unit.get("relation_hint") in {"relcl","acl","advcl","csubj","xcomp","ccomp"}:
        return
    s = form(c.subject) if c.subject else None
    operator = form(c.finite) if c.finite else None
    fn, alts = "D-003", []
    if mood == "D-025":
        fn, alts = "D-006", ["D-005"]
        let = c.unit.get("imperative_let")
        if let and form(c.by_start[let["person_start"]]) == "me":
            fn, alts = "D-005", ["D-006"]
    elif mood in {"D-023","D-024"}:
        fn = "D-004"
        if mood == "D-023" and operator in {"shall","can","may"} and s in {"i","we"}:
            fn, alts = "D-005", ["D-004"]
        elif mood == "D-023" and operator in {"could","can","would","will"} and s == "you":
            fn, alts = "D-006", ["D-004"]
    elif c.unit["tokens"][-1]["text"] == "?":
        fn, alts = "D-004", ["D-003"]
    c.note(fn,c.tokens,"Congruent mood or conventional indirect realization, subject to uptake","candidate",alternatives=alts)
    c.note("D-002" if fn in {"D-005","D-006"} else "D-001", c.tokens,
           "Commodity associated with proposed speech function","candidate")


def _structure(c: Clause, mood: str | None, freedom: str | None) -> None:
    """Identify mood block, residue and polarity with token membership for overlap."""
    f, s, vg = c.finite, c.subject, c.verbs
    subject = c.nominal(s) if s else []
    if s:
        competing = [t for t in c.words if t is not s and t["dep"] in SUBJECT and t["head"] == s["head"]]
        c.note("D-012", subject,
               "Competing parser Subjects; selected by finite adjacency" if competing else "Syntactic subject in the local clause",
               "candidate" if competing else "inferred")
        person = {"i":"speaker","we":"speaker-plus","you":"addressee"}.get(form(s), "non-interactant")
        c.note("D-030",subject,"Speech-role person of Subject", "candidate",person)
    if f:
        c.note("D-013", [f], "Finite inflection may be fused with Predicator")
    if f or s:
        c.note("D-011", [*subject, *([f] if f else [])], "Subject plus Finite where overt")
    if c.event:
        predicator = [t for t in vg if t is not f or t is c.event]
        for link in c.unit.get("verbal_complexes", []):
            predicator.extend(c.by_start[start] for start in link["secondary_words"])
        c.note("D-015", predicator,"Non-finite verbal group remainder or fused lexical Event")
        rest = [t for t in c.tokens if t not in subject and (t is not f or t is c.event)
                and t["pos"] != "PUNCT" and t["dep"] not in {"mark","cc","vocative","discourse","neg"}
                and form(t) not in NEGATIVE | _CONNECT]
        excluded = {n for a in c.unit["annotations"] if a["code"] in {"D-018","D-019","D-020","D-021"}
                    for n in range(a["start"],a["end"])}
        rest = [t for t in rest if t["start"] not in excluded]
        c.note("D-014", rest, "Predicator, complements and circumstantial residue", "candidate")
        for t in c.words:
            if t["start"] not in c.address_starts and t["dep"] in {"dobj","obj","iobj","dative","attr","oprd","acomp"}:
                c.note("D-016", c.subtree(t),"Complement identified by object/attribute dependency","candidate")
        polarity, cues, reason = polarity_of(c)
        c.note("D-029", cues, reason, "undetermined" if not polarity else
               "inferred" if polarity == "negative" else "candidate", polarity)
        c.note("D-027", c.tokens, "Position of this clause and its coordination host in the nexus",
               "candidate" if freedom else "undetermined", freedom)
        if freedom == "bound":
            choice = finiteness(c, mood)
            c.note("D-028", vg, "Bound clause: finite operator or non-finite predicate (Fig. 4-24)",
                   "inferred" if choice else "undetermined", choice)
        if f and form(f) in {"do","did","does"} and mood == "D-022" and polarity == "positive" and c.event is not f:
            row = c.note("J-035", [f], "Written affirmative auxiliary DO; stress requires prosodic evidence", "candidate", "written_do")
            row["origin"] = "written_form"


def _response(c: Clause, previous: dict | None) -> None:
    """Adjudicate only locally supported exchange-response types in labelled dialogue."""
    if not previous or not c.unit["speaker"] or not previous["speaker"] or previous["speaker"] == c.unit["speaker"]:
        return
    prior = {a["code"] for a in previous["annotations"]}
    clause = " ".join(form(t) for t in c.words)
    if "D-005" in prior and re.match(r"^(yes|no|sure|thanks|thank you|please do)\b", clause):
        n = 7
    elif "D-006" in prior and re.match(r"^(i (will|wo|can)|no|okay|ok|sure|all right)\b", clause):
        n = 8
    elif "D-004" in prior:
        n = 10
    elif "D-003" in prior and re.match(r"^(right|no|yes|exactly|i agree)\b",clause):
        n = 9
    else:
        return
    refusal = bool(re.match(r"^(no\b|i (?:will|wo|ca|can) (?:not|n't)\b)", clause))
    if n == 7:
        value = "decline" if refusal else "accept"
    elif n == 8:
        value = "refuse" if refusal else "undertake"
    elif n == 9:
        value = "contradict" if refusal else "acknowledge"
    else:
        ignorance = re.search(r"\b(?:do n't know|do not know|no idea|not sure)\b", clause)
        value = "disclaim" if ignorance else "answer"
    response = c.note(key("D",n),c.tokens,f"Response to previous speaker in {previous['id']}","candidate",value)
    response["responds_to"] = previous["id"]
    if n == 10 and not c.event and clause not in _MINOR:
        c.note("C-029", c.tokens, "Fragment following a question; omitted material depends on prior turn", "candidate")
    if n in {8,9,10} and (not c.event or c.finite is c.event and c.finite and form(c.finite) in {"has","have","had","did","do","is","are","will","can"}):
        c.note("D-031", c.tokens, "Response leaves predicate or Mood presupposed", "candidate")
        if c.finite:
            c.note("J-036",[c.finite],"Stranded operator in response, recover event from preceding turn","candidate","lexical_ellipsis")


def _boundaries(doc: dict, clauses: dict[str, Clause]) -> None:
    """Resolve Theme and Subject spans interrupted by nominal embedding.

    A restrictive relative belongs inside its host nominal group. A
    supplementary relative and an unrelated subordinate clause keep their own
    rank. A relative-clause dependency alone cannot distinguish these readings;
    commas remain a clue and the expanded spans are explicitly candidates.
    """
    by_parent: dict[str,list[Clause]] = defaultdict(list)
    for c in clauses.values():
        if c.unit.get("parent_clause_id"):
            by_parent[c.unit["parent_clause_id"]].append(c)
    for ident, relatives in by_parent.items():
        host = clauses.get(ident)
        if not host:
            continue
        for sub in relatives:
            hint = sub.unit.get("relation_hint")
            anchor = sub.by_start.get(sub.unit["root_start"], {})
            parent_token = host.by_start.get(anchor.get("head"))
            if not parent_token or not sub.words:
                continue
            if hint == "ccomp" and host.event and host.event["lemma"].lower() in {
                "say","tell","think","believe","claim","report","reply","ask","explain","suspect","realize"
            } and host.finite and host.finite["tag"] == "VBD" and sub.finite:
                if sub.finite["tag"] == "VBD" or form(sub.finite) in {"would","could","might","should"}:
                    for a in sub.unit["annotations"]:
                        if a["code"] == "J-032":
                            a.update(value="II",status="candidate",
                                     evidence="Finite projected by a past reporting clause; sequent tense is a possible interpretation")
                        elif a["code"].startswith("JT-"):
                            a.update(status="candidate", evidence=a["evidence"]+"; surface form may reflect backshift in reported discourse")
            if hint in {"csubj","csubjpass"}:
                host.note("D-032", sub.tokens, "Embedded subject clause", "candidate")
                host.note("D-012", sub.tokens, "A clause realizes Subject", "candidate")
                if sub.words[0]["start"] < host.words[0]["start"]:
                    # The rank-shifted Subject is wholly external to the host's
                    # owned words. Replace the provisional host-only onset.
                    replacements = {"C-001","C-002","C-003","C-004","C-005","C-012","C-013","D-011"}
                    host.unit["annotations"][:] = [a for a in host.unit["annotations"] if a["code"] not in replacements]
                    for code in ("C-001","C-003","C-004","C-012"):
                        host.note(code,sub.tokens,"Initial embedded clause occupies Subject and topical Theme","candidate")
                    host.note("C-002",host.tokens,"Host-clause remainder following embedded Theme","candidate")
                    if host.finite:
                        host.note("D-011",[*sub.tokens,host.finite],"Embedded Subject and overt Finite","candidate")
            if hint in {"ccomp","csubj","xcomp","relcl","advcl"} and host.subject and form(host.subject) == "it":
                if any(t["lemma"] == "be" for t in host.verbs):
                    first = form(sub.words[0])
                    focused = next((t for t in host.words if t["dep"] == "attr" and t["pos"] in NOMINAL),None)
                    if first in {"that","to","whether"} and parent_token["pos"] in {"ADJ","VERB","AUX"} and not focused:
                        host.note("D-033",[host.subject],"Anticipatory it with extraposed clause","candidate")
                    if first in {"that","who","which"} and (parent_token["pos"] in NOMINAL or focused):
                        host.note("C-018",host.tokens,"Cleft frame with focused complement and relative clause","candidate")
                        host.note("C-019",host.tokens,"Predicated Theme construction","candidate","predicated")
            if hint in {"csubj","csubjpass"} and form(sub.words[0]) in _WH and host.event and host.event["lemma"] == "be":
                host.note("C-017",sub.tokens,"Free relative subject in equative frame","candidate")
                host.note("C-019",sub.tokens,"Equative frame with nominalized WH subject","candidate","equative")
            if hint not in {"relcl","acl"} or parent_token["pos"] not in NOMINAL:
                continue
            lo, hi = sub.words[0]["start"], sub.words[-1]["end"]
            if "," in doc["text"][parent_token["end"]:lo] or hi <= lo:
                continue
            host.note("J-013",sub.words,"Embedded restrictive modifier of nominal group","candidate")
            for a in host.unit["annotations"]:
                if a["code"] not in {"C-001","C-003","C-004","C-005","C-012","C-013","D-012","D-011","J-001"}:
                    continue
                pieces = a.get("segments", [[a["start"],a["end"]]])
                if not any(x <= parent_token["start"] < y for x,y in pieces):
                    continue
                pieces = sorted([[x,y] for x,y in pieces] + [[lo,hi]])
                merged = [pieces[0]]
                for left,right in pieces[1:]:
                    if left <= merged[-1][1] or not doc["text"][merged[-1][1]:left].strip():
                        merged[-1][1] = max(merged[-1][1],right)
                    else:
                        merged.append([left,right])
                a.update(start=merged[0][0],end=merged[-1][1],segments=merged,status="candidate")
                a["evidence"] += f"; includes restrictive modifier {sub.unit['id']}"


# Social activity descriptions belong at passage rank. These lexical cues only
# propose candidates; users may instead provide externally known register facts.
_ACTIVITY_PATTERNS = {
    4:r"\b(?:this (?:happens|occurs) because|the reason (?:is|why)|this explains why)\b",
    5:r"\b(?:can be (?:classified|grouped|divided) into|(?:kinds|types|classes) of)\b",
    6:r"\b(?:inventory|items? (?:in stock|on hand)|there (?:are|were) (?:two|three|four|\d+))\b",
    7:r"\b(?:on (?:the|your) (?:left|right)|to the (?:north|south|east|west))\b",
    8:r"\b(?:the following (?:day|year)|by (?:Monday|Tuesday|Wednesday|Thursday|Friday)|meanwhile)\b",
    9:r"\b(?:once upon a time|one (?:winter|summer) night|long ago)\b",
    10:r"\b(?:curtain rises|exit stage|enters? stage|aside to the audience)\b",
    11:r"\b(?:in my experience|i remember when|when i was|happened to me)\b",
    12:r"\b(?:what matters to me|we value|i care about|i believe in)\b",
    13:r"\b(?:hold (?:it|this)|wait for my signal|on my signal|stand back)\b",
    14:r"\b(?:let['’]s work together|you take .{1,30} i(?:'ll| will)|we can do this together)\b",
    15:r"\b(?:step (?:one|two|three|[1-9])|first,? (?:open|connect|insert|measure|add|turn))\b",
    16:r"\b(?:must not|is prohibited|are required to|is forbidden)\b",
    17:r"\b(?:i recommend|you might (?:want|consider)|my advice|you should consider)\b",
    18:r"\b(?:buy now|sign up today|special offer|book your)\b",
    19:r"\b(?:a (?:major|key) (?:limitation|strength)|on the other hand|the main drawback)\b",
    20:r"\b(?:i argue that|my claim is|this supports the claim|the evidence suggests)\b",
}


def _register(doc: dict, settings: dict) -> None:
    """Record speaker configuration, supplied register values and local activity cues."""
    text = doc["text"]
    if not text:
        return
    if not isinstance(settings,dict):
        raise ValueError("register must be an object")
    permitted = {"field","tenor","mode","medium","interaction","activity"}
    unknown = settings.keys()-permitted
    if unknown:
        raise ValueError(f"Unknown register keys: {sorted(unknown)}")
    for name, n in {"field":1,"tenor":2,"mode":3,"medium":21,"interaction":22,"activity":0}.items():
        v = settings.get(name)
        if v is None:
            continue
        valid = {"medium":{"spoken","written"},"interaction":{"monologic","dialogic"},
                 "activity":{key("B",i) for i in range(4,21)}}.get(name)
        if not isinstance(v,str) or not v.strip() or valid and v not in valid:
            raise ValueError(f"Invalid register.{name}: {v!r}")
        item = add(doc,key("B",n) if n else v,0,len(text),f"User-supplied register.{name}","observed")
        item["value"] = v
    people = {u.get("speaker") for u in doc["units"] if u.get("speaker")}
    if "interaction" not in settings and len(people) > 1:
        add(doc,"B-022",0,len(text),"Multiple distinct speaker labels","inferred")["value"] = "dialogic"
    if "activity" in settings:
        return
    for p in doc.get("passages",[]):
        segment = text[p["start"]:p["end"]]
        for n, pattern in _ACTIVITY_PATTERNS.items():
            m = re.search(pattern,segment,re.I)
            if m:
                item = add(doc,key("B",n),p["start"],p["end"],"Possible social activity indicated by local wording","candidate")
                item.update(passage_id=p["id"],cue=[p["start"]+m.start(),p["start"]+m.end()])


_TONE = {1:1,2:2,3:3,4:4,5:5,13:6,53:7}
_KEY = {"D-022":{1:8,4:9,5:10,3:11,2:12},"D-024":{1:13,2:14},
        "D-023":{2:16,1:17},"D-025":{1:18,3:19,4:21}}


def _range(value: object, start: int, end: int, name: str) -> tuple[int,int]:
    """Validate supplied offsets before applying any label to the source text."""
    if (not isinstance(value,(list,tuple)) or len(value) != 2 or
        not all(type(x) is int for x in value) or not start <= value[0] < value[1] <= end):
        raise ValueError(f"{name} must be [start,end) inside {start}..{end}")
    return value[0],value[1]


def _prosody(doc: dict, supplied: list, clauses: dict[str, Clause]) -> None:
    """Use reported tone-group boundaries and observations from an external annotation.

    A tone group may cross a grammatical boundary or be smaller than a clause.
    KEY is only proposed if the words covered belong to exactly one clause.
    Actual scope of New may exceed the tonic segment; it is stored independently.
    """
    if not isinstance(supplied,list):
        raise ValueError("prosody must be a list of observations")
    from bisect import bisect_left
    tokens = sorted((t["start"],ident,t) for ident,c in clauses.items() for t in c.words)
    starts = [entry[0] for entry in tokens]
    for obs in supplied:
        if not isinstance(obs,dict):
            raise ValueError("Each prosody observation must be an object")
        start,end = _range([obs.get("start"),obs.get("end")],0,len(doc["text"]),"prosody")
        tone = obs.get("tone")
        if type(tone) is not int or tone not in _TONE:
            raise ValueError("prosody.tone must be 1,2,3,4,5,13 or 53")
        parts = {k:_range(obs[k],start,end,k) for k in ("tonic","given","new") if k in obs}
        provenance = obs.get("source","supplied annotation")
        if not isinstance(provenance,str) or not provenance.strip():
            raise ValueError("prosody.source must be a nonempty description when supplied")
        hypothetical = obs.get("basis","annotation") == "illustration"
        if obs.get("basis","annotation") not in {"annotation","illustration"}:
            raise ValueError("prosody.basis must be annotation or illustration")
        status = "candidate" if hypothetical else "observed"
        note = f"{provenance}; supplied tone {tone}"
        first_record = len(doc["annotations"])
        add(doc,key("R",_TONE[tone]),start,end,note,status)
        add(doc,"D-034",start,end,note,status)["value"] = str(tone)
        add(doc,"C-021",start,end,"Externally delimited tone group interpreted as information unit","inferred")
        if "given" in parts:
            add(doc,"C-022",*parts["given"],f"Supplied Given span: {provenance}",status)
        if "new" in parts:
            add(doc,"C-023",*parts["new"],f"Supplied New span: {provenance}",status)
        if "given" in parts or "new" in parts:
            add(doc,"C-026",start,end,"External information analysis aligned by offset with independent textual Theme analysis","inferred")
        left = max(0,bisect_left(starts,start)-1)
        covered = [(ident,t) for _,ident,t in tokens[left:bisect_left(starts,end)] if t["end"] > start]
        ids = {ident for ident,_ in covered}
        tonic = []
        if "tonic" in parts:
            a,b = parts["tonic"]
            tonic = [t for _,t in covered if t["start"] < b and t["end"] > a]
            lexical = [t for _,t in covered if t["pos"] in NOMINAL | {"VERB","ADJ","ADV","NUM"}]
            if lexical:
                code = "C-024" if lexical[-1] in tonic else "C-025"
                add(doc,code,a,b,"Tonic relative to final lexical item, subject to contextual exceptions","candidate")
        if len(ids) == 1:
            clause = clauses[next(iter(ids))]
            mood = next((a["code"] for a in clause.unit["annotations"] if a["code"] in _KEY),None)
            read = _KEY.get(mood,{}).get(tone)
            if mood == "D-024" and tone == 2 and any(form(t) in _WH for t in tonic):
                read = 15
            if mood == "D-025" and tone == 13 and any(form(t) in {"do","n't","not","don't"} for t in tonic):
                read = 20
            if read:
                add(doc,key("R",read),start,end,"Typical KEY association of supplied tone with inferred grammatical mood","candidate")
        for row in doc["annotations"][first_record:]:
            row.update(origin=obs.get("basis","annotation"), source=provenance, tone_group_span=[start,end])
            if hypothetical:
                row["status"] = "candidate"


def analyze(doc: dict, config: dict) -> None:
    """Annotate clause and discourse ranks in place; preserve raw text and all offsets.

    config.register optionally describes field/tenor/mode, medium, interaction,
    and activity. config.prosody may carry manual observations in document
    coordinates. Missing prosody is recorded once, outside the asserted labels.
    """
    clauses, previous_by_sentence = {}, {}
    unit_index = {u["id"]: u for u in doc["units"]}
    previous = None
    speakers = {p["speaker"].casefold() for p in doc["passages"] if p.get("speaker")}
    for unit in doc["units"]:
        if unit.get("kind") != "clause":
            continue
        c = Clause(unit,doc["text"])
        clauses[unit["id"]] = c
        if not c.words:
            continue
        previous_by_sentence.setdefault(unit["sentence_id"],previous)
        prior = previous_by_sentence[unit["sentence_id"]]
        addresses = detect_vocatives(c,speakers,prior)
        remaining = " ".join(form(t) for t in c.words if t["start"] not in c.address_starts)
        if addresses and not remaining:
            c.note("C-030",c.tokens,"Independent call: minor speech function (§4.6)","candidate")
            if not unit.get("parent_clause_id"):
                previous = unit
            nominal_groups(c,config.get("appraisal_lexicon"))
            continue
        phrases = _lexical_items(c)
        prefix,i = _onset(c,phrases)
        freedom = freedom_of(unit, unit_index, doc["text"])
        mood = _mood(c,i,prior,freedom)
        words = " ".join(form(t) for t in c.words)
        if (words in _MINOR or addresses and remaining in _MINOR | _CONT) and not c.finite:
            c.note("C-030",c.tokens,"Conventional greeting, call or brief response","candidate")
        else:
            _theme(c,prefix,i,mood,addresses)
        _modality(c,phrases,mood)
        _structure(c,mood,freedom)
        _functions(c,mood,prior)
        if not unit.get("parent_clause_id"):
            _response(c,prior)
            previous = unit
        nominal_groups(c,config.get("appraisal_lexicon"))
        phrase_groups(c)
        verbal_group(c,mood)
        for link in unit.get("verbal_complexes", []):
            if link.get("construction") != "single_verbal_group":
                members = [c.by_start[start] for start in link["secondary_words"]]
                c.note("J-024", members, "Non-finite secondary group in a verbal group complex (§8.5–8.8)",
                       "inferred", "nonfinite")
                c.note("J-023", [c.by_start[link["event_start"]]], "Event of the secondary verbal group")
        if c.subject and len(c.words) > 2 and c.subject["pos"] == "PRON" and c.words[0]["pos"] in NOMINAL | {"DET"}:
            head = next((t for t in c.words if t["dep"] in {"dislocated","npadvmod","dep"} and t["start"] < c.subject["start"]),None)
            if head and "," in doc["text"][head["end"]:c.subject["start"]]:
                c.note("C-020",c.nominal(head),"Left-dislocated nominal before a pronominal Subject","candidate")
    _boundaries(doc,clauses)
    # Record adjacent topical themes only where there is surface lexical continuity.
    previous_topic = None
    for unit in sorted(doc["units"],key=lambda u:u["start"]):
        if unit.get("parent_clause_id"):
            continue
        topical = next((a for a in unit["annotations"] if a["code"] == "C-003"),None)
        if not topical:
            continue
        words = {t["lemma"].lower() for t in unit["tokens"] if topical["start"] <= t["start"] < topical["end"]
                 and t["pos"] in {"NOUN","PROPN"}}
        if previous_topic and words & previous_topic[1]:
            edge(doc,"C-031",previous_topic[0],unit["id"],"Lexical recurrence across consecutive topical Themes",
                 "candidate",shared_lemmas=sorted(words & previous_topic[1]))
        previous_topic = unit["id"],words
    _register(doc,config.get("register",{}))
    supplied = config.get("prosody",[])
    _prosody(doc,supplied,clauses)
    if not supplied:
        doc.setdefault("warnings",[]).append({"type":"prosody_unobserved","systems":["R","C-021..026","D-034"],
                                             "reason":"No external tone-group or information-structure observations supplied."})
