"""English realizations used in Chapters 7–10 analyses.

These are independently authored search cues. A matching expression enters a
decision rule; it does not by itself establish a relation or discourse referent.
Code IDs are those of the supplied IFG4 workbook.
"""

# Dependent/coordinate clause markers. Order is resolved by longest match.
CLAUSE_MARKERS = {
    "K-012": "in other words|that is to say|that is",
    "K-013": "for example|for instance",
    "K-014": "to be precise|more precisely|or rather",
    "K-016": "and|and also|but also",
    "K-017": "nor|neither",
    "K-018": "but|whereas|yet",
    "K-019": "but instead|instead of|rather than",
    "K-020": "except that|except when|except for",
    "K-021": "or|or else",
    "K-022": "while|when|whenever|as soon as|as long as|as",
    "K-023": "after|since|once|and then|and afterwards",
    "K-024": "before|until|till",
    "K-025": "where|wherever",
    "K-026": "by",
    "K-027": "as if|as though|just as|as much as",
    "K-028": "because|given that|seeing that|now that",
    "K-029": "in order to|in order that|so as to|so that",
    "K-030": "so|and so|so much so that|such that",
    "K-031": "if|provided that|providing that|assuming that|in case",
    "K-032": "unless|otherwise",
    "K-033": "although|though|even though|even if|despite the fact that",
}
MARKER_ALTERNATIVES = {
    "while": ["K-018", "K-033"], "as": ["K-027", "K-028"],
    "since": ["K-028"], "but": ["K-033", "K-019"],
    "and": ["K-023", "K-030"], "so that": ["K-030"], "yet": ["K-033"],
}

# Conjunctive Adjuncts connect messages. The enclosing rule requires another
# message and locates the actual cue in the new message.
MESSAGE_MARKERS = {
    "N-004": "in other words|that is to say|put differently|to put it another way",
    "N-005": "for instance|for example|by way of illustration",
    "N-006": "or rather|more precisely|to be more precise|to be precise",
    "N-007": "by the way|incidentally|as an aside",
    "N-008": "anyway|in any case|leaving that aside|be that as it may",
    "N-009": "in particular|more especially|specifically",
    "N-010": "to resume|as i was saying|to return to|returning to",
    "N-011": "in short|to sum up|in conclusion|in summary|all in all",
    "N-012": "in fact|as a matter of fact|indeed",
    "N-013": "moreover|furthermore|in addition|also|besides|and",
    "N-014": "nor|neither",
    "N-015": "however|on the other hand|by contrast|in contrast|but|yet",
    "N-016": "instead|on the contrary|rather",
    "N-017": "apart from that|except for that|excepting that",
    "N-018": "alternatively|or alternatively|or else",
    "N-019": "then|next|afterwards|afterward|after that|subsequently",
    "N-020": "at the same time|just then|simultaneously",
    "N-021": "previously|before that|earlier",
    "N-022": "finally|in the end|at last",
    "N-023": "immediately afterwards|thereupon|right afterwards|straightaway",
    "N-024": "after a while|soon afterwards|before long",
    "N-025": "next time|the next time|on another occasion",
    "N-026": "the next day|the following day|an hour later|a day later",
    "N-027": "meanwhile|in the meantime|all that time",
    "N-028": "until then|up to that point|by then",
    "N-029": "at that moment|at this moment|at that point",
    "N-030": "likewise|similarly|in the same way",
    "N-031": "in a different way|quite differently",
    "N-032": "thereby|by such means|in this way",
    "N-033": "therefore|thus|hence|so",
    "N-034": "as a result|in consequence|consequently|as a consequence",
    "N-035": "for that reason|on account of this|for this reason",
    "N-036": "for that purpose|with this in view|to that end",
    "N-037": "in that case|under the circumstances|if so",
    "N-038": "otherwise|if not",
    "N-039": "nevertheless|nonetheless|even so|despite this|for all that",
    "N-040": "in this respect|as to that|with regard to this",
    "N-041": "in other respects|in all other respects",
}

