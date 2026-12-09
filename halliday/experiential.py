"""English experiential analysis, following IFG4 chapter 5.

Dependencies locate grammatical realizations. Lexical frames propose a process
reading in context. The transitive and ergative functions are then assigned in
parallel (IFG4 Table 5-41). Sense order is a lexical prior only. No confidence
score here is a calibrated probability. Coordinates refer to the original text.
"""
from __future__ import annotations

import csv
import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Any

from .common import add, catalogue

Token = dict[str, Any]
DATA = Path(__file__).parent / "data"
MATERIAL, MENTAL, RELATIONAL, BEHAVIOURAL, VERBAL, EXISTENTIAL = [
    f"F-{n:03d}" for n in range(1, 7)
]

# These weak priors translate WordNet lexicographer-file numbers into plausible
# process regions. Distinct senses remain alternatives. Classes like possession
# explicitly allow both transfer and a static possessive configuration.
LEX_PRIORS = {
    "29": (BEHAVIOURAL, MATERIAL), "30": (MATERIAL,), "31": (MENTAL, MATERIAL),
    "32": (VERBAL, BEHAVIOURAL), "33": (MATERIAL,), "34": (MATERIAL, BEHAVIOURAL),
    "35": (MATERIAL,), "36": (MATERIAL,), "37": (MENTAL,), "38": (MATERIAL,),
    "39": (MENTAL, BEHAVIOURAL), "40": (MATERIAL, RELATIONAL),
    "41": (MATERIAL, VERBAL), "42": (RELATIONAL, EXISTENTIAL), "43": (MATERIAL,),
}


def indexed(groups: dict[str, str]) -> dict[str, str]:
    """Expand compact delimited lemma inventories into immutable-by-convention lookups."""
    return {word: code for code, words in groups.items() for word in words.split()}


MENTAL_SUB = indexed({
    "F-013": "see perceive hear notice detect discern glimpse overhear sense smell taste feel recognize spot",
    "F-014": "think understand know believe suppose expect doubt remember recall forget imagine conceive comprehend infer guess consider assume predict realize recognise recognize appreciate wonder calculate hypothesize learn mean puzzle convince remind",
    "F-015": "want wish desire intend hope crave prefer long yearn plan decide resolve tempt",
    "F-016": "like love adore hate detest enjoy fear dread regret miss mind dislike respect cherish resent admire appreciate delight please annoy depress bore interest alarm horrify amuse startle astonish frighten surprise shock sadden disgust fascinate calm worry offend trouble upset",
})
IMPINGE = set("please annoy depress bore interest alarm horrify amuse startle astonish frighten surprise shock sadden disgust fascinate offend puzzle convince remind tempt delight".split())
BEHAVIOUR = set("laugh smile frown grin weep sob cough hiccup sigh breathe yawn snore sleep sneeze blink twitch shiver tremble stare gaze listen watch dream pant nod wince faint blush".split())
VERBALS = set("say tell ask speak talk announce report state claim remark explain indicate suggest argue whisper promise demand reply answer order request command shout reveal confess concede respond quote write describe mention praise blame insult criticize criticise accuse scold thank congratulate rebuke".split())
TARGET = set("praise blame insult criticize criticise accuse scold thank congratulate rebuke".split())
TRANSFER = set("give send lend hand pass award bring offer pay sell show mail teach supply donate".split())
CREATE = set("build create construct compose invent produce assemble forge generate manufacture write draw design bake print compile carve erect establish devise".split())
CLIENT = CREATE | {"make", "cook", "sew", "fetch", "buy"}
BE = {"be", "become", "seem", "remain", "appear", "stay", "get", "turn", "grow", "look", "sound", "smell", "taste", "feel"}
REPRESENT = {"represent", "symbolize", "symbolise", "embody", "signify", "denote", "constitute", "equal", "mean"}
POSSESS = {"have", "own", "possess", "lack", "belong", "contain", "comprise", "include"}
WEATHER = {"rain", "drizzle", "snow", "hail", "thunder", "pour", "sleet", "lighten"}
CAUSAL_REL = {"cause", "necessitate", "entail", "precede", "predate", "outnumber",
              "resemble", "span", "coincide", "exceed"}
PRACTICAL = {"measure", "weigh", "collect", "record", "sample", "count", "check",
             "test", "assay", "weave", "pack", "fill", "place", "set", "remove",
             "select", "fix", "add", "mix", "wash", "load", "stir", "insert", "lift"}
ASSIGN = {"elect", "appoint", "name", "declare", "pronounce", "designate"}
ROLES = {"leader", "captain", "director", "president", "winner", "treasurer", "secretary",
         "teacher", "manager", "owner", "chair", "chairperson", "name"}
COLOURS = {"red", "blue", "green", "yellow", "black", "white", "brown", "purple", "orange", "grey", "gray"}
COGNATE = {"sing": {"song", "anthem"}, "dance": {"dance", "waltz"}, "play": {"game", "tennis", "chess"},
           "fight": {"fight", "battle"}, "take": {"walk", "look", "nap", "bath", "break"},
           "make": {"decision", "attempt", "move"}, "give": {"sigh", "smile"}, "run": {"race"}}
SCOPES = {"cross", "traverse", "climb", "enter", "leave", "round", "scale", "skirt"}
MATERIAL_FINE = indexed({
    "F-036": "heat cool warm burn boil melt freeze harden soften vaporize thaw solidify",
    "F-037": "crack shatter smash break tear repair split fracture crush mend shred",
    "F-038": "polish rub scrub wipe scrape clean sand buff",
    "F-039": "expand shrink enlarge swell lengthen shorten thin widen stretch narrow",
    "F-040": "bend twist curl fold flatten shape straighten deform distort",
    "F-041": "age ripen mature decay rot",
    "F-042": "decrease increase strengthen weaken accelerate intensify diminish raise reduce",
    "F-043": "darken redden whiten blacken bleach dye color colour fade paint",
    "F-044": "illuminate brighten shine glow light flash",
    "F-045": "ring rumble rattle buzz chime resonate clang whistle",
    "F-046": "coat wrap peel uncover cover unwrap seal",
    "F-047": "gut pit core hollow",
    "F-048": "hit tap slap strike push pull kick tap pat touch press knock",
    "F-049": "open close shut lock unlock unfasten",
    "F-050": "operate work start stop function fail pump",
    "F-051": "give buy sell lend loan send steal receive offer take allocate award transfer",
    "F-052": "join combine separate detach attach connect disconnect unite disperse mix",
    "F-053": "roll spin walk crawl jump run stride swim slide tumble hop fly flow rotate",
    "F-054": "enter leave approach arrive bring return go come depart move travel cross fall rise carry transport",
})
HUMANS = set("me you him her us them whom teacher student pupil doctor nurse worker child colleague partner friend manager technician assistant team staff class people crew passenger audience visitor client customers parents children".split())
HUMANS.update("guest deckhand curator mechanic engineer cook apprentice captain sailor witness neighbour neighbor".split())
TOOLS = set("sensor probe hammer knife fork spoon screwdriver key brush pen pencil machine microscope telescope tool ruler pliers shovel wrench camera instrument scale thermometer pump gauge".split())
TIME = set("monday tuesday wednesday thursday friday saturday sunday morning evening afternoon night noon midnight dawn dusk lunch breakfast dinner winter summer spring autumn fall january february march april may june july august september october november december today tomorrow yesterday weekend".split())
DURATION = set("second minute hour day week month year decade century fortnight moment".split())
DISTANCE = set("metre meter mile inch kilometre kilometer foot feet yard centimetre centimeter".split())
NUM = set("one two three four five six seven eight nine ten eleven twelve half several many all few every each".split())
NP_POS = {"NOUN", "PROPN", "PRON", "NUM"}
PREPS = set("in on at from toward towards into onto across by with near before after during for around under above between beyond without about despite like as of to via through over along off behind beside underneath".split())
CLAUSE_DEPS = {"acl", "relcl", "advcl", "ccomp", "xcomp", "parataxis", "csubj", "acl:relcl"}


