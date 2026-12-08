"""Research inspection platform (read-only). Run: .venv/bin/uvicorn dashboard.app:app --host 127.0.0.1 --port 8765

The research agent writes JSON/JSONL under data/. This app only reads it, builds an in-memory index when files
change, and serves validated GET endpoints. There are no write endpoints.
"""
import csv, io, json, re, sys, threading
from collections import Counter, defaultdict
from pathlib import Path
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from lib import store  # noqa: E402

DATA = ROOT / "data"
app = FastAPI(title="Startup research platform", docs_url=None, redoc_url=None)
_lock = threading.Lock()
_state = {"sig": None, "ix": None}
YC_ORDER = ["Winter", "Spring", "Summer", "Fall"]


def _files():
    fs = list(DATA.glob("*.jsonl")) + list(DATA.glob("*.json"))
    for d in ("companies", "ideas", "problems", "market_ideas", "v3_ideas", "research_v3"):
        fs += list((DATA / d).glob("*.json"))
    fs.append(ROOT / "checkpoints" / "state.json")
    return [f for f in fs if f.exists()]


def _sig():
    return tuple(sorted((str(f), f.stat().st_mtime_ns, f.stat().st_size) for f in _files()))


def _load_dir(d):
    out = []
    for p in sorted((DATA / d).glob("*.json")):
        try:
            out.append(json.loads(p.read_text()))
        except Exception:
            pass
    return out


def _cohort_key(c):
    m = re.match(r"(Winter|Spring|Summer|Fall) (\d{4})", c or "")
    return (int(m.group(2)), YC_ORDER.index(m.group(1))) if m else (9999, 9)


def build_index():
    ix = {k: store.read_jsonl(DATA / f"{k}.jsonl") for k in ("sources", "claims", "acquisitions", "evaluations", "discovery", "discovery_other")}
    ix["funding"] = store.read_jsonl(DATA / "funding_events.jsonl")
    ix["discovery_ext"] = store.read_jsonl(DATA / "discovery_yc_2020_2023.jsonl")
    ix["yc_all"] = ix["discovery"] + ix["discovery_ext"]
    ix["yc_trends"] = store.read_json(DATA / "yc_trends.json", {}) or {}
    ix["ai_evidence"] = (store.read_json(DATA / "ai_evidence.json", {}) or {}).get("items", [])
    ix["ideas_raw"] = _load_dir("ideas")
    ix["ranking"] = store.read_json(DATA / "rankings.json", {}) or {}
    ix["coverage"] = store.read_json(DATA / "coverage.json", {}) or {}
    ix["checkpoint"] = store.read_json(ROOT / "checkpoints" / "state.json", {}) or {}
    # companies: YC discovery, overlaid with profiled records, plus Antler
    prof = {c["company_id"]: c for c in _load_dir("companies")}
    comps = []
    for d in ix["yc_all"]:
        c = dict(d, **prof.get(d["company_id"], {}))
        c["source"] = "YC"; c["cohort"] = d.get("batch"); c["profiled"] = d["company_id"] in prof
        comps.append(c)
    for d in ix["discovery_other"]:
        c = dict(d, source=d.get("accelerator") or "Other", cohort=f"Antler {d.get('antler_year')}" if d.get("antler_year") else "Antler",
                 sector=", ".join(d.get("sectors") or []) or None, profiled=False)
        comps.append(c)
    fund = defaultdict(list)
    for f in ix["funding"]:
        fund[f["company"].lower()].append(f)
    acq_by = defaultdict(list)
    for a in ix["acquisitions"]:
        acq_by[a["target"].lower()].append(a)
    for c in comps:
        c["funding"] = fund.get((c.get("name") or "").lower(), [])
        c["acquisition"] = acq_by.get((c.get("name") or "").lower(), [])
    ix["companies"] = comps
    ix["company_by_id"] = {c["company_id"]: c for c in comps}
    by_name = defaultdict(list)
    for c in comps:
        by_name[(c.get("name") or "").lower()].append(c["company_id"])
    ix["company_ids_by_name"] = by_name
    # ideas: merge ranking row
    rrow = {r["idea_id"]: r for r in ix["ranking"].get("ranking", [])}
    ideas = []
    for i in ix["ideas_raw"]:
        r = rrow.get(i["idea_id"], {})
        ideas.append({**i, "rank": r.get("rank"), "band": r.get("band"), "in_top30": r.get("in_top30", i.get("in_top30")),
                      "persona_mean": r.get("persona_mean"), "persona_min": r.get("persona_min"), "persona_max": r.get("persona_max"),
                      "gates_failed": r.get("gates_failed", []), "gates_unknown": r.get("gates_unknown", []), "score_value": (i.get("score") or {}).get("score")})
    ideas.sort(key=lambda x: (x["rank"] is None, x["rank"] or 0, x["idea_id"]))
    ix["ideas"] = ideas
    idea_refs = defaultdict(list)
    for i in ideas:
        for la in i.get("lookalikes", []):
            for cid in by_name.get((la.get("name") or "").lower(), []):
                idea_refs[cid].append({"idea_id": i["idea_id"], "name": i["name"], "score": i["score_value"], "band": i["band"]})
    ix["idea_refs"] = idea_refs
    ix["src_by_id"] = {s["source_id"]: s for s in ix["sources"]}
    ix["claim_by_id"] = {c["claim_id"]: c for c in ix["claims"]}
    mi = _load_dir("market_ideas")
    mi.sort(key=lambda x: x.get("market_rank") or 9999)
    ix["mideas"] = mi
    ix["markets"] = (store.read_json(DATA / "markets.json", {}) or {}).get("markets", [])
    ix["analogs"] = (store.read_json(DATA / "analogs.json", {}) or {}).get("analogs", [])
    v3 = _load_dir("v3_ideas")
    v3.sort(key=lambda x: x.get("rank") or 9999)
    ix["v3"] = v3
    ix["v3_summary"] = store.read_json(DATA / "v3_summary.json", {}) or {}
    ix["v3_library"] = store.read_json(DATA / "research_v3" / "library.json", {}) or {}
    ix["yc_industry"] = store.read_json(DATA / "yc_industry_trends.json", {}) or {}
    return ix


