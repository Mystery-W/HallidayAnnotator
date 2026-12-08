"""IFG4 §9.3 realizations used in the explicit-message experiment.

Keys are catalogue IDs. BOOK lists additions motivated by Table 9-6;
SUPPLEMENT contains project-authored contemporary alternatives. AMBIGUOUS
records competing readings even when there is insufficient evidence to choose.
"""

from .discourse_inventory import MESSAGE_MARKERS

BOOK = {
    "N-004": "that is|i mean|i mean to say",
    "N-005": "to illustrate", "N-006": "at least", "N-010": "to get back to the point",
    "N-011": "briefly", "N-012": "actually", "N-019": "secondly",
    "N-020": "at this point|here|now", "N-021": "hitherto|up to now",
    "N-022": "lastly|last of all", "N-023": "at once", "N-024": "soon",
    "N-026": "next day|that morning", "N-033": "because of that|for",
    "N-037": "in that event", "N-039": "still|though|all the same",
    "N-040": "there|in that respect", "N-041": "elsewhere",
}
SUPPLEMENT = {
    "N-004": "to rephrase|in essence|in plain terms",
    "N-005": "as an illustration|as an example|for one thing",
    "N-006": "to be exact|to be accurate",
    "N-007": "on a different note", "N-008": "in any event|anyhow|at any rate",
    "N-010": "back to the point|back to the question",
    "N-011": "in sum|in brief|in a nutshell|overall|to summarize|to summarise",
    "N-013": "additionally|what is more|what's more|on top of that",
    "N-015": "conversely|by comparison", "N-016": "quite the contrary",
    "N-018": "as an alternative", "N-019": "thereafter|later|thirdly",
    "N-022": "ultimately|eventually", "N-027": "meantime",
    "N-032": "by doing so", "N-033": "accordingly", "N-035": "after all",
    "N-037": "if that is so", "N-039": "that said|having said that|mind you|even then",
}
AMBIGUOUS = {
    "thus": ("N-033","N-005","N-032"), "then": ("N-019","N-033","N-037"),
    "however": ("N-015","N-039"), "yet": ("N-015","N-039"),
    "consequently": ("N-034","N-033"), "here": ("N-020","N-040"),
    "next": ("N-019",), "now": ("N-020",),
}
# Register both arms of the correlative; matching them as one discontinuous
# signal belongs to the positional model, not to the list-only treatment.
PAIRS = {
    "on the other hand": ("on the one hand","N-015"),
    "secondly": ("firstly","N-019"),
    "next": ("first","N-019"),
    "then": ("first","N-019"),
}


def expanded() -> dict[str, str]:
    """Return a fresh inventory, preserving every original primary reading."""
    groups = {k:v.split("|") for k,v in MESSAGE_MARKERS.items()}
    for source in (BOOK,SUPPLEMENT):
        for code, forms in source.items():
            groups[code].extend(forms.split("|"))
    return {k:"|".join(dict.fromkeys(v)) for k,v in groups.items()}
