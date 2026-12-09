"""English dependency analysis with document-wide offsets and explicitly tentative clause boundaries."""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Iterator

from .common import add
from .infinitives import classify, verbal_members

SPEAKER = re.compile(r"^([A-Z][\w.'’-]*(?:[ \t]+[A-Z][\w.'’-]*){0,3}):[ \t]+")
CLAUSAL = {"advcl", "ccomp", "xcomp", "relcl", "acl", "csubj", "csubjpass", "parataxis","pcomp","oprd"}


@lru_cache(maxsize=2)
def load_model(model: str):
    """Keep models across API calls and batch files; never install into the active environment."""
    import spacy
    try:
        bundled = Path(__file__).resolve().parents[1] / "models" / "en_core_web_sm"
        resolved = bundled if model=="en_core_web_sm" and bundled.is_dir() else model
        nlp = spacy.load(resolved)
    except OSError as exc:
        raise ValueError(f"English spaCy model unavailable: {model}. Select an existing model with --model.") from exc
    if nlp.lang != "en" or not nlp.has_pipe("parser") or not nlp.has_pipe("lemmatizer"):
        raise ValueError("This English IFG grammar requires an English dependency parser and lemmatizer.")
    return nlp


def passages(text: str, speakers: bool) -> Iterator[tuple[int, int, str | None]]:
    """Blank lines delimit paragraphs; speaker-labelled lines start turns, soft-wrapped lines continue them."""
    left = right = 0
    speaker = None
    for line in text.splitlines(keepends=True):
        body = line.rstrip("\r\n")
        indent = len(body) - len(body.lstrip())
        mark = SPEAKER.match(body[indent:]) if speakers else None
        if mark or not body.strip():
            if right > left and text[left:right].strip():
                yield left, right, speaker
            speaker = mark[1] if mark else None
            left = right + (indent + mark.end() if mark else len(line))
        right += len(line)
    if right > left and text[left:right].strip():
        yield left, right, speaker


def chunks(text: str, start: int, end: int, limit: int, warnings: list) -> Iterator[tuple[int, int]]:
    """Bound parser calls by character count; record every synthetic boundary, preserving source offsets."""
    while end - start > limit:
        probe = text[start:start + limit]
        breaks = list(re.finditer(r"""[.!?]["'’”)]*\s+""", probe))
        cut = breaks[-1].end() if breaks else max(probe.rfind(" "), probe.rfind("\n")) + 1
        cut = cut or limit
        warnings.append({"type": "parse_chunk_boundary", "offset": start + cut,
                         "basis": "punctuation" if breaks else "forced", "scope": "syntax"})
        yield start, start + cut
        start += cut
    if start < end:
        yield start, end


def imperative_let_event(token) -> bool:
    """Recognize matrix LET + first-person form + bare event (§3.3).

    A parser commonly assigns the pronoun to a ccomp rather than to LET.
    The hortative then forms one clause. A finite subject of LET, an intervening
    overt nominal or a third-person complement preserves ordinary causation.
    With uncontracted me/us the permission reading remains a documented rival.
    """
    head = token.head
    if (token.dep_ not in {"ccomp","xcomp","oprd"} or head.dep_ != "ROOT" or
            head.lower_ != "let" or head.tag_ != "VB" or token.tag_ not in {"VB","VBP"}):
        return False
    if head.i+1 >= token.i or any(t.dep_.startswith(("nsubj","csubj")) for t in head.children):
        return False
    pronoun = head.doc[head.i+1].text.casefold().replace("’","'")
    if pronoun not in {"'s","us","me"}:
        return False
    if pronoun != "'s" and any(t.dep_ == "neg" for t in head.children):
        return False
    return True


