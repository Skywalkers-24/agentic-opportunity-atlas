"""Score the v3 candidate ideas with the fixed 20-judge venture panel (config/judges_v3.json).

Reads: config/judges_v3.json (rubric, hash recorded), scripts/v3_ideas_*.py (candidates), data/research_v3/*.json and
scripts/market_data.py (evidence), YC and Antler records via yc_signal.
Writes: data/v3_ideas/V3-nnn.json, data/v3_evaluations.jsonl, data/v3_summary.json, data/research_v3/library.json,
reports/v3_top_ideas.md; registers sources (snippet-only) and claims (capped at medium confidence).
All 20 judges are rules applied by one model: synthetic and correlated. Idempotent.
"""
import hashlib, json, statistics, sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import store
from fetch import fetch_one
from scoring import score_idea
import agentic as AG
import yc_signal as YS
import market_data as MD
import market_ideas_data as MI
from v3_ideas_a import IDEAS_A
from v3_ideas_b import IDEAS_B
from v3_ideas_c import IDEAS_C
try:
    from v3_ideas_d import IDEAS_D
except ImportError:
    IDEAS_D = []

D, ROOT = store.DATA, store.ROOT
RV = D / "research_v3"
CFG_PATH = ROOT / "config" / "judges_v3.json"
CFG = json.loads(CFG_PATH.read_text())
CFG_SHA = hashlib.sha256(CFG_PATH.read_bytes()).hexdigest()
NJ, CJ, SK = CFG["numeric_judges"], CFG["categorical_judges"], CFG["skeptic"]["J20"]
CROSS = set(CFG["cross_cutting_themes_not_counted_by_J04"])
AS_OF = "2026-11-21"
CODE = [("scope", {"P": "platform", "F": "point"}), ("expansion", {"S": "suite", "A": "adjacent", "N": "narrow"}),
        ("outcome", {"D": "dollars", "T": "throughput", "H": "time", "U": "unclear"}),
        ("volume", {"H": "daily_high", "D": "daily", "W": "weekly", "M": "monthly", "R": "rare"}),
        ("incumbent", {"L": "low", "M": "medium", "H": "high"}), ("regulation", {"T": "tailwind", "N": "neutral", "L": "liability", "B": "barrier"}),
        ("trust", {"L": "low_risk", "G": "sensitive_gated", "A": "sensitive_autonomous"}), ("unit", {"H": "high", "M": "medium", "L": "low"}),
        ("gtm", {"M": "midmarket", "E": "enterprise", "S": "smb", "P": "public"}), ("moat", {"S": "strong", "M": "medium", "W": "weak"})]
CAT_FIELD = {"J10": "expansion", "J11": "outcome", "J12": "volume", "J14": "incumbent", "J15": "regulation", "J16": "trust", "J17": "unit", "J18": "gtm", "J19": "moat"}
PRIOR_BY_THEME = [("healthcare_admin", "HC"), ("clinical", "HC"), ("life_sciences", "HC"), ("insurance", "FIN"), ("banking_payments", "FIN"), ("finance_accounting", "FIN"),
                  ("legal", "LEG"), ("security", "SEC"), ("ai_governance_security", "SEC"), ("compliance_risk", "SEC"), ("customer_service", "CX"),
                  ("software_engineering", "DEV"), ("it_operations", "DEV"), ("ai_infrastructure", "DEV"), ("supply_chain_logistics", "SC"), ("procurement", "SC"),
                  ("manufacturing_industrial", "IND"), ("energy_utilities", "IND"), ("construction_real_estate", "IND"), ("government_public", "IND")]


def jl(p):
    return json.loads(p.read_text()) if p.exists() else None