def IX():
    with _lock:
        s = _sig()
        if s != _state["sig"]:
            _state["ix"], _state["sig"] = build_index(), s
        return _state["ix"]


LIGHT_IDEA = ("idea_id", "name", "proposition", "cluster", "status", "decision", "buyer", "price_hypothesis", "recurring_founder_hours_week",
              "operating_cost_month_inr", "biggest_risk", "dimension_scores", "gates", "origin", "lookalike_count", "rank", "band", "in_top30",
              "persona_mean", "persona_min", "persona_max", "gates_failed", "gates_unknown", "score_value")
LIGHT_CO = ("company_id", "name", "domain", "one_liner", "source", "cohort", "status", "sector", "buyer", "team_size", "ai_related",
            "profiled", "locations", "regions", "cluster_primary_inferred", "record_stage")


def light(d, keys):
    return {k: d.get(k) for k in keys}


@app.get("/api/version")
def version():
    IX()
    return {"sig": hash(_state["sig"])}


@app.get("/api/overview")
def overview():
    ix = IX()
    src = ix["sources"]
    return {"counts": {"ideas": len(ix["ideas"]), "test": sum(1 for i in ix["ideas"] if i.get("decision") == "test"),
                       "top30": sum(1 for i in ix["ideas"] if i.get("in_top30")), "companies": len(ix["companies"]),
                       "yc": len(ix["yc_all"]), "antler": len(ix["discovery_other"]), "profiled": sum(1 for c in ix["companies"] if c["profiled"]),
                       "sources": len(src), "opened": sum(1 for s in src if s.get("access_status") == "opened"), "claims": len(ix["claims"]),
                       "acquisitions": len(ix["acquisitions"]), "evaluations": len(ix["evaluations"]), "funding": len(ix["funding"])},
            "top": [light(i, LIGHT_IDEA) for i in ix["ideas"][:6]],
            "targets": ix["coverage"].get("targets_vs_actual", {}), "gaps": ix["coverage"].get("gaps", []),
            "next_action": ix["checkpoint"].get("next_action"), "research_as_of": ix["checkpoint"].get("research_as_of")}


