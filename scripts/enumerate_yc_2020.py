"""Extend the YC view to 2020 through 2026.

- Re-reads the same yc-oss mirror used for Winter 2024 to Fall 2026 (source already recorded; no new source row).
- Writes B2B records for batches in 2020 to 2023 to data/discovery_yc_2020_2023.jsonl (the 2024 to 2026 records stay in discovery.jsonl).
- Writes data/yc_trends.json: per-year and per-batch counts, B2B and AI-keyword shares, survival status, and cluster counts by year for 2020 to 2026.
AI share is a keyword proxy on company text (agent inference). Status is YC's own field at the time of the mirror snapshot.
"""
import json, re, sys, os, tempfile
from collections import Counter, defaultdict
from pathlib import Path
import httpx
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import store
from fetch import robots_ok, UA
from enumerate_yc import URL, AI_PAT, norm_domain
import classify as CL

SEASON = {"Winter": 0, "Spring": 1, "Summer": 2, "Fall": 3}


def parse_batch(b):
    m = re.match(r"(Winter|Spring|Summer|Fall) (\d{4})$", b or "")
    return (int(m.group(2)), SEASON[m.group(1)]) if m else None


def main():
    with httpx.Client(headers={"User-Agent": UA}, timeout=90) as cl:
        if not robots_ok(URL, cl):
            raise SystemExit("robots disallow")
        r = cl.get(URL)
    if r.status_code != 200:
        raise SystemExit(f"HTTP {r.status_code}")
    data = r.json()
    srcs = store.read_jsonl(store.DATA / "sources.jsonl")
    sid = next(s["source_id"] for s in srcs if s["requested_url"] == URL)
    yrs = list(range(2020, 2027))
    rows = [c for c in data if (parse_batch(c.get("batch")) or (0, 0))[0] in yrs]
    b2b = [c for c in rows if c.get("industry") == "B2B" or "B2B" in (c.get("industries") or [])]

    def text(c):
        return " ".join([c.get("one_liner") or "", c.get("long_description") or "", " ".join(c.get("tags") or [])])

    def clusters(c):
        return CL.classify({"one_liner": c.get("one_liner"), "tags": c.get("tags") or [], "sector": c.get("subindustry")})

    per_year, per_batch, cl_year = {}, defaultdict(lambda: Counter()), defaultdict(Counter)
    for y in yrs:
        a = [c for c in rows if parse_batch(c["batch"])[0] == y]
        b = [c for c in b2b if parse_batch(c["batch"])[0] == y]
        bai = [c for c in b if AI_PAT.search(text(c))]
        st = Counter(c.get("status") or "unknown" for c in b)
        per_year[y] = {"year": y, "all": len(a), "b2b": len(b), "b2b_share": round(len(b) / max(len(a), 1), 3), "b2b_ai": len(bai),
                       "ai_share_of_b2b": round(len(bai) / max(len(b), 1), 3), "active": st.get("Active", 0), "acquired": st.get("Acquired", 0),
                       "inactive": st.get("Inactive", 0), "active_share": round(st.get("Active", 0) / max(len(b), 1), 3),
                       "batches": sorted({c["batch"] for c in a}, key=parse_batch)}
        for c in b:
            for k in (clusters(c) or ["unclassified"])[:1]:
                cl_year[k][y] += 1
    for c in b2b:
        per_batch[c["batch"]]["b2b"] += 1
        per_batch[c["batch"]]["ai"] += 1 if AI_PAT.search(text(c)) else 0
    for c in rows:
        per_batch[c["batch"]]["all"] += 1
    batches = sorted(per_batch, key=parse_batch)

    # --- records for 2020 to 2023 (B2B), deduplicated against the existing 2024 to 2026 file and within themselves
    existing = store.read_jsonl(store.DATA / "discovery.jsonl")
    seen = {x.get("domain") or x["company_id"] for x in existing} | {x["company_id"] for x in existing}
    out = []
    for c in b2b:
        if parse_batch(c["batch"])[0] > 2023:
            continue
        dom = norm_domain(c.get("website"))
        cid = f"YC-{c.get('slug')}"
        key = dom or cid
        if key in seen or cid in seen:
            continue
        seen.add(key); seen.add(cid)
        hits = clusters(c)
        out.append({"schema_version": "1.0", "company_id": cid, "name": c.get("name"), "domain": dom, "former_names": c.get("former_names") or [],
                    "one_liner": c.get("one_liner"), "record_stage": "provisional", "accelerator": "Y Combinator", "batch": c.get("batch"),
                    "status": c.get("status") or "unknown", "industry": c.get("industry"), "sector": c.get("subindustry"), "tags": c.get("tags") or [],
                    "regions": c.get("regions") or [], "locations": c.get("all_locations"),
                    "team_size": {"value": c.get("team_size"), "type": "self_reported_on_yc_profile", "as_of": store.now()[:10]} if c.get("team_size") else None,
                    "ai_related": bool(AI_PAT.search(text(c))), "yc_url": c.get("url"),
                    "cohort_flags": {"accelerator_in_window": False, "extended_window_2020_2023": True, "founded_in_window": None, "founded_missing_reason": "not in dataset",
                                     "funded_in_window": None, "funded_missing_reason": "not enriched", "acquired_in_window": c.get("status") == "Acquired" or None},
                    "funding_total": None, "funding_missing_reason": "not in dataset", "valuation": None, "valuation_missing_reason": "not disclosed in dataset",
                    "buyer": None, "source_ids": [sid], "last_verified": store.now()[:10],
                    "clusters_inferred": hits, "cluster_primary_inferred": hits[0] if hits else "unclassified"})
    p = store.DATA / "discovery_yc_2020_2023.jsonl"
    fd, tmp = tempfile.mkstemp(dir=p.parent)
    with os.fdopen(fd, "w") as f:
        for x in out:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    os.replace(tmp, p)

    early, late = [2020, 2021, 2022, 2023], [2024, 2025, 2026]

    def per_batch_rate(k, ys):
        nb = sum(len(per_year[y]["batches"]) for y in ys)
        return sum(cl_year[k][y] for y in ys) / max(nb, 1)
    growth = []
    for k in cl_year:
        e, l = per_batch_rate(k, early), per_batch_rate(k, late)
        growth.append({"cluster": k, "early_per_batch": round(e, 2), "late_per_batch": round(l, 2), "multiple": round(l / e, 2) if e else None,
                       "total": sum(cl_year[k].values())})
    trends = {"schema_version": "1.0", "as_of": store.now()[:10], "source_id": sid, "years": yrs, "per_year": [per_year[y] for y in yrs],
              "per_batch": [{"batch": b, **dict(per_batch[b])} for b in batches],
              "clusters_by_year": {k: {str(y): v[y] for y in yrs} for k, v in sorted(cl_year.items(), key=lambda kv: -sum(kv[1].values()))},
              "cluster_growth": sorted(growth, key=lambda g: -(g["multiple"] or 0)),
              "totals": {"all": len(rows), "b2b": len(b2b), "b2b_ai": sum(v["b2b_ai"] for v in per_year.values()), "records_2020_2023": len(out)},
              "note": "Counts come from the yc-oss mirror (publicly launched companies only). B2B uses YC's industry field. AI share is a keyword proxy on company text. "
                      "Cluster is the first rule that matches (agent inference). Batches per year differ (YC added Spring and more batches), so rates use companies per batch."}
    store.atomic_write_json(store.DATA / "yc_trends.json", trends)
    cov = store.read_json(store.DATA / "coverage.json", {})
    cov["yc_2020_2023"] = {"records": len(out), "b2b_in_2020_2023_raw": sum(per_year[y]["b2b"] for y in early), "source_id": sid}
    store.atomic_write_json(store.DATA / "coverage.json", cov)
    store.log_event("enumeration", "YC 2020 to 2023 B2B records and 2020 to 2026 trends written", records=len(out))
    print(json.dumps({"records_2020_2023": len(out), "per_year": [{k: v for k, v in per_year[y].items() if k != "batches"} for y in yrs],
                      "growth_top": trends["cluster_growth"][:12]}, indent=1))


if __name__ == "__main__":
    main()
