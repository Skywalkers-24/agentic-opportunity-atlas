"""Phase H QA. Writes reports/qa_results.md. Usage: python scripts/qa.py [--live]"""
import json, glob, random, sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import store
from validate import validate_all
from scoring import score_idea

D, ROOT = store.DATA, store.ROOT
res = []


def chk(name, ok, detail=""):
    res.append((name, "PASS" if ok else "FAIL", detail)); print(("PASS" if ok else "FAIL"), name, detail)


errs = validate_all()
chk("JSON schema + reference resolution", not errs, f"{len(errs)} errors" + (": " + "; ".join(errs[:5]) if errs else ""))
ev = store.read_jsonl(D / "evaluations.jsonl")
ini = [e for e in ev if e["pass"] == "initial"]
chk("600 initial persona evaluations", len(ini) == 600, f"{len(ini)} initial, {len(ev)-len(ini)} revised")
pairs = Counter((e["idea_id"], e["persona_id"]) for e in ini)
chk("each idea × persona exactly once (initial)", len(pairs) == 600 and set(pairs.values()) == {1})
chk("all evaluations labelled synthetic/correlated", all(e["synthetic"] and e.get("correlated_same_model") for e in ev))
ideas = [json.loads(Path(p).read_text()) for p in glob.glob(str(D / "ideas" / "*.json"))]
bad = [i["idea_id"] for i in ideas if score_idea(i["dimension_scores"])["score"] != i["score"]["score"]]
chk("weighted-score formula recomputes", not bad, ",".join(bad))
nullok = all((i["score"]["score"] is None) == any(v is None for v in i["dimension_scores"].values()) for i in ideas)
chk("null dimensions never produce an official score", nullok)
rk = store.read_json(D / "rankings.json")
chk("unranked ideas have no rank", all(r["rank"] is None for r in rk["ranking"] if not r["official"]))
disc = store.read_jsonl(D / "discovery.jsonl")
ids = Counter(r["company_id"] for r in disc); doms = Counter(r["domain"] for r in disc if r["domain"])
chk("discovery: unique company_id", max(ids.values()) == 1)
chk("discovery: unique domain", max(doms.values()) == 1, f"max dup {max(doms.values())}")
comps = [json.loads(Path(p).read_text()) for p in glob.glob(str(D / "companies" / "*.json"))]
chk("financials: no invented funding/valuation", all(c.get("funding_total") is None and c.get("valuation") is None for c in comps))
chk("team size labelled as self-reported", all((c.get("team_size") or {}).get("type", "self_reported_on_yc_profile") == "self_reported_on_yc_profile" for c in comps))
acq = store.read_jsonl(D / "acquisitions.jsonl")
ac = next(a for a in acq if a["target"] == "Applied Compute")
chk("Applied Compute recorded as pending (not closed)", ac["status"] == "announced_pending" and ac["close_date"] is None)
src = store.read_jsonl(D / "sources.jsonl")
chk("resume/idempotency: no duplicate source URLs after repeated pipeline runs", max(Counter(s["requested_url"] for s in src).values()) == 1)
chk("resume/idempotency: no duplicate claim refs", max(Counter(c.get("ref") for c in store.read_jsonl(D / "claims.jsonl") if c.get("ref")).values()) == 1)
chk("no snippet-only source used for a 'high' confidence claim", all(not (c.get("snippet_based") and c["confidence"] == "high") for c in store.read_jsonl(D / "claims.jsonl")))
sids_all = {s["source_id"] for s in src}
fe = store.read_jsonl(D / "funding_events.jsonl")
chk("funding events: sources resolve; amounts numeric; missing currency explained", all(set(f["source_ids"]) <= sids_all and isinstance(f["amount"], (int, float)) and (f["currency"] or f["currency_missing_reason"]) for f in fe), f"{len(fe)} events")
oth = store.read_jsonl(D / "discovery_other.jsonl")
chk("non-YC discovery: unique company_id; sources resolve", len({r["company_id"] for r in oth}) == len(oth) and all(set(r["source_ids"]) <= sids_all for r in oth), f"{len(oth)} records")
chk("100 agentic ideas present and scored", sum(1 for i in ideas if i.get("origin") == "agentic_100") == 100 and all(i.get("score") for i in ideas))
chk("top 30 has exactly 30 ideas, all with 20 initial persona ratings", sum(1 for i in ideas if i.get("in_top30")) == 30 and len({e["idea_id"] for e in ini}) == 30)
chk("no idea marked build without a paid pilot", all(i.get("decision") != "build" for i in ideas))
import glob as _g
mi = [json.loads(Path(p).read_text()) for p in sorted(_g.glob(str(D / "market_ideas" / "MI-*.json")))]
an = {a["key"]: a for a in store.read_json(D / "analogs.json")["analogs"]}
mk = {m["key"]: m for m in store.read_json(D / "markets.json")["markets"]}
cids_all = {c["claim_id"] for c in store.read_jsonl(D / "claims.jsonl")}
chk("market-first: exactly 100 ideas with ids MI-001 to MI-100", [i["idea_id"] for i in mi] == [f"MI-{n:03d}" for n in range(1, 101)])
rw = sorted(i["rewrites"] for i in mi if i["rewrites"])
chk("market-first: the earlier 30 ideas are each rewritten exactly once", rw == [f"IDEA-{n:03d}" for n in range(1, 31)])
chk("market-first: every idea has a title, wedge text and a human approval step", all(i["title"] and i["wedge_vs_analog"] and i["human_gate"] for i in mi))
chk("market-first: claim and source references resolve", all(set(i["claim_ids"]) <= cids_all and set(i["source_ids"]) <= sids_all for i in mi))
chk("market-first: each market has estimates with a source; each analog has funding text and a source", all(m["estimates"] and m["source_ids"] for m in mk.values()) and all(a["funding"] and a["source_ids"] for a in an.values()))
_caps = {"size": 25, "growth": 15, "analog_proof": 20, "yc_demand": 15, "ai_shift": 15, "whitespace": 10}
chk("market-first v2: score parts sum to the total and stay within their caps", all(i["market_score"]["total"] == sum(i["market_score"][k] for k in _caps)
    and all(i["market_score"][k] <= c for k, c in _caps.items()) for i in mi))
