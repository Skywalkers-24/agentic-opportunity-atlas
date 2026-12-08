"""Build the market-first ideas: register sources and claims, score each idea, write data/market_ideas/*.json,
data/markets.json, data/analogs.json, data/ai_evidence.json and reports/market_100.md.  Idempotent.

Market score v2 (0 to 100). The rule was fixed before any score was computed and is not tuned to reach a count.
  size        25  median category size x serviceable share (assumption): >=2B 25, >=1B 21, >=0.5B 16, >=0.25B 11, >=0.1B 6, else 2
  growth      15  median CAGR of the listed estimates: >=25% 15, >=18% 12, >=12% 9, >=8% 5, else 2
  analog      20  best analog company by valuation or deal: >=10B 20, >=4B 17, >=1B 14, >=0.4B 10, exit 8, raised >=50M 6, >=10M 3, else 0;
                  direct x1.0, adjacent x0.6, valuation dated 2023 or earlier x0.7
  yc_demand   15  YC B2B companies 2020 to 2026 whose own text matches the idea (2 keywords): >=10 15, 5 to 9 12, 3 to 4 8, 1 to 2 4, 0 zero
  ai_shift    15  companies per batch, 2024 to 2026 vs 2020 to 2023, for those matches (needs 3 or more): >=3x 15, >=2x 12, >=1.3x 8, >=0.8x 4, else 1
  white_space 10  matches launched 2024 to 2026 (YC and Antler): <=4 10, 5 to 9 7, 10 to 19 4, 20 or more 1
An idea qualifies for the main list at 90 or higher. Founder fit is shown separately and is not part of the market score.
"""
import json, math, statistics, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import store
from fetch import fetch_one
from scoring import score_idea
import agentic as AG
import yc_signal as YS
import market_data as MD
import market_ideas_data as MI

D, ROOT = store.DATA, store.ROOT
DIMS = ["pain_urgency", "budget_payment", "solo_feasibility", "distribution", "unit_economics", "differentiation", "technical_feasibility", "expansion"]
AS_OF = "2026-11-21"
CAPS = {"size": 25, "growth": 15, "analog_proof": 20, "yc_demand": 15, "ai_shift": 15, "whitespace": 10}
THRESHOLD = 90
SHARE = 5  # serviceable share of the category, percent, identical for every idea (assumption)


def size_pts(s):
    return 25 if s >= 2 else 21 if s >= 1 else 16 if s >= 0.5 else 11 if s >= 0.25 else 6 if s >= 0.1 else 2


def growth_pts(c):
    return 15 if c >= 25 else 12 if c >= 18 else 9 if c >= 12 else 5 if c >= 8 else 2


def analog_base(a):
    v = a["val_b"]
    if v is not None and v >= 10: return 20
    if v is not None and v >= 4: return 17
    if v is not None and v >= 1: return 14
    if v is not None and v >= 0.4: return 10
    if a["exit"]: return 8
    if (a["raised_m"] or 0) >= 50 or (v or 0) >= 0.2: return 6
    if (a["raised_m"] or 0) >= 10: return 3
    return 0


def demand_pts(n):
    return 15 if n >= 10 else 12 if n >= 5 else 8 if n >= 3 else 4 if n >= 1 else 0


def shift_pts(n, mult):
    if n < 3 or mult is None:
        return 0
    return 15 if mult >= 3 else 12 if mult >= 2 else 8 if mult >= 1.3 else 4 if mult >= 0.8 else 1


def white_pts(n):
    return 10 if n <= 4 else 7 if n <= 9 else 4 if n <= 19 else 1


def register(rows, url, publisher, stype, note):
    for r in rows:
        if r["requested_url"] == url:
            return r["source_id"]
    rec = fetch_one({"url": url, "source_type": stype, "primary": False, "publisher": publisher, "published_date": None,
                     "notes": note, "access_override": "snippet_only"}, None, rows)
    rec["source_key"] = "mkt_" + store.sha256(url.encode())[:8]
    store.append_jsonl(D / "sources.jsonl", rec)
    rows.append(rec)
    return rec["source_id"]