@lru_cache(maxsize=1)
def lexical_priors() -> dict[str, tuple[int, tuple[str, ...]]]:
    """Load ordered WordNet verb classes once per process; propagate malformed-file errors."""
    with (DATA / "wordnet_verbs.tsv").open(encoding="utf-8", newline="") as handle:
        return {r["lemma"]: (int(r["sense_count"]), tuple(r["lexfiles"].split(",")))
                for r in csv.DictReader(handle, delimiter="\t")}


@lru_cache(maxsize=1)
def irregular_lemmas() -> dict[str, list[str]]:
    """Reach for the WordNet exception index only when a predicted verb lemma is unknown."""
    values: dict[str, list[str]] = defaultdict(list)
    with (DATA / "wordnet_verb_exceptions.tsv").open(encoding="utf-8", newline="") as src:
        for row in csv.DictReader(src, delimiter="\t"):
            values[row["form"]].extend(row["lemmas"].split(","))
    return values


def lemma(token: Token | None) -> str:
    """Case-normalized lemma; tolerate token dictionaries from the lightweight backend."""
    if not token:
        return ""
    base = str(token.get("lemma") or token["text"]).lower()
    if token.get("pos") == "VERB" and base not in lexical_priors():
        # Some model lemmas carry an extra consonant/e (e.g. gutted -> gutte).
        # Only accept a repair present in WordNet; preserve model tokens verbatim.
        form = token["text"].lower()
        stem = form[:-2] if form.endswith("ed") else form[:-3] if form.endswith("ing") else ""
        stems = [stem[:-1]] if len(stem) > 2 and stem[-1] == stem[-2] else []
        for candidate in irregular_lemmas().get(form, []) + stems + [stem, stem + "e"]:
            if candidate and candidate in lexical_priors():
                return candidate
    return base


class Frame:
    """Local syntax and spans for one process, retaining absolute document offsets.

    A head can have subordinate-clause children which belong to another unit. Only
    local tokens contribute to a span, and embedded predicates are not folded
    into a participant by default.
    """

    def __init__(self, unit: dict, text: str) -> None:
        self.u = unit
        self.text = text
        self.tokens = unit["tokens"]
        self.by_start = {t["start"]: t for t in self.tokens}
        self.index = {t["start"]: i for i, t in enumerate(self.tokens)}
        self.children: dict[int, list[Token]] = defaultdict(list)
        for token in self.tokens:
            if token.get("head") != token["start"]:
                self.children[token.get("head", -1)].append(token)
        self.root = self._root()
        self.used: list[tuple[int, int]] = []
        self.process_status = "candidate"
        self.weak = not any(t.get("dep", "").lower() not in {"", "dep"} for t in self.tokens)

    def _root(self) -> Token | None:
        """Prefer the specified unit head, then a root or externally governed verb."""
        for key in ("root_start", "predicate_start", "head_start"):
            t = self.by_start.get(self.u.get(key))
            if t and t.get("pos") in {"VERB", "AUX"}:
                return t
        verbs = [t for t in self.tokens if t.get("pos") in {"VERB", "AUX"}
                 and t.get("dep", "").lower() not in {"aux", "auxpass", "aux:pass"}]
        roots = [t for t in verbs if t.get("dep", "").lower() == "root"
                 or t.get("head") not in self.by_start or t.get("head") == t["start"]]
        return next(iter(roots or verbs), None)

    def child(self, head: Token | None, *deps: str) -> Token | None:
        """Get the first local dependent from a caller-specified relation set."""
        if head:
            return next((t for t in self.children[head["start"]]
                         if t.get("dep", "").lower() in deps), None)
        return None

    def span(self, token: Token | None, phrase: bool = True) -> tuple[int, int] | None:
        """Get the contiguous functional core; stop at clauses, PP attachments and gaps."""
        if not token:
            return None
        if not phrase:
            return token["start"], token["end"]
        todo = [token]
        seen = {token["start"]}
        deps = {"det", "amod", "compound", "nummod", "poss", "case", "quantmod",
                "advmod", "predet", "flat", "name", "fixed", "appos", "prt"}
        while todo:
            for child in self.children[todo.pop()["start"]]:
                if child["start"] not in seen and child.get("dep", "").lower() in deps:
                    seen.add(child["start"])
                    todo.append(child)
        left = right = self.index[token["start"]]
        while (left and self.tokens[left - 1]["start"] in seen and
               not self.text[self.tokens[left - 1]["end"]:self.tokens[left]["start"]].strip()):
            left -= 1
        while (right + 1 < len(self.tokens) and self.tokens[right + 1]["start"] in seen and
               not self.text[self.tokens[right]["end"]:self.tokens[right + 1]["start"]].strip()):
            right += 1
        return self.tokens[left]["start"], self.tokens[right]["end"]

    def mark(self, code: str, evidence: str, token: Token | None = None, *,
             status: str = "inferred", span: tuple[int, int] | None = None,
             phrase: bool = False, alternatives: list[str] | None = None, value: str | None = None) -> dict | None:
        """Emit an anchored category; repeated calls for the same code/span are avoided."""
        where = span or self.span(token or self.root, phrase)
        if not where:
            return None
        if any(a["code"] == code and (a["start"], a["end"]) == where for a in self.u["annotations"]):
            return None
        row = add(self.u, code, *where, evidence, status, alternatives)
        if value is not None:
            row["value"] = value
        return row

    def role(self, code: str, token: Token | None, reason: str,
             erg: str | None = None, *, provisional: bool = False,
             span: tuple[int, int] | None = None) -> None:
        """Attach the role and its possible ergative counterpart to the same NP."""
        where = span or self.span(token)
        if not where:
            return
        self.used.append(where)
        status = "candidate" if provisional or self.weak or self.process_status == "candidate" else "inferred"
        self.mark(code, reason, span=where, status=status)
        if erg:
            self.mark(erg, "Table 5-41 correspondence with " + code + ". " + reason,
                      span=where, status=status)

    def pp(self, preposition: Token) -> tuple[tuple[int, int], Token | None]:
        """Get an adposition plus its NP, allowing whitespace-preserving native offsets."""
        obj = self.child(preposition, "pobj", "obj", "pcomp")
        if not obj:
            tail = self.tokens[self.index[preposition["start"]] + 1:]
            for token in tail:
                if token.get("pos") in NP_POS:
                    obj = token
                    break
                if token.get("pos") not in {"DET", "ADJ", "NUM", "ADV"}:
                    break
        extent = self.span(obj) if obj else None
        return (preposition["start"], extent[1] if extent else preposition["end"]), obj

    def arguments(self) -> tuple[Token | None, Token | None, Token | None]:
        """Match grammatical dependents; local order is only used with weak parses."""
        s = self.child(self.root, "nsubj", "nsubjpass", "nsubj:pass", "csubj")
        o = self.child(self.root, "dobj", "obj", "attr", "acomp", "oprd")
        indirect = self.child(self.root, "dative", "iobj")
        if lemma(self.root) == "paint" and lemma(o) in COLOURS:
            nominal = self.child(o, "nmod", "compound")
            if nominal and nominal.get("pos") in NP_POS:
                o = nominal
        if indirect and indirect.get("pos") == "ADP":
            indirect = self.pp(indirect)[1]
        if lemma(self.root) in TRANSFER and not o:
            promoted = [t for t in self.children[self.root["start"]]
                        if t.get("dep") in {"nsubjpass", "nsubj:pass"}]
            # Fig. 2-13 has a topicalized Goal and promoted Recipient before
            # one receptive predicate. Some English models label both nsubjpass.
            if len(promoted) == 2 and promoted[1]["start"] < self.root["start"]:
                first, last = promoted
                if (last.get("ent_type") == "PERSON" or lemma(last) in HUMANS |
                        {"sister", "brother", "mother", "father", "aunt", "uncle", "cousin"}):
                    s, o = last, first
        if self.weak and self.root:
            before = self.tokens[:self.index[self.root["start"]]]
            after = self.tokens[self.index[self.root["start"]] + 1:]
            if not s:
                s = next((t for t in reversed(before) if t.get("pos") in NP_POS
                          and t.get("dep") not in {"pobj", "obl"}), None)
            if not o:
                for t in after:
                    if t.get("pos") in {"ADP", "PUNCT", "SCONJ", "VERB"}:
                        break
                    if t.get("pos") in NP_POS or (lemma(self.root) in BE and t.get("pos") == "ADJ"):
                        o = t
                        break
        return s, o, indirect

    def assigned(self, obj: Token | None) -> Token | None:
        """Retrieve a secondary predicative, including 'appoint someone as chair'."""
        result = self.child(self.root, "oprd", "acomp")
        if result and result != obj:
            return result
        prep = next((t for t in self.children[self.root["start"]]
                     if lemma(t) == "as" and t.get("dep") == "prep"), None)
        return self.pp(prep)[1] if obj and prep and lemma(self.root) in ASSIGN else None


