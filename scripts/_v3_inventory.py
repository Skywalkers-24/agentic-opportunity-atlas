"""Inventory of data/research_v3/*.json: does each file parse, how many items, which keys."""
import json
from pathlib import Path
R = Path(__file__).resolve().parents[1] / "data" / "research_v3"
for f in ["markets_a1.json", "markets_a2.json", "predictions_b1.json", "forecasts_b2.json", "papers.json", "analogs_d1.json", "analogs_d2.json", "analogs_d3.json", "analogs_d4.json", "labor_ooh.json", "labor_e1.json", "labor_e2.json", "labor_bls.json"]:
    p = R / f
    if not p.exists():
        print(f"{f}: MISSING"); continue
    try:
        j = json.loads(p.read_text())
    except Exception as e:
        print(f"{f}: PARSE ERROR {e}"); continue
    if "markets" in j:
        print(f"{f}: {len(j['markets'])} markets:", " ".join(f"{m['key']}({len(m['estimates'])})" for m in j["markets"]))
    elif "occupations" in j:
        ok = [o for o in j["occupations"] if o.get("employment")]
        print(f"{f}: {len(ok)} of {len(j['occupations'])} occupations with employment; codes:", " ".join(o["soc"] for o in ok))
    elif "items" in j:
        it = j["items"]
        if f.startswith("analogs"):
            print(f"{f}: {len(it)} analogs:", " ".join(f"{a['key']}({a.get('val_b')})" for a in it), "| not_found:", j.get("not_found"))
        elif f == "papers.json":
            print(f"{f}: {len(it)} studies:", " ".join(f"{a['id']}:{a['task_type']}:{a['design']}:{a.get('effect_pct')}:{a['direction']}" for a in it))
        else:
            from collections import Counter
            th = Counter(t for a in it for t in a.get("themes", []))
            print(f"{f}: {len(it)} items; stance:", dict(Counter(a.get("stance") for a in it)), "| themes:", dict(th))
