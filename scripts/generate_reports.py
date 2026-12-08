"""Generate reports/*.md, coverage targets/gaps, reading notes and planned validation experiments from canonical data."""
import json, glob, sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import store
import research_data as R
from plain import plain, human

D, ROOT, REP = store.DATA, store.ROOT, store.ROOT / "reports"
src = store.read_jsonl(D / "sources.jsonl"); clm = store.read_jsonl(D / "claims.jsonl")
acq = store.read_jsonl(D / "acquisitions.jsonl"); disc = store.read_jsonl(D / "discovery.jsonl")
ideas = {json.loads(Path(p).read_text())["idea_id"]: json.loads(Path(p).read_text()) for p in glob.glob(str(D / "ideas" / "*.json"))}
rk = store.read_json(D / "rankings.json"); sens = store.read_json(D / "sensitivity.json")
ev = store.read_jsonl(D / "evaluations.jsonl"); rej = store.read_jsonl(D / "rejected_ideas.jsonl")
cov = store.read_json(D / "coverage.json", {})
sid = {s["source_id"]: s for s in src}

# ---------- coverage ----------
comp_names = sorted({c["name"] for i in ideas.values() for c in i["dossier"]["05_competition"]["compared"]})
acc = Counter(s["access_status"] for s in src)
cov["targets_vs_actual"] = {
 "discovery_records (dedup, YC in-window B2B)": {"target": 1000, "actual": len(disc)},
 "enriched_companies (profile-level, unverified funding)": {"target": 300, "actual": len(glob.glob(str(D / "companies" / "*.json")))},
 "enriched_with_verified_funding": {"target": "part of 300", "actual": 0},
 "competitors/substitutes named across dossiers (most snippet-sourced; ideas 24-29 unsourced)": {"target": 100, "actual": len(comp_names)},
 "competitor product/pricing pages opened in full": {"target": "≥5 per top-10 idea", "actual": sum(1 for s in src if s["access_status"] == "opened" and s.get("source_type") in ("pricing_page", "vendor_article")),
     "list": [s.get("publisher") for s in src if s["access_status"] == "opened" and s.get("source_type") in ("pricing_page", "vendor_article")]},
 "company/press pages opened in full (all purposes, incl. acquisitions)": {"target": None, "actual": sum(1 for s in src if s["access_status"] == "opened" and s.get("agent_read"))},
 "hypotheses (30 original + 100 agentic scored, plus rejected)": {"target": 60, "actual": len(ideas) + len(rej)},
 "agentic ideas scored": {"target": 100, "actual": sum(1 for i in ideas.values() if i.get("origin") == "agentic_100")},
 "top 30 dossiers with persona ratings": {"target": 30, "actual": sum(1 for i in ideas.values() if i.get("in_top30"))},
 "agentic ideas red-teamed with targeted searches": {"target": "top tier", "actual": sum(1 for i in ideas.values() if i.get("origin") == "agentic_100" and any(h["phase"] == "G_red_team" for h in i.get("score_history", [])))},
 "persona_evaluations_initial": {"target": 600, "actual": sum(1 for e in ev if e["pass"] == "initial")},
 "persona_evaluations_revised": {"target": "as needed", "actual": sum(1 for e in ev if e["pass"] == "revised")},
 "acquisition_cases": {"target": 15, "actual": len(acq)},
 "non_YC_discovery_records (Antler, provisional)": {"target": "selected public universes", "actual": len(store.read_jsonl(D / "discovery_other.jsonl"))},
 "funding_events (sourced)": {"target": None, "actual": len(store.read_jsonl(D / "funding_events.jsonl"))},
 "technical tests run (Presidio, field-name context, Squawk on real migrations, job-queue triage, vendor bank-change checks)": {"target": "one per top option", "actual": 5},
 "sources_total": {"target": None, "actual": len(src)},
}
cov["sources_by_access"] = dict(acc)
cov["source_concentration_top_publishers"] = Counter((s.get("publisher") or "unknown") for s in src).most_common(8)
cov["blocked_or_failed_sources"] = [{"source_id": s["source_id"], "url": s["requested_url"], "status": s["access_status"], "http": s.get("http_status")} for s in src if s["access_status"] in ("blocked", "failed")]
ant = cov.get("other_portfolios", {}).get("antler", {})
cov["gaps"] = [
 f"Non-YC coverage: only Antler enumerated ({ant.get('records')} of '1,800+' claimed; HTML exposes {ant.get('pages_fetched')} pages). Peak XV, Blume and 100X.VC portfolio URLs returned 404, and Blume's sector pages answer scripts with a Cloudflare challenge (respected, not bypassed). Indian investors, other accelerators, specialist funds and bootstrapped companies remain unenumerated.",
 f"Funding: {len(store.read_jsonl(D / 'funding_events.jsonl'))} sourced funding events for competitors/acquisition cases only; the 300 enriched YC companies still have funding null with missing_reason.",
 "Option C spike (Kpow Community Edition hands-on) NOT run: CE requires requesting a licence key (account registration), which is not authorised. Comparison relies on vendor docs/pricing pages.",
 "YC 'B2B' classification uses YC's own industry label; B2B companies labelled Fintech/Healthcare/Industrials are undercounted (806 in-window non-B2B-labelled companies excluded).",
 "Cluster classification of YC companies is keyword-based agent inference; 268 B2B records unclassified.",
 f"Most competitor/pricing evidence is search-snippet level ({acc.get('snippet_only', 0)} snippet_only vs {acc.get('opened', 0)} opened sources).",
 "No buyer interviews, payment tests, or hands-on product tests were performed.",
 "Market sizes: only the top-3 have bottom-up sizing, built on one sourced base each plus labelled assumptions; other 27 dossiers state required inputs only.",
 "Rilo primary announcement blocked (HTTP 402); deal structure relies on TechCrunch.",
 "Five acquisition cases remain 'unverified' (single secondary or snippet source).",
 "Persona evaluations are rule-derived from one model's dimension scores: correlated, not independent.",
]
cov["denominator_note"] = "Percentages are not shown where the denominator (all companies worldwide) is unknown."
store.atomic_write_json(D / "coverage.json", cov)
open(D / "funding_events.jsonl", "a").close()