def ordered_priors(key: str) -> tuple[list[str], str]:
    """Map every attested verb lexfile, retaining rank without inventing frequencies."""
    record = lexical_priors().get(key)
    if not record:
        return [], ""
    count, classes = record
    codes = list(dict.fromkeys(code for c in classes for code in LEX_PRIORS[c]))
    return codes, f"WordNet 3.0 '{key}', {count} senses; ordered lexfiles {','.join(classes)}."


def lexical_key(f: Frame, overrides: dict) -> str:
    """Find adjacent multiword entries or a syntactically linked separated particle.

    The span of the process remains anchored on the lexical head. Matched words
    are recorded in evidence; separable English particles need not be adjacent.
    """
    root = f.root
    v = lemma(root)
    tail = f.tokens[f.index[root["start"]] + 1:]
    keys = [v]
    words = [v]
    end = root["end"]
    for tok in tail[:7]:
        if f.text[end:tok["start"]].strip() or tok.get("pos") == "PUNCT":
            break
        words.append(tok["text"].lower())
        key = " ".join(words)
        if key in overrides or key in lexical_priors():
            keys.append(key)
        end = tok["end"]
    particle = f.child(root, "prt")
    if particle:
        key = v + " " + lemma(particle)
        if key in overrides or key in lexical_priors():
            keys.append(key)
    return max([key for key in keys if key in overrides] or keys, key=lambda key: len(key.split()))