def _bins(vals, lo, hi, step):
    edges = [lo + k * step for k in range(int((hi - lo) / step) + 1)]
    out = []
    for a in edges[:-1]:
        b = a + step
        out.append({"label": f"{a:g} to {b:g}", "value": sum(1 for v in vals if a <= v < b)})
    return out


@app.get("/api/stats")
def stats():
    ix = IX()
    yc, an, ideas, comps = ix["yc_all"], ix["discovery_other"], ix["ideas"], ix["companies"]
    batches = Counter(c.get("batch") for c in yc if c.get("batch"))
    years = Counter(c.get("antler_year") for c in an if c.get("antler_year"))
    scored = [i["score_value"] for i in ideas if i["score_value"] is not None]
    dims = list((ideas[0].get("dimension_scores") or {}).keys()) if ideas else []

    def avg(group, k):
        v = [i["dimension_scores"].get(k) for i in group if i.get("dimension_scores") and i["dimension_scores"].get(k) is not None]
        return round(sum(v) / len(v), 2) if v else None
    top30 = [i for i in ideas if i.get("in_top30")]
    gate_fail = Counter(g for i in ideas for g in i.get("gates_failed", []))
    acq_q = Counter()
    for a in ix["acquisitions"]:
        d = a.get("announced_date") or a.get("close_date")
        if d and len(d) >= 7:
            acq_q[f"{d[:4]} Q{(int(d[5:7]) - 1) // 3 + 1}"] += 1
    team = Counter()
    for c in yc:
        v = (c.get("team_size") or {}).get("value")
        if v is None:
            continue
        team["1 to 2" if v <= 2 else "3 to 5" if v <= 5 else "6 to 10" if v <= 10 else "11 to 25" if v <= 25 else "26+"] += 1
    regions = Counter()
    for c in yc:
        for r in (c.get("regions") or [])[:1]:
            regions[r] += 1
    return {
        "companies": {
            "yc_by_batch": [{"label": b, "value": batches[b]} for b in sorted(batches, key=_cohort_key)],
            "antler_by_year": [{"label": str(y), "value": years[y]} for y in sorted(years)],
            "by_source": [{"label": k, "value": v} for k, v in Counter(c["source"] for c in comps).most_common()],
            "yc_by_status": [{"label": k, "value": v} for k, v in Counter(c.get("status") or "Unknown" for c in yc).most_common()],
            "yc_by_cluster": [{"label": (k or "unclassified").replace("_", " "), "value": v} for k, v in Counter(c.get("cluster_primary_inferred") for c in yc).most_common(14)],
            "antler_by_sector": [{"label": k, "value": v} for k, v in Counter(s for c in an for s in (c.get("sectors") or [])).most_common(8)],
            "yc_team_size": [{"label": k, "value": team[k]} for k in ["1 to 2", "3 to 5", "6 to 10", "11 to 25", "26+"]],
            "yc_regions": [{"label": k, "value": v} for k, v in regions.most_common(8)],
            "ai_share": {"ai": sum(1 for c in comps if c.get("ai_related")), "other": sum(1 for c in comps if not c.get("ai_related"))},
        },
        "ideas": {
            "score_hist": _bins(scored, 40, 65, 2.5),
            "by_band": [{"label": k, "value": v} for k, v in sorted(Counter(i.get("band") or "unranked" for i in ideas).items())],
            "by_decision": [{"label": k, "value": v} for k, v in Counter(i.get("decision") for i in ideas).most_common()],
            "by_origin": [{"label": "Agentic 100" if k == "agentic_100" else "Original 30", "value": v} for k, v in Counter(i.get("origin") for i in ideas).most_common()],
            "gate_fail": [{"label": k, "value": v} for k, v in gate_fail.most_common()],
            "dims_all": [{"label": k, "value": avg(ideas, k)} for k in dims],
            "dims_top30": [{"label": k, "value": avg(top30, k)} for k in dims],
            "scatter": [{"x": i.get("lookalike_count") or 0, "y": i["score_value"], "id": i["idea_id"], "name": i["name"], "decision": i.get("decision")} for i in ideas if i["score_value"] is not None],
        },
        "evidence": {
            "by_access": [{"label": k, "value": v} for k, v in Counter(s.get("access_status") for s in ix["sources"]).most_common()],
            "by_type": [{"label": (k or "other").replace("_", " "), "value": v} for k, v in Counter(s.get("source_type") for s in ix["sources"]).most_common(10)],
            "claims_by_type": [{"label": k, "value": v} for k, v in Counter(c.get("evidence_type") for c in ix["claims"]).most_common()],
            "claims_by_conf": [{"label": k, "value": v} for k, v in Counter(c.get("confidence") for c in ix["claims"]).most_common()],
        },
        "acquisitions": {
            "by_status": [{"label": k, "value": v} for k, v in Counter(a.get("status") for a in ix["acquisitions"]).most_common()],
            "by_quarter": [{"label": k, "value": acq_q[k]} for k in sorted(acq_q)],
        },
    }


