"""Which prediction-market questions actually move with flight cancellations?

Each candidate hedge is a yes/no question that a market could settle on the
day you fly. For every flight between the major airports (winters 2022-23) we
ask: would the contract have paid that day, and was the flight cancelled?

Candidates, matched to market families that exist on Kalshi (open ones checked
live in markets.py):

  snow      >= 0.1 in at the airport             Christmas / Christmas Eve snow, KXSNOWCHRISTMAS
  bigsnow   >= 3 in at the airport               monthly ladders, KXMSPDAILYSNOW (8+ in)
  rain      >= 0.01 in at the airport            KXRAIN (daily, 70+ cities)
  freeze    low <= 20F at the airport            KXLOWT<city> (daily lows)
  wind      2-min gust >= 35 mph at the airport  KXWINDSPEED<city> (weekly)
  airport   >= 10% of the airport's flights cancelled that day   FLIGHTORD / KXJFKFLYCAN (when listed)
  nation    >= 5% of all US flights cancelled that day          KXUSFLYCAN (when listed)
  oil       WTI crude up >= 2% that day          KXWTI (daily) - a control: should not work

For each hedge and route we keep [flights on days it paid, cancellations on those days].
"""
from __future__ import annotations

import json
import os

import numpy as np
import pandas as pd
import requests

from . import data

ENDS = ["snow", "bigsnow", "rain", "freeze", "wind", "airport"]
GLOBAL = ["nation", "oil"]
LABEL = {
    "snow": "Snow (any) at {c}", "bigsnow": "3+ inches of snow at {c}", "rain": "Rain at {c}", "freeze": "Low of 20°F or colder at {c}",
    "wind": "Gusts of 35 mph+ at {c}", "airport": "{c} cancels 10%+ of its flights that day", "nation": "5%+ of all US flights cancelled that day",
    "oil": "Oil price jumps 2%+",
}


def weather(code: str, root: str = "data") -> pd.DataFrame:
    st = data.STATIONS[code]
    w = pd.read_csv(f"{root}/noaa/{st}.csv", usecols=lambda c: c in {"DATE", "SNOW", "PRCP", "TMIN", "WSF2"}, parse_dates=["DATE"]).set_index("DATE")
    out = pd.DataFrame(index=w.index)
    snow = w.SNOW / 25.4
    out["snow"] = snow >= 0.1
    out["bigsnow"] = snow >= 3
    out["rain"] = (w.PRCP / 254) >= 0.01                     # PRCP is tenths of mm
    out["freeze"] = (w.TMIN / 10 * 9 / 5 + 32) <= 20        # tenths of deg C
    out["wind"] = (w.WSF2 / 10 * 2.23694) >= 35 if "WSF2" in w else False   # tenths of m/s
    return out


def oil_days(cache: str = "data/wti.json") -> pd.Series:
    if not os.path.exists(cache):
        r = requests.get("https://query1.finance.yahoo.com/v8/finance/chart/CL=F",
                         params={"period1": 1638316800, "period2": 1704067200, "interval": "1d"},
                         headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
        res = r.json()["chart"]["result"][0]
        json.dump({"t": res["timestamp"], "c": res["indicators"]["quote"][0]["close"]}, open(cache, "w"))
    d = json.load(open(cache))
    s = pd.Series(d["c"], index=pd.to_datetime(d["t"], unit="s").normalize()).dropna()
    return (s.pct_change() >= 0.02).rename("oil")


def table(df: pd.DataFrame, min_flights: int = 150) -> tuple[dict, dict]:
    codes = list(data.STATIONS)
    # airport-day and national cancellation shares, from every flight in the data
    ap = pd.concat([df[["ORIGIN", "FL_DATE", "CANCELLED"]].rename(columns={"ORIGIN": "A"}),
                    df[["DEST", "FL_DATE", "CANCELLED"]].rename(columns={"DEST": "A"})])
    ap = ap.groupby(["A", "FL_DATE"]).CANCELLED.mean() >= 0.10
    nat = df.groupby("FL_DATE").CANCELLED.mean() >= 0.05
    oil = oil_days()
    W = {c: weather(c) for c in codes}
    f = df[df.ORIGIN.isin(codes) & df.DEST.isin(codes)].copy()
    f["c"] = f.CANCELLED.astype(bool)
    cols = []
    for end in ("ORIGIN", "DEST"):
        idx = pd.MultiIndex.from_arrays([f[end], f.FL_DATE])
        allw = pd.concat(W)
        for h in ENDS[:-1]:
            col = f"{h}_{end[0]}"
            f[col] = allw[h].reindex(idx).fillna(False).to_numpy().astype(bool)
            cols.append(col)
        col = f"airport_{end[0]}"
        f[col] = ap.reindex(idx).fillna(False).to_numpy().astype(bool)
        cols.append(col)
    f["nation"] = f.FL_DATE.map(nat).fillna(False).astype(bool)
    f["oil"] = f.FL_DATE.map(oil).fillna(False).astype(bool)
    cols += GLOBAL
    out = {}
    for (o, d), g in f.groupby(["ORIGIN", "DEST"]):
        if len(g) < min_flights:
            continue
        out[f"{o}-{d}"] = [int(len(g)), int(g.c.sum())] + [[int(g[k].sum()), int((g[k] & g.c).sum())] for k in cols]
    # pooled, all routes
    pool = {"flights": int(len(f)), "cancels": int(f.c.sum())}
    for k in cols:
        pool[k] = [int(f[k].sum()), int((f[k] & f.c).sum())]
    return {"cols": cols, "routes": out}, pool


def score(flights, cancels, paid, paid_cancel) -> dict:
    """pay = share of flights on days it paid (roughly the fair price); coverage = share of cancellations it paid for;
    multiple = what you pay per $1 of expected loss it actually covers (1.0 would be perfect insurance at a fair price)."""
    pay = paid / flights
    p = cancels / flights
    cov = paid_cancel / cancels if cancels else np.nan
    return {"pay": pay, "coverage": cov, "lift": (paid_cancel / paid) / p if paid and p else np.nan,
            "multiple": pay / (p * cov) if p and cov else np.nan}


if __name__ == "__main__":
    t, pool = table(data.flights())
    for k in t["cols"]:
        s = score(pool["flights"], pool["cancels"], *pool[k])
        print(f"{k:12s} pays {s['pay']:6.1%}  covers {s['coverage']:6.1%}  lift {s['lift']:5.1f}x  costs {s['multiple']:5.1f}x expected loss covered")