def clause_anchor(token) -> bool:
    """Find possible predicates; keep be-going-to prospective chains inside their verbal group."""
    if token.dep_ == "ROOT":
        return True
    if token.dep_ not in CLAUSAL | {"conj"}:
        return False
    if imperative_let_event(token):
        return False
    if token.dep_ in {"oprd","pcomp"} and token.pos_ not in {"VERB","AUX"}:
        return False
    if token.dep_ == "xcomp" and token.head.lemma_ == "go" and token.head.tag_ == "VBG":
        if any(t.lemma_ == "be" and t.dep_.startswith("aux") for t in token.head.children):
            return False
    if token.dep_ == "conj" and token.pos_ not in {"VERB", "AUX"}:
        return False
    return token.pos_ in {"VERB", "AUX"} or any(
        t.dep_ in {"nsubj", "nsubjpass", "expl", "csubj"} for t in token.children)


def segments(tokens: list[dict], text: str) -> list[list[int]]:
    """Coalesce adjacent owned tokens separated only by whitespace; preserve holes around embeddings."""
    result = []
    for token in tokens:
        start, end = token["start"], token["end"]
        if result and not text[result[-1][1]:start].strip():
            result[-1][1] = end
        else:
            result.append([start, end])
    return result


def parse_sentence(sent, offset: int, passage: dict, doc: dict) -> None:
    """Assign each token to one local predicate, retaining offsets to governors in other clauses."""
    index = len(doc["sentences"]) + 1
    sid = f"s{index}"
    words = [t for t in sent if not t.is_space]
    if not words:
        return
    roots = {t.i: t for t in words if clause_anchor(t)}
    decisions = {}
    for i, candidate in list(roots.items()):
        choice = classify(candidate, sent, offset)
        if choice:
            decisions[i] = choice
            if choice["rank"] == "group":
                del roots[i]
    # An infinitive can coordinate further infinitives under the same governor
    # ("allowed to stay and work"). An overt new Subject or tense starts a clause.
    for i, candidate in list(roots.items()):
        previous = decisions.get(candidate.head.i)
        if (candidate.dep_ == "conj" and previous and previous["rank"] == "group"
                and candidate.tag_ == "VB" and not any("subj" in t.dep_ or t.tag_ in {"MD","VBD","VBP","VBZ"}
                                                        for t in candidate.children)):
            decisions[i] = {**previous, "code":"M-006", "head_start":offset+candidate.head.idx,
                            "event_start":offset+candidate.idx, "evidence":"Coordinated verbal group with shared infinitival governor."}
            del roots[i]
    if not roots:
        roots[sent.root.i] = sent.root
    ordered = sorted(roots)
    ids = {i: f"c{len(doc['units']) + n}" for n, i in enumerate(ordered, 1)}
    owners = dict.fromkeys(roots)
    owners.update({i: i for i in roots})

    def owner(t):
        """Memoize governor walks so long coordination chains do not repeat full ancestor traversals."""
        path = []
        while t.i not in owners and t.head.i != t.i:
            path.append(t.i)
            t = t.head
        root = owners.get(t.i, ordered[0])
        for i in path:
            owners[i] = root
        return root

    buckets = {i: [] for i in roots}
    for t in words:
        owner(t)
    group_members = {}
    for i, choice in decisions.items():
        token = sent.doc[i]
        if choice["rank"] == "group":
            primary, secondary = verbal_members(token.head), verbal_members(token)
            group_members.setdefault(owner(token), []).append({
                **choice, "primary_words":[offset+t.idx for t in primary],
                "secondary_words":[offset+t.idx for t in secondary]})
        elif choice["rank"] == "purpose":
            # spaCy may attach "in order" to the matrix. Keep the written marker together.
            start, end = choice["marker_span"]
            for t in sent.doc[max(sent.start,token.i-8):token.i]:
                if start <= offset+t.idx < end:
                    owners[t.i] = i
    # In the English spaCy scheme a coordinator is often attached to its left conjunct.
    # Transfer only when an actual right-hand clausal conjunct is present.
    for t in words:
        if t.dep_ == "cc":
            candidates = [v for v in t.head.children if v.i in roots and v.dep_ == "conj" and v.i > t.i]
            if candidates:
                owners[t.i] = min(candidates, key=lambda v: v.i).i
        buckets[owners[t.i]].append({"text": t.text, "lemma": t.lemma_, "pos": t.pos_, "tag": t.tag_,
                                     "dep": t.dep_, "head": offset + t.head.idx, "start": offset + t.idx,
                                     "end": offset + t.idx + len(t), "morph": t.morph.to_dict(),
                                     "ent_type": t.ent_type_})
    sentence = {"id": sid, "start": offset + words[0].idx, "end": offset + words[-1].idx + len(words[-1]),
                "passage_id": passage["id"], "clause_ids": []}
    passage["sentence_ids"].append(sid)
    doc["sentences"].append(sentence)
    for i in ordered:
        anchor, tokens = roots[i], buckets[i]
        if not tokens:
            continue
        parent = ids[owner(anchor.head)] if anchor.head.i != i else None
        unit = {"id": ids[i], "kind": "clause", "sentence_id": sid, "speaker": passage["speaker"],
                "start": tokens[0]["start"], "end": tokens[-1]["end"], "root_start": offset + anchor.idx,
                "parent_clause_id": parent, "relation_hint": anchor.dep_.lower(),
                "rank_status": "embedding_candidate" if anchor.dep_ in {"relcl","acl","csubj","csubjpass"}
                else "group_or_clause" if anchor.dep_ == "xcomp" else "ranking_candidate",
                "segments": segments(tokens, doc["text"]), "tokens": tokens, "annotations": []}
        if i in group_members:
            unit["verbal_complexes"] = group_members[i]
        if i in decisions:
            unit["infinitive_analysis"] = decisions[i]
            unit["rank_status"] = {"purpose":"ranking","embedded":"embedded","projection":"ranking",
                                   "undetermined":"rank_undetermined"}[decisions[i]["rank"]]
            if unit["rank_status"] == "rank_undetermined":
                unit["kind"] = "rank_candidate"
        if anchor.lower_ == "let":
            event = next((t for t in anchor.children if imperative_let_event(t)),None)
            if event is not None:
                person = anchor.doc[anchor.i+1]
                unit.update(parser_root_start=unit["root_start"], root_start=offset+event.idx,
                            imperative_let={"operator_start":offset+anchor.idx,
                                            "person_start":offset+person.idx,
                                            "alternative":"permission" if person.lower_ in {"us","me"} else None})
        doc["units"].append(unit)
        sentence["clause_ids"].append(unit["id"])
        if unit["kind"] == "clause":
            add(unit, "A-011", unit["start"], unit["end"], "Dependency predicate or fragment root; see owned segments.",
                "candidate").update(segments=unit["segments"])
        if unit["rank_status"] in {"embedded","embedding_candidate"}:
            add(unit, "A-014", unit["start"], unit["end"], unit.get("infinitive_analysis",{}).get("evidence",
                "Relative, adnominal or subject dependency; check restrictive reading."),
                "candidate")