# ---------- reading notes ----------
nd = ROOT / "evidence" / "reading_notes"
for s in src:
    if s["access_status"] == "opened" and s.get("agent_read"):
        (nd / f"{s['source_id']}.md").write_text(f"# {s['source_id']}: {s.get('title') or s['requested_url']}\n\n- URL: {s['requested_url']}\n- Publisher: {s.get('publisher')}\n- Published: {s.get('published_date') or 'unknown'}\n- Retrieved: {s['retrieved_at']}\n- Primary: {s['primary']}\n- Hash: {s.get('content_hash') or 'none (read via agent tool)'}\n\n## Reading notes (agent's own words)\n{s.get('notes') or ''}\n")

# ---------- validation experiments (planned only) ----------
vx = [("IDEA-003", "SPIKE: synthetic benchmark of validators vs Presidio (+In* recognizers), spikes/results_indian_pii.json", "Kill detection-edge if Presidio within 2%", "completed 2026-11-21: Presidio@0.5 matched on Aadhaar/PAN/GSTIN → detection edge killed; continue only on speed/UPI/context/report"),
      ("IDEA-003", "Test 2: field-name context scoring, plus a held-out run with renamed field names", "precision ≥0.95 at recall ≥0.98 (target)", "completed 2026-11-21: met on known field names (0.97 to 1.0); failed on unseen names (back to 0.70 to 0.89). Context must be learned per customer through a review step."),
      ("IDEA-003", "Scan 3 volunteer teams' own sample log exports; ask for ₹10k/month pilot", "≥2 of 3 accept a paid pilot", "planned (requires user to authorise outreach)"),
      ("IDEA-030", "Offer 3 support-agent quality audits at a $500 founding price", "≥2 purchases; ≥1 converts to subscription intent", "planned (requires user to authorise outreach)"),
      ("IDEA-006", "Test: 50 random cal.com migrations through Squawk 2.71.0 vs my rule list", "kill if Squawk covers ≥90% of my findings", "completed 2026-11-21: raw coverage 57%, but every gap came from my outdated DEFAULT rule; excluding it, 16 of 16 (100%). Kill criterion met."),
      ("IDEA-001", "Hands-on Kpow CE / Conduktor Community replay-tracking comparison", "gap confirmed in practice", "blocked: Kpow CE needs licence registration (not authorised); idea moved to watchlist"),
      ("IDEA-030", "LLM-judge agreement on 200 public support dialogues", "agreement ≥80%", "not run: no model API key authorised; idea left the top 30 after the crowding rule"),
      ("IDEA-129", "Test: 300 synthetic RQ jobs with 4 planted causes; crash-and-resume re-enqueue", "groups pure, no duplicate re-sends", "completed 2026-11-21: 4 of 4 pure groups, 100% classification, 0 duplicates after crash and rerun"),
      ("IDEA-129", "Test 2: real Celery + Redis in Docker, 3 workers, messy tracebacks", "group purity ≥90%", "planned"),
      ("IDEA-052", "Test: look-alike domains, Indian legal-name matching, RDAP access", "0 false accepts", "completed 2026-11-21: 120/120 look-alikes, 0 false flags; 1 false name accept, so fuzzy matches go to call-back"),
      ("IDEA-052", "Test 2: 50 real MCA company names with hard variants", "0 false accepts", "planned")]