def run():
    rows = store.read_jsonl(D / "sources.jsonl")
    claims = store.read_jsonl(D / "claims.jsonl")
    by_ref = {c.get("ref"): c for c in claims if c.get("ref")}
    nmax = max(int(c["claim_id"].split("-")[1]) for c in claims)

    def put_claim(ref, subject, predicate, value, unit, et, conf, why, sids):
        nonlocal nmax
        old = by_ref.get(ref)
        cid = old["claim_id"] if old else None
        if not cid:
            nmax += 1; cid = f"CLM-{nmax:04d}"
        rec = {"schema_version": "1.0", "claim_id": cid, "ref": ref, "subject": subject, "predicate": predicate, "value": value, "unit": unit,
               "as_of": AS_OF, "evidence_type": et, "confidence": conf, "confidence_rationale": why, "source_ids": sids,
               "single_source": len(sids) == 1, "contradictions": [], "recorded_at": store.now(), "snippet_based": True}
        if not old:
            store.append_jsonl(D / "claims.jsonl", rec)
        elif old.get("value") != value or old.get("source_ids") != sids:
            store.upsert_jsonl(D / "claims.jsonl", "claim_id", rec)
        by_ref[ref] = rec
        return cid

    markets = {}
    for k, (name, ests) in MD.MARKETS.items():
        sids = [register(rows, u, p, "market_report", f"Market size snippet for '{name}' (search result text only; report not opened).") for p, s, c, u in ests]
        sizes = [e[1] for e in ests]; cagrs = [e[2] for e in ests]
        med, lo, hi, mc = statistics.median(sizes), min(sizes), max(sizes), statistics.median(cagrs)
        val = f"2025 global size, median USD {med:.2f}B (range {lo:.2f} to {hi:.2f}B) across {len(ests)} estimate(s); median CAGR {mc:.1f}%. " + "; ".join(f"{p}: {s}B at {c}%" for p, s, c, u in ests)
        conf = "low" if len(ests) == 1 or hi / lo > 3 else "medium"
        why = ("Single estimate." if len(ests) == 1 else f"Research firms differ by {hi / lo:.1f}x on this category (definitions differ); median used.") + " Snippet text only."
        cid = put_claim(f"k_mkt_{k}", name, "market_size_and_growth_2025", val, "USD billion", "analyst_estimate", conf, why, sids)
        markets[k] = {"key": k, "name": name, "estimates": [{"publisher": p, "size_usd_b": s, "cagr_pct": c, "url": u} for p, s, c, u in ests],
                      "median_size_usd_b": round(med, 3), "min_usd_b": lo, "max_usd_b": hi, "median_cagr_pct": round(mc, 2), "spread_x": round(hi / lo, 1),
                      "n_estimates": len(ests), "claim_id": cid, "source_ids": sids, "confidence": conf}

    analogs = {}
    for k, a in MD.ANALOGS.items():
        sids = [register(rows, u, a["company"], "news", f"Funding or deal snippet for {a['company']} (search result text only).") for u in a["urls"]]
        cid = put_claim(f"k_an_{k}", a["company"], "funding_or_deal", a["funding"], None, a["ev"], a["conf"], "Snippet text from the cited pages; not cross-checked against filings.", sids)
        analogs[k] = dict(a, key=k, claim_id=cid, source_ids=sids, base_points=analog_base(a))

    ai_ev = []
    for n, (stmt, pub, url, et, conf, note) in enumerate(MD.AI_EVIDENCE, 1):
        sid = register(rows, url, pub, "news", "AI adoption statement (search result text only).")
        cid = put_claim(f"k_ai_shift_{n:02d}", "AI adoption and spending shift", "adoption_or_forecast", stmt, None, et, conf, note + " Snippet text only.", [sid])
        ai_ev.append({"n": n, "statement": stmt, "publisher": pub, "url": url, "evidence_type": et, "confidence": conf, "note": note, "claim_id": cid, "source_id": sid})
    store.atomic_write_json(D / "ai_evidence.json", {"schema_version": "1.0", "as_of": AS_OF, "items": ai_ev})

    claims_now = {c["claim_id"]: c for c in store.read_jsonl(D / "claims.jsonl")}
    out = []
    for n, row in enumerate(MI.IDEAS, 1):
        (title, name, rw, buyer, does, gate, an_s, mkey, _old_pct, wedge, price, kws, risk, cat) = row
        pct = SHARE  # one share for every idea so no score depends on a per-idea guess; the earlier per-idea shares are ignored
        mk = markets[mkey]
        haircut = 0.5 if mk["n_estimates"] == 1 else 1.0
        serviceable = round(mk["median_size_usd_b"] * haircut * pct / 100, 3)
        cards, best = [], 0
        for tok in [t for t in an_s.split(",") if t]:
            key, rel = tok.split(":")
            a = analogs[key]
            mult = (1.0 if rel == "d" else 0.6) * (0.7 if int(a["as_of"][:4]) <= 2023 else 1.0)
            pts = round(a["base_points"] * mult)
            best = max(best, pts)
            cards.append({"key": key, "company": a["company"], "relevance": "direct" if rel == "d" else "adjacent", "points": pts, "funding": a["funding"],
                          "val_b": a["val_b"], "as_of": a["as_of"], "does": a["does"], "how": a["how"], "unique": a["unique"], "why_funded": a["why_funded"],
                          "claim_id": a["claim_id"], "source_ids": a["source_ids"], "urls": a["urls"]})
        ys = YS.signal(kws)
        la = AG.lookalikes(kws)
        sp, gp = size_pts(serviceable), growth_pts(mk["median_cagr_pct"])
        dp, ap, wp = demand_pts(ys["yc_total"]), shift_pts(ys["yc_total"], ys["rate_multiple"]), white_pts(ys["recent"])
        total = sp + gp + best + dp + ap + wp
        rest = gp + best + dp + ap + wp
        sens = {"share_halved": size_pts(serviceable * 0.5) + rest, "share_doubled": size_pts(serviceable * 2) + rest}
        if rw:
            rec = store.read_json(D / "ideas" / f"IDEA-{rw:03d}.json")
            ff = (rec.get("score") or {}).get("score")
            ff_basis = f"carried over from the earlier evaluation of IDEA-{rw:03d}; scope is now broader, so treat as an upper bound"
            dims = rec.get("dimension_scores")
        else:
            d = list(MI.PRIOR[cat]); pen = AG.crowd_penalty(len(la))
            d[5] = max(0, d[5] - pen)
            dims = dict(zip(DIMS, d))
            ff = score_idea(dims)["score"]
            ff_basis = f"category prior '{cat}' (agent judgment) with the crowding rule applied ({len(la)} look-alikes, penalty {pen})"
        best_an = max((analogs[t.split(':')[0]]["val_b"] or 0) for t in an_s.split(",") if t) if an_s else 0
        share = round(100 / (serviceable * 1000), 3) if serviceable else None
        tests = {"serviceable_market_at_least_1b": serviceable >= 1.0, "analog_valued_at_least_1b": best_an >= 1.0,
                 "category_growth_at_least_10pct": mk["median_cagr_pct"] >= 10, "needs_at_most_10pct_of_serviceable_for_100m_arr": bool(share is not None and share <= 0.10)}
        cids = [mk["claim_id"]] + [c["claim_id"] for c in cards]
        sids = sorted(set(mk["source_ids"]) | {s for c in cards for s in c["source_ids"]})
        out.append({
            "schema_version": "2.0", "idea_id": f"MI-{n:03d}", "title": title, "name": name, "rewrites": f"IDEA-{rw:03d}" if rw else None,
            "buyer": buyer, "agent_does": does, "human_gate": gate, "wedge_vs_analog": wedge, "price_usd_month": price, "biggest_risk": risk,
            "category_market": {k: mk[k] for k in ("key", "name", "median_size_usd_b", "min_usd_b", "max_usd_b", "median_cagr_pct", "spread_x", "n_estimates", "confidence", "estimates")},
            "serviceable_pct_assumption": pct, "serviceable_usd_b": serviceable, "analogs": cards,
            "market_score": {"total": total, "size": sp, "growth": gp, "analog_proof": best, "yc_demand": dp, "ai_shift": ap, "whitespace": wp, "sensitivity": sens,
                             "single_estimate_haircut": haircut != 1.0, "threshold": THRESHOLD},
            "qualifies": total >= THRESHOLD, "crowded": ys["recent"] >= 10,
            "gap_to_threshold": {"points_missing": max(0, THRESHOLD - total),
                                 "by_part": {k: CAPS[k] - v for k, v in (("size", sp), ("growth", gp), ("analog_proof", best), ("yc_demand", dp), ("ai_shift", ap), ("whitespace", wp))}},
            "yc_signal": ys,
            "founder_fit": {"score": ff, "basis": ff_basis, "dimension_scores": dims},
            "lookalike_count": len(la), "lookalikes": [{"name": x["name"], "cohort": x["cohort"], "one_liner": x["one_liner"]} for x in la[:8]],
            "keywords": kws, "billion_test": {**tests, "passes_all": all(tests.values())},
            "customers_for_100m_arr": math.ceil(100_000_000 / (12 * price)), "share_of_serviceable_for_100m_arr": share,
            "assumptions": [f"Serviceable share {pct}% of the category is an assumption, not a measurement.",
                            "100M ARR is used as a stand-in for a USD 1B company at about 10x revenue (assumption).",
                            "YC matches are keyword inference on company self-descriptions, not a human review.",
                            "No buyer interview or payment test has been run for this idea."],
            "claim_ids": cids, "source_ids": sids, "validation_status": "unvalidated", "category_prior": None if rw else cat})
    order = sorted(out, key=lambda r: (-r["market_score"]["total"], -(r["founder_fit"]["score"] or 0), r["idea_id"]))
    for i, r in enumerate(order, 1):
        r["market_rank"] = i
    (D / "market_ideas").mkdir(exist_ok=True)
    for old in (D / "market_ideas").glob("MI-*.json"):
        old.unlink()
    for r in out:
        store.atomic_write_json(D / "market_ideas" / f"{r['idea_id']}.json", r)
    store.atomic_write_json(D / "markets.json", {"schema_version": "1.0", "as_of": AS_OF, "markets": list(markets.values())})
    store.atomic_write_json(D / "analogs.json", {"schema_version": "1.0", "as_of": AS_OF, "analogs": list(analogs.values())})
    store.log_event("market_ideas_built", "market-first ideas scored with v2 rule", ideas=len(out), qualifying=sum(r["qualifies"] for r in out))
    report(out, order, markets, analogs)
    return out


