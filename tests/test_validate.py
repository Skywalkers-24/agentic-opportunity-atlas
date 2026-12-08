import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from validate import check, validate_all
from lib import store

SRC = {"schema_version": "1.0", "source_id": "SRC-0001", "requested_url": "https://x", "final_url": "https://x",
       "access_status": "opened", "retrieved_at": "2026-11-21T00:00:00Z", "source_type": "press_release", "primary": True}
CLM = {"schema_version": "1.0", "claim_id": "CLM-0001", "subject": "a", "predicate": "b", "value": 1,
       "evidence_type": "observed", "source_ids": ["SRC-0001"], "confidence": "high"}


def test_valid_source_and_claim():
    assert check("source", SRC) == [] and check("claim", CLM) == []


def test_bad_enum_fails():
    assert check("source", {**SRC, "access_status": "maybe"})


def test_dangling_source(tmp_path):
    (tmp_path / "sources.jsonl").write_text(json.dumps(SRC) + "\n")
    (tmp_path / "claims.jsonl").write_text(json.dumps({**CLM, "source_ids": ["SRC-9999"]}) + "\n")
    errs = validate_all(tmp_path)
    assert any("dangling SRC-9999" in e for e in errs)


def test_clean_data(tmp_path):
    (tmp_path / "sources.jsonl").write_text(json.dumps(SRC) + "\n")
    (tmp_path / "claims.jsonl").write_text(json.dumps(CLM) + "\n")
    assert validate_all(tmp_path) == []


def test_atomic_upsert(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "LOGS", tmp_path)
    p = tmp_path / "a.jsonl"
    store.upsert_jsonl(p, "k", {"k": 1, "v": "a"})
    store.upsert_jsonl(p, "k", {"k": 1, "v": "b"})
    assert store.read_jsonl(p) == [{"k": 1, "v": "b"}]
