import httpx, json
B = "http://127.0.0.1:8765"
c = httpx.Client(timeout=30)
html, js = c.get(B + "/").text, c.get(B + "/static/app.js").text
print("index ok", "Startup research" in html, "| em dash in UI files:", ("—" in html) or ("—" in js), "| ' -- ' in UI:", " -- " in html + js)
d = c.get(B + "/api/ideas").json()
rk = d["ranking"]["ranking"]
print("ideas", len(d["ideas"]), "ranked rows", len(rk), "top30", sum(r["in_top30"] for r in rk), "agentic", sum(r["origin"] == "agentic_100" for r in rk))
i = c.get(B + "/api/ideas/IDEA-129").json()
print("IDEA-129", i["idea"]["name"], "| evals", len(i["evaluations"]), "| claims", len(i["claims"]), "| lookalikes", i["idea"]["lookalike_count"])
o = c.get(B + "/api/overview").json()
print("counts", json.dumps(o["counts"]))