chk("market-first v2: an idea qualifies only at a total of 90 or higher", all(i["qualifies"] == (i["market_score"]["total"] >= 90) for i in mi))
chk("market-first v2: every idea uses the same serviceable share", len({i["serviceable_pct_assumption"] for i in mi}) == 1)
ext = store.read_jsonl(D / "discovery_yc_2020_2023.jsonl")
tr = store.read_json(D / "yc_trends.json")
chk("YC 2020 to 2023 extension: unique ids, batches within 2020 to 2023, none duplicate the 2024 to 2026 file",
    len({r["company_id"] for r in ext}) == len(ext) and all(2020 <= int(r["batch"][-4:]) <= 2023 for r in ext)
    and not ({r["company_id"] for r in ext} & {r["company_id"] for r in store.read_jsonl(D / "discovery.jsonl")}), f"{len(ext)} records")
chk("YC trends cover 2020 to 2026 with counts that add up", tr["years"] == list(range(2020, 2027)) and all(y["b2b_ai"] <= y["b2b"] <= y["all"] for y in tr["per_year"]))
chk("AI-evidence claims resolve to sources", all(c["claim_id"] in cids_all and c["source_id"] in sids_all for c in store.read_json(D / "ai_evidence.json")["items"]))
import hashlib as _h
_cfg_sha = _h.sha256((ROOT / "config" / "judges_v3.json").read_bytes()).hexdigest()
v3 = [json.loads(Path(p).read_text()) for p in sorted(_g.glob(str(D / "v3_ideas" / "V3-*.json")))]
v3s = store.read_json(D / "v3_summary.json")
chk("v3: every idea and the summary carry the current rubric hash (rubric unchanged since scoring)", bool(v3) and all(i["rubric_sha256"] == _cfg_sha for i in v3) and v3s["rubric_sha256"] == _cfg_sha, f"{len(v3)} ideas")
chk("v3: every idea has 20 judges with scores in 0 to 100 or an abstention", all(len(i["judges"]) == 20 and all((j["score"] is None) == j["abstained"] and (j["score"] is None or 0 <= j["score"] <= 100) for j in i["judges"]) for i in v3))
chk("v3: panel mean recomputes and qualifies only at 90 or higher", all(abs(i["panel"]["mean"] - round(sum(j["score"] for j in i["judges"] if j["score"] is not None) / i["panel"]["n_scored"], 1)) < 0.06
    and i["panel"]["qualifies"] == (i["panel"]["mean"] >= 90) for i in v3))