def select_process(f: Frame, obj: Token | None, children: list[dict],
                   overrides: dict) -> tuple[str | None, list[str], str, str]:
    """Rank process types from construction plus lemma, keeping lexical alternatives.

    Overrides take precedence, including over common constructions. Lexical-only
    readings are always candidates. Unknown predicates remain unresolved.
    """
    v = lemma(f.root)
    key = lexical_key(f, overrides)
    prior, source = ordered_priors(key)
    if key in overrides or v in overrides:
        selected = overrides[key if key in overrides else v]
        return (selected[0], selected[1:], "User process_lexicon: " + key, "candidate")
    d = lambda *deps: f.child(f.root, *deps)
    passive = bool(d("nsubjpass", "nsubj:pass", "auxpass", "aux:pass"))
    adjective = obj and obj.get("pos") == "ADJ"
    complement = bool(children and any(c.get("relation_hint") in {"ccomp", "xcomp"} for c in children))
    specific = True
    if (v in {"be", "arise", "remain", "exist", "appear", "occur", "follow", "come", "live", "stand"}
            and d("expl")) or (v == "exist" and not obj):
        p, why = EXISTENTIAL, "Existential frame with expletive there or intransitive exist."
    elif v in {"make", "have", "get", "let"} and complement and not passive:
        child_head = next((t for c in children if c.get("relation_hint") in {"xcomp", "ccomp"}
                           for t in c["tokens"] if t["start"] == c.get("root_start")), None)
        if v == "make" and child_head and child_head.get("pos") == "ADJ":
            p, why = RELATIONAL, "Attribute assigned to an overt participant in a small-clause complement."
        else:
            p = MENTAL if lemma(child_head) in MENTAL_SUB else MATERIAL
            why = "Complex causative with an inner sensing or doing predicate; compare group-complex analysis."
    elif v == "make" and f.assigned(obj):
        p, why = RELATIONAL, "Causative make with an assigned predicative complement."
    elif v in ASSIGN and f.assigned(obj):
        p, why = RELATIONAL, "Identity/attribute assigned by an external participant."
    elif v in BE and (adjective or d("attr", "acomp") or v in {"be", "become", "seem", "remain"}):
        p, why = RELATIONAL, "Copular/linking predicate and nominal, adjectival or circumstantial complement."
    elif v == "have" and lemma(obj) in {"shower", "meal", "lunch", "dinner", "bath", "walk", "drink", "break"}:
        p, why = MATERIAL, "Light have with an activity noun; possessive analysis remains a lexical alternative."
    elif v in POSSESS:
        p, why = RELATIONAL, "Lexical possession, composition or inclusion frame."
    elif v in CAUSAL_REL or (key in {"result in", "result from", "depend on", "hinge on", "lead to"}
                              and not (d("nsubj") or {}).get("ent_type") == "PERSON"):
        p, why = RELATIONAL, "The predicate itself realizes a circumstantial relation (Table 5-20)."
    elif v == "mean" and complement:
        p, why = VERBAL, "Meaning communicated in a clausal complement."
    elif v in REPRESENT:
        p, why = RELATIONAL, "Representational or equative predicate."
    elif v in VERBALS and (v != "write" or complement or lemma(obj) in {"letter", "message", "email", "note"}):
        p, why = VERBAL, "Communication predicate with permitted Sayer, Target, Verbiage or projection."
    elif v in BEHAVIOUR and (v != "watch" or not complement):
        p, why = BEHAVIOURAL, "Behavioural predicate denoting an overt physiological or perceptual activity."
    elif v in MENTAL_SUB:
        p, why = MENTAL, "Sensing predicate in a possible Senser–Phenomenon frame."
    elif v == "look" and any(lemma(t) == "at" for t in f.tokens):
        p, why = BEHAVIOURAL, "Directed looking with an at-phrase."
    elif v in MATERIAL_FINE or v in CREATE or v in TRANSFER or v in COGNATE or v in SCOPES or v in PRACTICAL or (v == "make" and (obj or complement)):
        p, why = MATERIAL, "Doing/happening lexical frame, subject to affectedness and result in context."
    else:
        p, why, specific = (prior[0] if prior else None), source or "Unlisted predicate.", False
    if not p:
        return None, [], why, "undetermined"
    alternatives = [c for c in prior if c != p]
    if p == RELATIONAL and v in {"appear", "become", "get", "look", "feel"}:
        alternatives = list(dict.fromkeys(alternatives + [MATERIAL, MENTAL]))
    # Productive metaphor, personification and polysemy remain open beyond the dictionary.
    strong = specific and ((p == EXISTENTIAL and bool(d("expl"))) or
                            (p == RELATIONAL and v == "be" and bool(d("attr", "acomp"))) or
                            (p == VERBAL and (complement or v in {"say", "tell"})) or
                            (p == MATERIAL and (passive or (obj and v in MATERIAL_FINE))))
    if key != v and specific and key not in overrides and v not in (CAUSAL_REL | {"be", "become", "remain", "seem"}) and key not in {
            "result in", "result from", "depend on", "hinge on", "lead to"}:
        # The base verb of "look up"/"make out"/"give up" is often misleading.
        if prior:
            p = prior[0]
            alternatives = list(dict.fromkeys(prior[1:] + ([MATERIAL] if p != MATERIAL else [])))
            strong, why = False, "Verb-particle lexical entry takes precedence over bare lemma."
    return p, alternatives, why + (" " + source if source and specific else ""), "inferred" if strong else "candidate"


def process_details(f: Frame, p: str, s: Token | None, o: Token | None,
                    children: list[dict], overrides: dict) -> str | None:
    """Choose licensed delicacy axes and return the selected relational matrix cell."""
    v = lemma(f.root)
    def detail(code: str, rationale: str, alternatives: list[str] | None = None, value: str | None = None) -> None:
        """Subtyping of a lexically possible process remains an analysis candidate."""
        f.mark(code, rationale, status="candidate", alternatives=alternatives, value=value)
    if p == MATERIAL:
        fine = MATERIAL_FINE.get(v)
        if v == "run" and lemma(s) in {"pump", "machine", "engine", "motor", "program", "programme"}:
            fine = "F-050"
        if v in CREATE or (v == "make" and o and not children):
            detail("F-008", "Creation reading: referent may come into being through this process.")
        if fine:
            detail("F-009", "Transformation/continuation reading of the material predicate.")
            detail(fine, "Lexical outcome region; confirm that the contextual sense has this result.")
            if fine in {"F-051", "F-052"}:
                outcome = "F-011"
            elif fine in {"F-053", "F-054"}:
                outcome = "F-012"
            else:
                outcome = "F-010"
            detail(outcome, "Higher material outcome region licensed by " + fine)
    elif p == MENTAL:
        subtype = MENTAL_SUB.get(v)
        if v == "see" and lemma(o) in {"point", "reason", "problem", "meaning", "difference"}:
            subtype = "F-014"
        if v == "feel" and lemma(o) in {"fear", "love", "anger", "joy", "pain"}:
            subtype = "F-016"
        if subtype:
            detail(subtype, "Typical sensing sense with a contextual object check.")
            detail("F-018" if v in IMPINGE else "F-017", "Lexical direction of sensing (Table 5-9).")
        clausal = [c for c in children if c.get("relation_hint") in {"ccomp", "xcomp"}]
        if clausal and v in {"regret", "resent", "notice", "forget", "remember", "realize"} and any(
                any(lemma(t) == "that" for t in c["tokens"]) for c in clausal):
            if subtype:
                fact = f.mark("F-021", "Factive embedding candidate; inspect presupposition in context.", status="candidate")
                if fact and subtype in {"F-014", "F-015"}:
                    fact["system_path"] = catalogue()["F-021"]["other_paths"][0]
        elif clausal and subtype == "F-013" and any(
                any(t.get("tag") in {"VBG", "VB"} for t in c["tokens"]) for c in clausal):
            detail("F-020", "Perception with an embedded activity candidate.")
        elif o and not clausal:
            detail("F-019", "Nominal realization of the phenomenon.")
    elif p == RELATIONAL:
        prep = f.child(f.root, "prep")
        secondary = f.assigned(o)
        assigned = bool(s and o and secondary and (v in ASSIGN or v == "make"))
        # Definite NPs can also be attributes; do not treat definiteness as decisive.
        os = f.span(o)
        otext = f.text[slice(*os)].lower() if os else ""
        ss = f.span(s)
        stext = f.text[slice(*ss)].lower() if ss else ""
        possessive = bool(re.search(r"(?:['’]s|\b(?:mine|yours|hers|ours|theirs|his|whose))$", otext))
        temporal = (lemma(s) in TIME and o and (lemma(o) in TIME | DURATION |
                    {"date", "occasion", "deadline", "time"} or o.get("ent_type") in {"DATE", "TIME"}))
        if v in POSSESS or possessive:
            dimension, column = "F-024", 2
        elif (v in BE and not o and prep) or temporal or v in CAUSAL_REL or v in {"result", "depend", "hinge", "lead"}:
            dimension, column = "F-023", 1
        else:
            dimension, column = "F-022", 0
        identifying = bool(v in REPRESENT or v in CAUSAL_REL or v in {"lead", "result"} or (assigned and (v in ASSIGN or
                           (secondary.get("pos") in NP_POS and lemma(secondary) in ROLES and v == "make")))
                           or (v == "be" and possessive)
                           or (v in BE and o and (o.get("pos") == "PROPN"
                               or (otext.startswith("the ") and stext.startswith(("the ", "this ", "that ", "which ", "who ")))
                               or (otext.startswith("the ") and lemma(o) in ROLES and s and s.get("pos") == "PROPN")
                               or temporal)))
        detail(dimension, "Relational type inferred from copular/lexical construction.")
        mode = "F-026" if identifying else "F-025"
        detail(mode, "Identification/attribution hypothesis using complement, referential cues and lexical frame.",
               ["F-025" if identifying else "F-026"] if v == "be" and o and o.get("pos") != "ADJ" else None)
        matrix = f"F-{55 + 2 * column + int(identifying):03d}"
        cell = f.mark(matrix, "Intersection of " + dimension + " and " + mode, status="candidate")
        if cell:
            cell["derived_from"] = [dimension, mode]
        attribute = secondary if assigned else o
        if not identifying and attribute and dimension == "F-022":
            pos = attribute.get("pos")
            value = "quality" if pos == "ADJ" else "entity" if pos in NP_POS else None
            f.mark("F-027", "Attribute realization: " + str(pos), span=f.span(attribute),
                   status="candidate" if value else "undetermined", value=value)
        if matrix == "F-055" and v in {"be", "become", "remain", "turn", "grow", "get"}:
            detail("F-028", "Lexical phase of intensive attribution: " + v, value="neutral" if v == "be" else "phased")
        return matrix
    elif p == BEHAVIOURAL:
        detail("F-032", "Behaviour candidate; physiological and expressive acts grade into other processes.")
    elif p == VERBAL:
        if v in TARGET or v in {"talk", "speak", "converse", "chat"}:
            detail("F-033", "Targeting frame." if v in TARGET else "Talking frame.")
        if v in {"say", "tell", "report", "order", "command", "request", "quote", "indicate"}:
            detail("F-034", "Possible verbal projection or reported proposal; scope is evaluated separately.")
    elif p == EXISTENTIAL:
        detail("F-035", "Realization has expletive there." if f.child(f.root, "expl") else "Lexical existence frame.")
    return None