def parse(doc: dict, config: dict) -> None:
    """Parse each turn independently and retain document scope for later semantic and cohesion analysis."""
    import spacy
    nlp = load_model(config["model"])
    doc["parser"] = {"framework": "spaCy", "version": spacy.__version__, "model": config["model"],
                     "model_version": nlp.meta["version"]}
    for start, end, speaker in passages(doc["text"], config["speaker_labels"]):
        p = {"id": f"p{len(doc['passages'])+1}", "kind": "turn" if speaker else "paragraph",
             "speaker": speaker, "start": start, "end": end, "sentence_ids": []}
        doc["passages"].append(p)
        passage_text=doc["text"][start:end]
        if not passage_text.isascii():
            letters=[c for c in passage_text if c.isalpha()]
            latin=sum("LATIN" in unicodedata.name(c,"") for c in letters)
            if letters and latin==0:
                doc["warnings"].append({"type":"outside_english_script","passage_id":p["id"],
                                        "reason":"Passage retained verbatim; no Latin-script alphabetic evidence for the English grammar."})
                continue
            if letters and latin*2<len(letters):
                doc["warnings"].append({"type":"mixed_script","passage_id":p["id"],
                                        "reason":"English grammar predictions need checking against the language of each span."})
        for left, right in chunks(doc["text"], start, end, min(config["chunk_chars"], nlp.max_length-1), doc["warnings"]):
            parsed = nlp(doc["text"][left:right])
            for sent in parsed.sents:
                parse_sentence(sent, left, p, doc)
