"""Complete YC pass, 2020 to 2026: every business-facing company (all YC industries except Consumer-only).

The earlier passes kept YC's "B2B" industry only, which misses business-facing companies YC files under Fintech,
Healthcare, Industrials, Real Estate and Construction, Government or Education. This pass:
- writes those missing companies to data/discovery_yc_more_2020_2026.jsonl (same record shape as the other YC files);
- writes data/yc_industry_trends.json: counts by YC industry and sub-industry per year, AI share, status, and the
  per-batch change from 2020 to 2023 to 2024 to 2026.
Same source as before (yc-oss mirror of YC's public directory), so no new source row.
"""
import json, os, sys, tempfile
from collections import Counter, defaultdict
from pathlib import Path
import httpx
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import store
from fetch import robots_ok, UA
from enumerate_yc import URL, AI_PAT, norm_domain
from enumerate_yc_2020 import parse_batch
import classify as CL

YEARS = list(range(2020, 2027))
EARLY, LATE = (2020, 2021, 2022, 2023), (2024, 2025, 2026)


def inds(c):
    s = set(c.get("industries") or [])
    if c.get("industry"):
        s.add(c["industry"])
    return s


def text(c):
    return " ".join([c.get("one_liner") or "", c.get("long_description") or "", " ".join(c.get("tags") or [])])


def write_jsonl(p, rows):
    fd, tmp = tempfile.mkstemp(dir=p.parent)
    with os.fdopen(fd, "w") as f:
        for x in rows:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    os.replace(tmp, p)