def assign_roles(f: Frame, p: str, s: Token | None, o: Token | None,
                 indirect: Token | None, matrix: str | None,
                 children: list[dict], previous_text: str) -> None:
    """Interpret subject and object through the selected frame before mapping to Table 5-41.

    Passives exchange grammatical realization, not experiential roles. For a
    Target-verbal clause the Medium can be Target; a Sayer in a talking clause
    can itself be Medium. Cognate objects, ranges and secondary results are kept
    distinct from an affected Goal.
    """
    v = lemma(f.root)
    passive = f.child(f.root, "nsubjpass", "nsubj:pass", "auxpass", "aux:pass") is not None
    by = next((t for t in f.children[f.root["start"]] if lemma(t) == "by" and t.get("pos") == "ADP"), None)
    agent = f.pp(by)[1] if by and passive else None
    if agent and lemma(agent) in {"hand", "machine", "mistake", "accident", "chance", "train", "bus"}:
        # English dependency models often mark every receptive by-phrase as
        # agent. "By hand/by train" are realizations of manner/means.
        f.mark("H-006", "Idiomatic non-agentive by-phrase in a passive.", span=f.pp(by)[0],
               status="candidate", alternatives=["H-007"] if lemma(agent) in {"mistake", "accident", "chance"} else None)
        f.used.append(f.pp(by)[0])
        agent = None
    if by and agent:
        f.used.append(f.pp(by)[0])
    actor, patient = (agent, s) if passive else (s, o)
    causative = v in {"make", "let", "have", "get"} and any(
        c.get("relation_hint") in {"xcomp", "ccomp"} for c in children)
    affected = False
    medium = False
    if p == MATERIAL:
        kind = "G-002"
        if patient and lemma(patient) in COGNATE.get(v, ()):
            kind = "G-004"
        elif v in SCOPES:
            kind = "G-003"
        converted = bool(patient and kind == "G-002")
        # In "Anna was given a book" the grammatical subject is Recipient. A true
        # direct object remains in the receptive clause.
        if passive and o and v in TRANSFER:
            f.role("G-005", s, "Promoted Recipient with separate material goods.", "I-004",
                   provisional=True)
            patient, kind, converted = o, "G-002", True
        f.mark("F-007", "Material configuration with or without an identified Goal.",
               status="candidate", value="transitive" if converted else "intransitive")
        if lemma(s) == "it" and v in WEATHER and not o:
            f.mark("I-005", "Participantless meteorological event; dummy it has only interpersonal/textual function.",
                   status="candidate")
            return
        if causative:
            f.role("G-008", actor, "Causative predicate introduces the Initiator of an inner process.",
                   "I-011", provisional=True)
        else:
            f.role("G-001", actor, "Participant that brings about or undergoes the happening.",
                   "I-002" if converted or passive else "I-001")
        stranded = next((t for t in f.children[f.root["start"]] if
                         t.get("pos") == "ADP" and t.get("dep") == "prep" and
                         not f.child(t, "pobj", "pcomp")), None)
        if passive and stranded and lemma(stranded) in {"in", "on", "at", "over"}:
            f.mark("I-010", "Passive and stranded locative preposition; subject may be circumstantial.",
                   status="candidate")
            f.role("H-004", patient, "Promoted location in a possible circumstantial receptive.",
                   provisional=True)
        elif patient:
            f.role(kind, patient, "Affected/created entity." if kind == "G-002" else
                   "Lexical frame licences a scope reading; test affectedness.",
                   "I-001" if kind == "G-002" else "I-003", provisional=kind != "G-002")
        if indirect and (v in TRANSFER or v in CLIENT):
            f.role("G-005" if v in TRANSFER else "G-006", indirect,
                   "Indirect participant of a goods transfer or service frame.", "I-004")
        result = f.child(f.root, "oprd", "acomp")
        direct = f.child(f.root, "dobj", "obj")
        if not result and v == "paint" and o != direct and lemma(direct) in COLOURS:
            result = direct
        if result and o and result != o:
            f.role("G-007", result, "Secondary predicate describes the result for the affected entity.",
                   provisional=True)
        affected, medium = converted or causative, bool(s)
    elif p == MENTAL:
        if causative:
            f.role("G-011", actor, "Outer inducing agency in a causative sensing frame.", "I-002", provisional=True)
            if actor:
                f.role("I-011", actor, "Possible second-order agency in inducing the inner process.", provisional=True)
            return
        reverse = v in IMPINGE
        senser, phenomenon = (patient, actor) if reverse else (actor, patient)
        f.role("G-009", senser, "Participant construed as sensing the experience.", "I-001")
        f.role("G-010", phenomenon, "Sensory, cognitive, desired or emotive phenomenon.",
               "I-002" if reverse else "I-003")
        affected, medium = reverse, bool(senser)
    elif p == VERBAL:
        targeted = v in TARGET
        recipient = indirect
        if v in {"tell", "ask", "order", "command", "thank"} and patient and not recipient and not targeted:
            if (lemma(patient) in HUMANS or patient.get("ent_type") == "PERSON" or
                    (children and patient.get("pos") == "PROPN") or passive):
                recipient, patient = patient, o if passive else None
        f.role("G-022", actor, "Source of the symbolic exchange.", "I-002" if targeted else "I-001")
        f.role("G-023", recipient, "Addressee identified by grammatical/lexical frame.", "I-004")
        f.role("G-025" if targeted else "G-024", patient,
               "Entity verbally targeted." if targeted else "Nominal wording, message or topic.",
               "I-001" if targeted else "I-003", provisional=bool(patient and not targeted))
        affected, medium = targeted, bool(actor)
    elif p == BEHAVIOURAL:
        f.role("G-020", actor, "Participant enacting the behaviour.", "I-001")
        if patient and (lemma(patient) == v or lemma(patient) in {"sigh", "smile", "laugh", "breath", "dream"}):
            f.role("G-021", patient, "Cognate nominal realization of the behaviour.", "I-003")
        stranded = next((t for t in f.children[f.root["start"]] if t.get("dep") in {"prep", "prt"}
                         and lemma(t) in {"in", "on", "at"} and not f.child(t, "pobj", "pcomp")), None)
        if passive and stranded:
            f.mark("I-010", "Stranded preposition with receptive behavioural process.", status="candidate")
            f.role("H-004", patient, "Promoted location in a circumstantial receptive.", provisional=True)
        medium = bool(s)
    elif p == EXISTENTIAL:
        entity = o if f.child(f.root, "expl") and o else s
        if entity and lemma(entity) != "there":
            f.role("G-026", entity, "Entity whose existence is introduced.", "I-001")
            medium = True
    elif p == RELATIONAL:
        assigned = f.assigned(o)
        small = next((c for c in children if c.get("relation_hint") in {"ccomp", "xcomp"}
                      and any(t["start"] == c["root_start"] and t.get("pos") == "ADJ" for t in c["tokens"])), None)
        if matrix == "F-055" and v == "make" and small and actor:
            f.role("G-018", actor, "Attributor in a complex causative adjectival construction.",
                   "I-002", provisional=True)
            f.mark("F-031", "Assigned quality is realized in a small clause.", status="candidate", value="assigned")
            inner = Frame(small, f.text)
            quality = inner.by_start[small["root_start"]]
            bearer = inner.child(quality, "nsubj")
            inner.role("G-012", bearer, "Carrier of assigned quality (parent make).", "I-001", provisional=True)
            inner.role("G-013", quality, "Assigned quality in the parent make-construction.", "I-003", provisional=True)
            f.mark("I-006", "Explicit external Attributor in causative quality assignment.", status="candidate")
            if not passive:
                f.mark("I-007", "Operative realization of the external assignment.", status="candidate")
            return
        if matrix in {"F-055", "F-056"} and assigned and (v in ASSIGN or v == "make") and o and o != assigned:
            f.role("G-019" if matrix == "F-056" else "G-018", actor,
                   "Explicit external assigner/attributor.", "I-002", provisional=True)
            s, o, affected = o, assigned, True
        else:
            assigned = None
        if matrix in {"F-055", "F-056"}:
            f.mark("F-031", "Assignment inferred from the intensive relational frame and its participants.",
                   status="candidate", value="assigned" if assigned else "unassigned")
        prep = f.child(f.root, "prep")
        pp_span = f.pp(prep)[0] if (not o and prep and v in BE | POSSESS | {"result", "depend", "lead", "hinge"}
                                    and prep["start"] > f.root["start"]) else None
        if matrix in {"F-056", "F-058", "F-060"}:
            # Resolve Token–Value direction only with a directional symbol verb,
            # or with a proper name against an identifiable occupational role.
            token, value = None, None
            if v in REPRESENT or v in CAUSAL_REL:
                token, value = (o, s) if passive else (s, o)
            elif s and o and o.get("pos") == "PROPN" and lemma(s) in ROLES:
                token, value = o, s
            elif s and o and s.get("pos") == "PROPN" and lemma(o) in ROLES:
                token, value = s, o
            if token and value:
                f.role("G-014", token, "Token reading supported by encoding or name/role frame.",
                       "I-001", provisional=True)
                f.role("G-015", value, "Value paired with the explicit Token.", "I-003", provisional=True)
            # An adjacent wh-question can indicate which known expression is
            # identified. Word overlap alone never establishes the information focus.
            prior = previous_text.lower().strip()
            if s and o and prior.endswith("?") and re.match(r"^(who|which|what|whose)\b", prior):
                s_given = bool(re.search(r"\b" + re.escape(lemma(s)) + r"\b", prior))
                o_given = bool(re.search(r"\b" + re.escape(lemma(o)) + r"\b", prior))
                if s_given != o_given:
                    identified, identifier = (s, o) if s_given else (o, s)
                    f.role("G-016", identified, "Adjacent wh-question names this participant.", provisional=True)
                    f.role("G-017", identifier, "Possible answer to the adjacent wh-question.", provisional=True)
                    if token in (identified, identifier):
                        f.mark("F-029" if identified == token else "F-030",
                               "Tentative decoding/encoding based on question and Token assignment.", status="candidate")
        else:
            f.role("G-012", s, "Carrier of a quality, class, location or possession.", "I-001")
            if o or pp_span:
                f.role("G-013", o, "Attribute, including a circumstantial or possessed realization.",
                       "I-003", span=pp_span)
        medium = bool(s)
    if passive:
        f.mark("I-008", "Receptive verbal frame with passive subject or auxiliary.")
        f.mark("I-009", "Overt by-agent present." if agent else "No overt by-agent found.",
               status="candidate", value="overt_agent" if agent else "no_overt_agent")
    if affected or (passive and p == MATERIAL):
        f.mark("I-006", "Effective configuration candidate licensed by role configuration.", status="candidate")
        if not passive:
            f.mark("I-007", "Operative orientation of a candidate effective configuration.", status="candidate")
    elif medium and not passive:
        f.mark("I-005", "Middle configuration candidate with no separately identified external Agent.",
               status="candidate")


