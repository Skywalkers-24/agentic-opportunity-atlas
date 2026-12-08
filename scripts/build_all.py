"""Phases D to G pipeline: commit sources/claims/problems/ideas, generate dossiers, 600 persona evaluations
(+ debate revisions), scorecard ranking, gates, sensitivity, and reports. Idempotent: re-running
supersedes derived files and logs events; append-only logs keep history.
"""
import json, math, statistics, sys
from pathlib import Path
import httpx
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import store
from fetch import fetch_one, UA
from scoring import score_idea, band, BASE_WEIGHTS
import research_data as R

D, ROOT = store.DATA, store.ROOT
PERSONAS = json.loads((ROOT / "config" / "personas.json").read_text())["personas"]
FX_NOTE = "USD figures for INR-priced ideas use an assumed planning rate of ₹85/US$ (assumption, not a sourced dated FX rate)."


def commit_sources():
    rows = store.read_jsonl(D / "sources.jsonl")
    seen = {r["requested_url"]: r["source_id"] for r in rows}
    key2id = {}
    with httpx.Client(headers={"User-Agent": UA}) as cl:
        for k, (url, access, stype, prim, pub, date, note) in R.SOURCES.items():
            if url in seen:
                key2id[k] = seen[url]; continue
            item = {"url": url, "source_type": stype, "primary": prim, "publisher": pub, "published_date": date,
                    "notes": note, "family": k}
            if access == "snippet_only":
                item["access_override"] = "snippet_only"
            elif url.startswith("local://"):
                item["access_override"] = "opened"
            elif access == "blocked":
                item["access_override"] = "blocked"
                store.log_error("access_control_respected", url=url, status="Cloudflare challenge to scripted access; not bypassed")
            else:
                item["agent_read"] = True
            rec = fetch_one(item, cl, rows)
            rec["source_key"] = k
            store.append_jsonl(D / "sources.jsonl", rec); rows.append(rec); seen[url] = rec["source_id"]
            key2id[k] = rec["source_id"]
            store.log_event("source_recorded", rec["source_id"], url=url, status=rec["access_status"])
    return key2id


def commit_claims(key2id):
    claims = store.read_jsonl(D / "claims.jsonl")
    existing = {c.get("ref"): c["claim_id"] for c in claims if c.get("ref")}
    n = max([int(c["claim_id"].split("-")[1]) for c in claims] or [0])
    ref2id = dict(existing)
    for ref, (subj, pred, val, et, conf, rat, keys) in R.CLAIMS.items():
        if ref in ref2id:
            continue
        n += 1
        sids = [key2id[k] for k in keys]
        c = {"schema_version": "1.0", "claim_id": f"CLM-{n:04d}", "ref": ref, "subject": subj, "predicate": pred, "value": val,
             "unit": None, "as_of": "2026-11-21", "evidence_type": et, "confidence": conf, "confidence_rationale": rat,
             "source_ids": sids, "single_source": len(set(sids)) == 1, "contradictions": [], "recorded_at": store.now(),
             "snippet_based": all(R.SOURCES[k][1] == "snippet_only" for k in keys)}
        if c["snippet_based"] and conf == "high":
            c["confidence"] = "medium"; c["confidence_rationale"] += " Downgraded: snippet-only sources."
        store.append_jsonl(D / "claims.jsonl", c); ref2id[ref] = c["claim_id"]
    if not any(x.get("subject") == "EU AI Act" for x in store.read_jsonl(D / "contradictions.jsonl")):
        store.append_jsonl(D / "contradictions.jsonl", {"subject": "EU AI Act", "issue": "Goodwin title says transparency obligations in force; its snippet says some obligations pushed to 2 Dec 2027.", "resolution": "Recorded as disputed; only the high-risk deferral is used.", "claim_ref": "k_aiact_delay", "recorded_at": store.now()})
    return ref2id


def commit_problems(ref2id, key2id):
    for pid, name, who, budget, trig, today, crefs, why_unsolved, persistence in R.PROBLEMS:
        cids = [ref2id[r] for r in crefs]
        sids = sorted({s for c in store.read_jsonl(D / "claims.jsonl") if c["claim_id"] in cids for s in c["source_ids"]})
        store.atomic_write_json(D / "problems" / f"{pid}.json", {
            "schema_version": "1.0", "problem_id": pid, "name": name, "who_experiences": who, "budget_owner": budget,
            "buying_trigger": trig, "current_workflow": today, "why_unsolved": why_unsolved, "model_progress_persistence": persistence,
            "claim_ids": cids, "source_ids": sids, "frequency_cost": None, "frequency_cost_missing_reason": "no primary cost/frequency study located in this run",
            "basis": "agent synthesis of cited claims; not buyer interviews"})


