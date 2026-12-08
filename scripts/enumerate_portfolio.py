"""Enumerate public accelerator/investor portfolio pages (server-rendered HTML only; robots respected; 2 s delay).

Usage: python scripts/enumerate_portfolio.py antler [max_pages]
Writes provisional records to data/discovery_other.jsonl (separate from YC discovery) and coverage["other_portfolios"].
Fields available on Antler cards: name, one-liner. Sector/location/year filters are client-side, so they are NOT
captured; B2B status is inferred by keyword (agent inference) and labelled as such.
"""
import json, re, sys, time
from html import unescape
from pathlib import Path
from urllib.parse import urljoin
import httpx
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import store
from fetch import robots_ok, next_source_id, UA

B2B_PAT = re.compile(r"\b(b2b|enterprise|businesses|teams|compan(y|ies)|saas|platform for|workflow|automat|compliance|procure|invoice|accounting|sales|crm|devops|security|logistics|supply chain|manufactur|insurance|legal|hr\b|recruit|operations|api|developer|infrastructure|agents? for)\b", re.I)
CONSUMER_PAT = re.compile(r"\b(consumer|shop(pers)?|wardrobe|dating|fitness|parents|students|gamers|travel(l)?ers|personal|creator economy|esim|co-living|supplement)\b", re.I)
AI_PAT = re.compile(r"\b(ai|agent|agents|agentic|llm|genai|generative|machine learning|copilot)\b", re.I)

SITES = {"antler": {"url": "https://www.antler.co/portfolio", "publisher": "Antler"}}


def _field(card, name):
    return [re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", "", v))).strip()
            for v in re.findall(rf'fs-cmsfilter-field="{name}"[^>]*>(.*?)</(?:p|div)>', card, re.S)]


def parse_antler(html):
    # Each company is a Finsweet CMS card with fs-cmsfilter-field="name"/"description"/"location"/"sector"/"year"
    out = []
    for card in html.split('class="portco_card"')[1:]:
        names = _field(card, "name")
        if not names or not names[0]:
            continue
        desc = _field(card, "description")
        years = [y for y in _field(card, "year") if re.fullmatch(r"20\d\d", y)]
        out.append({"name": names[0], "one_liner": desc[0] if desc else None,
                    "locations": [x for x in _field(card, "location") if x], "sectors": [x for x in _field(card, "sector") if x],
                    "year": int(years[0]) if years else None})
    nxt = re.search(r'href="(\?[a-z0-9]+_page=\d+)"[^>]*(?:aria-label="Next Page"|class="[^"]*w-pagination-next)', html) or \
        re.search(r'class="[^"]*w-pagination-next[^"]*"[^>]*href="(\?[^"]+)"', html)
    return out, (nxt.group(1) if nxt else None)


