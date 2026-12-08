# Session 6 plan: venture-scale ideas, 20-judge panel (v3)

User request: 100+ AI ideas, each rated 90+ by a panel of 20 judge personas, backed by the full company database,
market research, research papers, Gartner and other analyst predictions. "No excuses."

## Integrity rules for this session
- The v3 rubric (config/judges_v3.json) is written BEFORE research outputs and BEFORE any idea is scored. Not tuned after.
- Judges are synthetic (one model applying 20 rule sets to sourced evidence). Labelled as such.
- A panel includes skeptical judges (competition, incumbents, regulation, red team). Not removed.
- Report the honest count at 90+. If below 100, generate more distinct candidates against the same fixed rubric; never change the rubric.
- Robustness checks reported: low-end market estimates; every categorical judgment one notch worse; every judge at 80+.
- Founder fit (part-time solo founder) stays a separate, visible score. It is not one of the 20 judges.
- v2 results stay on the dashboard for comparison.

## Steps
1. Write config/judges_v3.json (rubric, fixed). [this step]
2. Scripts: enumerate_yc_full.py (all non-consumer YC 2020 to 2026), bls_labor.py (BLS OEWS wage bills via public API v1).
3. Parallel research sub-agents writing JSON to data/research_v3/:
   A1 markets (health, life sciences, finance, insurance, legal, HR, government, real estate)
   A2 markets (industry, supply chain, energy, IT, security, CX, sales, services)
   B1 Gartner/Forrester/IDC predictions by function
   B2 macro forecasts, services-as-software, India, counter-evidence
   C  research papers and rigorous studies by task type
   D1 funded analogs (health, insurance, fintech, finance ops, legal, HR)
   D2 funded analogs (security, dev/AI infra, GTM/CX, supply chain, energy, construction, government, India)
4. scripts/v3_ideas_data.py: ~150 candidate ideas with titles, revolution thesis, evidence keys, categorical fields.
5. scripts/v3_build.py: score with the fixed panel, write data/v3_ideas/*.json, data/v3_evaluations.jsonl, reports/v3_top_ideas.md.
6. Dashboard: Top ideas (v3) list + detail with 20 judges, Research library page. QA checks and tests.

## Status log
- (step 1) rubric written: config/judges_v3.json.
- (step 2) YC full pass done: 4,202 business-facing YC companies 2020 to 2026 (Consumer-only excluded), 1,766 new records in
  data/discovery_yc_more_2020_2026.jsonl, trends in data/yc_industry_trends.json. Fastest growing per batch: Industrials ->
  Manufacturing and Robotics 4.25x, Government 1.91x, Legal 1.59x, Energy 1.24x.
- (step 2) BLS API v1: robots.txt at api.bls.gov disallows scripts. Respected; no fetch. Labor data comes from BLS pages via
  search (sub-agent E), recorded as employment x median pay.
- (step 3) research sub-agents dispatched: A1, A2, B1, B2, C, D1, D2, E -> data/research_v3/*.json
  Round 1 result: A1 18 markets, A2 25 markets, B2 25 forecasts, C 30 studies, D1 47 analogs (HR missing), D2 20 analogs (stopped at scale_ai).
  Stalled with nothing saved: B1 (Gartner predictions), E (BLS labor). Round 2: smaller jobs B1, D3 (rest of D2 + HR), D4, E1, E2.
  Round 2 also stalled with nothing saved. Sub-agents are not reliable today; doing remaining research directly.
- Labor data: bls.gov returns 403 to fetches; O*NET timed out; snippets give wages but rarely job counts.
  Decision (written into config before scoring): J02 abstains where employment could not be sourced. Sourced so far:
  claims adjusters 365,300 jobs x 76,790 median (May 2024, via sonant.ai citing BLS); customer service reps 2.9M (BLS release, May 2023) x 45,760 median (May 2024).
- Gartner predictions done directly: 40 items in predictions_b1.json, _b1b.json, _b1c.json (support and warning; all major functions).
- Analogs added directly: Mercor 20B, Clay 7.1B, Parloa 3B (analogs_d3.json); EliseAI 4B, Emerald AI 1.05B, Neara 1B+, GridCARE, ThinkLabs (analogs_d4.json).
- Research phase closed. Total: 43 new markets + 41 earlier, 40 Gartner items + 25 macro forecasts + 10 earlier, 30 studies, ~75 new analogs + 37 earlier.
- Ideas written: v3_ideas_a/b/c (103), scored; then v3_ideas_d (28 more), scored with the same rubric (hash 5c87efc8...).
- RESULT: 41 of 131 candidates reach panel 90+. 28 stay 90+ at low-end market estimates; 0 stay 90+ if every judgment call is one notch worse;
  1 has every judge at 80+. Panel range 83.5 to 93.5, median 89.2. J02 (labor) abstained for 118 ideas (BLS blocked).
- Binding judges (averages): J07 momentum 70, J06 YC demand 77, J09 exits 77, J08 analog 83, J03 growth 84, J14 incumbents 85.
- Dashboard: Top ideas (v3) list + detail with 20 judges, Research library. QA 58/58, pytest 21/21.
- Not done, by choice: changing the rubric or keywords to reach 100. Adding ~200 more near-duplicate candidates would be needed at a 30% pass rate.
