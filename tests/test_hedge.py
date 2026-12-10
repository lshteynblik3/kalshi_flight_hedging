import numpy as np
import pandas as pd
import pytest

from hedge import stats


def fake_route(n_days=200, seed=1):
    """Snow on 10% of days; snow raises cancellations from 1% to 20%."""
    rng = np.random.default_rng(seed)
    rows = []
    for i, d in enumerate(pd.date_range("2022-12-01", periods=n_days)):
        snowy = i % 10 == 0
        for _ in range(8):
            rows.append({"FL_DATE": d, "snowy": snowy, "CANCELLED": float(rng.random() < (0.2 if snowy else 0.01))})
    return pd.DataFrame(rows)


def test_two_by_two_adds_up():
    f = fake_route()
    r = stats.summarise(f, "XXX")
    n = r["n"]
    assert sum(n.values()) == len(f)
    assert r["cancel_snow"] > 5 * r["cancel_clear"]
    assert r["p_snow_day"] == pytest.approx(0.1)
    assert r["coverage"] == pytest.approx(n["snow_cancel"] / (n["snow_cancel"] + n["clear_cancel"]))


def test_hedge_math():
    h = stats.hedge_math(loss=400, price=0.29, coverage=0.5, p_cancel=0.017)
    assert h["contracts"] == 400 and h["cost"] == pytest.approx(116)
    assert h["expected_loss"] == pytest.approx(6.8)
    assert h["expected_loss_hedged"] == pytest.approx(3.4)


def test_hedge_score():
    from hedge import hedges
    # 1000 flights, 20 cancelled; the bet paid on 100 flights, 10 of them cancelled
    s = hedges.score(1000, 20, 100, 10)
    assert s["pay"] == pytest.approx(0.1)
    assert s["coverage"] == pytest.approx(0.5)
    # $100 at a fair 10c buys 1000 contracts; expected payout on cancelled days = 1000 * 10/1000 = $10
    assert 100 / s["multiple"] == pytest.approx(10)
