"""How well does a snow contract hedge a cancelled flight?

For every route out of Atlanta with a weather station at the other end, each
scheduled flight is one observation: was it cancelled, and did the destination
get at least `inches` of snow that day? That gives the 2x2 table at the heart
of the lesson:

                    snow day          no snow
    cancelled       hedge pays  ✓     you lose, hedge doesn't  ✗  (basis risk)
    flew fine       hedge pays anyway  nothing happens
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import data

ORIGIN = "ATL"


def route_table(df: pd.DataFrame, inches: float = 1.0, origin: str = ORIGIN) -> tuple[pd.DataFrame, dict]:
    o = df[df.ORIGIN == origin]
    rows, pool = [], []
    for code in data.STATIONS:
        if code == origin:
            continue
        f = o[o.DEST == code].copy()
        if len(f) < 300:
            continue
        snow = data.snowfall(code)
        f["snow"] = f.FL_DATE.map(snow)
        f = f.dropna(subset=["snow"])
        f["snowy"] = f.snow >= inches
        pool.append(f)
        rows.append(summarise(f, code))
    tab = pd.DataFrame(rows).set_index("dest")
    allf = pd.concat(pool)
    return tab, summarise(allf, "ALL")


def summarise(f: pd.DataFrame, code: str) -> dict:
    s, n = f[f.snowy], f[~f.snowy]
    canc = f.CANCELLED.sum()
    days = f.groupby("FL_DATE").snowy.first()
    return {
        "dest": code, "flights": int(len(f)),
        "cancel_rate": float(f.CANCELLED.mean()),
        "cancel_snow": float(s.CANCELLED.mean()) if len(s) else np.nan,
        "cancel_clear": float(n.CANCELLED.mean()),
        "flights_snow": int(len(s)),
        # share of all cancellations that happened on a snow day: how often the hedge is there when you need it
        "coverage": float(s.CANCELLED.sum() / canc) if canc else np.nan,
        # share of days the contract would pay: what the hedge costs, roughly
        "p_snow_day": float(days.mean()),
        # 2x2 counts
        "n": {"snow_cancel": int(s.CANCELLED.sum()), "snow_flew": int(len(s) - s.CANCELLED.sum()),
              "clear_cancel": int(n.CANCELLED.sum()), "clear_flew": int(len(n) - n.CANCELLED.sum())},
    }


def hedge_math(loss: float, price: float, coverage: float, p_cancel: float) -> dict:
    """Buy `loss` contracts that pay $1 each. What does it cost and what does it buy?"""
    contracts = int(round(loss))
    cost = contracts * price
    expected_loss = loss * p_cancel
    covered = expected_loss * coverage            # expected loss that falls on days the hedge pays
    return {"contracts": contracts, "cost": round(cost, 2), "expected_loss": round(expected_loss, 2),
            "expected_loss_hedged": round(covered, 2), "coverage": coverage}
