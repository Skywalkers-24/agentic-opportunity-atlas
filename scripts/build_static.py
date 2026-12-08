"""Builds the static site into ./site for GitHub Pages.

The dashboard is a read-only FastAPI app. This script asks that same app for every answer it can give and writes
each one as JSON under site/api/, so the browser needs no server. The company list (filters, sort, paging) is
done in the browser from site/api/companies_index.json. The markdown reports are rendered to site/reports/.
Run: make static   (or: python scripts/build_static.py inside the Docker image)
"""
import csv, io, json, re, shutil, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import markdown  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from dashboard import app as dash  # noqa: E402

SITE = ROOT / "site"
client = TestClient(dash.app)
count = 0


def put(rel: str, data) -> None:
    global count
    p = SITE / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(data if isinstance(data, str) else json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    count += 1


def get(url: str, **params):
    r = client.get(url, params=params)
    if r.status_code != 200:
        raise SystemExit(f"{url} {params} -> {r.status_code} {r.text[:200]}")
    return r


def copy_endpoint(path: str) -> None:
    put(f"api/{path.removeprefix('/api/')}.json", get(path).json())


if SITE.exists():
    shutil.rmtree(SITE)
SITE.mkdir()

# ---- the app itself, switched to static mode ----
page = (ROOT / "dashboard/static/index.html").read_text(encoding="utf-8")
page = page.replace('<html lang="en">', '<html lang="en" data-static="1">', 1).replace('src="/static/app.js"', 'src="static/app.js"')
assert 'data-static="1"' in page and 'src="static/app.js"' in page
put("index.html", page)
put("static/app.js", (ROOT / "dashboard/static/app.js").read_text(encoding="utf-8"))
put(".nojekyll", "")

# ---- one file per list endpoint ----
for path in ("/api/overview", "/api/stats", "/api/market-stats", "/api/v3/ideas", "/api/v3/summary", "/api/v3/library", "/api/yc-trends",
             "/api/ai-evidence", "/api/ideas", "/api/market-ideas", "/api/analogs", "/api/companies/facets", "/api/sources", "/api/claims",
             "/api/acquisitions"):
    copy_endpoint(path)

# ---- one file per detail endpoint ----
ix = dash.IX()
for base, rows, key in (("/api/ideas", ix["ideas"], "idea_id"), ("/api/market-ideas", ix["mideas"], "idea_id"),
                        ("/api/v3/ideas", ix["v3"], "idea_id"), ("/api/companies", ix["companies"], "company_id")):
    for row in rows:
        copy_endpoint(f"{base}/{row[key]}")

# ---- the company list: light records, a search string, and the server's sort order for each column ----
cs = ix["companies"]
rows = []
for c in cs:
    r = dash.light(c, dash.LIGHT_CO)
    r["_s"] = ((c.get("name") or "") + " " + (c.get("one_liner") or "") + " " + " ".join(c.get("tags") or [])).lower()
    rows.append(r)
pos = {}
for name, fn in dash.SORT_KEYS.items():
    for d in ("asc", "desc"):
        order = sorted(range(len(cs)), key=lambda i: fn(cs[i]), reverse=d == "desc")
        rank = [0] * len(cs)
        for k, i in enumerate(order):
            rank[i] = k
        pos[f"{name}_{d}"] = rank
put("api/companies_index.json", {"rows": rows, "pos": pos})

# ---- CSV and JSON downloads ----
for kind in ("ideas", "companies", "claims", "sources", "evaluations", "acquisitions"):
    put(f"api/export/{kind}.csv", get("/api/export", kind=kind, fmt="csv").text)
    put(f"api/export/{kind}.json", get("/api/export", kind=kind, fmt="json").json())

# ---- reports ----
REPORTS = [
    ("top_3_execution_plans", "The three options to test, with test results, workflow specs, outreach drafts (not sent) and payment tests"),
    ("v3_top_ideas", "The top ideas after the 20-judge panel, with robustness checks"),
    ("top_30", "The top 30 of 130 ideas, with bands, gates and sensitivity"),
    ("market_100", "100 market-first ideas, each scored against a funded look-alike company"),
    ("agentic_100", "All 100 agentic ideas, look-alike companies and red-team changes"),
    ("top_10_red_team", "Evidence against the top 10, and the score changes it caused"),
    ("acquisition_patterns", "Who buys what, and what past acquisitions say"),
    ("landscape", "The startup landscape: what was enumerated, from which sources"),
    ("market_problem_maps", "Problem maps for the markets studied"),
    ("limitations", "What this research cannot tell you"),
    ("qa_results", "Validation and QA results"),
]
CSS = """body{font:16px/1.6 system-ui,-apple-system,Segoe UI,sans-serif;margin:0;color:#1f2430;background:#f6f7fb}
header{background:#fff;border-bottom:1px solid #e3e6ee;padding:12px 24px;display:flex;gap:20px;align-items:center}
header a{color:#4f46e5;text-decoration:none;font-weight:600}main{max-width:920px;margin:0 auto;padding:28px 24px 80px}
h1,h2,h3{line-height:1.25}table{border-collapse:collapse;display:block;overflow-x:auto;margin:16px 0}
th,td{border:1px solid #dfe3ec;padding:6px 10px;text-align:left;vertical-align:top;font-size:.92rem}th{background:#eef0f7}
code{background:#eceef6;padding:1px 5px;border-radius:4px;font-size:.9em}pre{background:#eceef6;padding:12px;overflow-x:auto;border-radius:8px}
li{margin:3px 0}a{color:#4f46e5}.card{background:#fff;border:1px solid #e3e6ee;border-radius:12px;padding:14px 18px;margin:12px 0}
.card p{margin:4px 0;color:#566}"""
NAVBAR = '<header><a href="../index.html">&larr; Dashboard</a><a href="index.html">Reports</a></header>'


def page_html(title: str, body: str) -> str:
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{title} | Agentic Opportunity Atlas</title><style>{CSS}</style></head><body>{NAVBAR}<main>{body}</main></body></html>")


def render(md_text: str) -> str:
    html = markdown.markdown(md_text, extensions=["tables", "fenced_code", "toc", "sane_lists"])
    return re.sub(r'href="([A-Za-z0-9_]+)\.md(#[^"]*)?"', lambda m: f'href="{m.group(1)}.html{m.group(2) or ""}"', html)


def title_of(md_text: str, fallback: str) -> str:
    m = re.search(r"^#\s+(.+)$", md_text, re.M)
    return m.group(1).strip() if m else fallback


cards = []
for name, blurb in REPORTS + [("brief", "The brief this research was run against: the rules, the founder assumptions and the required outputs")]:
    src = ROOT / ("docs/brief.md" if name == "brief" else f"reports/{name}.md")
    if not src.exists():
        print(f"skipped missing report {src}")
        continue
    text = src.read_text(encoding="utf-8")
    t = title_of(text, name.replace("_", " ").capitalize())
    put(f"reports/{name}.html", page_html(t, render(text)))
    cards.append(f'<div class="card"><a href="{name}.html"><b>{t}</b></a><p>{blurb}</p></div>')
put("reports/index.html", page_html("Reports", "<h1>Reports</h1><p>Written by the research system from the data in this repository. "
                                              "Persona and judge ratings are one model applying many viewpoints, not independent experts.</p>" + "".join(cards)))

size = sum(f.stat().st_size for f in SITE.rglob("*") if f.is_file())
print(f"site/: {count} files, {size / 1e6:.1f} MB, {len(cs)} companies, {len(ix['ideas'])} + {len(ix['mideas'])} + {len(ix['v3'])} ideas")