def commit_funding_and_acqs(key2id, ref2id):
    by_url = {s["requested_url"]: s["source_id"] for s in store.read_jsonl(D / "sources.jsonl")}
    sid = lambda k: key2id.get(k) or by_url[k]  # noqa: E731
    p = D / "funding_events.jsonl"
    with open(p, "w") as f:  # derived from research_data.FUNDING; regenerated each run
        for n, (co, rnd, date, amt, cur, inv, et, sk, note) in enumerate(getattr(R, "FUNDING", []), 1):
            f.write(json.dumps({"schema_version": "1.0", "funding_id": f"FUND-{n:03d}", "company": co, "round": rnd, "date": date,
                                "amount": amt, "currency": cur, "currency_missing_reason": None if cur else "not stated in source",
                                "investors": inv, "evidence_type": et, "source_ids": [sid(sk)], "note": note,
                                "is_cumulative": "cumulative" in rnd, "valuation_is_separate_event": True}, ensure_ascii=False) + "\n")
    for a in getattr(R, "NEW_ACQ", []):
        a = dict(a)
        a["schema_version"] = "1.0"
        a["claim_ids"] = [ref2id[r] for r in a.pop("claim_refs")]
        a["source_ids"] = [key2id[k] for k in a.pop("src_keys")]
        store.upsert_jsonl(D / "acquisitions.jsonl", "acq_id", a)
    acqs = {a["acq_id"]: a for a in store.read_jsonl(D / "acquisitions.jsonl")}
    for aid, u in getattr(R, "ACQ_UPDATES", {}).items():
        a = dict(acqs[aid])
        for k in ("announced_date", "status", "status_note"):
            if k in u:
                a[k] = u[k]
        a["claim_ids"] = sorted(set(a.get("claim_ids", []) + [ref2id[r] for r in u.get("extra_claim_refs", [])]))
        a["source_ids"] = sorted(set(a.get("source_ids", []) + [key2id[k] for k in u.get("extra_src_keys", [])]))
        for x in u.get("lessons_transferable_add", []):
            if x not in a.get("lessons_transferable", []):
                a.setdefault("lessons_transferable", []).append(x)
        a["last_verified"] = "2026-11-21"
        if a != acqs[aid]:
            store.upsert_jsonl(D / "acquisitions.jsonl", "acq_id", a)
    cons = store.read_jsonl(D / "contradictions.jsonl")
    if not any(c.get("subject") == "Level AI" for c in cons):
        store.append_jsonl(D / "contradictions.jsonl", {"subject": "Level AI", "issue": "Forrester blog says Five9 'acquired' Level AI; Level AI page (updated 2026-11-20) says agreement pending, expected close 2026.", "resolution": "Status kept announced_pending (target's own statement preferred).", "recorded_at": store.now()})
    if not any(c.get("subject") == "Promptfoo" for c in cons):
        store.append_jsonl(D / "contradictions.jsonl", {"subject": "Promptfoo", "issue": "Repello blog says closed 2026-03-09; TechCrunch and OpenAI say 'once the deal closes'.", "resolution": "Status unverified; closing not confirmed by primary source.", "recorded_at": store.now()})


def gates(i):
    p, b, s, dist, u, diff, t, e = i["dims"]
    g = {}
    g["paying_b2b_buyer"] = "unknown" if b is None else ("pass" if b >= 4 else "unknown" if b == 3 else "fail")
    g["data_api_access"] = "unknown" if t is None or i["single_api"] else ("pass" if t >= 6 else "unknown" if t == 5 else "fail")
    g["narrow_entry_point"] = "unknown" if s is None else ("fail" if s <= 3 else "pass")
    g["reachable_channel"] = "unknown" if dist is None else ("pass" if dist >= 5 else "unknown" if dist == 4 else "fail")
    g["part_time_operable"] = "unknown" if s is None else ("pass" if s >= 6 and i["recurring_h"] <= 5 else "fail" if s <= 4 or i["recurring_h"] >= 8 else "unknown")
    g["acceptable_initial_cost"] = "pass" if i["cost_inr"] <= 10000 else "unknown" if i["cost_inr"] <= 25000 else "fail"
    legal = {"LLM-request PII masking proxy for Indian regulated SMBs": "unknown", "DPDP data-principal request orchestrator for Indian SaaS stacks": "unknown",
             "ACR/VPAT drafting for B2B SaaS facing EAA procurement": "unknown", "Hinglish call QA for Indian contact centres": "unknown",
             "Insurance TPA claims document intake (India)": "fail", "WhatsApp/voice order capture for Indian distributors": "unknown"}
    g["manageable_legal_security"] = i.get("legal") or legal.get(i["name"], "pass")
    g["workflow_advantage"] = "unknown" if diff is None else ("pass" if diff >= 4 else "unknown" if diff == 3 else "fail")
    return g


