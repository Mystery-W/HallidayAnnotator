"""Evidence rules for the Martin & White (2005) discourse-semantic network.

Feature IDs refer to appraisal_network.json. Each emitted span is a candidate;
the absence of a lexical signal never establishes monogloss or invoked attitude.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from .common import DATA
from .appraisal_vocabulary import STANCE_VERBS


@lru_cache(maxsize=1)
def network() -> dict:
    """Index the source-linked bilingual network shared with the offline reader."""
    return {row["id"]: row for row in json.loads((DATA/"appraisal_network.json").read_text("utf8"))}


def path(feature: str) -> list[str]:
    """Return the theoretical path in top-down order, including the root."""
    parts = [feature]
    while parts[-1] != "appraisal":
        parts.append(network()[parts[-1]]["parent"])
    return parts[::-1]


# Narrow lexical readings. Ambiguous and domain-specific terms can stay at a parent.
SUBTYPES = {word: feature for feature, words in {
    "happiness":"happy unhappy joyful sad cheerful miserable love hate",
    "security":"anxious afraid worried relieved secure insecure confident terrified",
    "satisfaction":"satisfied dissatisfied frustrated bored disappointed",
    "inclination":"eager reluctant yearn crave",
    "capacity":"capable competent incompetent skillful skilful incapable genius clever",
    "tenacity":"diligent brave coward cowardly dependable lazy courageous",
    "veracity":"honest dishonest deceitful liar truthful",
    "propriety":"ethical cruel unfair unjust compassionate corrupt despicable",
    "impact":"fascinating captivating boring tedious riveting",
    "quality":"wonderful lovely beautiful delightful disgusting repulsive",
    "balance":"balanced harmonious symmetrical lopsided unbalanced",
    "complexity":"lucid intricate convoluted opaque",
    "valuation":"useful useless worthwhile worthless effective ineffective innovative",
}.items() for word in words.split()}


def attitude_feature(kind: str, lemma: str, custom: dict | None) -> str:
    """Respect overrides and retain a coarse category when a finer reading is unlicensed."""
    if custom and custom.get("subtype"):
        return custom["subtype"]
    subtype = SUBTYPES.get(lemma)
    return subtype if subtype and kind in path(subtype) and kind != "attitude" else kind


MARKERS = {
    "perhaps":"entertain", "maybe":"entertain", "possibly":"entertain", "probably":"entertain",
    "allegedly":"distance", "reportedly":"acknowledge",
    "but":"counter", "however":"counter", "nevertheless":"counter", "although":"counter",
    "admittedly":"concede", "indeed":"pronounce", "obviously":"affirm",
}
EVIDENTIAL = {"evidence","report","study","data","result","finding","research","trial","record","analysis","test",
              "experiment","survey","audit","dataset","testimony","investigation","review","measurement"}
UP = {"very","extremely","highly","deeply","greatly","intensely","exceptionally","utterly"}
DOWN = {"slightly","mildly","somewhat","partially","barely"}
CATEGORY = {"friend","hero","leader","artist","expert","professional","scholar","champion"}


def stance_reading(sent, token: dict, sentence: dict) -> tuple | None:
    """Classify a reporting predicate in its actual voice, tense and complement frame.

    Return the feature, overt source, proposition head and diagnostic. An unfinished
    first-person assertion can locate the marker while leaving the proposition open.
    """
    profile = STANCE_VERBS[token["lemma"].lower()]
    subject = sent.child(token, {"nsubj"})
    if not subject:
        return None
    own = subject["lemma"].lower() in {"i","we"}
    content = sent.child(token, {"ccomp"})
    current = token["tag"] in {"VB","VBP","VBZ"}
    tail = sent.text[token["end"]:sentence["end"]].strip().lower()
    incomplete = not content and own and current and profile == "assert" and re.fullmatch(r"that(?:\s*(?:…|\.\.\.))?", tail)
    if not content and not incomplete:
        return None
    children = sent.children[token["start"]]
    if any(c["dep"] == "neg" or c["lemma"].lower() in {"if","unless","whether"} for c in children):
        return None
    if (sent.text[sentence["start"]:sentence["end"]].rstrip().endswith("?")
            and token["dep"] == "ROOT"):
        return None
    # These verbs also introduce proposals or demands with a mandative subjunctive.
    if content and token["lemma"].lower() in {"insist","propose","suggest"}:
        actor = sent.child(content, {"nsubj","nsubjpass"})
        # A bare form after a third-person singular subject diagnoses a demand
        # even when the parser assigns the present-tense VBP tag to "he leave".
        singular = actor and (actor["lemma"].lower() in {"he","she","it"} or actor["tag"] in {"NN","NNP"})
        if content["tag"] == "VB" or (singular and content["tag"] == "VBP" and not sent.child(content, {"aux"})):
            return None
    modals = {c["lemma"].lower() for c in children if c["tag"] == "MD"}
    if own and modals:
        if modals <= {"may","might","could","would"}:
            return "entertain", subject, content, "第一人称立场动词受情态算子限定。"
        return None
    if profile == "endorse":
        if subject["lemma"].lower() in EVIDENTIAL:
            return "endorse", subject, content, "证据来源作主语，谓词将补语命题呈现为有证据支持。"
        return None
    if not own:
        feature = "distance" if profile == "distance" else "acknowledge"
        return feature, subject, content, "引入外部来源及其命题，观点归属见主语。"
    if profile == "assert" and current and token["dep"] in {"ROOT","conj","parataxis"}:
        return "pronounce", subject, content, "第一人称在当前陈述中显式提出或坚持一个主张。"
    if profile == "entertain" and current:
        return "entertain", subject, content, "说话人将命题表述为个人判断或推测。"
    if profile == "concede" and current:
        return "concede", subject, content, "说话人显式承认所引命题，可结合上下文复核让步读法。"
    return None


def resources(sent, sentence: dict, branches: list[str]) -> list[dict]:
    """Find independent engagement/graduation cues in a parsed sentence.

    Cue spans identify the wording. Scope IDs and target spans are separate so that
    an attributed proposition is not confused with its source or with an attitude.
    """
    rows = []
    tokens = sent.tokens

    def add(feature, first, last, evidence, *, target=None, source=None, scope=None, direction=None, incomplete=False):
        feature_path = path(feature)
        if feature_path[1] not in branches:
            return
        span = [first["start"], last["end"]]
        clause = sent.owner[first["start"]]["id"]
        row = {"feature":feature, "path":feature_path, "system":feature_path[1], "span":span,
               "expression":sent.text[slice(*span)], "clause":clause, "sentence":sentence["id"],
               "scope_clause":scope or clause, "evidence":evidence, "status":"candidate"}
        if incomplete:
            row.update(scope_clause=None, scope_status="incomplete")
        if target:
            row["target"] = sent.entity(target)
        if source:
            row["source"] = sent.entity(source)
        if direction:
            row["direction"] = direction
            if "force" in feature_path:
                row["mechanism"] = "isolating"
        rows.append(row)

    for i, token in enumerate(tokens):
        word, lemma = token["text"].lower(), token["lemma"].lower()
        head = sent.by.get(token["head"], token)
        following = tokens[i+1] if i+1<len(tokens) else None
        next_word = following["text"].lower() if following else ""
        dep, pos = token["dep"], token["pos"]
        if "engagement" in branches:
            if word in MARKERS and pos in {"ADV","SCONJ","CCONJ"}:
                if word!="but" or dep=="cc":
                    add(MARKERS[word],token,token,"立场副词或转折标记，结合上下文复核其作用域。")
            elif word in {"not","n't","never"} and dep in {"neg","advmod"} and next_word not in {"only","just","merely"}:
                add("deny",token,token,"小句的显式否定标记。")
            elif word=="might" and token["tag"]=="MD":
                add("entertain",token,token,"情态算子 might 提出一种可能性。")
            elif lemma in STANCE_VERBS and pos=="VERB":
                reading = stance_reading(sent, token, sentence)
                if reading:
                    feature, subject, content, evidence = reading
                    if not content:
                        evidence += " 当前输入止于 that，后续命题尚未给出。"
                    add(feature, token, token, evidence, source=subject, incomplete=not content,
                        scope=sent.owner[content["start"]]["id"] if content else None)
            elif word=="of" and next_word=="course":
                add("affirm",token,following,"固定短语将判断呈现为可共同接受。")
            elif word=="according" and next_word=="to":
                obj = sent.child(following,{"pobj","obj"})
                if obj and obj["lemma"].lower() not in {"plan","schedule","size","type"}:
                    add("acknowledge",token,following,"据来源引述的介词结构。",source=obj)
        if "graduation" not in branches:
            continue
        if word in UP | DOWN and dep=="advmod" and head["pos"] in {"ADJ","ADV","VERB"}:
            add("process_vigour" if head["pos"]=="VERB" else "quality_degree",token,token,
                "程度副词直接修饰品质或过程。",target=head,direction="up" if word in UP else "down")
        elif word in {"many","few","numerous","countless"} and head["pos"]=="NOUN" and dep in {"amod","det","nummod"}:
            add("number",token,token,"数量标记直接修饰可数名词。",target=head,direction="down" if word=="few" else "up")
        elif word in {"true","real"} and dep=="amod" and head["lemma"].lower() in CATEGORY:
            add("sharpen",token,token,"原型修饰语强调类别身份。",target=head,direction="up")
        elif word=="of" and next_word=="sorts" and head["pos"]=="NOUN":
            add("soften",token,following,"名词后的 of sorts 弱化类别归属。",target=head,direction="down")
    return rows
