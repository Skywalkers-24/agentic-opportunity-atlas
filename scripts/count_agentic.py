import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import agentic
from collections import Counter
names = [a[0] for a in agentic.A]
print("count", len(names), "dupes", [n for n, c in Counter(names).items() if c > 1])
for a in agentic.A[:3]:
    print(a[0], len(agentic.lookalikes(a[14])))