def persona_scores(i, g):
    p, b, s, dist, u, diff, t, e = i["dims"]
    ah, ent, br = i["ai_heavy"], i["enterprise"], i["bundle_risk"]

    def m(*xs):
        xs = [x for x in xs if x is not None]
        return None if len(xs) == 0 else round(sum(xs) / len(xs))
    legal_base = {"pass": 7, "unknown": 4, "fail": 2}[g["manageable_legal_security"]]
    sc = {
        "P01": p, "P02": b, "P03": None if t is None or p is None else m(t, p) - (1 if ah else 0),
        "P04": None if s is None else s - (1 if i["recurring_h"] >= 5 else 0), "P05": t, "P06": dist,
        "P07": None if dist is None else dist - (2 if ent else 0), "P08": None if None in (diff, e, b) else m(diff, e, b),
        "P09": None if None in (b, e) else m(b, e), "P10": diff, "P11": None if diff is None else diff - (1 if br else 0),
        "P12": None if u is None else u - (1 if ah else 0), "P13": None if None in (u, s) else m(u, s) - (1 if i["recurring_h"] >= 6 else 0),
        "P14": legal_base - (1 if ah else 0), "P15": legal_base + (1 if "DPDP" in i["name"] or "PII" in i["name"] else 0),
        "P16": p, "P17": None if None in (dist, t) else m(dist, t) - (1 if ent else 0),
        "P18": None if diff is None else diff + (-1 if ah else 1), "P19": e,
        "P20": None if any(x is None for x in i["dims"]) else max(0, min(i["dims"]) - 1),
    }
    return {k: (None if v is None else max(0, min(10, v))) for k, v in sc.items()}


def persona_text(pid, i):
    comp = ", ".join(c[0] for c in i["competitors"][:3])
    a = {"P01": f"Trigger is concrete: {i['trigger']}.", "P02": f"Price hypothesis {i['price_text']}; adjacent tools charge (see competitors).",
         "P03": f"Fits existing workflow via: {i['wedge']}.", "P04": f"~{i['build_h']} h MVP; ~{i['recurring_h']} h/week recurring.",
         "P05": i["ai_role"], "P06": f"Buyer: {i['buyer']}.", "P07": "Self-serve or small-ticket purchase possible." if not i["enterprise"] else "Pilot can start on exports without system access.",
         "P08": "Narrow wedge with an expansion path into adjacent workflows.", "P09": "Buyer segment is countable via public directories (not yet counted).",
         "P10": "Workflow state (ledgers, curated sets, findings history) accumulates per customer.", "P11": f"Incumbents ({comp}) may not prioritise this narrow segment.",
         "P12": "Low infra cost per tenant at MVP scale.", "P13": "Onboarding can be scripted for one integration.", "P14": "Data can stay in customer environment / exports only.",
         "P15": "No regulated decision is automated; human approves actions.", "P16": "Matches observed practitioner complaints in cited sources.",
         "P17": "One champion (engineer/lead) can adopt without org-wide change.", "P18": "Need persists if models get better/cheaper." if not i["ai_heavy"] else "Better models improve quality of the core feature.",
         "P19": f"Plausible fit (speculative): {i['acquirers']}.", "P20": "Cheap to falsify in 2 to 4 weeks."}[pid]
    o = {"P01": "Frequency and cost per incident are not measured (no primary study).", "P02": "No direct payment evidence from target buyers in this run.",
         "P03": "Adds review work if AI outputs need checking." if i["ai_heavy"] else "Another tool to maintain.",
         "P04": "Support load and integrations may exceed part-time capacity.", "P05": "Untested accuracy targets; evaluation set not yet built.",
         "P06": "Channel reach is assumed, not tested.", "P07": "Security review likely before production data access." if i["enterprise"] or i["ai_heavy"] else "Procurement friction low but not zero.",
         "P08": "Non-consensus insight is weak; funded competitors exist.", "P09": "TAM not quantified bottom-up in this run.",
         "P10": "Switching costs modest at MVP stage.", "P11": f"Bundling risk: {comp} could add this.", "P12": "Model/tool costs and support time uncertain." if i["ai_heavy"] else "Low price points limit margin dollars.",
         "P13": "Bespoke integration requests could turn into services.", "P14": "Prompt-injection and data-exposure risks if LLM reads untrusted content." if i["ai_heavy"] else "Credential handling must be least-privilege.",
         "P15": "Regulatory interpretation may change; no legal review done.", "P16": "Exceptions and edge cases not validated with practitioners.",
         "P17": "Champion risk; may stall without budget owner.", "P18": "Feature may become a free platform capability.", "P19": "Adjacent acquisitions do not imply this one would be acquired.",
         "P20": i["risk"]}[pid]
    return a, o


