"""Classify YC in-window B2B discovery records into workflow clusters and select a balanced enrichment set.

Classification is a keyword rule over company-provided text (one_liner, tags, subindustry). It is an
AGENT INFERENCE, labelled as such on every record. "Profile-level enrichment" adds cluster, inferred
buyer and workflow from the company's own description; funding/traction remain null with missing_reason
unless verified separately (see data/companies/*.json with enrichment_level == "web_verified").
"""
import json, re, sys
from collections import Counter, defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import store

CLUSTERS = {
 "procurement_intake": (r"procure|purchas|supplier|vendor management|sourcing|rfp|rfq|tender|spend", "Procurement / sourcing teams"),
 "finance_ops": (r"accounting|accounts payable|invoice|bookkeep|reconcil|month-end|close|audit|tax|cfo|finance team|ar |collections|expense", "Finance / accounting teams"),
 "security_ops": (r"security|soc\b|vulnerab|pentest|threat|appsec|siem|phishing|identity", "Security teams (CISO org)"),
 "grc_compliance": (r"complian|soc 2|iso 27001|regulat|grc|risk management|kyc|aml", "Compliance / risk teams"),
 "infra_devops": (r"devops|incident|observab|kubernetes|cloud cost|sre|on-call|infrastructure|deploy|ci/cd|logs", "Platform / SRE / DevOps teams"),
 "data_ops": (r"data pipeline|etl|data quality|warehouse|dbt|data engineer|analytics|bi\b|spreadsheet", "Data / analytics teams"),
 "qa_testing": (r"\bqa\b|testing|test automation|end-to-end test|e2e|bug", "Engineering / QA teams"),
 "ai_reliability": (r"eval|llm observab|guardrail|agent testing|red team|prompt|ai safety|hallucinat|model monitoring", "AI engineering teams"),
 "revops_sales": (r"sales|crm|outbound|sdr|pipeline|revenue|lead|prospect|gtm", "Sales / RevOps"),
 "marketing": (r"marketing|seo|content|ads|brand|campaign", "Marketing teams"),
 "customer_support": (r"customer support|ticket|customer service|contact center|call center|helpdesk|cx\b", "Support / CX leaders"),
 "logistics_supply": (r"logistic|freight|shipping|supply chain|trucking|warehouse|customs|import|export|3pl", "Logistics / supply-chain ops"),
 "legal_ops": (r"legal|contract|law firm|paralegal|litigation|attorney|lawyer", "Legal teams / law firms"),
 "insurance_ops": (r"insurance|underwrit|claims|broker|carrier", "Insurance ops"),
 "healthcare_admin": (r"prior auth|medical billing|revenue cycle|clinic|patient|healthcare|ehr", "Healthcare admin"),
 "hr_recruiting": (r"recruit|hiring|payroll|\bhr\b|talent|interview", "HR / recruiting"),
 "industrial_field": (r"construction|manufactur|field service|inspection|industrial|energy|utilities|maintenance", "Industrial / field ops"),
 "documents_privacy": (r"redact|pii|document processing|ocr|privacy|data protection|forms", "Ops teams handling documents"),
 "voice_agents": (r"voice agent|phone call|voice ai|calls\b|receptionist", "SMB front office / ops"),
 "dev_tools": (r"developer|code|coding|api\b|sdk|engineer", "Software engineering teams"),
}


def classify(r):
    text = " ".join([r.get("one_liner") or "", " ".join(r.get("tags") or []), r.get("sector") or ""]).lower()
    hits = [k for k, (pat, _) in CLUSTERS.items() if re.search(pat, text)]
    return hits


def main(n_target=300):
    recs = store.read_jsonl(store.DATA / "discovery.jsonl")
    counts, by = Counter(), defaultdict(list)
    for r in recs:
        hits = classify(r)
        r["clusters_inferred"] = hits
        primary = hits[0] if hits else "unclassified"
        r["cluster_primary_inferred"] = primary
        counts[primary] += 1
        by[primary].append(r)
    # write classifications back (atomic)
    import os, tempfile
    p = store.DATA / "discovery.jsonl"
    fd, tmp = tempfile.mkstemp(dir=p.parent)
    with os.fdopen(fd, "w") as f:
        for r in recs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    os.replace(tmp, p)
    # balanced selection: round-robin across clusters, prefer AI-related, spread across batches, include Inactive/Acquired
    sel, pools = [], {k: sorted(v, key=lambda x: (not x["ai_related"], x.get("status") == "Active", x.get("batch") or "")) for k, v in by.items() if k != "unclassified"}
    while len(sel) < n_target and any(pools.values()):
        for k in list(pools):
            if pools[k] and len(sel) < n_target:
                sel.append(pools[k].pop(0))
    for r in sel:
        cl = r["cluster_primary_inferred"]
        comp = dict(r)
        comp.update({"record_stage": "enriched", "enrichment_level": "profile_classified",
                     "enrichment_note": "Cluster, buyer and workflow inferred by keyword rules from company-provided YC profile text (agent inference). Funding, revenue, customers and valuation NOT verified.",
                     "cluster": cl, "buyer": CLUSTERS[cl][1], "buyer_basis": "agent_inference",
                     "workflow_addressed": r.get("one_liner"), "workflow_basis": "company_reported (YC profile one-liner)",
                     "missing_fields": ["founded_year", "founders", "funding_rounds", "pricing", "revenue", "customers", "valuation"],
                     "founded_year": None, "funding_total": None, "valuation": None})
        store.atomic_write_json(store.DATA / "companies" / f"{comp['company_id']}.json", comp)
    cov = store.read_json(store.DATA / "coverage.json", {})
    cov["yc_clusters_primary_inferred"] = dict(counts.most_common())
    cov["enrichment"] = {"profile_classified": len(sel), "selection": "round-robin across inferred clusters; AI-related first; includes Inactive/Acquired",
                         "cluster_counts_in_selection": dict(Counter(r["cluster_primary_inferred"] for r in sel)),
                         "status_counts_in_selection": dict(Counter(r["status"] for r in sel)),
                         "batch_counts_in_selection": dict(Counter(r["batch"] for r in sel))}
    store.atomic_write_json(store.DATA / "coverage.json", cov)
    store.log_event("enrichment", "profile-level enrichment of balanced YC B2B set", n=len(sel))
    print(json.dumps({"clusters": cov["yc_clusters_primary_inferred"], "enrichment": cov["enrichment"]}, indent=1))


if __name__ == "__main__":
    main()