def main(site, max_pages=40):
    cfg = SITES[site]
    recs, pages, url, fails = [], 0, cfg["url"], []
    srcs = store.read_jsonl(store.DATA / "sources.jsonl")
    hashes = []
    with httpx.Client(headers={"User-Agent": UA}, timeout=30, follow_redirects=True) as cl:
        if not robots_ok(url, cl):
            store.log_error("robots_blocked", url=url); raise SystemExit("robots disallow")
        while url and pages < max_pages:
            r = cl.get(url); pages += 1
            if r.status_code != 200:
                fails.append({"url": url, "status": r.status_code}); store.log_error("pagination_failure", url=url, status=r.status_code); break
            hashes.append(store.sha256(r.content))
            items, nxt = parse_antler(r.text)
            recs += items
            store.log_query(url, "httpx", results=len(items))
            url = urljoin(cfg["url"], nxt) if nxt else None
            time.sleep(2)
    src = {"schema_version": "1.0", "source_id": next_source_id(srcs), "requested_url": cfg["url"], "final_url": cfg["url"],
           "canonical_url": cfg["url"], "title": f"{cfg['publisher']} portfolio directory", "publisher": cfg["publisher"], "author": None,
           "source_type": "portfolio_directory", "published_date": None, "date_precision": None, "retrieved_at": store.now(),
           "access_status": "opened" if recs else "failed", "http_status": 200 if recs else None,
           "content_hash": store.sha256("".join(hashes).encode()) if hashes else None, "primary": True, "family": f"{site}-portfolio",
           "excerpt": None, "notes": f"{pages} page(s) fetched; hash is over concatenated page hashes.",
           "limitations": "Cards expose name and one-liner only; sector/location/year are client-side filters and not captured; funding not shown.",
           "claims_supported": []}
    prior = next((s for s in srcs if s["requested_url"] == cfg["url"]), None)
    if prior:
        src["source_id"] = prior["source_id"]
        store.upsert_jsonl(store.DATA / "sources.jsonl", "source_id", src)
    else:
        store.append_jsonl(store.DATA / "sources.jsonl", src)
    seen, out = set(), []
    yc_names = {r["name"].lower() for r in store.read_jsonl(store.DATA / "discovery.jsonl")}
    for x in recs:
        k = x["name"].lower()
        if k in seen:
            continue
        seen.add(k)
        t = (x.get("one_liner") or "")
        sec = " ".join(x.get("sectors") or [])
        b2b = (("Enterprise Software" in sec) or bool(B2B_PAT.search(t))) and not ("ConsumerTech" in sec or CONSUMER_PAT.search(t))
        out.append({"schema_version": "1.0", "company_id": f"{site.upper()}-{re.sub(r'[^a-z0-9]+', '-', k).strip('-')}", "name": x["name"],
                    "one_liner": x.get("one_liner"), "accelerator": cfg["publisher"], "record_stage": "provisional",
                    "locations": x.get("locations"), "sectors": x.get("sectors"), "antler_year": x.get("year"),
                    "b2b_inferred": b2b, "b2b_basis": "Antler sector tag (Enterprise Software & SaaS) or keyword inference on one-liner; ConsumerTech excluded", "ai_related": bool(AI_PAT.search(t)),
                    "also_in_yc_by_name": k in yc_names,
                    "cohort_flags": {"accelerator_in_window": (x["year"] >= 2022) if x.get("year") else None,
                                     "accelerator_missing_reason": None if x.get("year") else "year tag absent on card",
                                     "founded_in_window": None, "funded_in_window": None, "acquired_in_window": None},
                    "domain": None, "status": "unknown", "source_ids": [src["source_id"]], "last_verified": store.now()[:10]})
    p = store.DATA / "discovery_other.jsonl"
    keep = [r for r in store.read_jsonl(p) if r.get("accelerator") != cfg["publisher"]]
    store.atomic_write_json  # noqa (atomic rewrite below)
    import os, tempfile
    fd, tmp = tempfile.mkstemp(dir=p.parent)
    with os.fdopen(fd, "w") as f:
        for r in keep + out:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    os.replace(tmp, p)
    cov = store.read_json(store.DATA / "coverage.json", {})
    cov.setdefault("other_portfolios", {})[site] = {
        "source_id": src["source_id"], "pages_fetched": pages, "pagination_failures": fails, "records": len(out),
        "claimed_portfolio_size": "1,800+ (site text)", "b2b_inferred": sum(r["b2b_inferred"] for r in out),
        "ai_related_by_keyword": sum(r["ai_related"] for r in out), "name_overlap_with_yc": sum(r["also_in_yc_by_name"] for r in out),
        "with_year": sum(1 for r in out if r["antler_year"]), "accelerator_in_window_2022plus": sum(1 for r in out if r["cohort_flags"]["accelerator_in_window"]),
        "india_located": sum(1 for r in out if "India" in (r.get("locations") or [])),
        "b2b_ai_india": sum(1 for r in out if r["b2b_inferred"] and r["ai_related"] and "India" in (r.get("locations") or [])),
        "sector_counts": dict(__import__("collections").Counter(s for r in out for s in (r.get("sectors") or [])).most_common(12)),
        "year_counts": dict(sorted(__import__("collections").Counter(r["antler_year"] for r in out if r["antler_year"]).items())),
        "note": "Name-only dedupe against YC. 'Year' is Antler's card year tag (cohort/investment year; meaning not documented), used as accelerator_in_window proxy (>=2022). Site claims 1,800+ but only the paginated set above is exposed in HTML; remainder unknown. B2B is inferred (sector tag or keywords)."}
    store.atomic_write_json(store.DATA / "coverage.json", cov)
    store.log_event("enumeration", f"{site} portfolio enumerated", records=len(out), pages=pages)
    print(json.dumps(cov["other_portfolios"][site], indent=1))


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 40)