@app.get("/api/ideas")
def ideas():
    return [light(i, LIGHT_IDEA) for i in IX()["ideas"]]


@app.get("/api/ideas/{idea_id}")
def idea(idea_id: str):
    if not re.fullmatch(r"IDEA-\d{3}", idea_id):
        raise HTTPException(400, "bad id")
    ix = IX()
    i = next((x for x in ix["ideas"] if x["idea_id"] == idea_id), None)
    if not i:
        raise HTTPException(404, "not found")
    las = [dict(la, company_id=(ix["company_ids_by_name"].get((la.get("name") or "").lower()) or [None])[0]) for la in i.get("lookalikes", [])]
    return {"idea": {**i, "lookalikes": las}, "evaluations": [e for e in ix["evaluations"] if e["idea_id"] == idea_id],
            "claims": [ix["claim_by_id"][c] for c in i.get("claim_ids", []) if c in ix["claim_by_id"]],
            "sources": [ix["src_by_id"][s] for s in i.get("source_ids", []) if s in ix["src_by_id"]]}


PARTS = ("size", "growth", "analog_proof", "yc_demand", "ai_shift", "whitespace")
PART_CAPS = {"size": 25, "growth": 15, "analog_proof": 20, "yc_demand": 15, "ai_shift": 15, "whitespace": 10}
TEST_KEYS = ("serviceable_market_at_least_1b", "analog_valued_at_least_1b", "category_growth_at_least_10pct", "needs_at_most_10pct_of_serviceable_for_100m_arr")


def _mlight(i):
    ba = max(i["analogs"], key=lambda a: a["points"]) if i["analogs"] else None
    return {"idea_id": i["idea_id"], "title": i["title"], "name": i["name"], "rewrites": i.get("rewrites"), "buyer": i["buyer"],
            "agent_does": i["agent_does"], "wedge": i["wedge_vs_analog"], "price": i["price_usd_month"], "risk": i["biggest_risk"],
            "market": i["market_score"]["total"], "parts": {k: i["market_score"][k] for k in PARTS},
            "sens": i["market_score"]["sensitivity"], "qualifies": i["qualifies"], "crowded": i["crowded"],
            "yc_total": i["yc_signal"]["yc_total"], "yc_recent": i["yc_signal"]["recent"], "yc_multiple": i["yc_signal"]["rate_multiple"], "fit": i["founder_fit"]["score"], "rank": i.get("market_rank"),
            "category": i["category_market"]["name"], "cat_key": i["category_market"]["key"], "cagr": i["category_market"]["median_cagr_pct"],
            "serviceable": i["serviceable_usd_b"], "lookalikes": i["lookalike_count"],
            "best_analog": ba["company"] if ba else None, "analogs": [{"company": a["company"], "relevance": a["relevance"]} for a in i["analogs"]],
            "tests": i["billion_test"], "tests_passed": sum(1 for k in TEST_KEYS if i["billion_test"].get(k))}


@app.get("/api/market-ideas")
def market_ideas():
    return [_mlight(i) for i in IX()["mideas"]]


