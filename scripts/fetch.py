"""Polite fetcher. Records provenance for each URL into data/sources.jsonl.

Usage: python scripts/fetch.py <batch.json>
batch.json: [{"url":..., "source_type":..., "primary":bool, "publisher":..., "published_date":..., "family":..., "notes":..., "excerpt":...}]
- Checks robots.txt, rate limits (2 s/host), records final URL, HTTP status, content hash, title.
- Full page text is NOT stored (licensing); only hash, title and the short excerpt supplied in the batch.
- If a URL was already recorded, it is skipped (dedupe by requested_url).
"""
import json, sys, time, re, urllib.robotparser
from urllib.parse import urlparse
from pathlib import Path
import httpx
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import store

UA = "startup-research-local/0.1 (personal non-commercial research; low rate)"
SRC_FILE = store.DATA / "sources.jsonl"
_robots, _last = {}, {}


def next_source_id(rows):
    n = max([int(r["source_id"].split("-")[1]) for r in rows] or [0])
    return f"SRC-{n + 1:04d}"


def robots_ok(url, client):
    host = urlparse(url).scheme + "://" + urlparse(url).netloc
    if host not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            r = client.get(host + "/robots.txt", timeout=15)
            rp.parse(r.text.splitlines() if r.status_code == 200 else [])
        except Exception:
            rp.parse([])
        _robots[host] = rp
    return _robots[host].can_fetch(UA, url)


def fetch_one(item, client, rows):
    url = item["url"]
    rec = {"schema_version": store.SCHEMA_VERSION, "source_id": next_source_id(rows), "requested_url": url,
           "final_url": None, "canonical_url": None, "title": item.get("title"), "publisher": item.get("publisher"),
           "author": item.get("author"), "source_type": item.get("source_type", "web_page"),
           "published_date": item.get("published_date"), "date_precision": item.get("date_precision", "day" if item.get("published_date") else None),
           "retrieved_at": store.now(), "access_status": "failed", "http_status": None, "content_hash": None,
           "primary": bool(item.get("primary", False)), "family": item.get("family"), "excerpt": item.get("excerpt"),
           "notes": item.get("notes"), "limitations": item.get("limitations"), "claims_supported": item.get("claims_supported", [])}
    if item.get("access_override"):  # e.g. read via web_fetch tool / snippet only
        rec["access_status"] = item["access_override"]
        rec["notes"] = (rec["notes"] or "") + " [access recorded from agent web_fetch/search tool]"
        return rec
    if not robots_ok(url, client):
        rec["access_status"] = "blocked"; rec["limitations"] = "robots.txt disallows script user-agent; script did not fetch"
        store.log_error("robots_blocked", url=url)
        if item.get("agent_read"):
            rec["agent_read"] = True; rec["access_status"] = "opened"
            rec["notes"] = (rec["notes"] or "") + " [content read via agent web_fetch tool; script respected robots and did not fetch; no hash]"
        return rec
    host = urlparse(url).netloc
    wait = 2 - (time.time() - _last.get(host, 0))
    if wait > 0:
        time.sleep(wait)
    try:
        r = client.get(url, timeout=30, follow_redirects=True)
        _last[host] = time.time()
        rec["http_status"] = r.status_code; rec["final_url"] = str(r.url)
        if r.status_code == 200:
            rec["access_status"] = "opened"; rec["content_hash"] = store.sha256(r.content)
            m = re.search(r"<title[^>]*>(.*?)</title>", r.text, re.S | re.I)
            if m and not rec["title"]:
                rec["title"] = re.sub(r"\s+", " ", m.group(1)).strip()[:300]
            c = re.search(r'<link[^>]+rel="canonical"[^>]+href="([^"]+)"', r.text)
            rec["canonical_url"] = c.group(1) if c else rec["final_url"]
        else:
            rec["access_status"] = "blocked" if r.status_code in (401, 402, 403, 429) else "failed"
            store.log_error("fetch_status", url=url, status=r.status_code)
    except Exception as e:
        store.log_error("fetch_exception", url=url, err=str(e)[:200])
    rec["agent_read"] = bool(item.get("agent_read"))
    if rec["agent_read"] and rec["access_status"] != "opened":
        # Page content was read by the research agent's web_fetch tool, but the script fetch failed.
        rec["notes"] = (rec["notes"] or "") + f" [script fetch {rec['access_status']} (HTTP {rec['http_status']}); content read via agent web_fetch; no hash]"
        rec["access_status"] = "opened"
    return rec


def main(batch_path):
    items = json.loads(Path(batch_path).read_text())
    rows = store.read_jsonl(SRC_FILE)
    seen = {r["requested_url"]: r["source_id"] for r in rows}
    out = {}
    with httpx.Client(headers={"User-Agent": UA}) as client:
        for it in items:
            if it["url"] in seen:
                out[it["url"]] = seen[it["url"]]; continue
            rec = fetch_one(it, client, rows)
            store.append_jsonl(SRC_FILE, rec); rows.append(rec); seen[it["url"]] = rec["source_id"]
            out[it["url"]] = rec["source_id"]
            store.log_event("source_recorded", rec["source_id"], url=it["url"], status=rec["access_status"])
            print(rec["source_id"], rec["access_status"], rec["http_status"], it["url"])
    return out


if __name__ == "__main__":
    main(sys.argv[1])
