"""Validate JSON schemas and cross-references. Usage: python scripts/validate.py [--root DIR]"""
import json, sys
from pathlib import Path
from jsonschema import Draft202012Validator
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import store

SCHEMAS = json.loads((store.SCHEMAS / "schemas.json").read_text())


def check(kind, rec):
    v = Draft202012Validator(SCHEMAS[kind])
    return [f"{kind}: {'/'.join(map(str, e.path))}: {e.message}" for e in v.iter_errors(rec)]


def validate_all(data=None):
    data = Path(data) if data else store.DATA
    errs = []
    sources = {r["source_id"] for r in store.read_jsonl(data / "sources.jsonl")}
    claims = store.read_jsonl(data / "claims.jsonl")
    claim_ids = {c["claim_id"] for c in claims}
    for r in store.read_jsonl(data / "sources.jsonl"):
        errs += check("source", r)
    for c in claims:
        errs += check("claim", c)
        errs += [f"claim {c['claim_id']}: dangling {s}" for s in c.get("source_ids", []) if s not in sources]
    for a in store.read_jsonl(data / "acquisitions.jsonl"):
        errs += check("acquisition", a)
        errs += [f"acq {a['acq_id']}: dangling {s}" for s in a.get("source_ids", []) if s not in sources]
        errs += [f"acq {a['acq_id']}: dangling {c}" for c in a.get("claim_ids", []) if c not in claim_ids]
    for p in (data / "companies").glob("*.json"):
        c = json.loads(p.read_text()); errs += check("company", c)
        errs += [f"company {c['company_id']}: dangling {s}" for s in c.get("source_ids", []) if s not in sources]
    idea_ids = set()
    for p in (data / "ideas").glob("*.json"):
        i = json.loads(p.read_text()); errs += check("idea", i); idea_ids.add(i["idea_id"])
        errs += [f"idea {i['idea_id']}: dangling {s}" for s in i.get("source_ids", []) if s not in sources]
        errs += [f"idea {i['idea_id']}: dangling {c}" for c in i.get("claim_ids", []) if c not in claim_ids]
    for e in store.read_jsonl(data / "evaluations.jsonl"):
        errs += check("evaluation", e)
        if e["idea_id"] not in idea_ids:
            errs.append(f"eval {e['eval_id']}: unknown idea {e['idea_id']}")
        errs += [f"eval {e['eval_id']}: dangling {s}" for s in e.get("evidence_ids", []) if s not in sources and s not in claim_ids]
    return errs


if __name__ == "__main__":
    e = validate_all(sys.argv[2] if len(sys.argv) > 2 and sys.argv[1] == "--root" else None)
    print("\n".join(e[:50]) or "OK: no validation errors")
    print(f"{len(e)} error(s)")
    sys.exit(1 if e else 0)