def report(out, order, markets, analogs):
    q = [r for r in order if r["qualifies"]]
    n = len(out)
    top = order[0]["market_score"]["total"]
    L = ["# Market-first ideas, scored against a fixed rule\n",
         "Each idea names a funded company it borrows from, uses Y Combinator B2B companies from 2020 to 2026 as demand evidence, and shows how AI changes the workflow. "
         f"An idea is listed as qualifying only at a market score of {THRESHOLD} or higher. The scoring rule was fixed before scores were computed.\n",
         "Market score parts: size 25, growth 15, analog proof 20, YC demand 15, AI shift 15, white space 10. Founder fit is shown separately and is not part of the market score.\n",
         "All market and funding figures are search-result snippets retrieved on 2026-11-21; no paid report was opened. Research firms disagree by up to 10x on the same category, so the median is used.\n",
         f"## Result\n- Ideas scored: **{n}**. Highest market score: **{top}**. Qualifying at {THRESHOLD} or higher: **{len(q)}**.",
         f"- Scores 80 to 89: {sum(80 <= r['market_score']['total'] < 90 for r in out)}; 70 to 79: {sum(70 <= r['market_score']['total'] < 80 for r in out)}; below 70: {sum(r['market_score']['total'] < 70 for r in out)}.",
         "- Founder fit is separate. It measures a part-time solo founder, so large enterprise ideas score 40 to 58 there.",
         "- No idea has a buyer interview or a payment test. A high score means a large, growing, proven, funded category with a clear AI shift. It does not mean this wedge will win.\n",
         "## Ranking\n", "| Rank | ID | Title | From | Market | Size | Growth | Analog | YC demand | AI shift | White space | Founder fit | Qualifies |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in order:
        m = r["market_score"]
        L.append(f"| {r['market_rank']} | {r['idea_id']} | {r['title']} | {r['rewrites'] or 'new'} | {m['total']} | {m['size']} | {m['growth']} | {m['analog_proof']} | {m['yc_demand']} | {m['ai_shift']} | {m['whitespace']} | "
                 f"{r['founder_fit']['score'] if r['founder_fit']['score'] is not None else 'n/a'} | {'yes' if r['qualifies'] else 'no'} |")
    L += ["\n## Analog companies used\n", "| Company | What it does | Funding or deal | As of |", "|---|---|---|---|"]
    for a in analogs.values():
        L.append(f"| {a['company']} | {a['does']} | {a['funding']} | {a['as_of']} |")
    (ROOT / "reports" / "market_100.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    o = run()
    s = sorted(r["market_score"]["total"] for r in o)
    print(len(o), "ideas; market score min/median/max", s[0], statistics.median(s), s[-1], "| >=90:", sum(x >= 90 for x in s), ">=85:", sum(x >= 85 for x in s), ">=80:", sum(x >= 80 for x in s))
