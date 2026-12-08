"""One-off correction of SRC-0012 (robots branch bug). Logged as a superseding event."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import store
rows = store.read_jsonl(store.DATA / "sources.jsonl")
for r in rows:
    if r["source_id"] == "SRC-0012" and r["access_status"] == "blocked":
        new = dict(r, access_status="opened", agent_read=True,
                   notes=(r.get("notes") or "") + " [corrected: content read via agent web_fetch; script respected robots and did not fetch; no hash]")
        store.upsert_jsonl(store.DATA / "sources.jsonl", "source_id", new)
        print("fixed SRC-0012")
