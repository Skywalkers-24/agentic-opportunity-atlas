"""Probe whether DataUSA's public API allows scripted access and returns occupation-level workers and wages."""
import sys
from pathlib import Path
import httpx
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch import robots_ok, UA

URLS = [
    "https://datausa.io/api/data?drilldowns=Detailed%20Occupation&measures=Total%20Population,Average%20Wage&Year=latest",
    "https://api.datausa.io/tesseract/data.jsonrecords?cube=acs_ygo_occupation_for_median_earnings_5&drilldowns=Detailed+Occupation,Year&measures=Workforce+Status,Average+Wage",
]
with httpx.Client(headers={"User-Agent": UA}, timeout=60, follow_redirects=True) as cl:
    for u in URLS:
        ok = robots_ok(u, cl)
        print("robots ok:", ok, u)
        if not ok:
            continue
        try:
            r = cl.get(u)
            print("HTTP", r.status_code, r.headers.get("content-type"), len(r.content))
            print(r.text[:700].replace("\n", " "))
        except Exception as e:
            print("error", e)