with open(D / "validation_experiments.jsonl", "w") as f:
    for i, t, p, s in vx:
        f.write(json.dumps({"idea_id": i, "experiment": t, "pass_threshold": p, "status": s, "contacted_anyone": False, "created_at": store.now()}) + "\n")

# ---------- reports ----------
def w(name, txt):
    (REP / name).write_text("\n".join(l if l.startswith("|---") else plain(l) for l in txt.split("\n")))

yc = cov.get("yc", {})
w("landscape.md", f"""# Companies found (research as of 2026-11-21)

## Enumerated universe
- Source: yc-oss unofficial mirror of YC's public directory ({yc.get('source_id')}), fetched 2026-11-21. Only publicly launched companies with YC pages.
- Dataset total: {yc.get('dataset_total_companies')} companies. In-window batches (Winter 2024, Fall 2026; three-year YC window): {yc.get('in_window_total')} companies.
- B2B by YC's own label: {yc.get('in_window_b2b')} (deduplicated records: {yc.get('deduplicated_b2b_records')}); non-B2B-labelled excluded and only counted: {yc.get('in_window_non_b2b_excluded')}.
- B2B records matching AI keywords: {yc.get('b2b_ai_related_by_keyword')}.
- Status among in-window B2B: {json.dumps(yc.get('status_counts_b2b'))}.
- Per batch (B2B): {json.dumps(yc.get('per_batch_b2b'))}. "Spring 2024" shows 0 (batch name not present in dataset).

## Cohort flags
accelerator_in_window = true for all records. founded_in_window, funded_in_window are null (not in dataset). acquired_in_window derived from YC status "Acquired" only.

## Inferred workflow clusters (keyword rules on company text; agent inference)
{json.dumps(cov.get('yc_clusters_primary_inferred'), indent=1)}

Note: infra_devops and dev_tools are inflated because YC subindustry 'Infrastructure' and generic words like 'developer' match.

## Enrichment
300 companies enriched at profile level (cluster, inferred buyer, workflow from company text), balanced across clusters, including {cov.get('enrichment', {}).get('status_counts_in_selection')}. Funding/revenue/valuation NOT verified for any of them.

## Non-YC universe: Antler portfolio directory
{json.dumps(cov.get('other_portfolios', {}).get('antler'), indent=1)}

Records are in data/discovery_other.jsonl (provisional; not enriched). B2B is inferred from Antler's sector tag or keywords.

## Funding events (sourced, competitors/acquisition cases)
""" + "\n".join(f"- {f['company']}: {f['round']} {f['date'] or 'date unknown'}, {f['amount']:,} {f['currency'] or '(currency not stated)'} ({f['evidence_type']}; {', '.join(f['source_ids'])}). {f['note']}" for f in store.read_jsonl(D / 'funding_events.jsonl')) + f"""

## What this list cannot tell you
See data/coverage.json "gaps". Non-YC companies, Indian investors' portfolios and bootstrapped competitors were not enumerated; competitor knowledge for ideas comes from targeted searches instead.
""")