# ---------------- evidence ----------------
def load_markets():
    m = {}
    for k, (name, ests) in MD.MARKETS.items():
        m[k] = {"key": k, "name": name, "estimates": [{"publisher": p, "size_usd_b": s, "cagr_pct": c, "url": u, "base_year": 2025} for p, s, c, u in ests], "origin": "session 5"}
    for f in ("markets_a1.json", "markets_a2.json"):
        for x in (jl(RV / f) or {}).get("markets", []):
            ests = [e for e in x.get("estimates", []) if isinstance(e.get("size_usd_b"), (int, float)) and e["size_usd_b"] > 0 and e.get("url")]
            if ests:
                m[x["key"]] = {"key": x["key"], "name": x.get("name") or x["key"], "estimates": ests, "origin": f}
    for v in m.values():
        sz = [e["size_usd_b"] for e in v["estimates"]]
        cg = [e["cagr_pct"] for e in v["estimates"] if isinstance(e.get("cagr_pct"), (int, float))]
        v.update(n=len(sz), min=min(sz), max=max(sz), median=round(statistics.median(sz), 3), spread_x=round(max(sz) / min(sz), 1),
                 cagr_median=round(statistics.median(cg), 2) if cg else None, cagr_min=min(cg) if cg else None)
        v["conservative"] = v["spread_x"] > 20
        v["size_used"] = v["min"] if v["conservative"] else v["median"]
        v["cagr_used"] = v["cagr_min"] if v["conservative"] else v["cagr_median"]
    return m


def load_analogs():
    a = {}
    for k, x in MD.ANALOGS.items():
        a[k] = dict(x, key=k, evidence_type=x.get("ev"), confidence=x.get("conf"), origin="session 5")
    for f in ("analogs_d1.json", "analogs_d2.json", "analogs_d3.json", "analogs_d4.json"):
        for x in (jl(RV / f) or {}).get("items", []):
            if x.get("key") and x.get("urls"):
                a[x["key"]] = dict(x, origin=f)
    return a


def load_predictions():
    out, seen = [], set()
    for f in ("predictions_b1.json", "predictions_b1b.json", "predictions_b1c.json", "forecasts_b2.json"):
        for x in (jl(RV / f) or {}).get("items", []):
            if x.get("url") and x.get("statement"):
                out.append(dict(x, file=f))
    for n, (stmt, pub, url, et, conf, note) in enumerate(MD.AI_EVIDENCE, 1):
        warn = any(w in stmt.lower() for w in ("cancel", "abandon", "demote", "decommission"))
        out.append({"id": f"s5_{n:02d}", "org": pub, "statement": stmt, "url": url, "evidence_type": et, "confidence": conf,
                    "stance": "warning" if warn else "support", "themes": ["healthcare_admin"] if "healthcare" in stmt.lower() else ["agents_general"],
                    "file": "market_data.AI_EVIDENCE"})
    res = []
    for x in out:  # the same prediction reported twice counts once
        k = (str(x.get("org", "")).lower()[:12], str(x.get("value", "")).lower(), x.get("horizon_year")) if x.get("value") and x.get("horizon_year") else (x["url"], x["statement"][:60])
        if k not in seen:
            seen.add(k); res.append(x)
    return res


def load_papers():
    return [p for p in (jl(RV / "papers.json") or {}).get("items", []) if p.get("url")]


def load_labor():
    out = {}
    for o in (jl(RV / "labor_main.json") or {}).get("occupations", []):
        if o.get("employment") and o.get("median_pay"):
            out[o["soc"]] = dict(o, wage_bill_usd_b=round(o["employment"] * o["median_pay"] / 1e9, 2))
    return out


# ---------------- judges ----------------
def band_score(value, bands, lower=0):
    i = next((k for k, (t, s) in enumerate(bands) if value >= t), len(bands) - 1)
    return bands[min(i + lower, len(bands) - 1)][1]


def upper_score(n, ub):
    return next(s for u, s in ub if n <= u)


