"""Write checkpoint: python scripts/cp.py <phase> <status> "<next action>" ["queue item;queue item"]"""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import store
import glob
D = store.DATA
counts = {"sources": len(store.read_jsonl(D / "sources.jsonl")), "claims": len(store.read_jsonl(D / "claims.jsonl")),
          "acquisitions": len(store.read_jsonl(D / "acquisitions.jsonl")), "discovery": len(store.read_jsonl(D / "discovery.jsonl")),
          "companies_enriched": len(glob.glob(str(D / "companies" / "*.json"))), "problems": len(glob.glob(str(D / "problems" / "*.json"))),
          "ideas": len(glob.glob(str(D / "ideas" / "*.json"))), "evaluations": len(store.read_jsonl(D / "evaluations.jsonl")),
          "rejected": len(store.read_jsonl(D / "rejected_ideas.jsonl"))}
store.checkpoint(sys.argv[1], sys.argv[2], counts, sys.argv[3] if len(sys.argv) > 3 else None)
if len(sys.argv) > 4:
    st = store.read_json(store.ROOT / "checkpoints" / "state.json")
    st["queue"] = [q.strip() for q in sys.argv[4].split(";") if q.strip()]
    store.atomic_write_json(store.ROOT / "checkpoints" / "state.json", st)
store.log_event("checkpoint", f"{sys.argv[1]} {sys.argv[2]}", counts=counts)
print(json.dumps(counts))
