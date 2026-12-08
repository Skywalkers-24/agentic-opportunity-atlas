import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from scoring import score_idea, band, BASE_WEIGHTS

ALL = dict(pain_urgency=6, budget_payment=5, solo_feasibility=8, distribution=5, unit_economics=8,
           differentiation=5, technical_feasibility=8, expansion=4)


def test_weights_sum_to_one():
    assert abs(sum(BASE_WEIGHTS.values()) - 1) < 1e-9


def test_formula():
    # 0.2*6+0.15*5+0.15*8+0.15*5+0.1*8+0.1*5+0.1*8+0.05*4 = 6.2 -> 62.0
    assert score_idea(ALL)["score"] == 62.0


def test_null_not_normalized():
    d = dict(ALL, pain_urgency=None)
    s = score_idea(d)
    assert s["score"] is None and s["official"] is False
    assert s["known_weight_coverage"] == 0.8
    assert s["partial_range"] == [50.0, 70.0]


def test_bands():
    assert band(62) == "B" and band(70) == "A" and band(None) == "unranked" and band(30) == "D"
