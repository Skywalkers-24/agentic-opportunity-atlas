# Agentic Opportunity Atlas

**Which B2B AI and agentic startup should a part-time solo developer build first? An evidence-backed, skeptical ranking of 130 ideas.**

**Live dashboard: https://skywalkers-24.github.io/agentic-opportunity-atlas/** · [Reports](https://skywalkers-24.github.io/agentic-opportunity-atlas/reports/index.html) · [The brief](docs/brief.md)

Research as of **2026-11-21**. The question: find narrow, useful B2B entry products with a credible path to a large company, for one engineer with 10 to 15 hours a week and a small budget, and rank them without flattering the founder.

## What is in it

| | |
|---|---|
| **130 ideas** | 30 original, 100 agentic, plus 100 market-first rewrites and a 131-idea v3 set rated by a 20-judge panel. Each has a score breakdown, gates, red-team changes and sources. |
| **3,521 companies** | YC cohorts 2020 to 2026, Antler and a profiled set of 300, with funding, acquisition and look-alike links. |
| **Evidence chain** | source → claim → problem or company → idea → evaluation → ranking, checked by `scripts/validate.py`. 42 sources read in full; snippet-only sources never support a high-confidence claim. |
| **Skeptic built in** | Red-team reports, a crowding rule for look-alike companies, sensitivity tests (half and double the market share, every judgment one notch worse) and a plain list of limitations. |
| **Technical spikes** | Small tests of the riskiest claims: Indian PII detection, Postgres migration linting, queue failure triage, vendor-change monitoring. |

Two results that pull in different directions, on purpose:

- **v2 market-first scoring:** 0 of 100 ideas reach a market score of 90 (the highest is 70), and only 7 of 41 market categories could reach 90 even with perfect other parts.
- **v3 20-judge panel:** 41 of 131 ideas average 90 or higher (range 83.5 to 93.5), but **none stays at 90 if every judgment call is one notch worse**, and no idea has a buyer interview or a payment test. The panel is one model applying 20 viewpoints by rule, so read it as one opinion, not a forecast.

## Read these first

- [`reports/top_3_execution_plans.md`](reports/top_3_execution_plans.md): the three options to test, with test results, workflow specs, outreach drafts (not sent) and payment tests
- [`reports/v3_top_ideas.md`](reports/v3_top_ideas.md) and [`reports/top_30.md`](reports/top_30.md): the top ideas, with bands, gates and sensitivity
- [`reports/top_10_red_team.md`](reports/top_10_red_team.md): the evidence against the top 10
- [`reports/limitations.md`](reports/limitations.md) and [`reports/qa_results.md`](reports/qa_results.md): what this cannot tell you
- Also: `agentic_100.md`, `market_100.md`, `acquisition_patterns.md`, `landscape.md`, `market_problem_maps.md`

## Evidence labels

- Source access: read in full, search snippet only (never used for a high-confidence claim), blocked, or failed.
- Claim types: observed, company reported, third party, estimate, hypothesis, disputed, unknown.
- Judge and persona ratings are one model applying many viewpoints by rule. They are correlated synthetic judgments, not independent experts.
- Unknown values stay empty with a reason. Ideas with missing scores are unranked and show a partial range.
- No idea is marked "build" until a paid pilot exists.
- A planning aid, not investment advice. Nothing here was sent to anyone: outreach drafts are drafts.

## Run it

Everything runs in Docker. No Python is needed on your machine.

```sh
make image    # build the image
make dev      # live dashboard (FastAPI, read-only) at http://127.0.0.1:8765
make test     # 21 tests
make static   # build the static site into ./site (what GitHub Pages serves)
make preview  # build it and serve it at http://127.0.0.1:8080
make shell    # a shell in the image, to run the scripts below
```

The Pages site is the same dashboard without a server. `scripts/build_static.py` asks the FastAPI app for every answer, writes each one to `site/api/*.json`, and renders the reports to HTML. The company table is filtered, sorted and paged in the browser. A GitHub Actions workflow runs the tests, builds the site and deploys it on every push to `main`.

Rebuild the data and reports (idempotent; history is appended, baseline files superseded). Inside `make shell`, with the dashboard running for the live steps:

```sh
python scripts/rebuild_all.py --live   # text cleanup, build, reports, validation, QA
python -m pytest -q tests
```

Individual steps: `enumerate_yc.py`, `enumerate_portfolio.py antler`, `classify.py`, `build_all.py`, `generate_reports.py`, `plain.py`, `validate.py`, `qa.py`.

Technical spikes (synthetic or public data only; each needs its own setup, see the scripts):

- `spikes/indian_pii_bench.py`: Indian identifiers vs Presidio, with field-name context
- `spikes/migration_bench.py`: Squawk on 50 real cal.com migrations (needs `spikes/setup_squawk.sh` first)
- `spikes/queue_triage_spike.py`: RQ failure grouping and crash-safe re-enqueue (fakeredis)
- `spikes/vendor_change_spike.py`: look-alike domains, Indian name matching, public RDAP

## Where the ideas come from

- `scripts/research_data.py`: the original 30 ideas, sources, claims, problem maps, red-team adjustments, market sizing
- `scripts/agentic.py`: the 100 agentic ideas and the look-alike (crowding) rule
- `scripts/build_all.py`: merges all 130, applies red team and crowding, picks the top 30, writes persona ratings for those 30 only
- `scripts/market_build.py`: the 100 market-first ideas (v2). Inputs: `market_data.py` (41 market categories, 37 analog companies, 10 AI-adoption statements), `market_ideas_data.py`, `yc_signal.py`. Market score (0 to 100), rule fixed before scoring: size 25, growth 15, analog proof 20, YC demand 15, AI shift 15, white space 10. An idea qualifies at 90 or higher. Every idea uses the same 5% serviceable share. Founder fit is separate.
- `scripts/v3_build.py` and `config/judges_v3.json`: the 20-judge panel; the rubric was written before any idea was scored and not tuned after

## Layout

- `data/`: JSON and JSONL written by the research scripts (companies, ideas, sources, claims, evaluations, rankings history)
- `reports/`: the generated markdown reports
- `dashboard/`: the read-only FastAPI app and its single-page UI
- `scripts/`, `tests/`, `schemas/`, `config/`, `evidence/reading_notes/`, `checkpoints/`, `notes/`, `spikes/`
- `docs/brief.md`: the brief the research was run against

The founder assumptions in the brief (a software engineer in Bengaluru, 10 to 15 hours a week, ₹10,000 a month) are recorded assumptions, not facts to rely on. Change them in the brief and rerun to get a ranking for your own situation.
