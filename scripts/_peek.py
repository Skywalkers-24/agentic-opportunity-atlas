import json, os, sys
from pathlib import Path
R = Path(__file__).resolve().parents[1]
print(sorted(os.listdir(R / "scripts")))
print(sorted(os.listdir(R / "data")))
rows = [json.loads(l) for l in (R / "data" / "discovery.jsonl").read_text().splitlines()]
print(len(rows)); print(json.dumps(rows[0], indent=1)[:1800])
from collections import Counter
print(Counter(r.get("batch") for r in rows).most_common(30))
cov = json.loads((R / "data" / "coverage.json").read_text())
print(json.dumps({k: v for k, v in cov.items() if "yc" in k.lower() or "discovery" in k.lower()}, indent=1)[:2500])