COMPLEX_PREPS = {
    "according to": "H-021", "in the words of": "H-021", "as reported by": "H-021",
    "because of": "H-010", "on account of": "H-010", "due to": "H-010",
    "owing to": "H-010", "as a result of": "H-010", "thanks to": "H-010",
    "for the purpose of": "H-011", "for the sake of": "H-011",
    "on behalf of": "H-012", "on the part of": "H-012",
    "in case of": "H-013", "in the event of": "H-013", "subject to": "H-013",
    "in the absence of": "H-014", "in default of": "H-014",
    "in spite of": "H-015", "notwithstanding": "H-015", "despite": "H-015",
    "as well as": "H-017", "instead of": "H-017", "apart from": "H-017",
    "rather than": "H-017", "in addition to": "H-017",
    "by means of": "H-006", "with the help of": "H-006",
    "with respect to": "H-020", "as for": "H-020", "in regard to": "H-020",
    "concerning": "H-020", "regarding": "H-020", "in terms of": "H-020",
}
DEGREE = {"completely", "entirely", "fully", "partially", "partly", "utterly", "greatly",
          "slightly", "almost", "barely", "considerably", "substantially"}
QUALITY = {"carefully", "slowly", "quickly", "fast", "rapidly", "gently", "smoothly", "quietly",
           "loudly", "clearly", "accurately", "precisely", "efficiently", "eagerly", "well", "badly"}