def research(task, papers):
    ps = [p for p in papers if p.get("task_type") == task and task not in ("labor_exposure",)]
    if not ps:
        return "none", False, []
    eff = lambda p: p.get("effect_pct") if isinstance(p.get("effect_pct"), (int, float)) else None  # noqa: E731
    pos = [p for p in ps if p.get("direction") == "positive"]
    if any(p.get("design") in ("rct", "field") and eff(p) is not None and eff(p) >= 20 for p in pos):
        lvl = "A"
    elif any(p.get("design") in ("rct", "field", "lab") and (eff(p) is None or eff(p) >= 10) for p in pos) or any(p.get("design") == "benchmark" for p in pos):
        lvl = "B"
    elif pos:
        lvl = "C"
    else:
        lvl = "D"
    counter = lvl in ("A", "B", "C") and any(p.get("direction") in ("negative", "mixed") and p.get("design") in ("rct", "field", "lab", "benchmark") for p in ps)
    return lvl, counter, [p["id"] for p in ps]


def analog_points(a, rel):
    v = a.get("val_b")
    fb = NJ["J08"]["fallbacks"]
    if isinstance(v, (int, float)) and v >= 0.4:
        s = band_score(v, NJ["J08"]["bands"])
    elif a.get("exit"):
        s = fb["exit_undisclosed"]
    elif (a.get("raised_m") or 0) >= 50:
        s = fb["raised_50m_plus"]
    else:
        s = fb["raised_under_50m"]
    if rel == "a":
        s -= 8
    y = str(a.get("as_of") or "")[:4]
    if y.isdigit() and int(y) <= 2023:
        s -= 6
    return s


def fields_of(code):
    return {name: m[ch] for (name, m), ch in zip(CODE, code)}


def worse(f):
    order = CFG["idea_fields"]["one_notch_worse"]
    return {k: order[k][min(order[k].index(v) + 1, len(order[k]) - 1)] for k, v in f.items()}


