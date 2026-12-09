"""English appraisal vocabulary grouped by meaning and by licensed construction.

The attitude inventory keeps noun senses separate from adjective/verb homonyms.
The engagement profiles are priors for clauses with a propositional complement;
the grammatical subject and the local commitment frame select the reading.
"""
from __future__ import annotations


# (attitude family, most specific supported feature, lexical polarity)
NOUN_GROUPS = {
    ("judgement", "capacity", "negative"):
        "fool simpleton dunce nitwit dimwit halfwit ignoramus imbecile buffoon blockhead "
        "nincompoop numbskull numskull bonehead airhead dunderhead dullard bungler blunderer incompetent moron oaf",
    ("judgement", "capacity", "positive"):
        "prodigy virtuoso mastermind polymath luminary whiz whizz ace",
    ("judgement", "tenacity", "negative"):
        "quitter slacker shirker idler loafer weakling deserter",
    ("judgement", "tenacity", "positive"):
        "stalwart workhorse fighter trouper",
    ("judgement", "veracity", "negative"):
        "deceiver cheat impostor imposter charlatan swindler trickster perjurer fibber fabulist pretender",
    ("judgement", "propriety", "negative"):
        "bigot tyrant oppressor tormentor exploiter traitor backstabber betrayer sadist "
        "vandal thug crook profiteer scoundrel miscreant malefactor reprobate brute rascal extortionist jerk troublemaker",
    ("judgement", "propriety", "positive"):
        "benefactor philanthropist humanitarian altruist peacemaker",
    ("appreciation", "valuation", "positive"):
        "godsend boon breakthrough milestone achievement accomplishment lifesaver asset treasure gem",
    ("appreciation", "valuation", "negative"):
        "flop debacle blunder travesty fiasco calamity catastrophe setback liability waste boondoggle",
    ("appreciation", "quality", "positive"): "marvel wonder delight",
    ("appreciation", "quality", "negative"): "eyesore monstrosity abomination nightmare disappointment",
    ("appreciation", "impact", "positive"): "sensation showstopper revelation",
    ("appreciation", "impact", "negative"): "anticlimax letdown bore",
    ("appreciation", "balance", "negative"): "mishmash jumble hodgepodge muddle",
}
NOUN_READINGS = {word:(kind,feature,polarity) for (kind,feature,polarity),words in NOUN_GROUPS.items()
                 for word in words.split()}

# Restrict prominent literal or descriptive homonyms to an evaluative naming frame.
PREDICATIVE_NOUNS = frozenset(
    "ace asset treasure gem waste liability wonder nightmare fighter workhorse sensation "
    "revelation bore marvel".split()
)

# Lexical groups are separated by what the author does with the proposition. For
# example, an external researcher asserting a proposition can simply be attributed.
STANCE_GROUPS = {
    "assert": "argue contend maintain insist assert affirm avow declare reiterate emphasize emphasise "
              "stress underscore underline reaffirm submit aver proclaim",
    "entertain": "think believe suspect suppose guess imagine conjecture hypothesize hypothesise "
                 "speculate surmise presume postulate posit suggest propose",
    "concede": "admit concede grant acknowledge",
    "report": "say report write state note observe remark mention explain announce indicate testify recount",
    "distance": "claim allege",
    "endorse": "demonstrate prove show establish confirm verify substantiate reveal corroborate",
}
STANCE_VERBS = {w:group for group,forms in STANCE_GROUPS.items() for w in forms.split()}
