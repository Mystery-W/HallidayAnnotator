"""Shared evidence records. All coordinates are Python Unicode code-point offsets [start,end)."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

DATA = Path(__file__).parent / "data"
STATUSES = {"observed", "inferred", "candidate", "undetermined"}


@lru_cache(maxsize=1)
def catalogue() -> dict:
    """Load the IFG4 project codebook only once; callers treat its contents as read-only."""
    return json.loads((DATA / "systems.json").read_text(encoding="utf-8"))


def record(code: str, evidence: str, status: str) -> dict:
    """Resolve stable code and expose the bilingual category and delicacy path in every export."""
    entry = catalogue()[code]
    if status not in STATUSES or not evidence:
        raise ValueError(f"Invalid status or missing evidence for {code}: {status}")
    return {"code": code, "label": entry["en"], "zh": entry["zh"], "system_path": entry["path"],
            "status": status, "evidence": evidence}


def add(unit: dict, code: str, start: int, end: int, evidence: str,
        status: str = "inferred", alternatives: list | None = None) -> dict:
    """Append a selection or constituent span to the owning clause or document."""
    item = record(code, evidence, status)
    item.update(start=start, end=end)
    if alternatives:
        item["alternatives"] = alternatives
    unit["annotations"].append(item)
    return item


def edge(doc: dict, code: str, source: str, target: str, evidence: str,
         status: str = "candidate", **extra: Any) -> dict:
    """Store cross-unit links outside the tree so that overlapping metafunctions survive export."""
    item = record(code, evidence, status)
    item.update(id=f"r{len(doc['relations']) + 1}", source=source, target=target, **extra)
    doc["relations"].append(item)
    return item
