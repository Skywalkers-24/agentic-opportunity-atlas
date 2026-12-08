"""Demand signal from Y Combinator B2B companies 2020 to 2026 (and Antler) for an idea's keywords.

A company matches when its own description (one-liner, tags, sector) contains at least 2 of the idea's keywords
(or all of them if the idea has fewer than 2). This is keyword inference on self-reported text, not a human review.
Rates use companies per batch because YC ran more batches in later years.
"""
import re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import store

_C = {}


def _norm(t):
    return " " + re.sub(r"[^a-z0-9&]+", " ", (t or "").lower()) + " "


def _load():
    if _C:
        return _C
    recs = []
    for f in ("discovery_yc_2020_2023.jsonl", "discovery.jsonl", "discovery_yc_more_2020_2026.jsonl"):
        for r in store.read_jsonl(store.DATA / f):
            m = re.match(r"(Winter|Spring|Summer|Fall) (\d{4})", r.get("batch") or "")
            recs.append({"name": r["name"], "src": "YC", "cohort": r.get("batch"), "year": int(m.group(2)) if m else None, "status": r.get("status"),
                         "ai": bool(r.get("ai_related")), "one_liner": r.get("one_liner"), "text": _norm(" ".join([r.get("one_liner") or "", " ".join(r.get("tags") or []), r.get("sector") or ""]))})
    for r in store.read_jsonl(store.DATA / "discovery_other.jsonl"):
        recs.append({"name": r["name"], "src": "Antler", "cohort": f"Antler {r.get('antler_year')}", "year": r.get("antler_year"), "status": r.get("status"),
                     "ai": bool(r.get("ai_related")), "one_liner": r.get("one_liner"),
                     "text": _norm(" ".join([r.get("one_liner") or "", " ".join(r.get("sectors") or [])]))})
    tr = store.read_json(store.DATA / "yc_trends.json", {}) or {}
    pb = {y["year"]: len(y["batches"]) for y in tr.get("per_year", [])}
    _C.update(recs=recs, early_batches=sum(pb.get(y, 0) for y in (2020, 2021, 2022, 2023)) or 1, late_batches=sum(pb.get(y, 0) for y in (2024, 2025, 2026)) or 1)
    return _C


def signal(kws, min_hits=2, stopwords=()):
    """stopwords: keywords ignored entirely (config/judges_v3.json yc_keyword_stopwords), so generic words cannot inflate matches."""
    C = _load()
    stop = {s.lower() for s in stopwords}
    kws = [k for k in kws if k.lower().strip() not in stop]
    need = min(min_hits, len(kws))
    keys = [" " + _norm(k).strip() for k in kws if _norm(k).strip()]
    hit = [r for r in C["recs"] if sum(1 for k in keys if k in r["text"]) >= need]
    yc = [r for r in hit if r["src"] == "YC"]
    early = [r for r in yc if r["year"] and r["year"] <= 2023]
    late = [r for r in yc if r["year"] and r["year"] >= 2024]
    ant = [r for r in hit if r["src"] == "Antler"]
    er, lr = len(early) / C["early_batches"], len(late) / C["late_batches"]
    mult = None if not early else round(lr / er, 2)
    recent = len(late) + len(ant)
    peers = sorted(hit, key=lambda r: (-(r["year"] or 0), r["name"]))
    return {"yc_total": len(yc), "yc_early": len(early), "yc_late": len(late), "antler": len(ant), "recent": recent, "rate_multiple": mult,
            "early_per_batch": round(er, 2), "late_per_batch": round(lr, 2),
            "active_share": round(sum(1 for r in yc if r["status"] == "Active") / len(yc), 2) if yc else None,
            "yc_acquired": sum(1 for r in yc if r["status"] == "Acquired"), "keywords_used": kws,
            "ai_share": round(sum(1 for r in yc if r["ai"]) / len(yc), 2) if yc else None,
            "peers": [{"name": r["name"], "cohort": r["cohort"], "status": r["status"], "one_liner": r["one_liner"], "source": r["src"]} for r in peers[:14]]}