@app.get("/api/market-ideas/{idea_id}")
def market_idea(idea_id: str):
    if not re.fullmatch(r"MI-\d{3}", idea_id):
        raise HTTPException(400, "bad id")
    ix = IX()
    i = next((x for x in ix["mideas"] if x["idea_id"] == idea_id), None)
    if not i:
        raise HTTPException(404, "not found")
    las = [dict(la, company_id=(ix["company_ids_by_name"].get((la.get("name") or "").lower()) or [None])[0]) for la in i.get("lookalikes", [])]
    return {"idea": {**i, "lookalikes": las},
            "claims": [ix["claim_by_id"][c] for c in i.get("claim_ids", []) if c in ix["claim_by_id"]],
            "sources": [ix["src_by_id"][s] for s in i.get("source_ids", []) if s in ix["src_by_id"]]}


@app.get("/api/market-stats")
def market_stats():
    mi = IX()["mideas"]
    if not mi:
        return {"n": 0}
    parts = PARTS
    cat = defaultdict(lambda: {"n": 0, "serv": 0.0, "name": ""})
    for i in mi:
        c = cat[i["category_market"]["key"]]
        c["n"] += 1; c["serv"] += i["serviceable_usd_b"]; c["name"] = i["category_market"]["name"]
    an = Counter(a["company"] for i in mi for a in i["analogs"])
    tp = [sum(1 for k in TEST_KEYS if i["billion_test"].get(k)) for i in mi]
    return {"n": len(mi), "ge90": sum(1 for i in mi if i["market_score"]["total"] >= 90), "ge80": sum(1 for i in mi if i["market_score"]["total"] >= 80),
            "ge70": sum(1 for i in mi if i["market_score"]["total"] >= 70), "pass_all": sum(1 for i in mi if i["billion_test"]["passes_all"]),
            "markets": len(IX()["markets"]), "analogs": len(IX()["analogs"]),
            "hist": _bins([i["market_score"]["total"] for i in mi], 30, 90, 5),
            "tests": [{"label": k, "value": sum(1 for i in mi if i["billion_test"].get(k))} for k in TEST_KEYS],
            "avg_parts": [{"label": k, "value": round(sum(i["market_score"][k] for i in mi) / len(mi), 1)} for k in parts],
            "max_parts": PART_CAPS, "top": max(i["market_score"]["total"] for i in mi), "threshold": 90,
            "ge85": sum(1 for i in mi if i["market_score"]["total"] >= 85),
            "ceiling": _ceiling(),
            "by_category": [{"label": v["name"], "value": round(v["serv"], 1)} for v in sorted(cat.values(), key=lambda v: -v["serv"])[:10]],
            "analog_use": [{"label": k, "value": v} for k, v in an.most_common(12)],
            "tests_dist": [{"label": f"{k} of 4", "value": tp.count(k)} for k in range(5)],
            "scatter": [{"x": i["founder_fit"]["score"], "y": i["market_score"]["total"], "id": i["idea_id"], "name": i["title"]} for i in mi if i["founder_fit"]["score"] is not None]}


def _ceiling():
    """Highest market score a category could reach even if every non-market part were perfect (60 points)."""
    import statistics
    out = []
    for m in IX()["markets"]:
        med = m["median_size_usd_b"] * (0.5 if m["n_estimates"] == 1 else 1) * 0.05
        s = 25 if med >= 2 else 21 if med >= 1 else 16 if med >= 0.5 else 11 if med >= 0.25 else 6 if med >= 0.1 else 2
        c = m["median_cagr_pct"]
        g = 15 if c >= 25 else 12 if c >= 18 else 9 if c >= 12 else 5 if c >= 8 else 2
        out.append({"label": m["name"], "value": s + g + 60})
    return sorted(out, key=lambda x: -x["value"])[:12]


