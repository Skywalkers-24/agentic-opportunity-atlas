import httpx, json, time
time.sleep(3)
B = "http://127.0.0.1:8765"
c = httpx.Client(timeout=30)
o = c.get(B + "/api/overview").json()
print("counts", json.dumps(o["counts"]))
r = c.get(B + "/api/companies", params={"batch": "Antler 2024", "limit": 3}).json()
print("antler 2024 rows", r["total"], [x["name"] for x in r["rows"]])
r = c.get(B + "/api/companies", params={"q": "Langfuse"}).json()
print("q=Langfuse", r["total"])
r = c.get(B + "/api/acquisitions").json()
print("acquisitions", len(r), [(a["acq_id"], a["status"]) for a in r][-4:])
