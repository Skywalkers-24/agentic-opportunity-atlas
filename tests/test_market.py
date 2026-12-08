import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from fastapi.testclient import TestClient
import dashboard.app as dash
import market_build as MB
import market_data as MD
import market_ideas_data as MI


def test_v2_part_points_and_caps():
    assert MB.size_pts(2.0) == 25 and MB.size_pts(1.0) == 21 and MB.size_pts(0.05) == 2
    assert MB.growth_pts(30) == 15 and MB.growth_pts(5) == 2
    assert MB.demand_pts(10) == 15 and MB.demand_pts(0) == 0 and MB.demand_pts(4) == 8
    assert MB.shift_pts(2, 5) == 0 and MB.shift_pts(5, 3.0) == 15 and MB.shift_pts(5, 0.5) == 1
    assert MB.white_pts(0) == 10 and MB.white_pts(12) == 4 and MB.white_pts(25) == 1
    assert sum(MB.CAPS.values()) == 100 and MB.THRESHOLD == 90


def test_analog_points_scale_with_valuation():
    assert MB.analog_base({"val_b": 15.6, "raised_m": None, "exit": False}) == 20
    assert MB.analog_base({"val_b": 1.2, "raised_m": None, "exit": False}) == 14
    assert MB.analog_base({"val_b": None, "raised_m": 4, "exit": False}) == 0


def test_idea_table_is_consistent():
    assert len(MI.IDEAS) == 100
    assert sorted(r[2] for r in MI.IDEAS if r[2]) == list(range(1, 31))
    for r in MI.IDEAS:
        assert r[7] in MD.MARKETS
        for tok in [t for t in r[6].split(",") if t]:
            key, rel = tok.split(":")
            assert key in MD.ANALOGS and rel in ("d", "a")
        assert r[13] in MI.PRIOR or r[2]


def test_market_api_rejects_bad_ids():
    c = TestClient(dash.app)
    assert c.get("/api/market-ideas/NOPE").status_code == 400
    assert c.get("/api/market-ideas/MI-999").status_code == 404
    assert c.get("/api/market-ideas/MI-001").json()["idea"]["idea_id"] == "MI-001"
