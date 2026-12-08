"""US labor pools for occupations that AI agents work on: BLS OEWS national employment and annual mean wage,
via the BLS public API v1 (no key, 25 series per request). Writes data/research_v3/labor_bls.json.
Wage bill = employment x annual mean wage. It is a US-only lower bound for a global market, and an agent does only
part of each job, so it measures the size of the labor budget in play, not revenue.
"""
import json, sys
from pathlib import Path
import httpx
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import store
from fetch import robots_ok, UA

API = "https://api.bls.gov/publicAPI/v1/timeseries/data/"
OCC = {
 "434051": "Customer service representatives", "433031": "Bookkeeping, accounting and auditing clerks", "132011": "Accountants and auditors",
 "232011": "Paralegals and legal assistants", "231011": "Lawyers", "292072": "Medical records specialists", "436013": "Medical secretaries and administrative assistants",
 "433021": "Billing and posting clerks", "131031": "Claims adjusters, examiners and investigators", "439041": "Insurance claims and policy processing clerks",
 "132053": "Insurance underwriters", "151212": "Information security analysts", "151252": "Software developers", "151253": "Software QA analysts and testers",
 "131041": "Compliance officers", "132072": "Loan officers", "434131": "Loan interviewers and clerks", "132041": "Credit analysts",
 "131023": "Purchasing agents", "131022": "Wholesale and retail buyers", "131081": "Logisticians", "435011": "Cargo and freight agents",
 "435032": "Dispatchers (non-emergency)", "131071": "Human resources specialists", "434161": "Human resources assistants", "433051": "Payroll and timekeeping clerks",
 "132082": "Tax preparers", "439021": "Data entry keyers", "131051": "Cost estimators", "151244": "Network and computer systems administrators",
 "151232": "Computer user support specialists", "151211": "Computer systems analysts", "152051": "Data scientists",
 "414011": "Sales representatives, technical and scientific products", "414012": "Sales representatives, wholesale and manufacturing",
 "419041": "Telemarketers", "433011": "Bill and account collectors", "434041": "Credit authorizers, checkers and clerks", "132051": "Financial and investment analysts",
 "132061": "Financial examiners", "131111": "Management analysts", "131161": "Market research analysts and marketing specialists", "273091": "Interpreters and translators",
 "434171": "Receptionists and information clerks", "439061": "Office clerks, general", "436014": "Secretaries and administrative assistants",
 "434061": "Eligibility interviewers, government programs", "132081": "Tax examiners, collectors and revenue agents", "232093": "Title examiners, abstractors and searchers",
 "119141": "Property, real estate and community association managers", "499071": "Maintenance and repair workers, general",
 "519061": "Inspectors, testers, sorters, samplers and weighers", "172071": "Electrical engineers", "436012": "Legal secretaries and administrative assistants",
 "435061": "Production, planning and expediting clerks", "435071": "Shipping, receiving and inventory clerks", "413021": "Insurance sales agents",
 "434151": "Order clerks", "132023": "Appraisers and assessors of real estate", "319094": "Medical transcriptionists", "131199": "Business operations specialists, all other",
}


def sid(soc, dt):
    return f"OEUN{'0' * 13}{soc}{dt}"


def main():
    ids = [sid(s, d) for s in OCC for d in ("01", "04")]
    got, msgs = {}, []
    with httpx.Client(headers={"User-Agent": UA}, timeout=60) as cl:
        if not robots_ok(API, cl):
            raise SystemExit("robots disallow")
        for i in range(0, len(ids), 25):
            r = cl.post(API, json={"seriesid": ids[i:i + 25]})
            j = r.json() if r.status_code == 200 else {}
            if j.get("status") != "REQUEST_SUCCEEDED":
                msgs.append({"http": r.status_code, "status": j.get("status"), "message": j.get("message")})
            msgs += [m for m in (j.get("message") or []) if m]
            for s in (j.get("Results") or {}).get("series", []):
                d = [x for x in s.get("data", []) if x.get("value") not in (None, "-", "")]
                if d:
                    d.sort(key=lambda x: x["year"], reverse=True)
                    got[s["seriesID"]] = (d[0]["year"], float(d[0]["value"].replace(",", "")))
    occ = []
    for soc, title in OCC.items():
        e, w = got.get(sid(soc, "01")), got.get(sid(soc, "04"))
        if not e or not w:
            occ.append({"soc": soc, "title": title, "employment": None, "annual_mean_wage": None, "wage_bill_usd_b": None, "year": None, "missing": True})
            continue
        occ.append({"soc": soc, "title": title, "employment": int(e[1]), "annual_mean_wage": w[1], "wage_bill_usd_b": round(e[1] * w[1] / 1e9, 2), "year": e[0],
                    "series_ids": [sid(soc, "01"), sid(soc, "04")]})
    out = {"schema_version": "1.0", "source": "US Bureau of Labor Statistics, Occupational Employment and Wage Statistics (OEWS), national, all industries",
           "url": "https://www.bls.gov/oes/", "api": API, "retrieved_at": store.now(), "occupations": occ, "api_messages": msgs[:20],
           "note": "Wage bill = employment x annual mean wage. US only; an agent does part of each job, so this is the labor budget in play, not revenue."}
    p = store.DATA / "research_v3" / "labor_bls.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    store.atomic_write_json(p, out)
    ok = [o for o in occ if not o.get("missing")]
    print(f"{len(ok)} of {len(occ)} occupations with data")
    for o in sorted(ok, key=lambda o: -o["wage_bill_usd_b"])[:12]:
        print(o["soc"], o["title"], o["employment"], o["annual_mean_wage"], o["wage_bill_usd_b"], o["year"])
    print("messages:", msgs[:5])


if __name__ == "__main__":
    main()
