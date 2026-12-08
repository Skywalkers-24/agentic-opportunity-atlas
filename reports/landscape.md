# Companies found (research as of 2026-11-21)

## Enumerated universe
- Source: yc-oss unofficial mirror of YC's public directory (SRC-0018), fetched 2026-11-21. Only publicly launched companies with YC pages.
- Dataset total: 6406 companies. In-window batches (Winter 2024, Fall 2026; three-year YC window): 2064 companies.
- B2B by YC's own label: 1258 (deduplicated records: 1258); non-B2B-labelled excluded and only counted: 806.
- B2B records matching AI keywords: 1167.
- Status among in-window B2B: {"Active": 1183, "Acquired": 28, "Inactive": 47}.
- Per batch (B2B): {"Winter 2024": 155, "Spring 2024": 0, "Summer 2024": 161, "Fall 2024": 55, "Winter 2025": 103, "Spring 2025": 98, "Summer 2025": 113, "Fall 2025": 90, "Winter 2026": 126, "Spring 2026": 117, "Summer 2026": 118, "Fall 2026": 122}. "Spring 2024" shows 0 (batch name not present in dataset).

## Cohort flags
accelerator_in_window = true for all records. founded_in_window, funded_in_window are null (not in dataset). acquired_in_window derived from YC status "Acquired" only.

## Inferred workflow clusters (keyword rules on company text; agent inference)
{
 "unclassified": 268,
 "infra_devops": 234,
 "dev_tools": 207,
 "revops_sales": 69,
 "security_ops": 64,
 "finance_ops": 64,
 "data_ops": 61,
 "marketing": 47,
 "legal_ops": 41,
 "logistics_supply": 39,
 "grc_compliance": 28,
 "industrial_field": 27,
 "hr_recruiting": 21,
 "customer_support": 17,
 "healthcare_admin": 13,
 "voice_agents": 13,
 "ai_reliability": 13,
 "insurance_ops": 11,
 "procurement_intake": 11,
 "qa_testing": 9,
 "documents_privacy": 1
}

Note: infra_devops and dev_tools are inflated because YC subindustry 'Infrastructure' and generic words like 'developer' match.

## Enrichment
300 companies enriched at profile level (cluster, inferred buyer, workflow from company text), balanced across clusters, including {'Acquired': 20, 'Inactive': 30, 'Active': 250}. Funding/revenue/valuation NOT verified for any of them.

## Non-YC universe: Antler portfolio directory
{
 "source_id": "SRC-0079",
 "pages_fetched": 21,
 "pagination_failures": [],
 "records": 1085,
 "claimed_portfolio_size": "1,800+ (site text)",
 "b2b_inferred": 526,
 "ai_related_by_keyword": 388,
 "name_overlap_with_yc": 8,
 "with_year": 1081,
 "accelerator_in_window_2022plus": 932,
 "india_located": 84,
 "b2b_ai_india": 19,
 "sector_counts": {
  "Enterprise Software & SaaS": 383,
  "ConsumerTech": 177,
  "Fintech": 134,
  "HealthTech & Biotech": 116,
  "Energy & ClimateTech": 68,
  "Real Estate & PropTech": 59,
  "Industrials": 57,
  "DeepTech": 42,
  "Mobility": 33,
  "Defence & Dual-Use": 14
 },
 "year_counts": {
  "2018": 5,
  "2019": 27,
  "2020": 55,
  "2021": 62,
  "2022": 143,
  "2023": 202,
  "2024": 285,
  "2025": 222,
  "2026": 80
 },
 "note": "Name-only dedupe against YC. 'Year' is Antler's card year tag (cohort/investment year; meaning not documented), used as accelerator_in_window proxy (>=2022). Site claims 1,800+ but only the paginated set above is exposed in HTML; remainder unknown. B2B is inferred (sector tag or keywords)."
}

Records are in data/discovery_other.jsonl (provisional; not enriched). B2B is inferred from Antler's sector tag or keywords.

## Funding events (sourced, competitors/acquisition cases)
- Promptfoo: cumulative (all rounds) date unknown, 23,000,000 USD (third_party_reported; SRC-0080). Cumulative raised per PitchBook via TechCrunch; post-money valuation $86M after Jul 2025 round (valuation event, not funding).
- Rilo: seed (reported) date unknown, 1,000,000 USD (third_party_reported; SRC-0004). Reported $10M valuation.
- Agency: Seed 2024-10-16, 12,000,000 USD (third_party_reported; SRC-0010). Database listing.
- Agency: Series A 2025-11-12, 20,000,000 USD (third_party_reported; SRC-0010). Database listing.
- ClickHouse: Series D 2026-01-16, 400,000,000 USD (company_reported; SRC-0093). Valuation $15B per SiliconANGLE (separate valuation event).
- Factor House: Seed 2025-02, 5,000,000 (currency not stated) (third_party_reported; SRC-0095). Currency not stated (Australian publication; likely AUD, not assumed). First external capital after bootstrapping since 2019.
- Didero: Series A 2026-02-12, 30,000,000 USD (company_reported; SRC-0138). Procurement AI agents.
- Rocketlane: Series C 2026-03, 60,000,000 USD (company_reported; SRC-0132). Company's own blog snippet; not opened.

## What this list cannot tell you
See data/coverage.json "gaps". Non-YC companies, Indian investors' portfolios and bootstrapped competitors were not enumerated; competitor knowledge for ideas comes from targeted searches instead.
