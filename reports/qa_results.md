# QA results (Phase H)

Run at 2026-11-22T10:28:10Z

| Check | Result | Detail |
|---|---|---|
| JSON schema + reference resolution | PASS | 0 errors |
| 600 initial persona evaluations | PASS | 600 initial, 111 revised |
| each idea × persona exactly once (initial) | PASS |  |
| all evaluations labelled synthetic/correlated | PASS |  |
| weighted-score formula recomputes | PASS |  |
| null dimensions never produce an official score | PASS |  |
| unranked ideas have no rank | PASS |  |
| discovery: unique company_id | PASS |  |
| discovery: unique domain | PASS | max dup 1 |
| financials: no invented funding/valuation | PASS |  |
| team size labelled as self-reported | PASS |  |
| Applied Compute recorded as pending (not closed) | PASS |  |
| resume/idempotency: no duplicate source URLs after repeated pipeline runs | PASS |  |
| resume/idempotency: no duplicate claim refs | PASS |  |
| no snippet-only source used for a 'high' confidence claim | PASS |  |
| funding events: sources resolve; amounts numeric; missing currency explained | PASS | 8 events |
| non-YC discovery: unique company_id; sources resolve | PASS | 1085 records |
| 100 agentic ideas present and scored | PASS |  |
| top 30 has exactly 30 ideas, all with 20 initial persona ratings | PASS |  |
| no idea marked build without a paid pilot | PASS |  |
| market-first: exactly 100 ideas with ids MI-001 to MI-100 | PASS |  |
| market-first: the earlier 30 ideas are each rewritten exactly once | PASS |  |
| market-first: every idea has a title, wedge text and a human approval step | PASS |  |
| market-first: claim and source references resolve | PASS |  |
| market-first: each market has estimates with a source; each analog has funding text and a source | PASS |  |
| market-first v2: score parts sum to the total and stay within their caps | PASS |  |
| market-first v2: an idea qualifies only at a total of 90 or higher | PASS |  |
| market-first v2: every idea uses the same serviceable share | PASS |  |
| YC 2020 to 2023 extension: unique ids, batches within 2020 to 2023, none duplicate the 2024 to 2026 file | PASS | 1178 records |
| YC trends cover 2020 to 2026 with counts that add up | PASS |  |
| AI-evidence claims resolve to sources | PASS |  |
| v3: every idea and the summary carry the current rubric hash (rubric unchanged since scoring) | PASS | 131 ideas |
| v3: every idea has 20 judges with scores in 0 to 100 or an abstention | PASS |  |
| v3: panel mean recomputes and qualifies only at 90 or higher | PASS |  |
| v3: summary count of 90+ matches the idea files | PASS | 41 of 131 |
| v3: 20 synthetic evaluations per idea | PASS |  |
| v3: claim and source references resolve | PASS |  |
| v3: no idea claimed validated; founder fit shown separately | PASS |  |
| v3: no em dashes or double hyphens in project-authored idea text | PASS |  |
| market-first: ideas without a verified analog get 0 analog points | PASS |  |
| market-first: no idea is claimed validated | PASS |  |
| market-first: no em dashes or double hyphens in project-authored idea text | PASS |  |
| Level AI still pending; Promptfoo not marked closed | PASS |  |
| checkpoint has phase, counts, next_action | PASS |  |
| dashboard filter (sector=Security) | PASS | 93 rows |
| filtered CSV export | PASS |  |
| platform is read-only (no write endpoints) | PASS |  |
| server-side company paging | PASS |  |
| company detail page data | PASS |  |
| chart data present | PASS |  |
| idea detail resolves look-alikes to company pages | PASS |  |
| market-first: list API returns 100 ideas ranked by market score | PASS |  |
| market-first: detail API returns analogs, market range and evidence | PASS |  |
| YC trends and AI evidence APIs respond | PASS |  |
| market-first: stats API matches the data | PASS |  |
| v3: list API returns every candidate in rank order; detail has 20 judges | PASS |  |
| v3: bad id rejected; library and summary respond | PASS |  |
| market-first: bad id rejected | PASS |  |

## Spot-check sample (10 random claims, seed 7), source access levels
- CLM-0332 eDiscovery [medium] -> SRC-0399:snippet_only, SRC-0400:snippet_only, SRC-0401:snippet_only, SRC-0402:snippet_only
- CLM-0155 Insurance claim document chaser for brokers [medium] -> SRC-0018:opened, SRC-0079:opened
- CLM-0405 Eudia [medium] -> SRC-0649:snippet_only, SRC-0650:snippet_only, SRC-0651:snippet_only
- CLM-0050 Kpow [medium] -> SRC-0071:opened, SRC-0072:snippet_only
- CLM-0075 AI-agent conversation QA for SMB support teams [medium] -> SRC-0018:opened, SRC-0079:opened
- CLM-0097 CA-firm client document collection agent [medium] -> SRC-0018:opened, SRC-0079:opened
- CLM-0375 Tractable [low] -> SRC-0557:snippet_only, SRC-0558:snippet_only, SRC-0559:snippet_only
- CLM-0060 Kafka UI/ops tools [high] -> SRC-0088:opened, SRC-0089:opened
- CLM-0520 Large Language Models Are Poor Medical Coders: Benchmarking of Medical Code Querying [medium] -> SRC-0820:snippet_only
- CLM-0220 Recurring partner file feeds [medium] -> SRC-0143:snippet_only, SRC-0144:snippet_only, SRC-0145:snippet_only

Spot-check reading: claims resting only on snippet_only sources are capped at medium confidence; decisive top-10 claims (Kpow features, Langfuse CI gate, Presidio Indian recognizers, DPDP dates, Applied Compute status) were re-checked during red team.