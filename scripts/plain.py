"""Plain-text cleanup for anything a person reads (reports, dashboard data, notes).

Rules: no em dashes or double hyphens as punctuation; number ranges use "to"; headings use a colon.
Quoted third-party text (page titles, excerpts, company one-liners) is never changed.

CLI: python scripts/plain.py   -> cleans this project's own prose in place and logs an event.
"""
import json, re, sys
from pathlib import Path

LABELS = {
    "pain_urgency": "pain and urgency", "budget_payment": "budget and payment evidence", "solo_feasibility": "part-time solo feasibility",
    "distribution": "reachable distribution", "unit_economics": "unit economics", "differentiation": "differentiation",
    "technical_feasibility": "technical feasibility", "expansion": "five-year expansion",
    "paying_b2b_buyer": "paying business buyer", "data_api_access": "data and API access", "narrow_entry_point": "narrow entry point",
    "reachable_channel": "reachable channel", "part_time_operable": "works part-time", "acceptable_initial_cost": "initial cost",
    "manageable_legal_security": "legal and security exposure", "workflow_advantage": "advantage over alternatives",
}


def human(key):
    return LABELS.get(key, key.replace("_", " "))


def plain(s):
    if not isinstance(s, str):
        return s
    s = re.sub(r"(?m)^(#+ [^\n]*?)\s+[—–]\s+", r"\1: ", s)          # heading "A — B" -> "A: B"
    s = re.sub(r"(?<=\d)\s*[–—]\s*(?=[₹$€]?\d)", " to ", s)          # 2–6 -> 2 to 6
    s = re.sub(r"\s*—\s*", ", ", s)                                   # em dash -> comma
    s = re.sub(r"\s+–\s+", ", ", s)                                   # spaced en dash -> comma
    s = re.sub(r"(?<=\w)–(?=\w)", " to ", s)                          # Winter–Fall -> to
    s = s.replace("–", " to ")                                        # any remaining en dash is a range
    s = re.sub(r"(?<= )--(?= )", ",", s)                              # " -- " -> ", "
    # Deal pairs written as "Buyer–Target" mean an acquisition, not a range.
    s = re.sub(r"\b(Salesforce|Dialpad|SoundHound|Five9|NiCE|HubSpot|Coupa|Adobe|IBM|ClickHouse|Klaviyo|Sierra|Monaco|OpenAI) to "
               r"(Fin|Cresta|Ada|LivePerson|Level AI|Cognigy|Warmly|Tonkean|Rossum|Rilo|Confluent|Langfuse|Agency|Fragment|Overlayy|Promptfoo)\b",
               r"\1 buying \2", s)
    s = re.sub(r",\s*,", ",", s).replace(" ,", ",")
    s = re.sub(r"(?m)^,\s*", "", s)
    return s


SKIP_KEYS = {"title", "excerpt", "requested_url", "final_url", "canonical_url", "url", "one_liner", "long_description", "description", "name"}


def clean_obj(o):
    if isinstance(o, dict):
        return {k: (v if k in SKIP_KEYS else clean_obj(v)) for k, v in o.items()}
    if isinstance(o, list):
        return [clean_obj(x) for x in o]
    return plain(o)


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from lib import store
    root = store.ROOT
    changed = []
    # 1. this project's own text files (source strings, reports, README)
    files = [root / "README.md", *(root / "reports").glob("*.md"), *(root / "evidence" / "reading_notes").glob("*.md"),
             *[root / "scripts" / f for f in ("research_data.py", "build_all.py", "generate_reports.py", "qa.py", "enumerate_portfolio.py")]]
    for f in files:
        t = f.read_text()
        n = "\n".join(plain(line) if not line.lstrip().startswith(("|---", "```")) else line for line in t.split("\n"))
        if n != t:
            f.write_text(n); changed.append(str(f.relative_to(root)))
    # 2. committed records whose prose we authored (quoted fields skipped)
    for f in ["sources.jsonl", "claims.jsonl", "acquisitions.jsonl", "contradictions.jsonl", "funding_events.jsonl", "rejected_ideas.jsonl", "validation_experiments.jsonl"]:
        p = store.DATA / f
        rows = store.read_jsonl(p)
        new = [clean_obj(r) for r in rows]
        if new != rows:
            p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in new)); changed.append(f"data/{f}")
    for f in ["coverage.json"]:
        p = store.DATA / f
        o = store.read_json(p); n = clean_obj(o)
        if n != o:
            store.atomic_write_json(p, n); changed.append(f"data/{f}")
    store.log_event("text_cleanup", "punctuation-only cleanup of project-authored prose (quoted fields untouched)", files=changed)
    print("\n".join(changed) or "nothing to change")