def _v3light(i):
    ba = max(i["analogs"], key=lambda a: a["points"]) if i["analogs"] else None
    return {"idea_id": i["idea_id"], "title": i["title"], "name": i["name"], "upgrades": i.get("upgrades"), "buyer": i["buyer"], "revolution": i["revolution"],
            "risk": i["biggest_risk"], "price": i["price_usd_month"], "themes": i["themes"], "rank": i["rank"], "panel": i["panel"], "robustness": i["robustness"],
            "founder_fit": i["founder_fit"]["score"], "market": (i.get("market") or {}).get("name"), "best_analog": ba["company"] if ba else None,
            "judges": [{"id": j["id"], "score": j["score"]} for j in i["judges"]], "yc_total": i["yc_signal"]["yc_total"], "research_level": i["research_level"]}


@app.get("/api/v3/ideas")
def v3_ideas():
    return [_v3light(i) for i in IX()["v3"]]


@app.get("/api/v3/ideas/{idea_id}")
def v3_idea(idea_id: str):
    if not re.fullmatch(r"V3-\d{3}", idea_id):
        raise HTTPException(400, "bad id")
    ix = IX()
    i = next((x for x in ix["v3"] if x["idea_id"] == idea_id), None)
    if not i:
        raise HTTPException(404, "not found")
    lib = ix["v3_library"]
    pid = set(i["predictions_support"]) | set(i["predictions_warning"])
    return {"idea": i, "predictions": [p for p in lib.get("predictions", []) if p.get("id") in pid],
            "studies": [p for p in lib.get("studies", []) if p.get("id") in set(i["studies"])],
            "claims": [ix["claim_by_id"][c] for c in i.get("claim_ids", []) if c in ix["claim_by_id"]],
            "sources": [ix["src_by_id"][s] for s in i.get("source_ids", []) if s in ix["src_by_id"]]}


@app.get("/api/v3/summary")
def v3_summary():
    ix = IX()
    s = dict(ix["v3_summary"])
    v3 = ix["v3"]
    if v3:
        s["hist"] = _bins([i["panel"]["mean"] for i in v3], 80, 96, 1)
        s["by_theme"] = [{"label": k, "value": v} for k, v in Counter(t for i in v3 if i["panel"]["qualifies"] for t in i["themes"]).most_common(14)]
        s["judge_names"] = {j["id"]: j["name"] for j in v3[0]["judges"]}
    s["yc_industry"] = {k: ix["yc_industry"].get(k) for k in ("totals", "per_year", "industries", "fastest_growing_subindustries")}
    return s


@app.get("/api/v3/library")
def v3_library():
    lib = IX()["v3_library"]
    return {"predictions": lib.get("predictions", []), "studies": lib.get("studies", []),
            "markets": [{k: m.get(k) for k in ("key", "name", "median", "min", "max", "n", "spread_x", "cagr_median", "conservative")} for m in lib.get("markets", [])],
            "analogs": [{k: a.get(k) for k in ("key", "company", "theme", "does", "funding", "val_b", "exit", "as_of", "urls")} for a in lib.get("analogs", [])]}


@app.get("/api/yc-trends")
def yc_trends():
    return IX()["yc_trends"]


@app.get("/api/ai-evidence")
def ai_evidence():
    return IX()["ai_evidence"]


@app.get("/api/analogs")
def analogs_list():
    ix = IX()
    used = defaultdict(list)
    for i in ix["mideas"]:
        for a in i["analogs"]:
            used[a["key"]].append({"idea_id": i["idea_id"], "title": i["title"], "relevance": a["relevance"]})
    return [dict(a, ideas=used.get(a["key"], [])) for a in ix["analogs"]]


SORT_KEYS = {"name": lambda c: (c.get("name") or "").lower(), "cohort": lambda c: _cohort_key(c.get("cohort")) if c["source"] == "YC" else (int((c.get("cohort") or "0")[-4:] or 0) if (c.get("cohort") or "")[-4:].isdigit() else 0, 9),
             "team": lambda c: (c.get("team_size") or {}).get("value") or -1, "status": lambda c: c.get("status") or "", "sector": lambda c: c.get("sector") or ""}


