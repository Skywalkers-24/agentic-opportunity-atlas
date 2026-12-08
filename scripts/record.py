"""Commit a hand-authored research batch (claims, acquisitions, companies, problems, ideas) after validation.

Usage: python scripts/record.py <batch.json>
Batch: {"claims":[...], "acquisitions":[...], "companies":[...], "problems":[...], "ideas":[...], "contradictions":[...]}
Claims/acquisitions may reference sources by URL using "source_urls"; they are resolved to source_ids
from data/sources.jsonl (sources must be recorded by fetch.py first). Claim IDs are assigned if absent and
may be referenced inside the batch by a local "ref" key (e.g. "claim_refs").
"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import store
from validate import check

D = store.DATA


def resolve(urls, by_url):
    ids = []
    for u in urls:
        if u not in by_url:
            raise SystemExit(f"unrecorded source url: {u}")
        ids.append(by_url[u])
    return ids


def main(path):
    b = json.loads(Path(path).read_text())
    by_url = {s["requested_url"]: s["source_id"] for s in store.read_jsonl(D / "sources.jsonl")}
    claims = store.read_jsonl(D / "claims.jsonl")
    n = max([int(c["claim_id"].split("-")[1]) for c in claims] or [0])
    refs, errs, new_claims = {}, [], []
    for c in b.get("claims", []):
        n += 1
        ref = c.pop("ref", None)
        c.setdefault("claim_id", f"CLM-{n:04d}")
        c["schema_version"] = store.SCHEMA_VERSION
        c["source_ids"] = c.get("source_ids", []) + resolve(c.pop("source_urls", []), by_url)
        c.setdefault("single_source", len(c["source_ids"]) == 1)
        c.setdefault("contradictions", [])
        c["recorded_at"] = store.now()
        if ref:
            refs[ref] = c["claim_id"]
        errs += check("claim", c); new_claims.append(c)

    def fix(obj):
        obj["schema_version"] = store.SCHEMA_VERSION
        obj["source_ids"] = sorted(set(obj.get("source_ids", []) + resolve(obj.pop("source_urls", []), by_url)))
        obj["claim_ids"] = obj.get("claim_ids", []) + [refs[r] for r in obj.pop("claim_refs", [])]
        return obj

    acqs = [fix(a) for a in b.get("acquisitions", [])]
    for a in acqs:
        errs += check("acquisition", a)
    comps = [fix(c) for c in b.get("companies", [])]
    for c in comps:
        errs += check("company", c)
    probs = [fix(p) for p in b.get("problems", [])]
    ideas = [fix(i) for i in b.get("ideas", [])]
    for i in ideas:
        errs += check("idea", i)
    if errs:
        print("\n".join(errs)); raise SystemExit(1)
    for c in new_claims:
        store.append_jsonl(D / "claims.jsonl", c)
    for a in acqs:
        store.upsert_jsonl(D / "acquisitions.jsonl", "acq_id", a)
    for c in comps:
        store.atomic_write_json(D / "companies" / f"{c['company_id']}.json", c)
    for p in probs:
        store.atomic_write_json(D / "problems" / f"{p['problem_id']}.json", p)
    for i in ideas:
        store.atomic_write_json(D / "ideas" / f"{i['idea_id']}.json", i)
    for x in b.get("contradictions", []):
        store.append_jsonl(D / "contradictions.jsonl", {**x, "recorded_at": store.now()})
    store.log_event("batch_committed", Path(path).name, claims=len(new_claims), acquisitions=len(acqs),
                    companies=len(comps), problems=len(probs), ideas=len(ideas))
    print(f"committed {Path(path).name}: claims={len(new_claims)} acq={len(acqs)} companies={len(comps)} problems={len(probs)} ideas={len(ideas)}")


if __name__ == "__main__":
    main(sys.argv[1])