def judge_all(ctx, f, low_market=False):
    """Return {judge_id: (score or None, evidence text)}."""
    mk, ys, lab = ctx["market"], ctx["ys"], ctx["labor_b"]
    out = {}
    if mk:
        size = mk["min"] if low_market else mk["size_used"]
        lower = (1 if mk["n"] == 1 else 0) + (1 if f["scope"] == "point" else 0)
        out["J01"] = (band_score(size, NJ["J01"]["bands"], lower), f"{mk['name']}: USD {size:g}B used ({'lowest' if (low_market or mk['conservative']) else 'median'} of {mk['n']}); scope {f['scope']}")
        cg = mk["cagr_min"] if (low_market or mk["conservative"]) else mk["cagr_median"]
        out["J03"] = (band_score(cg, NJ["J03"]["bands"]), f"CAGR {cg}% used") if cg is not None else (None, "no CAGR sourced")
    else:
        out["J01"] = (None, "category not sourced"); out["J03"] = (None, "category not sourced")
    out["J02"] = (band_score(lab, NJ["J02"]["bands"]), f"US wage bill USD {lab}B (BLS via snippets)") if lab is not None else (None, "occupation job counts not sourced (BLS blocked automated access)")
    sup, warn = ctx["pred_support"], ctx["pred_warn"]
    s4 = band_score(len(sup), NJ["J04"]["bands"])
    if f["outcome"] in ("time", "unclear") and warn:
        s4 -= 8
    out["J04"] = (s4, f"{len(sup)} supporting analyst predictions; {len(warn)} warnings apply")
    lvl, counter, ids = ctx["research"]
    out["J05"] = (NJ["J05"]["levels"][lvl] - (6 if counter else 0), f"task {ctx['task']}: level {lvl}{', counter-evidence' if counter else ''} ({len(ids)} studies)")
    total = ys["yc_total"] + ys["antler"]
    out["J06"] = (band_score(total, NJ["J06"]["bands"]), f"{ys['yc_total']} YC + {ys['antler']} Antler matches")
    out["J07"] = ((band_score(ys["rate_multiple"], NJ["J07"]["bands"]), f"{ys['rate_multiple']}x per batch") if ys["yc_total"] >= 3 and ys["rate_multiple"] is not None
                  else (70, f"{ys['yc_total']} YC matches, too few to measure a trend"))
    out["J08"] = (ctx["analog_best"][0], ctx["analog_best"][1]) if ctx["analog_best"] else (NJ["J08"]["fallbacks"]["none"], "no funded analog found")
    ex = ctx["exits"]
    out["J09"] = (band_score(ex, NJ["J09"]["bands"]), f"{ex} exits (acquired analogs and acquired YC matches)")
    out["J13"] = (upper_score(ys["recent"], NJ["J13"]["upper_bands"]), f"{ys['recent']} matching companies since 2024")
    for jid, fld in CAT_FIELD.items():
        out[jid] = (CJ[jid]["values"][f[fld]], f"{fld} = {f[fld]}")
    d, ded = SK["deductions"], []
    if ys["recent"] >= 15: ded.append(("crowded_15_plus_recent", d["crowded_15_plus_recent"]))
    if f["incumbent"] == "high": ded.append(("incumbent_high", d["incumbent_high"]))
    if f["regulation"] in ("liability", "barrier"): ded.append(("regulation_liability_or_barrier", d["regulation_liability_or_barrier"]))
    if f["outcome"] in ("time", "unclear"): ded.append(("outcome_time_or_unclear", d["outcome_time_or_unclear"]))
    if lvl in ("C", "D", "none"): ded.append(("research_level_C_D_or_none", d["research_level_C_D_or_none"]))
    if not ctx["analog_best"]: ded.append(("no_funded_analog", d["no_funded_analog"]))
    if f["scope"] == "point": ded.append(("point_scope", d["point_scope"]))
    if mk and (mk["n"] == 1 or mk["spread_x"] > 5): ded.append(("market_estimate_uncertain", d["market_estimate_uncertain"]))
    out["J20"] = (max(SK["floor"], SK["start"] - sum(x for _, x in ded)), "; ".join(f"{k} -{x}" for k, x in ded) or "no deductions")
    return out


def panel(js):
    sc = [s for s, _ in js.values() if s is not None]
    mean = round(sum(sc) / len(sc), 1)
    return {"mean": mean, "min": min(sc), "n_scored": len(sc), "n_abstained": 20 - len(sc), "n_ge90": sum(1 for s in sc if s >= 90),
            "every_judge_80_plus": all(s >= 80 for s in sc), "qualifies": mean >= CFG["qualify"]["panel_mean_at_least"]}


# ---------------- sources and claims ----------------
class Ledger:
    def __init__(self):
        self.rows = store.read_jsonl(D / "sources.jsonl")
        self.by_url = {r["requested_url"]: r["source_id"] for r in self.rows}
        cl = store.read_jsonl(D / "claims.jsonl")
        self.by_ref = {c.get("ref"): c for c in cl if c.get("ref")}
        self.nmax = max(int(c["claim_id"].split("-")[1]) for c in cl)

    def src(self, url, publisher, stype, note):
        if url in self.by_url:
            return self.by_url[url]
        rec = fetch_one({"url": url, "source_type": stype, "primary": False, "publisher": publisher, "published_date": None, "notes": note, "access_override": "snippet_only"}, None, self.rows)
        rec["source_key"] = "v3_" + store.sha256(url.encode())[:8]
        store.append_jsonl(D / "sources.jsonl", rec); self.rows.append(rec); self.by_url[url] = rec["source_id"]
        return rec["source_id"]

    def claim(self, ref, subject, predicate, value, et, conf, why, sids):
        et = et if et in ("observed", "company_reported", "third_party_reported", "analyst_estimate", "hypothesis", "disputed", "unknown") else "third_party_reported"
        conf = "medium" if conf == "high" else (conf if conf in ("low", "medium") else "low")
        old = self.by_ref.get(ref)
        if old:
            cid = old["claim_id"]
        else:
            self.nmax += 1; cid = f"CLM-{self.nmax:04d}"
        rec = {"schema_version": "1.0", "claim_id": cid, "ref": ref, "subject": subject, "predicate": predicate, "value": value, "unit": None, "as_of": AS_OF,
               "evidence_type": et, "confidence": conf, "confidence_rationale": why + " Snippet text only; capped at medium.", "source_ids": sids,
               "single_source": len(set(sids)) == 1, "contradictions": [], "recorded_at": store.now(), "snippet_based": True}
        if not old:
            store.append_jsonl(D / "claims.jsonl", rec)
        elif old.get("value") != value or old.get("source_ids") != sids:
            store.upsert_jsonl(D / "claims.jsonl", "claim_id", rec)
        self.by_ref[ref] = rec
        return cid