@app.get("/api/companies")
def companies(q: str = Query("", max_length=200), source: str = Query("", max_length=40), cohort: str = Query("", max_length=60),
              sector: str = Query("", max_length=100), status: str = Query("", max_length=40), ai: bool = False,
              sort: str = Query("cohort", pattern="^(name|cohort|team|status|sector)$"), dir: str = Query("desc", pattern="^(asc|desc)$"),
              offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200)):
    ql = q.lower()
    out = [c for c in IX()["companies"]
           if (not ql or ql in ((c.get("name") or "") + " " + (c.get("one_liner") or "") + " " + " ".join(c.get("tags") or [])).lower())
           and (not source or c["source"] == source) and (not cohort or c.get("cohort") == cohort)
           and (not sector or sector.lower() in (c.get("sector") or "").lower()) and (not status or c.get("status") == status)
           and (not ai or c.get("ai_related"))]
    out.sort(key=SORT_KEYS[sort], reverse=dir == "desc")
    return {"total": len(out), "rows": [light(c, LIGHT_CO) for c in out[offset:offset + limit]]}


@app.get("/api/companies/facets")
def facets():
    cs = IX()["companies"]
    yc = sorted({c["cohort"] for c in cs if c["source"] == "YC" and c.get("cohort")}, key=_cohort_key, reverse=True)
    other = sorted({c["cohort"] for c in cs if c["source"] != "YC" and c.get("cohort")}, reverse=True)
    secs = Counter()
    for c in cs:
        for s in re.split(r",\s*|\s*->\s*", c.get("sector") or ""):
            if s and s != "B2B":
                secs[s] += 1
    return {"sources": sorted({c["source"] for c in cs}), "cohorts": yc + other, "sectors": [s for s, _ in secs.most_common(40)],
            "statuses": sorted({c.get("status") for c in cs if c.get("status")})}


@app.get("/api/companies/{company_id}")
def company(company_id: str):
    if not re.fullmatch(r"[A-Za-z0-9_.\-]{1,120}", company_id):
        raise HTTPException(400, "bad id")
    ix = IX()
    c = ix["company_by_id"].get(company_id)
    if not c:
        raise HTTPException(404, "not found")
    key = c.get("cluster_primary_inferred") if c["source"] == "YC" else (c.get("sectors") or [None])[0]
    sim = [x for x in ix["companies"] if x["company_id"] != company_id and x["source"] == c["source"]
           and ((x.get("cluster_primary_inferred") == key) if c["source"] == "YC" else key in (x.get("sectors") or []))]
    sim.sort(key=lambda x: (x.get("cohort") != c.get("cohort"), -((x.get("team_size") or {}).get("value") or 0)))
    return {"company": c, "similar": [light(x, LIGHT_CO) for x in sim[:9]], "similar_total": len(sim),
            "ideas": ix["idea_refs"].get(company_id, []), "sources": [ix["src_by_id"][s] for s in c.get("source_ids", []) if s in ix["src_by_id"]]}


@app.get("/api/sources")
def sources():
    return IX()["sources"]


@app.get("/api/claims")
def claims():
    return IX()["claims"]


@app.get("/api/acquisitions")
def acquisitions():
    return IX()["acquisitions"]


@app.get("/api/export")
def export(kind: str = Query(..., pattern="^(ideas|companies|claims|sources|evaluations|acquisitions)$"),
           fmt: str = Query("json", pattern="^(json|csv)$"), q: str = Query("", max_length=200)):
    ix = IX()
    data = {"ideas": [light(i, LIGHT_IDEA) for i in ix["ideas"]], "companies": [light(c, LIGHT_CO) for c in ix["companies"]]}.get(kind, ix.get(kind, []))
    data = [r for r in data if q.lower() in json.dumps(r).lower()]
    if fmt == "json":
        return JSONResponse(data, headers={"Content-Disposition": f"attachment; filename={kind}.json"})
    buf = io.StringIO()
    keys = sorted({k for r in data for k in r})
    w = csv.DictWriter(buf, fieldnames=keys)
    w.writeheader()
    for r in data:
        w.writerow({k: json.dumps(v) if isinstance(v, (dict, list)) else v for k, v in r.items()})
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv", headers={"Content-Disposition": f"attachment; filename={kind}.csv"})


app.mount("/static", StaticFiles(directory=ROOT / "dashboard" / "static"), name="static")


@app.get("/")
def index():
    return FileResponse(ROOT / "dashboard" / "static" / "index.html")