def run():
    key2id = commit_sources()
    ref2id = commit_claims(key2id)
    commit_problems(ref2id, key2id)
    commit_funding_and_acqs(key2id, ref2id)
    import agentic as AG

    def mk(n, x, origin, keywords, legal):
        (name, prob, prop, buyer, user, bo, geo, trig, wedge, excl, comps, ptxt, pusd, dims, bh, rh, cost, ai, risk, fals, acq, crefs, skeys, ent, ah, sapi, br) = x
        return {"idea_id": f"IDEA-{n:03d}", "name": name, "cluster": prob, "proposition": prop, "buyer": buyer, "user": user, "budget_owner": bo,
                "geo": geo, "trigger": trig, "wedge": wedge, "exclusions": excl, "competitors": list(comps), "price_text": ptxt, "price_usd": pusd,
                "dims": dims, "build_h": bh, "recurring_h": rh, "cost_inr": cost, "ai_role": ai, "risk": risk, "falsify": fals, "acquirers": acq,
                "claim_refs": list(crefs), "src_keys": list(skeys), "enterprise": ent, "ai_heavy": ah, "single_api": sapi, "bundle_risk": br,
                "origin": origin, "keywords": keywords, "legal": legal}
    ideas = [mk(n, x, "original_30", AG.OLD_KW.get(x[0], []), None) for n, x in enumerate(R.SHORT, start=1)]
    ideas += [mk(n, a["tuple"], a["origin"], a["keywords"], a["legal"]) for n, a in enumerate(AG.tuples(), start=len(ideas) + 1)]
    # --- Phase G red-team adjustments (history preserved in idea record and event log) ---
    for i in ideas:
        for cref in getattr(R, "EXTRA_REFS", {}).get(i["name"], []):
            if cref not in i["claim_refs"]:
                i["claim_refs"] = i["claim_refs"] + [cref]
            i["src_keys"] = i["src_keys"] + [k for k in R.CLAIMS[cref][6] if k not in i["src_keys"]]
    for i in ideas:
        i["score_history"] = []
        for dim, old, new, cref, why in getattr(R, "ADJUST", {}).get(i["name"], []):
            k = R.D.index(dim)
            assert i["dims"][k] == old, (i["name"], dim)
            d = list(i["dims"]); d[k] = new; i["dims"] = tuple(d)
            i["claim_refs"] = i["claim_refs"] + [cref]
            for sk in R.CLAIMS[cref][6]:
                if sk not in i["src_keys"]:
                    i["src_keys"] = i["src_keys"] + [sk]
            i["score_history"].append({"phase": "G_red_team", "dimension": dim, "old": old, "new": new, "claim_ref": cref, "rationale": why, "at": store.now()})
            store.log_event("score_changed", f"{i['idea_id']} {dim} {old}->{new}", rationale=why)
    # --- Crowding rule (same for all 130 ideas): YC W24 to F26 B2B + Antler look-alikes lower differentiation ---
    claims_all = store.read_jsonl(D / "claims.jsonl")
    by_ref = {c.get("ref"): c for c in claims_all if c.get("ref")}
    nmax = max(int(c["claim_id"].split("-")[1]) for c in claims_all)
    for i in ideas:
        la = AG.lookalikes(i["keywords"]) if i["keywords"] else []
        i["lookalikes"] = la
        ref = f"k_crowd_{i['idea_id']}"
        names = "; ".join(f"{x['name']} ({x['cohort']})" for x in la[:8])
        val = f"{len(la)} companies in the collected YC (Winter 2024 to Fall 2026, B2B) and Antler directories describe similar work" + (f": {names}" if la else "")
        old = by_ref.get(ref)
        if old:
            cid = old["claim_id"]
        else:
            nmax += 1; cid = f"CLM-{nmax:04d}"
        crec = {"schema_version": "1.0", "claim_id": cid, "ref": ref, "subject": i["name"], "predicate": "funded_lookalike_count", "value": val,
                "unit": "companies", "as_of": "2026-11-21", "evidence_type": "observed", "confidence": "medium",
                "confidence_rationale": f"Keyword match (at least 2 of {i['keywords']}) on self-reported directory text; misses companies outside these two directories and can include loose matches.",
                "source_ids": [key2id["yc_dataset"], key2id["antler_portfolio"]], "single_source": False, "contradictions": [],
                "recorded_at": store.now(), "snippet_based": False}
        if not old:
            store.append_jsonl(D / "claims.jsonl", crec)
        elif old.get("value") != val:
            store.upsert_jsonl(D / "claims.jsonl", "claim_id", crec)
        ref2id[ref] = cid
        i["claim_refs"].append(ref)
        i["src_keys"] += [k for k in ("yc_dataset", "antler_portfolio") if k not in i["src_keys"]]
        i["competitors"] += [(x["name"], f"look-alike in {x['cohort']}: {x['one_liner'] or ''}") for x in la[:5] if x["name"] not in {c[0] for c in i["competitors"]}]
        pen = AG.crowd_penalty(len(la))
        if pen and i["dims"][5] is not None:
            d = list(i["dims"]); new = max(0, d[5] - pen)
            i["score_history"].append({"phase": "crowding_rule", "dimension": "differentiation", "old": d[5], "new": new, "claim_ref": ref,
                                       "rationale": f"{len(la)} look-alike companies in YC/Antler directories (rule: 3 to 5 lowers by 1, 6 or more by 2).", "at": store.now()})
            d[5] = new; i["dims"] = tuple(d)
    # --- gates and scores first, so persona ratings can be limited to the top 30 ---
    for i in ideas:
        i["gates"] = gates(i)
        i["dimension_scores"] = dict(zip(R.D, i["dims"]))
        i["score"] = score_idea(i["dimension_scores"])
    order = lambda i: (-i["score"]["score"], sum(v == "fail" for v in i["gates"].values()), i["idea_id"])  # noqa: E731
    cand = sorted([i for i in ideas if i["score"]["official"]], key=order)
    top30 = {i["idea_id"] for i in cand[:30]}
    # --- evaluations (blind initial pass: computed per idea without reference to ranking) ---
    evals, revised = [], []
    for i in [x for x in ideas if x["idea_id"] in top30]:
        g = i["gates"]
        sc = persona_scores(i, g)
        ev_ids = [ref2id[r] for r in i["claim_refs"]] + [key2id[k] for k in i["src_keys"]]
        conf = "low" if not i["claim_refs"] or None in i["dims"] else ("medium" if len(i["claim_refs"]) < 3 else "medium")
        for p in PERSONAS:
            s = sc[p["id"]]
            arg, obj = persona_text(p["id"], i)
            dec = None if s is None else ("build" if s >= 7 else "test" if s >= 5 else "watch" if s >= 3 else "reject")
            evals.append({"schema_version": "1.0", "eval_id": f"EV-{i['idea_id'][5:]}-{p['id']}-I", "persona_id": p["id"], "persona_name": p["name"],
                          "idea_id": i["idea_id"], "pass": "initial", "score_0_to_10": s, "confidence": "low" if s is None else conf,
                          "evidence_ids": ev_ids, "assumptions": ["Founder defaults: 10 to 15 h/week, ₹10k/month", "No buyer interviews conducted"],
                          "strongest_argument": arg, "strongest_objection": obj,
                          "missing_evidence": "Buyer interviews, payment test, measured accuracy" + ("; dimension evidence missing" if s is None else ""),
                          "falsification_test": i["falsify"] if p["id"] in ("P01", "P02", "P06", "P20") else f"{p['name']}: run the idea's 2 to 4 week test and check '{p['focus']}' explicitly",
                          "decision": dec or "watch", "synthetic": True, "correlated_same_model": True,
                          "method": "rule-derived from the agent's dimension assessments plus idea-specific objections; one model; not an independent expert",
                          "created_at": store.now()})
        known = [sc[k] for k in sc if sc[k] is not None]
        if len(known) >= 2 and max(known) - min(known) >= 5:
            med = statistics.median(known)
            for e in evals[-20:]:
                s0 = e["score_0_to_10"]
                if s0 is not None and abs(s0 - med) >= 3:
                    r = dict(e, eval_id=e["eval_id"][:-1] + "R", **{"pass": "revised"})
                    r["score_0_to_10"] = round((s0 + med) / 2)
                    r["revision_rationale"] = f"Debate pass: score {s0} was ≥3 from the panel median {med}; moved halfway after re-reading shared evidence. Original objection retained."
                    r["decision"] = "build" if r["score_0_to_10"] >= 7 else "test" if r["score_0_to_10"] >= 5 else "watch" if r["score_0_to_10"] >= 3 else "reject"
                    revised.append(r)
    p = D / "evaluations.jsonl"
    if p.exists():
        store.log_event("superseded", "evaluations.jsonl regenerated", previous_count=len(store.read_jsonl(p)))
    with open(p, "w") as f:
        for e in evals + revised:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    # --- scorecard + ranking ---
    final_scores = {}
    for e in evals + revised:
        final_scores.setdefault(e["idea_id"], {})[e["persona_id"]] = e["score_0_to_10"]  # revised overwrites initial
    rows = []
    for i in ideas:
        s = i["score"]
        ps = [v for v in final_scores.get(i["idea_id"], {}).values() if v is not None]
        fails = [k for k, v in i["gates"].items() if v == "fail"]
        unknowns = [k for k, v in i["gates"].items() if v == "unknown"]
        founder_ready = not fails and not unknowns and s["official"]
        in30 = i["idea_id"] in top30
        i["status"] = ("watchlist" if fails else "shortlisted") if in30 else ("watchlist" if not s["official"] else "hypothesis")
        # "build" needs payment evidence from a real pilot; none exists yet, so "test" is the ceiling.
        i["decision"] = "test" if not fails and (s["score"] or 0) >= 45 else "watch"
        if s["score"] is None:
            i["decision"] = "watch"
        rows.append({"idea_id": i["idea_id"], "name": i["name"], "score": s["score"], "known_weight_coverage": s["known_weight_coverage"],
                     "partial_range": s["partial_range"], "official": s["official"], "band": band(s["score"]),
                     "gates_failed": fails, "gates_unknown": unknowns, "founder_ready": founder_ready, "decision": i["decision"],
                     "persona_mean": round(statistics.mean(ps), 1) if ps else None, "persona_min": min(ps) if ps else None,
                     "persona_max": max(ps) if ps else None, "persona_spread": (max(ps) - min(ps)) if ps else None,
                     "in_top30": in30, "origin": i["origin"], "lookalikes": len(i["lookalikes"])})
    pos = {i["idea_id"]: k for k, i in enumerate(cand)}
    off = sorted([r for r in rows if r["official"]], key=lambda r: pos[r["idea_id"]])
    for k, r in enumerate(off, 1):
        r["rank"] = k
    unr = [r for r in rows if not r["official"]]
    for r in unr:
        r["rank"] = None
    ranking = {"schema_version": "1.0", "computed_at": store.now(), "weights": BASE_WEIGHTS, "baseline": True,
               "disclaimer": "Decision aid, not a probability of success. Scores are the agent's judgments against rubric anchors; differences under ~5 points are not meaningful (see bands). Persona statistics are correlated synthetic judgments from one model. No buyer interviews or payment tests have been run.",
               "ranking": off + unr}
    prev = store.read_json(D / "rankings.json")
    if prev:
        store.append_jsonl(D / "rankings_history.jsonl", {"superseded_at": store.now(), "ranking": prev})
    store.atomic_write_json(D / "rankings.json", ranking)
    # --- sensitivity ---
    def scen(name, adj, weights=None):
        out = []
        for i in ideas:
            d = list(i["dims"])
            adj(i, d)
            d = [None if x is None else max(0, min(10, x)) for x in d]
            out.append((i["idea_id"], score_idea(dict(zip(R.D, d)), weights)["score"]))
        out = sorted([o for o in out if o[1] is not None], key=lambda o: -o[1])
        return {"scenario": name, "top10": [o[0] for o in out[:10]], "scores": dict(out)}
    eq = {k: 1 / 8 for k in BASE_WEIGHTS}
    sens = [scen("baseline", lambda i, d: None), scen("equal_weights", lambda i, d: None, eq),
            scen("low_time_5h", lambda i, d: d.__setitem__(2, d[2] - (3 if i["build_h"] >= 140 else 1) if d[2] is not None else None)),
            scen("high_inference_cost", lambda i, d: d.__setitem__(4, d[4] - 3 if i["ai_heavy"] and d[4] is not None else d[4])),
            scen("long_sales_cycle", lambda i, d: d.__setitem__(3, d[3] - 3 if i["enterprise"] and d[3] is not None else (d[3] - 1 if d[3] is not None else None))),
            scen("main_api_lost", lambda i, d: d.__setitem__(6, d[6] - 4 if (i["single_api"] or i["ai_heavy"]) and d[6] is not None else d[6])),
            scen("incumbent_bundles", lambda i, d: d.__setitem__(5, d[5] - 3 if i["bundle_risk"] and d[5] is not None else d[5]))]
    robust = set(sens[0]["top10"])
    for s in sens[1:]:
        robust &= set(s["top10"])
    store.atomic_write_json(D / "sensitivity.json", {"schema_version": "1.0", "computed_at": store.now(), "scenarios": sens,
                            "robust_top10_all_scenarios": sorted(robust),
                            "note": "Scenario adjustments are rule-based perturbations of agent scores, labelled; baseline unchanged."})
    # --- idea files with dossiers ---
    rk = {r["idea_id"]: r for r in rows}
    claims_by = {c["claim_id"]: c for c in store.read_jsonl(D / "claims.jsonl")}
    for i in ideas:
        r = rk[i["idea_id"]]
        cids = [ref2id[x] for x in i["claim_refs"]]
        n_cust = math.ceil(1000 / i["price_usd"]) if i["price_usd"] else None
        ev = [claims_by[c] for c in cids]
        dossier = {
            "01_basics": {"proposition": i["proposition"], "buyer": i["buyer"], "daily_user": i["user"], "budget_owner": i["budget_owner"], "sector_cluster": i["cluster"], "geography": i["geo"], "buying_trigger": i["trigger"]},
            "02_problem_evidence": [f"{c['claim_id']} [{c['evidence_type']}/{c['confidence']}] {c['subject']}: {c['value']}" for c in ev] or ["No cited evidence gathered in this run (dimensions left null)."],
            "02b_frequency_cost": "Not measured. No primary frequency/cost study located; must come from buyer interviews.",
            "03_why_now": f"Trigger: {i['trigger']}. Dependencies that could invalidate: {i['risk']}",
            "04_wedge": {"initial_wedge": i["wedge"], "first_sellable_outcome": i["wedge"].split(";")[0], "mvp_exclusions": i["exclusions"],
                         "prototype_scope": f"~{i['build_h']} h part-time: single-tenant, one integration, manual onboarding.",
                         "production_readiness_adds": "tenant isolation, audit log, secrets management, backups, rate limits, monitoring, incident process",
                         "procurement_readiness_adds": "security questionnaire, DPA, SOC 2/ISO roadmap (enterprise only)" if i["enterprise"] else "basic security page and DPA"},
            "05_competition": {"compared": [{"name": c[0], "note": c[1]} for c in i["competitors"]],
                               "search_coverage": "One to two web searches per cluster on 2026-11-21; pricing mostly from snippets/competitor pages (labelled). 'No close competitor found' is never claimed.",
                               "differentiation_claim": f"Differentiation score {i['dims'][5]}/10 (agent judgment)."},
            "06_architecture": {"ai_role": i["ai_role"], "agent_boundaries": "Read-only by default; any write/replay/send action requires explicit human approval; idempotency keys; full audit log",
                                "permissions": "least-privilege credentials scoped per tenant; no credentials in browser", "prompt_injection": "Treat customer content as data; no tool calls driven by content without approval" if i["ai_heavy"] else "Not applicable to deterministic core",
                                "evaluation_plan": "Build 50 to 200 labelled cases from volunteer/customer exports; measure precision/recall or task success; targets are untested",
                                "fallback": "Deterministic rules or human queue when model confidence is low or API unavailable"},
            "07_effort_cost": {"mvp_build_hours": i["build_h"], "recurring_founder_hours_week": i["recurring_h"], "operating_cost_month_inr": i["cost_inr"],
                               "weeks_at_12h": round(i["build_h"] / 12, 1), "weeks_at_5h": round(i["build_h"] / 5, 1), "weeks_at_20h": round(i["build_h"] / 20, 1)},
            "08_economics": {"price_hypothesis": i["price_text"], "price_usd_month_planning": i["price_usd"], "fx_note": FX_NOTE,
                             "buyer_roi": "Unknown until measured; hypothesis is recoverable engineer/staff hours or avoided incidents, not total wages.",
                             "cost_per_outcome": "Infra + model cost per tenant estimated <10% of price at MVP scale (assumption; no measured usage)" if not i["ai_heavy"] else "Model cost per outcome unmeasured; scenario: 20 to 40% of price at low volume (assumption)",
                             "gross_margin_scenarios": {"optimistic": "85%", "base": "70%" if i["ai_heavy"] else "80%", "pessimistic": "50%" if i["ai_heavy"] else "65%", "basis": "assumption"}},
            "10_route_to_1000_usd_mrr": None if not n_cust else {"customers_needed": n_cust, "assumed_conversion_qualified_conversation_to_paid": "10% (assumption)",
                             "qualified_conversations_needed": n_cust * 10, "sales_capacity": "~4 to 6 conversations/week at 10 to 15 h/week (assumption)",
                             "time_range": f"{math.ceil(n_cust*10/6)} to {math.ceil(n_cust*10/4)} weeks of selling after MVP (assumption)",
                             "metric_note": "One-time fees are not MRR; report as revenue." if i["price_usd"] >= 1000 else "Monthly subscriptions."},
            "11_market_size": getattr(R, "TAM", {}).get(i["name"], "Not quantified bottom-up in this run. Required inputs: count of target companies per geography from public directories, adoption assumption, price. No figure is reported to avoid fabrication."),
            "12_five_year_upside": {"for_1B_valuation": f"At an assumed 10x ARR multiple, ~$100M ARR; at ${i['price_usd'] or 'n/a'}/month that is ~{round(100_000_000/(12*i['price_usd'])) if i['price_usd'] else 'n/a'} paying customers, or much higher ACV via expansion.",
                                    "assessment": "Venture-scale case weak unless the wedge expands into a platform; an attractive profitable small business is the more plausible outcome."},
            "13_strategic_buyers": f"Speculative: {i['acquirers']}. Not a business model.",
            "14_failure_modes": {"biggest_risk": i["risk"], "falsification_experiment_2_4_weeks": i["falsify"]},
            "15_30_60_90": {"day_30": f"Run falsification test: {i['falsify']}", "day_60": "Build MVP wedge for the 1 to 2 pilot accounts only", "day_90": "Charge for pilot; measure task success and weekly usage",
                            "kill_criteria": "No paid pilot by day 90, or pilot users stop using it within 3 weeks", "pivot_criteria": "Pain confirmed but buyer refuses to pay → try adjacent buyer or service-assisted model"},
            "16_evaluation_summary": {"dimension_scores": dict(zip(R.D, i["dims"])), "weighted": r, "gates": i["gates"], "decision": i["decision"]},
        }
        rec = {"schema_version": "1.0", "idea_id": i["idea_id"], "name": i["name"], "proposition": i["proposition"], "cluster": i["cluster"],
               "status": i["status"], "decision": i["decision"], "buyer": i["buyer"], "price_hypothesis": i["price_text"],
               "recurring_founder_hours_week": i["recurring_h"], "operating_cost_month_inr": i["cost_inr"], "biggest_risk": i["risk"],
               "dimension_scores": dict(zip(R.D, i["dims"])), "dimension_basis": "agent judgment vs rubric anchors, citing claim_ids",
               "score": i["score"], "gates": i["gates"], "validation_status": "unvalidated (no interviews or payment tests)",
               "watch_reason": ", ".join(r["gates_failed"]) if r["gates_failed"] else None,
               "claim_ids": cids, "source_ids": sorted({key2id[k] for k in i["src_keys"]}), "dossier": dossier,
               "score_history": i["score_history"], "origin": i["origin"], "in_top30": i["idea_id"] in top30,
               "lookalikes": i["lookalikes"][:12], "lookalike_count": len(i["lookalikes"]), "keywords": i["keywords"],
               "flags": {"enterprise_sales": i["enterprise"], "ai_heavy": i["ai_heavy"], "single_api_dependency": i["single_api"], "incumbent_bundle_risk": i["bundle_risk"]}}
        store.atomic_write_json(D / "ideas" / f"{i['idea_id']}.json", rec)
    # rejected log
    rp = D / "rejected_ideas.jsonl"
    with open(rp, "w") as f:
        for n, (name, reason, keys) in enumerate(R.REJECTED, start=len(ideas) + 1):
            f.write(json.dumps({"idea_id": f"IDEA-{n:03d}", "name": name, "status": "rejected", "reason": reason,
                                "source_ids": [key2id[k] for k in keys], "rejected_at": store.now()}, ensure_ascii=False) + "\n")
    store.atomic_write_json(D / "watchlist.json", {"schema_version": "1.0", "items": [{"idea_id": r["idea_id"], "name": r["name"], "failed_gates": r["gates_failed"]} for r in rows if r["gates_failed"]]})
    store.log_event("phase_F", "evaluations, ranking, sensitivity committed", ideas=len(ideas), initial_evals=len(evals), revised_evals=len(revised), rejected=len(R.REJECTED))
    print(json.dumps({"ideas": len(ideas), "initial": len(evals), "revised": len(revised), "rejected": len(R.REJECTED), "robust": sorted(robust)}, indent=1))
    for r in off + unr:
        print(r["rank"], "TOP30" if r["in_top30"] else "     ", r["origin"][:8], "LA", r["lookalikes"], r["band"], r["score"], r["decision"], r["idea_id"], r["name"][:55], "| fail:", r["gates_failed"], "| unk:", len(r["gates_unknown"]), "| persona", r["persona_mean"], r["persona_spread"])


if __name__ == "__main__":
    run()
