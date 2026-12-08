"""Shared helpers: atomic writes, append-only JSONL, event log, IDs, schema validation."""
import hashlib, json, os, tempfile, datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA, LOGS, SCHEMAS = ROOT / "data", ROOT / "logs", ROOT / "schemas"
SCHEMA_VERSION = "1.0"


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def atomic_write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    with os.fdopen(fd, "w") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


def read_json(path, default=None):
    p = Path(path)
    return json.loads(p.read_text()) if p.exists() else default


def append_jsonl(path, rec):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def read_jsonl(path):
    p = Path(path)
    if not p.exists():
        return []
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()]


def log_event(kind, msg, **extra):
    append_jsonl(LOGS / "research_events.jsonl", {"ts": now(), "kind": kind, "msg": msg, **extra})


def log_query(q, tool, results=None):
    append_jsonl(LOGS / "queries.jsonl", {"ts": now(), "tool": tool, "query": q, "results": results})


def log_error(msg, **extra):
    append_jsonl(LOGS / "errors.jsonl", {"ts": now(), "msg": msg, **extra})


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def upsert_jsonl(path, key, rec):
    """Rewrite JSONL atomically, replacing record with same key (superseded versions go to event log)."""
    rows = read_jsonl(path)
    out, replaced = [], False
    for r in rows:
        if r.get(key) == rec[key]:
            log_event("superseded", f"{key}={rec[key]} in {Path(path).name}", old=r)
            out.append(rec); replaced = True
        else:
            out.append(r)
    if not replaced:
        out.append(rec)
    p = Path(path)
    fd, tmp = tempfile.mkstemp(dir=p.parent, suffix=".tmp")
    with os.fdopen(fd, "w") as f:
        for r in out:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    os.replace(tmp, p)


def checkpoint(phase, status, counts=None, next_action=None):
    st = read_json(ROOT / "checkpoints" / "state.json", {})
    st.update({"schema_version": SCHEMA_VERSION, "phase": phase, "status": status,
               "updated_at": now(), "research_as_of": "2026-11-21"})
    if counts is not None:
        st["counts"] = counts
    if next_action:
        st["next_action"] = next_action
    atomic_write_json(ROOT / "checkpoints" / "state.json", st)
