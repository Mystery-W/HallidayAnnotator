"""Estimate sentence-paired bootstrap intervals for the two external micro-F1 differences."""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path


def f1(tp: int, fp: int, fn: int) -> float:
    """Use unrounded micro F1 until the final display."""
    return 2*tp/max(1,2*tp+fp+fn)


def compare(base: dict, candidate: dict, replicates: int = 5000) -> dict:
    """Resample aligned document IDs. A sampled sentence contributes counts to both versions."""
    if base["ids_sha256"] != candidate["ids_sha256"]:
        raise ValueError("Sample IDs differ")
    rows = list(zip(base["by_document"],candidate["by_document"],strict=True))
    result = {}
    for task in base["metrics"]:
        rng = random.Random(4714)
        deltas = []
        pairs = [(old["counts"][task],new["counts"][task]) for old,new in rows]
        for _ in range(replicates):
            old,new = zip(*rng.choices(pairs,k=len(pairs)))
            deltas.append(100*(f1(*map(sum,zip(*new)))-f1(*map(sum,zip(*old)))))
        deltas.sort()
        result[task] = [round(deltas[int(p*(replicates-1))],3) for p in (0.025,0.975)]
    return result


def main() -> None:
    """Print exploratory percentile intervals in percentage points."""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base",type=Path)
    p.add_argument("candidate",type=Path)
    args = p.parse_args()
    print(json.dumps(compare(*[json.loads(s.read_text("utf8")) for s in (args.base,args.candidate)])))


if __name__ == "__main__":
    main()
