import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import v3_build as V


def test_bands_follow_the_fixed_rubric():
    b = V.NJ["J01"]["bands"]
    assert V.band_score(25, b) == 100 and V.band_score(5, b) == 92 and V.band_score(0.1, b) == 50
    assert V.band_score(5, b, lower=1) == 86  # one band lower for a single estimate or a point feature
    assert V.upper_score(2, V.NJ["J13"]["upper_bands"]) == 100 and V.upper_score(30, V.NJ["J13"]["upper_bands"]) == 62


def test_research_levels():
    papers = [{"id": "a", "task_type": "t1", "design": "rct", "effect_pct": 25, "direction": "positive"},
              {"id": "b", "task_type": "t2", "design": "benchmark", "effect_pct": None, "direction": "negative"},
              {"id": "c", "task_type": "t3", "design": "field", "effect_pct": 12, "direction": "positive"},
              {"id": "d", "task_type": "t3", "design": "rct", "effect_pct": -10, "direction": "negative"}]
    assert V.research("t1", papers)[:2] == ("A", False)
    assert V.research("t2", papers)[:2] == ("D", False)
    assert V.research("t3", papers)[:2] == ("B", True)
    assert V.research("none", papers)[0] == "none"


def test_fields_and_one_notch_worse():
    f = V.fields_of("PSDHLTLHMS")
    assert f["scope"] == "platform" and f["outcome"] == "dollars" and f["regulation"] == "tailwind"
    w = V.worse(f)
    assert w["scope"] == "point" and w["outcome"] == "throughput" and w["incumbent"] == "medium" and w["moat"] == "medium"


def test_panel_ignores_abstentions_and_uses_threshold():
    js = {f"J{k:02d}": (90, "") for k in range(1, 21)}
    js["J02"] = (None, "abstained")
    p = V.panel(js)
    assert p["n_scored"] == 19 and p["mean"] == 90 and p["qualifies"]
    js["J20"] = (70, "")
    assert not V.panel(js)["qualifies"]


def test_skeptic_deductions_cap_at_floor():
    assert V.SK["floor"] == 40 and sum(V.SK["deductions"].values()) == 54
