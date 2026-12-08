import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import statistics
import market_data as MD
import market_build as MB

rows = []
for k, (name, ests) in MD.MARKETS.items():
    med = statistics.median(e[1] for e in ests) * (0.5 if len(ests) == 1 else 1)
    cg = statistics.median(e[2] for e in ests)
    serv = med * MB.SHARE / 100
    s, g = MB.size_pts(serv), MB.growth_pts(cg)
    rows.append((s + g + 60, k, name, round(med, 1), round(cg, 1), round(serv, 2), s, g))
for r in sorted(rows, reverse=True):
    print(r)
print("categories whose ceiling reaches 90:", [r[1] for r in rows if r[0] >= 90])