lines = ["# Acquisition and strategic-outcome patterns\n", "Statuses verified on 2026-11-21. Direct statements are separated from inference. Adjacent deals do not make any idea here likely to be acquired.\n",
         "| ID | Target → Acquirer | Status | Announced | Closed | Consideration | Deal type |", "|---|---|---|---|---|---|---|"]
for a in acq:
    lines.append(f"| {a['acq_id']} | {a['target']} → {a['acquirer']} | {a['status']} | {a.get('announced_date') or 'unknown'} | {a.get('close_date') or 'not closed'} | {a.get('consideration') or a.get('consideration_missing_reason')} | {a.get('deal_type')} |")
lines += ["\n## Patterns (agent inference, labelled)",
          "1. Platform-partner path: Rossum (Coupa partner since 2024), Level AI (Five9 marketplace since 2022), Qualified (AppExchange partner, Salesforce Ventures) were embedded in the acquirer's ecosystem before the deal.",
          "2. Talent/IP deals with product shutdowns: Rilo (licence + six-person team; product shut down), Clockwise (team hire; Salesforce says not an acquisition; product off 2026-03-27). These are not durable-business outcomes.",
          "3. Large announced ≠ closed: Applied Compute ($4.5B all-stock, expected close PANW fiscal Q3 2027) and Level AI (~$325M cash, expected close 2026) were pending on 2026-11-21.",
          "4. Negative case: Builder.ai insolvency (2025) after overstated revenue and heavily human-delivered 'AI', disclose human-in-the-loop honestly.",
          "5. Survivorship bias: this list was found by searching for acquisitions; failed and unacquired peers are not sampled.",
          "\n## Founder-accessible lessons vs non-transferable",
          "- Transferable: integrate deeply with one platform's workflow; publish credibility assets (Overlayy's benchmark; Promptfoo's OSS); small Bengaluru teams can reach strategic buyers.",
          "- Not transferable: decade-long VC-funded enterprise sales (Tonkean founded 2015), research teams (Applied Compute), billion-interaction data (Level AI)."]
w("acquisition_patterns.md", "\n".join(lines))

pl = ["# Market problem maps (15 clusters)\n", "Agent synthesis of cited claims. Frequency/cost per problem were not measured (no primary studies found); buyer interviews are required.\n"]
for pid, name, who, budget, trig, today, crefs, why, pers in R.PROBLEMS:
    cl = [c for c in clm if c.get("ref") in crefs]
    pl.append(f"## {pid} {name}\n- Who: {who}\n- Budget owner: {budget}\n- Trigger: {trig}\n- Today: {today}\n- Why unsolved / obstacles: {why}\n- If models improve or incumbents bundle: {pers}\n- Evidence: " + "; ".join(f"{c['claim_id']} ({c['evidence_type']}, {c['confidence']}): {c['subject']}, {c['value']}" for c in cl) + "\n")
w("market_problem_maps.md", "\n".join(pl))

