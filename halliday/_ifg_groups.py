"""English group structure and serial tense, IFG4 ch. 6, esp. §§6.2–6.7.

The parser supplies evidence for a functional interpretation. A group may have
discontinuous surface realization (e.g. an inverted finite). Each such result
keeps its exact member spans along with its outer bounds. All offsets point into
the untouched discourse. No lexical resources beyond the package are required.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Any, Iterable

from .common import add, catalogue
from .appraisal import lookup

Token = dict[str, Any]
NOMINAL = {"NOUN", "PROPN", "PRON"}
SUBJECT = {"nsubj", "nsubjpass", "nsubj:pass", "csubj", "csubjpass", "expl"}
PREDICATE = {"VERB", "AUX"}
FINITE_TAG = {"VBD", "VBP", "VBZ", "MD"}
MODAL = {"may", "might", "can", "could", "must", "should", "would", "ought", "dare", "need"}
OPERATORS = MODAL | set("am is are was were be been being have has had do does did will shall 'll 're 've 'm 's 'd".split())
NEGATIVE = {"n't", "not", "never"}
NOM_DEPS = {"det", "predet", "amod", "compound", "nummod", "poss", "nmod:poss",
            "advmod", "quantmod", "case", "nmod", "nmod:npmod", "fixed", "flat",
            "prep", "pobj", "appos", "acl", "relcl", "acl:relcl", "punct", "cc", "conj"}


def form(token: Token) -> str:
    """Compare spelling case-insensitively and accept typographic apostrophes."""
    return token["text"].lower().replace("’", "'")


def key(prefix: str, n: int) -> str:
    """Format the stable keys used in the supplied codebook."""
    return f"{prefix}-{n:03d}"


def finiteness(c: Clause, mood: str | None) -> str | None:
    """IFG4 §6.3.5: free imperatives take a non-finite verbal group, including negative DO."""
    if mood == "D-025":
        return "nonfinite"
    if c.finite:
        return "finite"
    if c.event and c.event["tag"] in {"VB", "VBG", "VBN"}:
        return "nonfinite"
    return None


class Clause:
    """Index local dependency arcs, excluding words owned by another unit."""

    def __init__(self, unit: dict, source: str):
        self.unit = unit
        self.address_starts: set[int] = set()
        self.source = source
        self.tokens = [t for t in unit["tokens"] if t.get("pos") != "SPACE"]
        self.words = [t for t in self.tokens if t["pos"] != "PUNCT" and any(c.isalnum() for c in t["text"])]
        self.by_start = {t["start"]: t for t in self.tokens}
        self.children: dict[int, list[Token]] = defaultdict(list)
        for t in self.tokens:
            if t["head"] != t["start"]:
                self.children[t["head"]].append(t)
        self.verbs = self._verbal_chain()
        self.event = self.verbs[-1] if self.verbs else None
        self.finite = next((t for t in self.verbs if t["tag"] in FINITE_TAG), None)
        self.subject = self._subject()
        if unit.get("imperative_let"):
            # The person immediately after LET realizes the inclusive or
            # first-person construction; keep the original dependency separately.
            self.subject = None

    def subtree(self, root: Token, allowed: set[str] | None = None) -> list[Token]:
        """Collect local descendants iteratively to support deeply nested input."""
        nodes, stack = {}, [root]
        while stack:
            t = stack.pop()
            if t["start"] in nodes:
                continue
            nodes[t["start"]] = t
            stack.extend(c for c in self.children[t["start"]]
                         if allowed is None or c["dep"] in allowed)
        # A parser can attach an addressee as an appositive to Subject.
        # Retain the original arcs but exclude the address from its host span.
        if root["start"] not in self.address_starts:
            for start in self.address_starts:
                nodes.pop(start, None)
        ordered = sorted(nodes.values(), key=lambda t: t["start"])
        while ordered and ordered[-1]["pos"] == "PUNCT":
            ordered.pop()
        return ordered

    def nominal(self, t: Token) -> list[Token]:
        """Return the whole bounded group, including a local restrictive modifier."""
        return self.subtree(t, NOM_DEPS)

    def note(self, code: str, members: Iterable[Token], evidence: str,
             status: str = "inferred", value: str | None = None,
             alternatives: list[str] | None = None) -> dict | None:
        """Add one span; preserve gaps so an inverted subject never becomes an auxiliary."""
        ts = sorted({t["start"]: t for t in members}.values(), key=lambda t: t["start"])
        if not ts:
            return None
        ranges = [[ts[0]["start"], ts[0]["end"]]]
        for t in ts[1:]:
            gap = self.source[ranges[-1][1]:t["start"]]
            if not gap.strip():
                ranges[-1][1] = t["end"]
            else:
                ranges.append([t["start"], t["end"]])
        annotation = add(self.unit, code, ranges[0][0], ranges[-1][1], evidence, status, alternatives)
        if len(ranges) > 1:
            annotation["segments"] = ranges
        if value:
            annotation["value"] = value
        return annotation

    def _verbal_chain(self) -> list[Token]:
        """Select the local predicate and its operators, preserving prospective 'going to' chains."""
        # Homographs such as "ring" can be tagged NOUN after inverted DO.
        # An attached verbal operator gives positive structural evidence for
        # treating that local head as Event without changing the original POS.
        anchors = [t for t in self.words if t["pos"] in PREDICATE or
                   t["start"] == self.unit.get("root_start") and
                   any(a["dep"] == "aux" and (a["lemma"] == "do" or a["tag"] == "MD")
                       for a in self.children[t["start"]])]
        if not anchors:
            return []
        if self.unit.get("imperative_let"):
            # With hortative LET the lexical process is the proposal's Event;
            # discourse segmentation preserves the raw LET root in parser_root_start.
            event = self.by_start.get(self.unit["root_start"])
            return [event] if event is not None else []
        roots = [t for t in anchors if t["dep"].lower() == "root" or t["head"] not in self.by_start]
        root = next(iter(roots), next((t for t in anchors if t["dep"] not in {"aux", "auxpass", "aux:pass"}), anchors[0]))
        members = {root["start"]: root}
        current = root
        while True:
            children = self.children[current["start"]]
            for c in children:
                if c["dep"] in {"aux", "auxpass", "aux:pass", "cop"} or form(c) == "to" and c["tag"] == "TO":
                    members[c["start"]] = c
            if form(current) != "going":
                break
            inner = next((c for c in children if c["dep"] in {"xcomp", "ccomp", "advcl"} and c["pos"] in PREDICATE), None)
            if inner is None or inner["start"] in members:
                break
            members[inner["start"]] = current = inner
        # Heuristic backends sometimes attach operators flat or leave all heads unset.
        # Recover a contiguous sequence only; intervening noun groups block it.
        pos = self.words.index(root)
        for t in reversed(self.words[:pos]):
            if form(t) in OPERATORS | {"going", "to"} and (t["pos"] in PREDICATE or form(t) == "to"):
                members[t["start"]] = t
            elif form(t) not in NEGATIVE and t["pos"] != "ADV":
                break
        return sorted(members.values(), key=lambda t: t["start"])

    def _subject(self) -> Token | None:
        """Prefer subjects attached to the predicate, then a local subject or existential there."""
        subjects = [t for t in self.words if t["dep"] in SUBJECT and not (t["dep"] == "expl" and form(t) not in {"there", "it"})]
        heads = {v["start"] for v in self.verbs}
        direct = [t for t in subjects if t["head"] in heads]
        if len(direct) > 1 and self.finite:
            # In "This compass my sister was given", two *uncoordinated*
            # nominals may both be labelled passive subjects by the POS parser.
            # Only the one next to the finite has canonical English Subject
            # position. Do not extend this repair to extraposition or coordination.
            left = [t for t in direct if t["start"] < self.finite["start"]]
            if (len(left) > 1 and all(t["dep"] in {"nsubjpass","nsubj:pass"} for t in left)
                    and not any(t["pos"] == "CCONJ" and left[0]["start"] < t["start"] < self.finite["start"] for t in self.words)):
                return left[-1]
        return direct[0] if direct else subjects[0] if subjects else None


_SPECIFIC = set("the this these that those my your his her its our their whose".split())
_GENERIC = set("a an some any each every either neither both all no enough much many few little".split())
_ORDINAL = set("first second third fourth fifth sixth seventh eighth ninth tenth last next".split())
_FACETS = set("top bottom tip edge side middle center centre front rear inside outside".split())
_MEASURES = set("litre liter cup gram kilogram ounce pound millilitre milliliter meter metre inch foot gallon bottle pinch handful pair dozen".split())


def deictic_selection(c: Clause, child: Token) -> None:
    """Record the applicable J-005 system, preserving the observed determiner in value.

    Figure 6-2 distinguishes the definite article from selective demonstratives.
    Table 6-3 gives a separate partial-determiner contrast. Written 'some' leaves
    the strong/weak contrast open when no prosodic evidence is available.
    """
    word = form(child)
    if word in {"the", "this", "that", "these", "those"}:
        facets = {"entry": "specific.demonstrative.determinative",
                  "selectivity": "non-selective" if word == "the" else "selective"}
        path = catalogue()["J-005"]["other_paths"][0]
    elif word in {"all", "both", "each", "every", "neither", "no"}:
        facets = {"entry": "non-specific", "extent": "total"}
        path = catalogue()["J-005"]["path"]
    elif word in {"a", "an", "either", "any", "some"}:
        selection = "undetermined" if word == "some" else "non-selective" if word in {"a","an"} else "selective"
        facets = {"entry": "non-specific", "extent": "partial", "selectivity": selection}
        path = catalogue()["J-005"]["path"]
    else:
        return
    item = c.note("J-005", [child], "Nominal determiner in the " + facets["entry"] + " system.", value=word)
    if item:
        item.update(facets=facets, system_path=path)


def nominal_groups(c: Clause, appraisal_lexicon: dict | None = None) -> None:
    """Map nominal heads and dependents to experiential slots and logical modification.

    Heads with omitted Thing, and taxonomic adjectives without an explicit lexical
    diagnostic, retain candidate status. Do not assign generic reference from an
    indefinite article alone.
    """
    for t in c.words:
        if t is c.event and t["pos"] not in PREDICATE:
            continue
        dep, pos, lemma = t["dep"], t["pos"], t["lemma"].lower()
        fused = pos in {"NUM", "ADJ", "DET"} and dep in SUBJECT | {"dobj", "obj", "pobj", "attr"}
        if (pos not in NOMINAL or dep in {"compound", "poss", "nmod:poss", "flat"}) and not fused:
            continue
        members = c.nominal(t)
        c.note("J-001", members, "Nominal head and local group dependents")
        c.note("J-014", [t], "Logical Head of the nominal group")
        if not fused:
            c.note("J-012", [t], "Lexical head or personal pronoun realizing Thing")
        if t["tag"] in {"NN", "NNS", "NNP", "NNPS", "PRP", "WP"}:
            number = "plural" if t["tag"] in {"NNS", "NNPS"} or form(t) in {"we", "us", "they", "them"} else "unspecified" if form(t) in {"you", "who"} else "singular"
            person = ("first" if form(t) in {"i","me","we","us"} else
                      "second" if form(t) == "you" else "third")
            row = c.note("J-019", [t], "Grammatical person and nominal number", value=number)
            row["facets"] = {"person": person, "number": number}
        for child in c.children[t["start"]]:
            spelling, relation = form(child), child["dep"]
            code = None
            if relation in {"det", "predet", "poss", "nmod:poss"}:
                code = 2 if spelling in _SPECIFIC or relation in {"poss", "nmod:poss"} else 3 if spelling in _GENERIC else None
                if spelling in _SPECIFIC - {"the"} or relation in {"poss", "nmod:poss"}:
                    c.note("J-004", c.nominal(child), "Demonstrative or possessive dependent")
                deictic_selection(c, child)
            elif spelling in {"same", "other", "certain", "particular", "own", "usual"} and relation == "amod":
                code = 6
            elif spelling in _ORDINAL or spelling.endswith(("1st", "2nd", "3rd")) or (spelling[:-2].isdigit() and spelling.endswith("th")):
                code = 8
            elif relation == "nummod" or spelling in {"several", "many", "few", "numerous"}:
                code = 7
            elif relation == "amod":
                code = 10 if lookup(child,appraisal_lexicon or {}) else 9
            elif relation == "compound":
                code = 11
                c.note("J-044", [child], "A nominal word class serves as Classifier", "candidate")
            elif relation in {"prep", "acl", "relcl", "acl:relcl"}:
                code = 13
                if spelling == "of" and lemma in _MEASURES | _FACETS:
                    c.note("J-017" if lemma in _MEASURES else "J-018", members,
                           "Measure/facet noun followed by of-complement", "candidate")
            if code:
                dependent = c.subtree(child) if code == 13 else c.nominal(child)
                c.note(key("J", code), dependent, f"Nominal dependent {relation}: {spelling}",
                       "candidate" if code in {9, 10, 11, 13} else "inferred")
                c.note("J-015", dependent, "Position of modifier relative to head",
                       value="pre" if child["start"] < t["start"] else "post")
                for modifier in c.children[child["start"]]:
                    if modifier["dep"] == "advmod":
                        c.note("J-016", [modifier, child], "A modifier is itself degree-modified")
        if pos == "PROPN" or form(t) in {"i", "we", "he", "she"}:
            c.note("J-020", [t], "Proper name or personal pronoun suggests particular reference", "candidate", "particular")


def phrase_groups(c: Clause) -> None:
    """Annotate adverb groups, PP complementation and several group complexes."""
    for i, t in enumerate(c.words):
        children = c.children[t["start"]]
        if t["pos"] == "ADV" and t["dep"] != "neg":
            c.note("J-039", [t, *(n for n in children if n["dep"] == "advmod")], "Adverb and optional degree modifiers")
        if t["pos"] == "ADP" and t["dep"] not in {"mark", "agent"}:
            obj = next((n for n in children if n["dep"] in {"pobj", "obj", "pcomp"}), None)
            if obj:
                c.note("J-042", c.subtree(t), "Preposition with local complement")
                c.note("J-043", [t], "PP construed as minor clause", "candidate", "minor_process")
                c.note("J-043", c.subtree(obj), "Complement of preposition", "candidate", "range")
                if t["head"] in {v["start"] for v in c.verbs}:
                    c.note("D-017", c.subtree(t), "Verb-attached PP; participant readings may compete", "candidate")
            mods = [n for n in children if n["dep"] == "advmod"]
            c.note("J-041", [*mods, t], "Preposition group head and its modifiers")
        if t["pos"] in {"CCONJ", "SCONJ"} or t["dep"] in {"cc", "mark"}:
            prev = c.words[i-1] if i else None
            members = [prev, t] if prev and (form(prev), form(t)) in {("even", "if"), ("even", "though"), ("only", "if"), ("as", "if")} else [t]
            c.note("J-040", members, "Conjunction group")
        if t["dep"] in {"prt", "compound:prt"} and t["head"] in c.by_start:
            c.note("J-037", [c.by_start[t["head"]], t], "Particle attached to verbal head")
        if t["dep"] in {"dobj", "obj"} and t["head"] in c.by_start:
            v = c.by_start[t["head"]]["lemma"].lower()
            if (v, t["lemma"].lower()) in {("make", "decision"), ("have", "look"), ("take", "walk"), ("give", "sigh"), ("make", "attempt"), ("take", "look"), ("have", "rest"), ("give", "smile")}:
                c.note("J-038", [c.by_start[t["head"]], *c.nominal(t)], "Light verb and event noun", "candidate")


# Ordering follows the attached codebook's JT keys, which arrange secondary
# operators under each primary tense. Reading outward reverses this tuple.
_SECONDARY = [(), ("future",), ("present",), ("past",), ("future", "present"),
              ("future", "past"), ("future", "past", "present"), ("past", "future"),
              ("past", "present"), ("past", "future", "present"), ("past", "future", "past"),
              ("past", "future", "past", "present")]
_BE = {"be", "been", "being", "am", "are", "is", "was", "were", "'m", "'re"}
_HAVE = {"have", "had", "has", "having", "'ve"}


def verbal_group(c: Clause, mood: str | None) -> None:
    """Parse morphological choice recursively (§6.3); passive be is not progressive.

    Non-finite and modalized groups have System III. System II (sequent tense)
    requires a relation to the selecting verbal group; defer this if no evidence.
    """
    vg, f, event = c.verbs, c.finite, c.event
    if not event:
        return
    forms = [form(t) for t in vg]
    for i, s in enumerate(forms[:-1]):
        if s in {"'s", "'d"}:
            following = vg[i+1]
            forms[i] = (("has" if following["tag"] == "VBN" and following["lemma"] == "be" else "is") if s == "'s"
                        else "had" if following["tag"] == "VBN" else "would")
    c.note("J-023", [event], "Lexical Event at the end of the verbal group")
    if f:
        c.note("J-021", [f], "Finite operator or fused lexical finite")
    vg_finiteness = finiteness(c, mood)
    c.note("J-024", vg, "Verbal-group form interpreted with clause mood (§6.3.5)",
           "inferred" if vg_finiteness else "undetermined", value=vg_finiteness)
    for t in vg[:-1]:
        if t is not f and form(t) != "to":
            c.note("J-022", [t], "Auxiliary preceding the lexical Event")
    passive = next((t for t in vg if t["dep"] in {"auxpass", "aux:pass"}), None)
    if not passive and event["tag"] == "VBN":
        passive = next((t for t in reversed(vg[:-1]) if form(t) in _BE | {"get", "got", "gets", "getting"}), None)
    c.note("J-033", vg, "Voice inferred from passive auxiliary and participial configuration",
           "candidate" if not passive and event["tag"] == "VBN" else "inferred", "passive" if passive else "active")
    if passive:
        c.note("J-034", [passive, event], "Choice of auxiliary in passive group", value="mutative" if passive["lemma"] == "get" else "neutral")
    modalized = bool(f and f["tag"] == "MD" and form(f) in MODAL)
    finite = bool(f and not modalized and mood != "D-025")
    if mood == "D-025":
        c.note("J-025", vg, "Perfective aspect of a free imperative verbal group (§6.3.5)", value="perfective")
    elif not f and event["tag"] in {"VBG", "VB", "VBN"}:
        c.note("J-025", vg, "Participial or infinitival realization of non-finite event",
               "candidate", "imperfective" if event["tag"] == "VBG" else "perfective")
        if event["tag"] == "VB":
            c.note("J-026", vg, "Infinitival form", value="to" if "to" in forms else "zero")
    primary = None
    if finite:
        primary = "future" if form(f) in {"will", "shall", "'ll"} else "past" if f["tag"] == "VBD" else "present"
        c.note("J-027", [f], "Outermost finite realization of tense", value=primary)
    secondary = []
    i = 0
    while i < len(vg)-1:
        current, nxt = forms[i:i+2]
        if current in _BE and forms[i+1:i+3] == ["going", "to"] and i+3 < len(vg):
            secondary.append("future")
            c.note("J-030", vg[i:i+4], "BE going to followed by an infinitive", "candidate")
            i += 3
        elif current in _HAVE and (vg[i+1]["tag"] == "VBN" or nxt == "been"):
            secondary.append("past")
            c.note("J-029", vg[i:i+2], "HAVE followed by a past participle")
            i += 1
        elif current in _BE and (vg[i+1]["tag"] == "VBG" or nxt.endswith("ing")):
            secondary.append("present")
            c.note("J-028", vg[i:i+2], "BE followed by a present participle")
            i += 1
        else:
            i += 1
    if len(secondary) > 1:
        c.note("J-031", vg, "Nested secondary temporal choices", value=" > ".join(secondary))
    if mood != "D-025":
        c.note("J-032", vg, "System I for finite temporals; III for modalized or non-finite groups",
               "candidate", "I" if finite else "III")
    if primary and tuple(secondary) in _SECONDARY:
        k = {"future": 0, "present": 12, "past": 24}[primary] + _SECONDARY.index(tuple(secondary)) + 1
        c.note(key("JT", k), vg, "Primary inflection and ordered secondary auxiliary sequence",
               "candidate" if "future" in secondary or form(f) in {"'s", "'d", "shall"} else "inferred",
               " in ".join(reversed([primary, *secondary])))
