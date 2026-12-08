"""Print markup around a marker so a parser can be written. Nothing is saved to disk."""
import sys, httpx, re
import pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
from fetch import UA
h = httpx.get(sys.argv[1], headers={"User-Agent": UA}, timeout=30, follow_redirects=True).text
marker = sys.argv[2] if len(sys.argv) > 2 else "Investment Status"
i = h.find(marker)
print(len(h), i)
print(h[max(0, i - 1800): i + 600])
print("SECTOR LINKS:", sorted(set(re.findall(r'href="([^"]*sector:[^"]+)"', h))))