def location_facets(tokens: list[Token]) -> dict[str, str]:
    """Describe independent axes in Tables 5-31/32, leaving unlicensed values open."""
    words = [t["text"].casefold() for t in tokens]
    first, forms = words[0], set(words)
    near = {"here","now","nearby","recently","today"}
    remote = {"there","then"}
    facets = {"reference": "undetermined", "motion": "undetermined"}
    if forms & (near | remote | {"yesterday","tomorrow","ago","last","next","this"}):
        facets["reference"] = "relative"
        if forms & (near | remote):
            facets["distance"] = "near" if forms & near else "remote"
    elif any(t.get("ent_type") in {"GPE","LOC","FAC"} for t in tokens) or any(
            re.fullmatch(r"(?:\d{4}|\d{1,2}:\d{2}|noon|midnight)", word) for word in words):
        facets["reference"] = "absolute"
    if first in {"from","since","off","toward","towards","to","into","onto","until","till"}:
        facets.update(motion="motion", direction="away" if first in {"from","since","off"} else "towards")
    elif first in {"in","on","at","during"} or first in near | remote:
        facets["motion"] = "rest"
    return facets


def circumstances(f: Frame, p: str) -> None:
    """Use attachment, PP idioms and measurement heads to propose circumstance types.

    Consumed participant PPs, noun modifications and clausal 'because/if' are
    excluded. Ambiguous accompaniment, means and purpose remain candidates.
    """
    v = lemma(f.root)
    covered = list(f.used)
    def emit(code: str, where: tuple[int, int], why: str,
             alternatives: list[str] | None = None) -> None:
        """Claim a free span once. Add the cross-cutting location axis when appropriate."""
        if any(left < where[1] and where[0] < right for left, right in covered):
            return
        f.mark(code, why, span=where, status="candidate", alternatives=alternatives)
        covered.append(where)
        if code in {"H-004", "H-005"}:
            members = [t for t in f.tokens if where[0] <= t["start"] < where[1]]
            facets = location_facets(members)
            row = f.mark("H-023", "Locative expression and named or deictic anchor (Tables 5-31/32).",
                         span=where, status="candidate" if any(v != "undetermined" for v in facets.values()) else "undetermined")
            if row:
                row["facets"] = facets
    lowers = [t["text"].lower() for t in f.tokens]
    # Longest lexical match, then extend it through the last marker's nominal argument.
    for idx, tok in enumerate(f.tokens):
        for marker, code in COMPLEX_PREPS.items():
            words = marker.split()
            if words != lowers[idx:idx + len(words)]:
                continue
            last = f.tokens[idx + len(words) - 1]
            bounds, obj = f.pp(last)
            if obj and not any(f.text[f.tokens[j]["end"]:f.tokens[j+1]["start"]].strip()
                               for j in range(idx, idx+len(words)-1)):
                emit(code, (tok["start"], bounds[1]), "Complex circumstantial marker: " + marker)
            break
    for idx, tok in enumerate(f.tokens):
        word = lemma(tok)
        dep = tok.get("dep", "").lower()
        if dep in {"npadvmod", "obl:tmod"} or (
                tok.get("head") == f.root["start"] and word in TIME and dep in {"advmod", "obl"}):
            where = f.span(tok)
            if not where:
                continue
            if word in DURATION:
                emit("H-002", where, "Duration unit attached as a measure.")
            elif word in DISTANCE:
                emit("H-001", where, "Distance measure attached to the process.")
            elif word == "time" and any(c.get("dep") == "nummod" for c in f.children[tok["start"]]):
                emit("H-003", where, "Explicit count of repetitions.")
            elif word in TIME:
                emit("H-005", where, "Temporal adjunct of the process.")
        if dep == "advmod" and tok.get("head") == f.root["start"]:
            if word in DEGREE:
                emit("H-009", f.span(tok), "Degree modifier of the process.")
            elif word in QUALITY and not (idx == 0 and len(lowers) > 1 and lowers[1] == ","):
                emit("H-007", f.span(tok), "Process-modifying adverb of manner.")
            elif word in {"once", "twice", "thrice"}:
                emit("H-003", f.span(tok), "Explicit frequency adverb.")
            elif word in {"here", "there", "abroad", "outside", "indoors", "upstairs", "downstairs"}:
                emit("H-004", f.span(tok), "Locative adverb (excluding existential expletive).")
        if tok.get("pos") != "ADP" or dep == "agent":
            continue
        bounds, obj = f.pp(tok)
        if not obj or any(a < bounds[1] and bounds[0] < b for a,b in covered):
            continue
        ow = lemma(obj)
        if tok.get("head") != f.root["start"]:
            attachment = f.by_start.get(tok.get("head"))
            # A parser may prefer NP attachment in "measure pressure with a
            # sensor". Only propose reattachment for a direct-object head and
            # a conventional instrument in an operational frame.
            if (word == "with" and ow in TOOLS and v in PRACTICAL | MATERIAL_FINE.keys()
                    and attachment and attachment.get("head") == f.root["start"]
                    and attachment.get("dep") in {"dobj", "obj"}):
                emit("H-006", bounds, "Tool + operational predicate; NP vs VP attachment remains ambiguous.")
            continue
        phrase = f.text[slice(*bounds)].lower()
        human = obj.get("ent_type") == "PERSON" or ow in HUMANS
        if word == "with" and v in {"provide", "equip", "supply", "present"}:
            continue
        if word in {"of", "to"} and v in {"think", "belong", "refer", "consist", "listen"}:
            continue
        if word == "to" and v in TRANSFER | VERBALS:
            f.role("G-023" if p == VERBAL else "G-005", obj, "Recipient licensed by predicate + to.",
                   "I-004", provisional=True)
            continue
        if word == "for" and v in CLIENT and human:
            f.role("G-006", obj, "Benefactive service frame with an animate for-object.", "I-004", provisional=True)
            continue
        if word in {"from", "in"} and ow in {"opinion", "view", "perspective", "standpoint", "judgment"}:
            code = "H-022"
        elif word in {"with", "without"}:
            if v in {"coat", "fill", "line", "cover"} and word == "with":
                # Material on/inside an affected entity need not be an accompanying participant.
                emit("H-006", bounds, "Material or means used to affect the Goal.", ["G-003"])
                continue
            if human or (obj.get("pos") == "PROPN" and obj["text"][:1].isupper()):
                code = "H-016"
            elif ow in {"delay", "interruption", "hesitation", "difficulty", "effort"} and word == "without":
                code = "H-007"
            elif word == "without":
                emit("H-014", bounds, "Without-phrase may set a default condition.", ["H-016"])
                continue
            else:
                emit("H-006", bounds, "Instrumental with-phrase.", None if ow in TOOLS else ["H-016"])
                continue
        elif word in {"about", "regarding", "concerning"}:
            code = "H-020"
        elif word == "like":
            code = "H-008"
        elif word == "in" and ow in {"silence", "haste", "unison", "harmony", "detail"}:
            code = "H-007"
        elif word == "as":
            code = "H-018"
        elif word == "into" and v in {"shape", "turn", "transform", "mold", "mould", "make", "carve", "form"}:
            code = "H-019"
        elif word in {"for", "over", "throughout", "during", "in"} and ow in DURATION and re.search(
                r"\b(\d+|one|two|three|four|five|ten|several|many|a|an|half)\b", phrase):
            code = "H-002"
        elif ow in DISTANCE and word in {"for", "over", "across"}:
            code = "H-001"
        elif ow in TIME or obj.get("ent_type") in {"DATE", "TIME"} or word in {"during", "before", "after", "since", "until"}:
            code = "H-005"
        elif word in {"in", "on", "at", "from", "to", "toward", "towards", "through", "across", "near",
                      "above", "under", "beneath", "between", "beyond", "into", "onto", "behind", "beside",
                      "along", "off", "around", "outside", "inside", "over"}:
            code = "H-004"
        elif word in {"via", "by"}:
            code = "H-006"
        elif word == "for":
            code = "H-012" if human else "H-011"
        else:
            continue
        emit(code, bounds, "Predicate-attached circumstantial phrase; marker " + word + ", head " + ow + ".")