def main():
    with httpx.Client(headers={"User-Agent": UA}, timeout=120) as cl:
        if not robots_ok(URL, cl):
            raise SystemExit("robots disallow")
        r = cl.get(URL)
    if r.status_code != 200:
        raise SystemExit(f"HTTP {r.status_code}")
    data = r.json()
    sid = next(s["source_id"] for s in store.read_jsonl(store.DATA / "sources.jsonl") if s["requested_url"] == URL)
    rows = [c for c in data if (parse_batch(c.get("batch")) or (0, 0))[0] in YEARS]
    biz = [c for c in rows if not (inds(c) and inds(c) <= {"Consumer"})]
    batches = {y: len({c["batch"] for c in rows if parse_batch(c["batch"])[0] == y}) for y in YEARS}
    nb_e, nb_l = sum(batches[y] for y in EARLY), sum(batches[y] for y in LATE)

    # ---- trends by industry and sub-industry
    def agg(key):
        out = defaultdict(lambda: {"by_year": Counter(), "ai": 0, "n": 0, "status": Counter()})
        for c in biz:
            k = key(c) or "Unspecified"
            y = parse_batch(c["batch"])[0]
            o = out[k]
            o["by_year"][y] += 1; o["n"] += 1; o["status"][c.get("status") or "unknown"] += 1
            o["ai"] += 1 if AI_PAT.search(text(c)) else 0
        res = []
        for k, o in out.items():
            e = sum(o["by_year"][y] for y in EARLY) / max(nb_e, 1)
            l = sum(o["by_year"][y] for y in LATE) / max(nb_l, 1)
            res.append({"name": k, "total": o["n"], "by_year": {str(y): o["by_year"][y] for y in YEARS}, "ai_share": round(o["ai"] / o["n"], 3),
                        "active": o["status"].get("Active", 0), "acquired": o["status"].get("Acquired", 0), "inactive": o["status"].get("Inactive", 0),
                        "early_per_batch": round(e, 2), "late_per_batch": round(l, 2),
                        "multiple": round(l / e, 2) if sum(o["by_year"][y] for y in EARLY) >= 5 else None})
        return sorted(res, key=lambda x: -x["total"])

    ind = agg(lambda c: c.get("industry"))
    sub = agg(lambda c: c.get("subindustry"))
    per_year = [{"year": y, "business_facing": sum(1 for c in biz if parse_batch(c["batch"])[0] == y),
                 "ai": sum(1 for c in biz if parse_batch(c["batch"])[0] == y and AI_PAT.search(text(c))), "batches": batches[y]} for y in YEARS]
    for p in per_year:
        p["ai_share"] = round(p["ai"] / max(p["business_facing"], 1), 3)

    # ---- records missing from the two B2B files
    existing = store.read_jsonl(store.DATA / "discovery.jsonl") + store.read_jsonl(store.DATA / "discovery_yc_2020_2023.jsonl")
    seen = {x["company_id"] for x in existing} | {x["domain"] for x in existing if x.get("domain")}
    out = []
    for c in biz:
        cid, dom = f"YC-{c.get('slug')}", norm_domain(c.get("website"))
        if cid in seen or (dom and dom in seen):
            continue
        seen.add(cid)
        if dom:
            seen.add(dom)
        hits = CL.classify({"one_liner": c.get("one_liner"), "tags": c.get("tags") or [], "sector": c.get("subindustry")})
        y = parse_batch(c["batch"])[0]
        out.append({"schema_version": "1.0", "company_id": cid, "name": c.get("name"), "domain": dom, "former_names": c.get("former_names") or [],
                    "one_liner": c.get("one_liner"), "record_stage": "provisional", "accelerator": "Y Combinator", "batch": c.get("batch"),
                    "status": c.get("status") or "unknown", "industry": c.get("industry"), "industries": c.get("industries") or [], "sector": c.get("subindustry"),
                    "tags": c.get("tags") or [], "regions": c.get("regions") or [], "locations": c.get("all_locations"),
                    "team_size": {"value": c.get("team_size"), "type": "self_reported_on_yc_profile", "as_of": store.now()[:10]} if c.get("team_size") else None,
                    "ai_related": bool(AI_PAT.search(text(c))), "yc_url": c.get("url"),
                    "cohort_flags": {"accelerator_in_window": y >= 2024, "extended_window_2020_2023": y <= 2023, "business_facing_non_b2b_label": True,
                                     "founded_in_window": None, "founded_missing_reason": "not in dataset", "funded_in_window": None,
                                     "funded_missing_reason": "not enriched", "acquired_in_window": c.get("status") == "Acquired" or None},
                    "funding_total": None, "funding_missing_reason": "not in dataset", "valuation": None, "valuation_missing_reason": "not disclosed in dataset",
                    "buyer": None, "source_ids": [sid], "last_verified": store.now()[:10],
                    "clusters_inferred": hits, "cluster_primary_inferred": hits[0] if hits else "unclassified"})
    write_jsonl(store.DATA / "discovery_yc_more_2020_2026.jsonl", out)
    trends = {"schema_version": "1.0", "as_of": store.now()[:10], "source_id": sid, "years": YEARS, "batches_per_year": {str(y): batches[y] for y in YEARS},
              "totals": {"all_2020_2026": len(rows), "business_facing": len(biz), "consumer_only_excluded": len(rows) - len(biz), "new_records": len(out)},
              "per_year": per_year, "industries": ind, "subindustries": sub,
              "fastest_growing_subindustries": sorted([s for s in sub if s["multiple"] is not None], key=lambda s: -s["multiple"])[:15],
              "note": "Business-facing = any YC industry other than Consumer-only. AI share is a keyword proxy on company text. Per-batch rates adjust for YC running more batches in later years. Status is YC's field at snapshot time; later cohorts have had less time to fail."}
    store.atomic_write_json(store.DATA / "yc_industry_trends.json", trends)
    cov = store.read_json(store.DATA / "coverage.json", {})
    cov["yc_full_2020_2026"] = {"business_facing": len(biz), "new_records": len(out), "source_id": sid}
    store.atomic_write_json(store.DATA / "coverage.json", cov)
    store.log_event("enumeration", "YC 2020 to 2026 business-facing pass written", business_facing=len(biz), new_records=len(out))
    print(json.dumps({"totals": trends["totals"], "industries": [(i["name"], i["total"], i["multiple"]) for i in ind[:10]],
                      "fastest": [(s["name"], s["multiple"], s["total"]) for s in trends["fastest_growing_subindustries"][:12]]}, indent=1))


if __name__ == "__main__":
    main()