t = ["# Top 30 opportunities, ranked table\n", f"> {rk['disclaimer']}\n", "**No idea is marked build.** That needs a paid pilot. 'Test' ideas have no failed gates; 'watch' ideas failed at least one, usually because an existing product already does the job. The top 30 are drawn from 130 ideas (30 original, 100 agentic).\n",
     "| Rank | Band | Idea | Score | Coverage | Decision | Failed gates | Unknown gates | Price hypothesis | MVP h / recurring h/wk | Cost ₹/mo | Main competitors | Biggest risk | Persona mean (range) |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
for r in [x for x in rk["ranking"] if x.get("in_top30")]:
    i = ideas[r["idea_id"]]; d = i["dossier"]
    comps = ", ".join(c["name"] for c in d["05_competition"]["compared"][:3])
    t.append(f"| {r['rank'] or 'unranked'} | {r['band']} | {r['idea_id']} {i['name']} | {r['score'] if r['score'] is not None else 'incomplete, ' + ' to '.join(map(str, r['partial_range']))} | {r['known_weight_coverage']} | {r['decision']} | {', '.join(human(g) for g in r['gates_failed']) or 'none'} | {', '.join(human(g) for g in r['gates_unknown']) or 'none'} | {i['price_hypothesis']} | {d['07_effort_cost']['mvp_build_hours']} / {i['recurring_founder_hours_week']} | {i['operating_cost_month_inr']} | {comps} | {i['biggest_risk']} | {r['persona_mean']} ({r['persona_min']} to {r['persona_max']}) |")
t += ["\n## Sensitivity", f"Ideas in the top 10 under every scenario: {', '.join(sens['robust_top10_all_scenarios'])}."]
for s in sens["scenarios"]:
    t.append(f"- {s['scenario']}: top 10 = {', '.join(s['top10'])}")
t += ["\nDossiers: each idea's full 16-section dossier is in data/ideas/IDEA-xxx.json (field `dossier`) and in the dashboard Idea view.",
      f"\nRejected hypotheses ({len(rej)}) with reasons: data/rejected_ideas.jsonl. Total hypotheses: {len(ideas)+len(rej)}."]
w("top_30.md", "\n".join(t))

# ---------- agentic 100 ----------
ag = [r for r in rk["ranking"] if r.get("origin") == "agentic_100"]
a = ["# 100 agentic B2B ideas, scored and checked\n",
     "Each idea is an agent that completes a multi-step workflow with tools and a named human approval point. All 100 are scored on the same rubric as the original 30 and compete with them for the top 30.\n",
     "How they were checked:",
     "- **Crowding rule (all 130 ideas):** keyword match against 1,258 YC (Winter 2024 to Fall 2026, B2B) and 1,085 Antler companies. 3 to 5 look-alikes lower differentiation by 1; 6 or more lower it by 2.",
     f"- **Targeted red team:** {sum(1 for r in ag if any(h['phase'] == 'G_red_team' for h in ideas[r['idea_id']].get('score_history', [])))} agentic ideas near the top were searched for products that already do the job, and their scores were lowered with sources recorded.",
     "- **Technical tests:** job-queue triage and vendor bank-change verification were tested on synthetic data (see spikes/).",
     "- No buyer has been interviewed. Scores are judgments against the rubric, not probabilities.\n",
     f"Result: {sum(1 for r in ag if r['in_top30'])} of the top 30 places are agentic ideas; {sum(1 for r in ag if r['decision'] == 'test')} agentic ideas are worth a test, {sum(1 for r in ag if r['decision'] == 'watch')} are watch only.\n",
     "| Overall rank | Band | Idea | Score | Decision | Failed gates | Look-alikes | Red-team change | What the agent does |", "|---|---|---|---|---|---|---|---|---|"]
for r in ag:
    i = ideas[r["idea_id"]]
    rtc = "; ".join(f"{h['dimension'].replace('_', ' ')} {h['old']} to {h['new']}" for h in i.get("score_history", []) if h["phase"] == "G_red_team") or "none"
    las = ", ".join(x["name"] for x in i.get("lookalikes", [])[:3])
    a.append(f"| {r['rank'] or 'unranked'} | {r['band']} | {r['idea_id']} {i['name']} | {r['score']} | {r['decision']} | {', '.join(human(g) for g in r['gates_failed']) or 'none'} | {r['lookalikes']}{' (' + las + ')' if las else ''} | {rtc} | {i['proposition']} |")
w("agentic_100.md", "\n".join(a))

RT = {
 "IDEA-001": ("Kpow already provides poison-only filtering, scheduled offset skip, payload repair and re-produce, and clone-to-topic replay with RBAC/audit. Session 2: Conduktor Team Edition ($125/seat/month, pricing page opened) lists 'DLQ reprocessing and message replay'; Kpow Enterprise (from $4,500/cluster) has staged approvals and full audit. Kpow CE is free for ≤3 clusters. Confluent is now IBM (closed 2026-03-17).", "Only per-record exactly-once replay tracking remains, and two funded vendors are adjacent. Supporting precedent: Factor House bootstrapped Kpow 2019 to 2025 with ~5 people to Fortune 500 customers, but as full-time founders. Hands-on Kpow CE test not run (licence registration not authorised)."),
 "IDEA-002": ("Langfuse shipped a GitHub Action CI regression gate on datasets (changelog 2026-05-25); OpenAI is acquiring Promptfoo; LangSmith/Braintrust offer the same.", "Fails workflow_advantage. Keep only as the follow-on product of IDEA-030."),
 "IDEA-003": ("SPIKE RUN (session 2, spikes/results_indian_pii.json): on a synthetic 2,000-line set, Presidio with its In* recognizers and score≥0.5 matched the author's validators exactly on Aadhaar, PAN and GSTIN (recall 1.0; precision 0.876/0.728/1.0). Kill criterion 'Presidio within 2%' is MET for those three identifiers. Presidio lacks UPI and loses phone recall at ≥0.5; validators ran ~250× faster (~140k vs ~550 lines/s). Both systems share the same false positives on context-free 10 to 12-digit numbers. Datadog SDS lists $0.30 to 0.45 per scanned GB.", "Detection accuracy is not a moat. Remaining edge: throughput for inline pipelines, UPI/phone handling, field-name context to cut false positives, and the DPDP audit report. Continue only as a packaging/report product validated by willingness to pay; caveat: corpus and validators were written by the same author."),
 "IDEA-006": ("Test run (spikes/results_migrations.json): on 50 real cal.com migrations, Squawk flagged all 16 of my findings outside one outdated rule, and 28 more. My extra rule (constant DEFAULT on ADD COLUMN) is safe on Postgres 11 and later, so those were my false positives. Squawk flagged 46 of 50 files, mostly timeout rules, so noise is its weakness. pganalyze ($149 to 399/month) owns paid Postgres insight.", "Kill criterion met for pattern detection. The only gap left is ranking Squawk's warnings by real table size, which needs read access to production stats and has no payment evidence. Moved to watchlist."),
 "IDEA-030": ("Self-serve tools let teams do the same work; agencies offer custom work; service revenue does not scale part-time. Builder.ai shows the danger of marketing human labour as AI. Session 2: Langfuse is now part of ClickHouse; Salesforce completed Fin (Intercom) acquisition; Forrester notes automated QA among capabilities being consolidated into CRM/CCaaS.", "Disclose human labelling. Valuable as a paid discovery engine; sizing on Fin's 12,000-company base alone suggests $90k to 360k/yr service ceiling (assumption-driven)."),
 "IDEA-005": ("Zendesk QA scores 100% of interactions and monitors AI agents; Rippit has $185/mo plan; Five9 buying Level AI pending; Salesforce closed Fin; Forrester lists automated QA among consolidated functions.", "Differentiation lowered to 2. Only viable on helpdesks lacking native AI-agent QA (feature_unknown for Freshdesk/Intercom)."),
 "IDEA-017": ("Conveyor has a free tier and $9,600/yr plan; Vanta/Drata bundle questionnaires; several AI-native entrants.", "Failed workflow_advantage → watchlist."),
 "IDEA-005": ("Zendesk QA scores 100% of interactions and monitors AI agents; Rippit has $185/mo plan; Level AI being acquired by Five9 indicates consolidation.", "Only viable on helpdesks lacking native AI-agent QA (verify Freshdesk/Intercom native features, feature_unknown)."),
 "IDEA-004": ("LLM gateways (Portkey, LiteLLM, Bifrost) and Bedrock Guardrails offer masking; public guides show reversible tokenization for Indian IDs.", "Likely bundled; regulated buyers have slow procurement."),
 "IDEA-008": ("LangChain survey: cost concern declined; Helicone/Langfuse already attribute cost.", "Failed workflow_advantage → watchlist."),
 "IDEA-022": ("Confluent Schema Registry compatibility modes and Buf breaking checks catch most breaking changes deterministically.", "Low pain evidence (single benchmark PR)."),
}
RT["IDEA-003"] = (RT["IDEA-003"][0] + " Test 2: field-name context raised precision to 0.97 to 1.0 when the field names were known, but on renamed field names it fell back to 0.70 to 0.89.",
                  "Detection is not a moat. The product would have to learn each customer's field names through a review step (customer marks fields as non-personal), plus speed, UPI handling and the DPDP report. Continue only if a paid pilot confirms people pay for that.")
RT["IDEA-005"] = (RT["IDEA-005"][0] + " Freshdesk now ships a Test tab for Freddy AI Agent (100 queries per run, ratings, PDF export), which covers pre-launch checks but not scoring of live conversations.",
                  "Differentiation lowered to 2. The remaining gap is scoring live AI conversations on helpdesks that lack it; Zendesk already does this.")
top10 = [r for r in rk["ranking"] if r["rank"]][:10]
rt = ["# Top 10 red team\n", "Method: searched specifically for features/products that neutralise each idea, and re-scored with history preserved (`score_history` in idea files; `score_changed` events). Competitor evidence is mostly snippet-level; pages opened are marked in the evidence explorer.\n"]
for r in top10:
    i = ideas[r["idea_id"]]; comps = i["dossier"]["05_competition"]["compared"]
    if r["idea_id"] in RT:
        d, v = RT[r["idea_id"]]
    else:
        hist = [h for h in i.get("score_history", []) if h["phase"] == "G_red_team"]
        cl_by = {c["claim_id"]: c for c in clm}
        ev_txt = [str(cl_by[c]["value"]) for c in i.get("claim_ids", []) if c in cl_by and cl_by[c].get("predicate") in ("competition", "difficulty", "competition_search")]
        d = "; ".join(ev_txt) or "No targeted disconfirming search was run for this idea."
        v = " ".join(h["rationale"] for h in hist) or "Not red-teamed beyond the crowding rule."
    rt.append(f"## {r['idea_id']} {i['name']}, score {r['score']} ({r['band']}), decision {r['decision']}\n- Competitors/substitutes compared ({len(comps)}): " + "; ".join(f"{c['name']}, {c['note']}" for c in comps) +
              f"\n- Strongest disconfirming evidence: {d}\n- Red-team verdict: {v}\n- Score changes: {json.dumps(i.get('score_history', []), ensure_ascii=False) if i.get('score_history') else 'none'}\n- Cheapest falsification: {i['dossier']['14_failure_modes']['falsification_experiment_2_4_weeks']}\n" +
              ("- NOTE: fewer than five competitors compared; more search needed.\n" if len(comps) < 5 else ""))
w("top_10_red_team.md", "\n".join(rt))

w("limitations.md", "# Limitations and unfinished research\n\n" + "\n".join(f"- {g}" for g in cov["gaps"]) + """
- Dimension scores are one agent's judgments against rubric anchors; persona scores are derived mechanically from them, so persona agreement adds no independent confidence.
- Top-10 'five competitors inspected' is met only as 'named with a source' for most ideas. Competitor pages opened in full: Kpow (article + pricing), Conduktor, Langfuse, pganalyze, Datadog pricing, Vyapar TaxOne; no competitor product was used hands-on.
- All five technical tests used synthetic data designed by the same author as the code under test (Squawk used real cal.com migrations). Real-world performance is untested.
- The 100 agentic ideas were scored by the author against the rubric. About 30 near the top were red-teamed with targeted searches (mostly search snippets); the rest rely on the crowding rule only.
- The crowding rule matches keywords against two directories (YC Winter 2024 to Fall 2026 B2B, Antler). It misses older companies, incumbents and most Indian startups, and can include loose matches.
- No LLM step in any agent was tested, because no model API key was authorised.
- Original-study tracing for top-10 claims: LangChain survey methodology read (vendor-run, self-selected, Nov to Dec 2025); Transport Intelligence report (paywalled) not accessed; DPDP Rules text not opened directly (government answer and law-firm snippets only).
- The yc-oss dataset is a community mirror; YC's own directory requires JavaScript and was not scraped.
- FX: INR↔USD conversions are planning assumptions (₹85/US$), not sourced dated rates.
- The dashboard is local only and has no background research worker; it shows committed data.
""")
store.log_event("reports", "reports regenerated", files=["landscape.md", "acquisition_patterns.md", "market_problem_maps.md", "top_30.md", "top_10_red_team.md", "limitations.md"])
print(json.dumps(cov["targets_vs_actual"], indent=1, ensure_ascii=False))
