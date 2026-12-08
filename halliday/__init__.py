"""Public API for the English IFG4 annotator. Model weights are loaded on the first call."""
__version__ = "0.4.1rc1"


def annotate(text: str, config: dict | None = None) -> dict:
    """Analyze one complete English text, returning a serializable multi-rank evidence graph."""
    from .engine import annotate as run
    return run(text, config)