def run():
    L = Ledger()
    markets, analogs, preds, papers, labor = load_markets(), load_analogs(), load_predictions(), load_papers(), load_labor()
    for m in markets.values():
        ref = f"k_mkt_{m['key']}" if m["origin"] == "session 5" else f"k_v3_mkt_{m['key']}"
        if ref not in L.by_ref:
            sids = [L.src(e["url"], e["publisher"], "market_report", f"Market size snippet for {m['name']}.") for e in m["estimates"]]
            L.claim(ref, m["name"], "market_size_and_growth", f"median USD {m['median']}B (range {m['min']} to {m['max']}B, {m['n']} estimates); median CAGR {m['cagr_median']}%",
                    "analyst_estimate", "medium" if m["n"] > 1 and m["spread_x"] <= 3 else "low", f"{m['n']} research-firm estimates, {m['spread_x']}x apart.", sids)
        m["claim_id"] = L.by_ref[ref]["claim_id"]; m["source_ids"] = L.by_ref[ref]["source_ids"]
    for a in analogs.values():
        ref = f"k_an_{a['key']}" if a["origin"] == "session 5" else f"k_v3_an_{a['key']}"
        if ref not in L.by_ref:
            sids = [L.src(u, a["company"], "news", f"Funding or deal snippet for {a['company']}.") for u in a["urls"]]
            L.claim(ref, a["company"], "funding_or_deal", a.get("funding") or "not stated", a.get("evidence_type") or "third_party_reported", a.get("confidence") or "low", "Funding text from the cited pages.", sids)
        a["claim_id"] = L.by_ref[ref]["claim_id"]; a["source_ids"] = L.by_ref[ref]["source_ids"]
    for p in preds:
        sid = L.src(p["url"], p.get("org"), "news", "Analyst prediction or forecast (search snippet).")
        p["claim_id"] = L.claim(f"k_v3_pred_{p['id']}", p.get("org") or "analyst", "prediction", p["statement"], p.get("evidence_type"), p.get("confidence"), "Analyst statement.", [sid]); p["source_id"] = sid
    for p in papers:
        sid = L.src(p["url"], p.get("venue") or p.get("authors"), "research_paper", "Study finding (search snippet or abstract).")
        p["claim_id"] = L.claim(f"k_v3_paper_{p['id']}", p.get("title") or "study", "study_finding", p.get("finding"), "third_party_reported", p.get("confidence"), f"{p.get('design')} study.", [sid]); p["source_id"] = sid
    for soc, o in labor.items():
        sids = [L.src(u, "US Bureau of Labor Statistics (via snippet)", "statistics", "BLS figure quoted in a search snippet.") for u in o["urls"]]
        o["claim_id"] = L.claim(f"k_v3_labor_{soc}", o["title"], "us_jobs_and_median_pay", f"{o['employment']} jobs ({o['employment_year']}); median pay USD {o['median_pay']} ({o['pay_year']})", "third_party_reported", "medium", o.get("note", ""), sids)
        o["source_ids"] = sids

    ideas = IDEAS_A + IDEAS_B + IDEAS_C + IDEAS_D
    stop = CFG["yc_keyword_stopwords"]
    recs, evals, warnings = [], [], []
    for n, row in enumerate(ideas, 1):
        (title, name, ref, buyer, does, gate, mks, socs, ans, themes, task, kws, code, inc_note, reg_note, revolution, risk, price) = row
        assert len(code) == 10, (title, code)
        iid = f"V3-{n:03d}"
        f = fields_of(code)
        mkeys = [k for k in mks.split(",") if k]
        mk = next((markets[k] for k in mkeys if k in markets), None)
        if not mk:
            warnings.append(f"{iid}: no sourced market among {mkeys}")
        themes_l = [t for t in themes.split(",") if t]
        sup = [p for p in preds if p.get("stance") == "support" and (set(themes_l) - CROSS) & set(p.get("themes", []))]
        warn = [p for p in preds if p.get("stance") == "warning" and (set(themes_l) | {"agents_general"}) & set(p.get("themes", []))]
        ys = YS.signal(kws, stopwords=stop)
        cards, best = [], None
        for tok in [t for t in ans.split(",") if t]:
            key, rel = tok.split(":")
            a = analogs.get(key)
            if not a:
                warnings.append(f"{iid}: analog {key} not found"); continue
            pts = analog_points(a, rel)
            cards.append({"key": key, "company": a["company"], "relevance": "direct" if rel == "d" else "adjacent", "points": pts, "funding": a.get("funding"), "val_b": a.get("val_b"),
                          "exit": bool(a.get("exit")), "as_of": a.get("as_of"), "does": a.get("does"), "how": a.get("how"), "unique": a.get("unique"), "why_funded": a.get("why_funded"),
                          "urls": a.get("urls", []), "claim_id": a["claim_id"], "source_ids": a["source_ids"]})
            if best is None or pts > best[0]:
                best = (pts, f"{a['company']} ({'direct' if rel == 'd' else 'adjacent'}): {a.get('funding')}")
        soc_l = [s for s in socs.split(",") if s]
        lab_hits = [labor[s] for s in soc_l if s in labor]
        ctx = {"market": mk, "ys": ys, "labor_b": round(sum(o["wage_bill_usd_b"] for o in lab_hits), 2) if lab_hits else None, "pred_support": sup, "pred_warn": warn,
               "research": research(task, papers), "task": task, "analog_best": best, "exits": sum(1 for c in cards if c["exit"]) + ys.get("yc_acquired", 0)}
        js = judge_all(ctx, f)
        pnl = panel(js)
        r_low = panel(judge_all(ctx, f, low_market=True))["mean"]
        fw = worse(f)
        ctx_w = dict(ctx)
        r_worse = panel(judge_all(ctx_w, fw))["mean"]
        # founder fit (separate lens)
        if ref and (D / "market_ideas" / f"{ref}.json").exists():
            mi = store.read_json(D / "market_ideas" / f"{ref}.json")
            ff = {"score": mi["founder_fit"]["score"], "basis": f"carried over from {ref} ({mi['founder_fit']['basis']})"}
        else:
            cat = next((c for t, c in PRIOR_BY_THEME if t in themes_l), "DOC")
            dd = list(MI.PRIOR[cat]); la = AG.lookalikes(kws); pen = AG.crowd_penalty(len(la)); dd[5] = max(0, dd[5] - pen)
            ff = {"score": score_idea(dict(zip(["pain_urgency", "budget_payment", "solo_feasibility", "distribution", "unit_economics", "differentiation", "technical_feasibility", "expansion"], dd)))["score"],
                  "basis": f"category prior {cat} with crowding penalty {pen} (agent judgment)"}
        judges = []
        for jid in [f"J{k:02d}" for k in range(1, 21)]:
            meta = NJ.get(jid) or CJ.get(jid) or SK
            s, ev = js[jid]
            judges.append({"id": jid, "name": meta["name"], "asks": meta["asks"], "score": s, "abstained": s is None, "evidence": ev})
            evals.append({"schema_version": "3.0", "eval_id": f"{iid}-{jid}", "idea_id": iid, "judge_id": jid, "judge_name": meta["name"], "score_0_to_100": s,
                          "abstained": s is None, "evidence": ev, "synthetic": True, "correlated_same_model": True, "rubric_sha256": CFG_SHA, "created_at": store.now()})
        cids = ([mk["claim_id"]] if mk else []) + [c["claim_id"] for c in cards] + [p["claim_id"] for p in sup + warn] + \
               [p["claim_id"] for p in papers if p["id"] in ctx["research"][2]] + [o["claim_id"] for o in lab_hits]
        sids = sorted(set((mk["source_ids"] if mk else []) + [s for c in cards for s in c["source_ids"]] + [p["source_id"] for p in sup + warn] +
                          [p["source_id"] for p in papers if p["id"] in ctx["research"][2]] + [s for o in lab_hits for s in o["source_ids"]]))
        recs.append({"schema_version": "3.0", "idea_id": iid, "title": title, "name": name, "upgrades": ref, "buyer": buyer, "agent_does": does, "human_gate": gate,
                     "revolution": revolution, "biggest_risk": risk, "price_usd_month": price, "themes": themes_l, "task_type": task, "keywords": kws,
                     "fields": f, "notes": {"incumbent": inc_note, "regulation": reg_note},
                     "market": {k: mk[k] for k in ("key", "name", "median", "min", "max", "n", "spread_x", "cagr_median", "conservative", "size_used", "cagr_used", "estimates")} if mk else None,
                     "other_markets": mkeys[1:], "labor": [{k: o[k] for k in ("soc", "title", "employment", "median_pay", "wage_bill_usd_b")} for o in lab_hits], "occupations": soc_l,
                     "analogs": cards, "predictions_support": [p["id"] for p in sup], "predictions_warning": [p["id"] for p in warn],
                     "studies": ctx["research"][2], "research_level": ctx["research"][0], "yc_signal": ys, "judges": judges, "panel": pnl,
                     "robustness": {"low_end_market": r_low, "judgments_one_notch_worse": r_worse}, "founder_fit": ff,
                     "claim_ids": list(dict.fromkeys(cids)), "source_ids": sids, "validation_status": "unvalidated", "rubric_sha256": CFG_SHA})
    order = sorted(recs, key=lambda r: (-r["panel"]["mean"], -r["panel"]["min"], r["idea_id"]))
    for k, r in enumerate(order, 1):
        r["rank"] = k
    (D / "v3_ideas").mkdir(exist_ok=True)
    for old in (D / "v3_ideas").glob("V3-*.json"):
        old.unlink()
    for r in recs:
        store.atomic_write_json(D / "v3_ideas" / f"{r['idea_id']}.json", r)
    with open(D / "v3_evaluations.jsonl", "w") as fh:
        for e in evals:
            fh.write(json.dumps(e, ensure_ascii=False) + "\n")
    q = [r for r in recs if r["panel"]["qualifies"]]
    summ = {"schema_version": "3.0", "as_of": AS_OF, "rubric_sha256": CFG_SHA, "rubric_fixed_at": CFG["fixed_at"], "candidates": len(recs), "qualifying_90": len(q),
            "every_judge_80_plus_and_90": sum(1 for r in q if r["panel"]["every_judge_80_plus"]), "every_judge_90_plus": sum(1 for r in recs if r["panel"]["n_ge90"] == r["panel"]["n_scored"]),
            "robust_low_end_market_90": sum(1 for r in recs if r["robustness"]["low_end_market"] >= 90),
            "robust_one_notch_worse_90": sum(1 for r in recs if r["robustness"]["judgments_one_notch_worse"] >= 90),
            "panel_min": min(r["panel"]["mean"] for r in recs), "panel_median": statistics.median(r["panel"]["mean"] for r in recs), "panel_max": max(r["panel"]["mean"] for r in recs),
            "judge_means": {j: round(statistics.mean(x["score"] for r in recs for x in r["judges"] if x["id"] == j and x["score"] is not None), 1) for j in [f"J{k:02d}" for k in range(1, 21)]
                            if any(x["score"] is not None for r in recs for x in r["judges"] if x["id"] == j)},
            "abstentions": dict(Counter(x["id"] for r in recs for x in r["judges"] if x["abstained"])),
            "evidence_counts": {"markets": len(markets), "analogs": len(analogs), "predictions": len(preds), "studies": len(papers), "labor_occupations": len(labor)},
            "warnings": warnings}
    store.atomic_write_json(D / "v3_summary.json", summ)
    store.atomic_write_json(RV / "library.json", {"schema_version": "1.0", "as_of": AS_OF, "predictions": preds, "studies": papers,
                                                   "analogs": list(analogs.values()), "markets": list(markets.values()), "labor": list(labor.values())})
    store.log_event("v3_scored", f"{len(q)} of {len(recs)} v3 ideas at panel 90+", rubric_sha256=CFG_SHA)
    report(order, summ)
    return summ


