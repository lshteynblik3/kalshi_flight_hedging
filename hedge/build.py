"""Everything the page and the film need, in web/data.json.

    python -m hedge.build            # needs data (python -m hedge.data) and, for live prices, internet
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from . import data, markets, stats
from . import hedges as hedgemod

SNAP = "data/market_snapshot.json"
THRESHOLDS = [0.1, 1.0, 3.0]          # "any snow", 1 inch, 3 inches


def clean(o):
    if isinstance(o, float):
        return o if np.isfinite(o) else None
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, np.generic):
        return clean(o.item())
    return o


def build(out: str = "web/data.json") -> dict:
    import airportsdata
    db = airportsdata.load("IATA")
    df = data.flights()

    # where Atlanta flies in the week students leave: Dec 12-23
    o = df[df.ORIGIN == stats.ORIGIN]
    wk = o[(o.FL_DATE.dt.month == 12) & o.FL_DATE.dt.day.between(12, 23)]
    dest = wk.groupby("DEST").size().sort_values(ascending=False)
    dest = dest[[c for c in dest.index if c in db and -170 < db[c]["lon"] < -60]].head(90)

    routes = {}
    for t in THRESHOLDS:
        tab, pool = stats.route_table(df, t)
        routes[str(t)] = {"pool": pool, "by": {k: dict(v, n=v["n"]) for k, v in tab.to_dict("index").items()}}

    # all-cause risk on every route (no weather needed)
    allrisk = o.groupby("DEST").CANCELLED.mean()
    dec22 = o[(o.FL_DATE >= "2022-12-21") & (o.FL_DATE <= "2022-12-29")].groupby("DEST").CANCELLED.mean()

    try:
        if os.environ.get("HEDGE_OFFLINE"):
            raise RuntimeError("offline")
        mk = markets.snapshot()
        mk["fetched"] = datetime.now(timezone.utc).isoformat(timespec="minutes")
        os.makedirs("data", exist_ok=True)
        json.dump(mk, open(SNAP, "w"))
    except Exception as e:
        print("kalshi:", e)
        mk = json.load(open(SNAP)) if os.path.exists(SNAP) else None

    ht, hpool = hedgemod.table(df)
    pairs = ht["routes"]
    used = sorted({c for k in pairs for c in k.split("-")})
    airports = [{"code": c, "city": db[c]["city"], "lon": round(db[c]["lon"], 3), "lat": round(db[c]["lat"], 3),
                 "flights": int(sum(v[0] for k, v in pairs.items() if c in k.split("-")))} for c in used]
    report = {k: hedgemod.score(hpool["flights"], hpool["cancels"], *hpool[k]) for k in ht["cols"]}

    res = {
        "airports": airports,
        "pairs": pairs,
        "hedge_cols": ht["cols"],
        "hedge_pool": {"flights": hpool["flights"], "cancels": hpool["cancels"], "score": report},
        "open_markets": markets.open_families(),
        # which Kalshi Christmas-snow market covers each airport's city
        "xmas_market": {a: m for a, m in markets.CITY_MARKET.items() if a in used},
        "origin": [stats.ORIGIN, db[stats.ORIGIN]["lon"], db[stats.ORIGIN]["lat"]],
        "dests": [{"code": c, "city": db[c]["city"], "state": db[c].get("subd", ""), "lon": round(db[c]["lon"], 3),
                   "lat": round(db[c]["lat"], 3), "flights": int(n), "cancel": round(float(allrisk.get(c, np.nan)), 4),
                   "meltdown22": round(float(dec22.get(c, np.nan)), 4), "weather": c in data.STATIONS}
                  for c, n in dest.items()],
        "routes": routes,
        "markets": mk,
        "sources": {"flights": "US DOT BTS on-time data, Jan-Feb & Nov-Dec 2022-2023",
                    "weather": "NOAA GHCN-Daily airport stations", "markets": "Kalshi public API"},
    }
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w") as f:
        json.dump(clean(res), f, separators=(",", ":"), allow_nan=False)
    return res


if __name__ == "__main__":
    r = build()
    p = r["routes"]["1.0"]["pool"]
    print(f"{len(r['dests'])} destinations; 1in snow: cancel {p['cancel_snow']:.1%} vs {p['cancel_clear']:.1%}, "
          f"coverage {p['coverage']:.0%}; markets: {'yes' if r['markets'] else 'no'}")
