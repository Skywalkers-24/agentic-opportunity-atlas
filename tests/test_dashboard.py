import json, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from fastapi.testclient import TestClient
import dashboard.app as dash


def make(tmp_path, monkeypatch):
    for d in ("companies", "ideas", "problems"):
        (tmp_path / "data" / d).mkdir(parents=True)
    (tmp_path / "checkpoints").mkdir()
    monkeypatch.setattr(dash, "DATA", tmp_path / "data")
    monkeypatch.setattr(dash, "ROOT", tmp_path)
    dash._state["sig"] = None
    return TestClient(dash.app)


def test_new_record_appears(tmp_path, monkeypatch):
    c = make(tmp_path, monkeypatch)
    assert c.get("/api/overview").json()["counts"]["sources"] == 0
    v1 = c.get("/api/version").json()["sig"]
    time.sleep(0.01)
    (tmp_path / "data" / "sources.jsonl").write_text(json.dumps({"source_id": "SRC-0001", "requested_url": "https://x", "access_status": "opened"}) + "\n")
    assert c.get("/api/version").json()["sig"] != v1
    assert c.get("/api/overview").json()["counts"]["sources"] == 1


def test_read_only_and_validation(tmp_path, monkeypatch):
    c = make(tmp_path, monkeypatch)
    for p in ("/api/flag", "/api/hypothesis", "/api/scenario"):
        assert c.post(p, json={}).status_code in (404, 405)
    assert c.get("/api/ideas/../../x").status_code in (400, 404)
    assert c.get("/api/companies/bad id!").status_code in (400, 404)
    assert c.get("/api/export?kind=../../secrets").status_code == 422
    assert c.get("/api/companies?sort=drop_table").status_code == 422


def test_company_detail_and_paging(tmp_path, monkeypatch):
    c = make(tmp_path, monkeypatch)
    rows = [{"company_id": f"YC-c{n}", "name": f"Co {n}", "batch": "Fall 2025", "status": "Active", "one_liner": "agents for invoices" if n % 2 else "x",
             "cluster_primary_inferred": "finance_ops", "source_ids": []} for n in range(75)]
    (tmp_path / "data" / "discovery.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    r = c.get("/api/companies?limit=50&offset=50").json()
    assert r["total"] == 75 and len(r["rows"]) == 25
    assert c.get("/api/companies?q=invoices").json()["total"] == 37
    d = c.get("/api/companies/YC-c3").json()
    assert d["company"]["name"] == "Co 3" and d["similar_total"] == 74
    assert c.get("/api/companies/YC-nope").status_code == 404
    s = c.get("/api/stats").json()
    assert s["companies"]["yc_by_batch"] == [{"label": "Fall 2025", "value": 75}]