# Lemmas licensed by an independently identifiable complement or quote.
SAY = set("""say tell report claim argue explain insist assert announce add answer ask
reply suggest propose warn remind advise mention promise declare agree confirm deny
predict complain write remark whisper shout mutter scream repeat request order
command recommend instruct urge assure encourage threaten concede state reveal allege
signal conclude testify acknowledge note demand indicate""".split())
THINK = set("""think believe imagine guess wonder hope expect suppose assume suspect
doubt dream decide anticipate foresee predict consider wish want fear know reckon
remember forget understand conclude realize feel""".split())
PERCEIVE = set("watch see hear notice observe feel smell perceive spot witness".split())
FACTIVE = set("regret resent appreciate deplore rejoice surprise astonish amaze".split())
PROJECTION_NOUNS = set("""claim statement report assertion argument insistence view
opinion proposal request demand suggestion news rumor rumour belief thought idea
suspicion expectation prediction assumption question promise threat verdict judgment judgement decision""".split())
FACT_NOUNS = set("fact case possibility probability likelihood certainty evidence proof indication".split())
EXPANSION_NOUNS = set("reason cause purpose condition time occasion place way manner result".split())

# Group-rank controlled verbal predicates, with aspect and subject constraints
# supplied by the classifier. Periphrastic entries are handled there.
GROUP_HEADS = {
    "M-009": "keep continue carry go", "M-010": "begin start stop cease finish",
    "M-011": "take", "M-012": "seem appear", "M-013": "prove turn",
    "M-014": "try attempt strive endeavor endeavour contrive avoid",
    "M-015": "manage succeed fail", "M-016": "able unable", "M-017": "learn practise practice",
    "M-018": "tend", "M-019": "hasten venture hesitate risk regret",
    "M-020": "happen remember forget", "M-021": "", "M-022": "come get",
    "M-023": "help", "M-024": "", "M-025": "encourage enable teach",
    "M-026": "make force", "M-027": "have oblige", "M-028": "let allow permit",
    "M-029": "remind", "M-030": "want prefer wish desire long like",
    "M-031": "intend decide consider resolve plan", "M-032": "hope expect aspire",
    "M-033": "need require", "M-034": "fear afraid", "M-035": "ask request",
    "M-036": "agree consent refuse decline", "M-037": "promise vow threaten",
    "M-038": "pretend", "M-039": "claim allege",
}
HEAD_CODE = {word: code for code, words in GROUP_HEADS.items() for word in words.split()}

# Productive nominalizations are ambiguous. A small auditable set identifies a
# candidate source figure or quality; WordNet adds lexical semantic relations.
NOMINALS = dict(pair.split("/") for pair in """
expansion/expand reduction/reduce increase/increase growth/grow heating/heat
cooling/cool evaporation/evaporate condensation/condense movement/move
measurement/measure assessment/assess agreement/agree failure/fail success/succeed
arrival/arrive departure/depart refusal/refuse decision/decide loss/lose death/die
completion/complete migration/migrate erosion/erode displacement/displace
explanation/explain discussion/discuss investigation/investigate conversion/convert
transformation/transform adoption/adopt recovery/recover absorption/absorb
construction/construct examination/examine destruction/destroy rejection/reject
selection/select application/apply interpretation/interpret recognition/recognize
survival/survive collapse/collapse withdrawal/withdraw closure/close explosion/explode
discovery/discover description/describe announcement/announce production/produce
prediction/predict vibration/vibrate collision/collide resistance/resist
rotation/rotate combustion/burn acceleration/accelerate contraction/contract
loss/lose interruption/interrupt intervention/intervene registration/register""".split())
QUALITIES = dict(pair.split("/") for pair in """
density/dense instability/unstable stability/stable reliability/reliable
accuracy/accurate length/long thickness/thick strength/strong weakness/weak
height/high warmth/warm heat/hot coldness/cold ability/able similarity/similar
importance/important likelihood/likely difficulty/difficult complexity/complex
opacity/opaque transparency/transparent availability/available clarity/clear
conductivity/conductive elasticity/elastic diversity/diverse intensity/intense""".split())