def report(order, s):
    L = ["# Top AI ideas, scored by a fixed 20-judge panel (v3)\n",
         f"Rubric: `config/judges_v3.json` (SHA-256 `{s['rubric_sha256'][:16]}...`), fixed before research outputs were read and before any idea was scored. "
         "The 20 judges are rules applied by one model to sourced evidence and stated judgments. They are synthetic and correlated, not independent experts.\n",
         f"## Result\n- Candidates scored: **{s['candidates']}**. Panel average 90 or higher: **{s['qualifying_90']}**.",
         f"- Of those, every judge at 80 or higher: {s['every_judge_80_plus_and_90']}. Every judge at 90 or higher: {s['every_judge_90_plus']}.",
         f"- Still 90 or higher with the lowest market estimates: {s['robust_low_end_market_90']}. With every judgment call one notch worse: {s['robust_one_notch_worse_90']}.",
         f"- Panel range {s['panel_min']} to {s['panel_max']} (median {s['panel_median']}).",
         "- Founder fit (part-time solo founder) is a separate score and is not one of the 20 judges.",
         "- No idea has a buyer interview or payment test. A 90 means the evidence for the opportunity is strong across the panel's tests; it is not a forecast of success.\n",
         "## Ranking\n", "| Rank | ID | Title | Panel | Lowest judge | Judges 90+ | Low-end market | One notch worse | Founder fit | Best analog | Qualifies |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in order:
        p, rb = r["panel"], r["robustness"]
        ba = max(r["analogs"], key=lambda a: a["points"])["company"] if r["analogs"] else "none"
        L.append(f"| {r['rank']} | {r['idea_id']} | {r['title']} | {p['mean']} | {p['min']} | {p['n_ge90']} of {p['n_scored']} | {rb['low_end_market']} | {rb['judgments_one_notch_worse']} | {r['founder_fit']['score']} | {ba} | {'yes' if p['qualifies'] else 'no'} |")
    L += ["\n## Judge averages across all candidates\n", "| Judge | Average |", "|---|---|"] + [f"| {j} {(NJ.get(j) or CJ.get(j) or SK)['name']} | {v} |" for j, v in s["judge_means"].items()]
    L += [f"\nAbstentions (evidence could not be sourced): {s['abstentions']}.", f"\nWarnings: {s['warnings'] or 'none'}."]
    (ROOT / "reports" / "v3_top_ideas.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    s = run()
    print(json.dumps({k: v for k, v in s.items() if k not in ("judge_means",)}, indent=1))
    print("judge means:", s["judge_means"])
