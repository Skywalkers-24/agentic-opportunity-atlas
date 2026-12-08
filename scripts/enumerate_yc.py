"""Enumerate YC companies from the yc-oss unofficial mirror of YC's public directory (Algolia index).

- Records the dataset as a source (hash, retrieval time). Third-party mirror: NOT the YC site itself.
- Writes provisional discovery records for B2B companies in YC batches within the 3-year YC window.
- Non-B2B companies in-window are only counted in coverage (not enriched, not stored as records).
- Keeps accelerator_in_window separate from founded/funded/acquired flags (founding dates are not in
  this dataset, so founded_in_window = null with missing_reason).
"""
import json, re, sys
from collections import Counter
from pathlib import Path
import httpx
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import store
from fetch import next_source_id, robots_ok, UA

URL = "https://yc-oss.github.io/api/companies/all.json"
IN_WINDOW_BATCHES = ["Winter 2024", "Spring 2024", "Summer 2024", "Fall 2024", "Winter 2025", "Spring 2025",
                     "Summer 2025", "Fall 2025", "Winter 2026", "Spring 2026", "Summer 2026", "Fall 2026"]
AI_PAT = re.compile(r"\b(ai|agent|agents|agentic|llm|gpt|genai|generative|machine learning|ml|copilot|autonomous)\b", re.I)


def norm_domain(u):
    if not u:
        return None
    u = re.sub(r"^https?://", "", u.strip().lower()).split("/")[0]
    return u[4:] if u.startswith("www.") else u


def main():
    with httpx.Client(headers={"User-Agent": UA}, timeout=60) as cl:
        if not robots_ok(URL, cl):
            store.log_error("robots_blocked", url=URL); raise SystemExit("robots disallow")
        r = cl.get(URL)
    rows = store.read_jsonl(store.DATA / "sources.jsonl")
    src = {"schema_version": "1.0", "source_id": next_source_id(rows), "requested_url": URL, "final_url": str(r.url),
           "canonical_url": URL, "title": "yc-oss/api companies/all.json", "publisher": "yc-oss (unofficial, community)",
           "author": None, "source_type": "dataset", "published_date": None, "date_precision": None,
           "retrieved_at": store.now(), "access_status": "opened" if r.status_code == 200 else "failed",
           "http_status": r.status_code, "content_hash": store.sha256(r.content) if r.status_code == 200 else None,
           "primary": False, "family": "yc-directory", "excerpt": None,
           "notes": "Unofficial mirror of YC public directory Algolia index; only publicly launched companies with YC pages.",
           "limitations": "Unlaunched/stealth companies absent; fields self-reported to YC; team_size is a self-reported number at scrape time; no founding date or funding.",
           "claims_supported": []}
    store.append_jsonl(store.DATA / "sources.jsonl", src)
    store.log_query(URL, "httpx")
    if r.status_code != 200:
        raise SystemExit(f"HTTP {r.status_code}")
    data = r.json()
    sid = src["source_id"]
    total = len(data)
    by_batch = Counter(c.get("batch") for c in data)
    inwin = [c for c in data if c.get("batch") in IN_WINDOW_BATCHES]
    b2b = [c for c in inwin if (c.get("industry") == "B2B") or ("B2B" in (c.get("industries") or []))]
    recs, seen = [], {}
    for c in b2b:
        dom = norm_domain(c.get("website"))
        key = dom or ("yc:" + str(c.get("slug")))
        text = " ".join([c.get("one_liner") or "", c.get("long_description") or "", " ".join(c.get("tags") or [])])
        rec = {"schema_version": "1.0", "company_id": f"YC-{c.get('slug')}", "name": c.get("name"), "domain": dom,
               "former_names": c.get("former_names") or [], "one_liner": c.get("one_liner"),
               "record_stage": "provisional", "accelerator": "Y Combinator", "batch": c.get("batch"),
               "status": c.get("status") or "unknown", "industry": c.get("industry"), "sector": c.get("subindustry"),
               "tags": c.get("tags") or [], "regions": c.get("regions") or [], "locations": c.get("all_locations"),
               "team_size": {"value": c.get("team_size"), "type": "self_reported_on_yc_profile", "as_of": src["retrieved_at"][:10]} if c.get("team_size") else None,
               "ai_related": bool(AI_PAT.search(text)), "yc_url": c.get("url"),
               "cohort_flags": {"accelerator_in_window": True, "founded_in_window": None, "founded_missing_reason": "not in dataset",
                                "funded_in_window": None, "funded_missing_reason": "not enriched", "acquired_in_window": c.get("status") == "Acquired" or None},
               "funding_total": None, "funding_missing_reason": "not in dataset", "valuation": None, "valuation_missing_reason": "not disclosed in dataset",
               "buyer": None, "source_ids": [sid], "last_verified": src["retrieved_at"][:10]}
        if key in seen:
            seen[key].setdefault("aliases", []).append(rec["name"]); continue
        seen[key] = rec; recs.append(rec)
    p = store.DATA / "discovery.jsonl"
    import os, tempfile
    fd, tmp = tempfile.mkstemp(dir=p.parent)
    with os.fdopen(fd, "w") as f:
        for x in recs:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    os.replace(tmp, p)
    cov = store.read_json(store.DATA / "coverage.json", {})
    cov["yc"] = {"source_id": sid, "dataset_total_companies": total, "in_window_batches": IN_WINDOW_BATCHES,
                 "in_window_total": len(inwin), "in_window_b2b": len(b2b), "in_window_non_b2b_excluded": len(inwin) - len(b2b),
                 "deduplicated_b2b_records": len(recs), "duplicates_merged": len(b2b) - len(recs),
                 "b2b_ai_related_by_keyword": sum(1 for x in recs if x["ai_related"]),
                 "per_batch_all": {b: by_batch.get(b, 0) for b in IN_WINDOW_BATCHES},
                 "per_batch_b2b": {b: sum(1 for x in b2b if x.get("batch") == b) for b in IN_WINDOW_BATCHES},
                 "status_counts_b2b": dict(Counter(x["status"] for x in recs)),
                 "subindustry_counts_b2b": dict(Counter(x["sector"] for x in recs).most_common(40)),
                 "note": "Denominator = publicly launched companies in yc-oss mirror; unlaunched companies unknown.",
                 "other_batches_present": sorted([b for b in by_batch if b and b not in IN_WINDOW_BATCHES])[-8:]}
    store.atomic_write_json(store.DATA / "coverage.json", cov)
    store.log_event("enumeration", "YC in-window B2B discovery written", records=len(recs), source_id=sid)
    print(json.dumps(cov["yc"], indent=1)[:3000])


if __name__ == "__main__":
    main()
