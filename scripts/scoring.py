"""Weighted scorecard with null handling. Score = sum(w_i * s_i / 10) * 100 over the rubric.

If some dimensions are null: score is None, known_weight_coverage < 1, and a partial range
[min, max] is reported (unknowns at 0 and at 10). No imputation enters the official score.
"""
import json
from pathlib import Path

RUBRIC = json.loads((Path(__file__).resolve().parents[1] / "config" / "scoring_rubric.json").read_text())
BASE_WEIGHTS = {d["id"]: d["weight"] for d in RUBRIC["dimensions"]}


def score_idea(dims, weights=None):
    w = weights or BASE_WEIGHTS
    known = {k: v for k, v in dims.items() if k in w and v is not None}
    cov = round(sum(w[k] for k in known), 4)
    base = sum(w[k] * known[k] / 10 for k in known) * 100
    unknown_w = sum(w[k] for k in w if k not in known)
    rng = [round(base, 1), round(base + unknown_w * 100, 1)]
    return {"score": round(base, 1) if cov >= 0.999 else None, "known_weight_coverage": cov,
            "partial_range": rng, "official": cov >= RUBRIC["official_rank_min_coverage"] and cov >= 0.999}


def band(score):
    if score is None:
        return "unranked"
    for b, (lo, hi) in RUBRIC["bands"].items():
        if lo <= score < hi:
            return b
    return "D"