chk("v3: summary count of 90+ matches the idea files", v3s["qualifying_90"] == sum(1 for i in v3 if i["panel"]["qualifies"]), f"{v3s['qualifying_90']} of {len(v3)}")
chk("v3: 20 synthetic evaluations per idea", len(store.read_jsonl(D / "v3_evaluations.jsonl")) == 20 * len(v3) and all(e["synthetic"] for e in store.read_jsonl(D / "v3_evaluations.jsonl")))
chk("v3: claim and source references resolve", all(set(i["claim_ids"]) <= {c["claim_id"] for c in store.read_jsonl(D / "claims.jsonl")} and set(i["source_ids"]) <= {s["source_id"] for s in store.read_jsonl(D / "sources.jsonl")} for i in v3))
chk("v3: no idea claimed validated; founder fit shown separately", all(i["validation_status"] == "unvalidated" and "founder_fit" in i for i in v3))
_v3own = [json.dumps({k: v for k, v in i.items() if k not in ("yc_signal", "analogs")}, ensure_ascii=False) for i in v3]
chk("v3: no em dashes or double hyphens in project-authored idea text", not any("\u2014" in t or " -- " in t for t in _v3own))
chk("market-first: ideas without a verified analog get 0 analog points", all(i["market_score"]["analog_proof"] == 0 for i in mi if not i["analogs"]))
chk("market-first: no idea is claimed validated", all(i["validation_status"] == "unvalidated" for i in mi))
_own = [json.dumps({k: v for k, v in i.items() if k not in ("lookalikes", "yc_signal")}, ensure_ascii=False) for i in mi]  # company one-liners are quoted third-party text
chk("market-first: no em dashes or double hyphens in project-authored idea text", not any("\u2014" in t or " -- " in t for t in _own))
chk("Level AI still pending; Promptfoo not marked closed", next(a for a in acq if a["target"] == "Level AI")["status"] == "announced_pending" and next(a for a in acq if a["target"] == "Promptfoo")["status"] != "closed")
st = store.read_json(ROOT / "checkpoints" / "state.json")
chk("checkpoint has phase, counts, next_action", all(k in st for k in ("phase", "counts", "next_action")))
random.seed(7)
sample = random.sample(store.read_jsonl(D / "claims.jsonl"), 10)
sid = {s["source_id"]: s for s in src}
spot = [f"{c['claim_id']} {c['subject']} [{c['confidence']}] -> " + ", ".join(f"{s}:{sid[s]['access_status']}" for s in c["source_ids"]) for c in sample]
if "--live" in sys.argv:
    import httpx
    B = "http://127.0.0.1:8765"; cl = httpx.Client(timeout=30)
    r = cl.get(B + "/api/companies", params={"sector": "Security", "limit": 5}).json()
    chk("dashboard filter (sector=Security)", r["total"] > 0 and all("security" in (x.get("sector") or "").lower() for x in r["rows"]), f"{r['total']} rows")
    r = cl.get(B + "/api/export", params={"kind": "ideas", "fmt": "csv", "q": "Kafka"})
    chk("filtered CSV export", r.status_code == 200 and "Kafka" in r.text and r.text.count("\n") >= 2)
    chk("platform is read-only (no write endpoints)", all(cl.post(B + p, json={}).status_code in (404, 405) for p in ("/api/flag", "/api/hypothesis", "/api/scenario")))
    r = cl.get(B + "/api/companies", params={"limit": 50, "offset": 50})
    chk("server-side company paging", r.status_code == 200 and len(r.json()["rows"]) == 50 and r.json()["total"] > 100)
    first = cl.get(B + "/api/companies", params={"limit": 1}).json()["rows"][0]["company_id"]
    d = cl.get(B + f"/api/companies/{first}").json()
    chk("company detail page data", d["company"]["company_id"] == first and "similar" in d and "ideas" in d)
    st = cl.get(B + "/api/stats").json()
    chk("chart data present", len(st["companies"]["yc_by_batch"]) > 5 and len(st["ideas"]["score_hist"]) > 3 and st["evidence"]["by_access"])
    top = cl.get(B + "/api/ideas").json()[0]["idea_id"]
    chk("idea detail resolves look-alikes to company pages", "lookalikes" in cl.get(B + f"/api/ideas/{top}").json()["idea"])
    ml = cl.get(B + "/api/market-ideas").json()
    chk("market-first: list API returns 100 ideas ranked by market score", len(ml) == 100 and [r["market"] for r in ml] == sorted((r["market"] for r in ml), reverse=True) and len({r["rank"] for r in ml}) == 100)
    md = cl.get(B + "/api/market-ideas/MI-001").json()
    chk("market-first: detail API returns analogs, market range and evidence", md["idea"]["analogs"] and md["idea"]["category_market"]["estimates"] and md["claims"] and md["sources"])
    ms = cl.get(B + "/api/market-stats").json()
    chk("YC trends and AI evidence APIs respond", len(cl.get(B + "/api/yc-trends").json()["per_year"]) == 7 and len(cl.get(B + "/api/ai-evidence").json()) >= 5)
    chk("market-first: stats API matches the data", ms["n"] == 100 and ms["ge90"] == sum(1 for i in mi if i["market_score"]["total"] >= 90) and ms["pass_all"] == sum(1 for i in mi if i["billion_test"]["passes_all"]))
    vl = cl.get(B + "/api/v3/ideas").json()
    vd = cl.get(B + "/api/v3/ideas/" + vl[0]["idea_id"]).json()
    chk("v3: list API returns every candidate in rank order; detail has 20 judges", len(vl) == len(v3) and [r["rank"] for r in vl] == sorted(r["rank"] for r in vl) and len(vd["idea"]["judges"]) == 20)
    chk("v3: bad id rejected; library and summary respond", cl.get(B + "/api/v3/ideas/X-1").status_code == 400 and cl.get(B + "/api/v3/ideas/V3-999").status_code == 404
        and cl.get(B + "/api/v3/summary").json()["qualifying_90"] == v3s["qualifying_90"] and len(cl.get(B + "/api/v3/library").json()["predictions"]) > 20)
    chk("market-first: bad id rejected", cl.get(B + "/api/market-ideas/XX-1").status_code == 400 and cl.get(B + "/api/market-ideas/MI-999").status_code == 404)
out = ["# QA results (Phase H)\n", f"Run at {store.now()}\n", "| Check | Result | Detail |", "|---|---|---|"] + [f"| {a} | {b} | {c} |" for a, b, c in res]
out += ["\n## Spot-check sample (10 random claims, seed 7), source access levels", *[f"- {s}" for s in spot],
        "\nSpot-check reading: claims resting only on snippet_only sources are capped at medium confidence; decisive top-10 claims (Kpow features, Langfuse CI gate, Presidio Indian recognizers, DPDP dates, Applied Compute status) were re-checked during red team."]
(ROOT / "reports" / "qa_results.md").write_text("\n".join(out))
fails = [r for r in res if r[1] == "FAIL"]
print(f"{len(res)-len(fails)}/{len(res)} passed")
store.log_event("qa", f"{len(res)-len(fails)}/{len(res)} checks passed", failed=[f[0] for f in fails])