def analyze(doc: dict, config: dict) -> None:
    """Append experiential annotations without altering input text or segmentation.

    Custom mappings accept one or more ordered major F-codes per lemma/particle
    phrase. Unknowns and verbless fragments acquire no invented process label.
    Previous sentence context supports 'Identified/Identifier' in adjacent Q&A.
    """
    overrides = config.get("process_lexicon", {})
    legal = {MATERIAL, MENTAL, RELATIONAL, BEHAVIOURAL, VERBAL, EXISTENTIAL}
    for key, values in overrides.items():
        if not isinstance(key, str) or not isinstance(values, list) or not values or any(
                not isinstance(value, str) or value not in legal for value in values):
            raise ValueError("process_lexicon requires lemma: [F-001 … F-006, ...]")
    overrides = {k.lower(): list(dict.fromkeys(v)) for k, v in overrides.items()}
    children: dict[str, list[dict]] = defaultdict(list)
    for unit in doc["units"]:
        if unit.get("parent_clause_id"):
            children[unit["parent_clause_id"]].append(unit)
    previous, last = {}, ""
    for sentence in doc.get("sentences", []):
        previous[sentence["id"]] = last
        last = doc["text"][sentence["start"]:sentence["end"]]
    for unit in doc["units"]:
        if unit["kind"] != "clause":
            continue
        f = Frame(unit, doc["text"])
        if not f.root:
            continue
        s, o, indirect = f.arguments()
        # In a shared-actor expansion ("we were allowed to extend the licence"),
        # the secondary Event supplies the lexical process and its objects.
        for link in unit.get("verbal_complexes", []):
            if (link["head_start"] == f.root["start"] and (not link["code"] or 9 <= int(link["code"][2:]) <= 28)
                    and not o):
                f.root = f.by_start[link["event_start"]]
                _, o, indirect = f.arguments()
        # In a prospective "is going to melt", the dependent event supplies the
        # experiential predicate while the prospective chain belongs to tense.
        if lemma(f.root) == "go" and f.root.get("tag") == "VBG" and f.child(f.root, "aux"):
            event = f.child(f.root, "xcomp")
            if event:
                f.root = event
                _, o, indirect = f.arguments()
        local_children = children[unit["id"]]
        p, alternatives, reason, status = select_process(f, o, local_children, overrides)
        if not p:
            unit.setdefault("unresolved", []).append({"system": "process_type",
                "start": f.root["start"], "end": f.root["end"], "reason": reason})
            continue
        f.process_status = status
        f.mark(p, reason, status=status, alternatives=alternatives)
        matrix = process_details(f, p, s, o, local_children, overrides)
        assign_roles(f, p, s, o, indirect, matrix, local_children, previous.get(unit["sentence_id"], ""))
        # I-012 is a comparison of parallel analyses, recorded only when a
        # pair of functions can be anchored to precisely the same constituent.
        local = [a for a in unit["annotations"] if a["code"].startswith(("G-", "I-"))]
        ergatives = {(a["start"], a["end"]): a for a in local if a["code"] in {"I-001", "I-002", "I-003", "I-004", "I-011"}}
        for a in local:
            if a["code"].startswith("G-") and (er := ergatives.get((a["start"], a["end"]))):
                f.mark("I-012", f"Same constituent carries {a['code']} and {er['code']} under Table 5-41.",
                       span=(a["start"], a["end"]), status="candidate")
                break
        circumstances(f, p)
