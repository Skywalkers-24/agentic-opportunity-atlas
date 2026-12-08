"""UI check: JS syntax (node), served files, removed sections, and every API the views call."""
import shutil, subprocess, httpx
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
js = (ROOT / "dashboard/static/app.js").read_text()
html = (ROOT / "dashboard/static/index.html").read_text()
node = shutil.which("node")
if node:
    r = subprocess.run([node, "--check", str(ROOT / "dashboard/static/app.js")], capture_output=True, text=True)
    print("js syntax", "OK" if r.returncode == 0 else r.stderr[:800])
for bad in ["—", " -- ", "Nothing runs in the background", "Controls", "Activity", "Updated ", "/api/flag", "/api/hypothesis"]:
    print(f"absent {bad!r}:", bad not in js and bad not in html)
c = httpx.Client(timeout=30)
B = "http://127.0.0.1:8765"
first_co = c.get(B + "/api/companies?limit=1").json()["rows"][0]["company_id"]
for p in ["/", "/static/app.js", "/api/overview", "/api/stats", "/api/ideas", "/api/ideas/IDEA-129", "/api/companies?limit=50",
          "/api/companies?cohort=Fall%202025&source=YC", "/api/companies/facets", f"/api/companies/{first_co}", "/api/sources", "/api/claims", "/api/acquisitions",
          "/api/market-ideas", "/api/market-ideas/MI-001", "/api/market-stats", "/api/analogs", "/api/yc-trends", "/api/ai-evidence",
          "/api/v3/ideas", "/api/v3/ideas/V3-014", "/api/v3/summary", "/api/v3/library"]:
    r = c.get(B + p)
    print(p, r.status_code, len(r.content))
print("served js matches file:", c.get(B + "/static/app.js").text == js)
