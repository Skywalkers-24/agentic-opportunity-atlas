"""Verify the running local dashboard: endpoints respond and a newly committed record appears.
Usage: python scripts/check_dashboard.py [--live-update]"""
import json, sys, time
from pathlib import Path
import httpx
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import store

B = "http://127.0.0.1:8765"
c = httpx.Client(timeout=30)
for p in ["/", "/api/overview", "/api/sources", "/api/claims", "/api/acquisitions", "/api/companies?limit=5",
          "/api/ideas", "/api/activity", "/api/version", "/api/export?kind=claims&fmt=csv"]:
    r = c.get(B + p)
    print(p, r.status_code, len(r.content))
o = c.get(B + "/api/overview").json()
print("counts:", json.dumps(o["counts"]))
if "--live-update" in sys.argv:
    v1 = c.get(B + "/api/version").json()["sig"]
    before = o["counts"]["events"] if "events" in o["counts"] else None
    store.log_event("dashboard_check", "live-update verification event")
    time.sleep(1)
    v2 = c.get(B + "/api/version").json()["sig"]
    last = c.get(B + "/api/overview").json()["last_event"]
    print("version changed after commit:", v1 != v2, "| last_event:", last["kind"])
