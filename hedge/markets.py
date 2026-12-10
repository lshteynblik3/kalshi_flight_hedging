"""Kalshi's live weather markets that a traveller could use as a hedge.

  KXSNOWCHRISTMAS         one event, one contract per city: any snow on Dec 25
  KXSNOWXMAS<CITY>        the same question, one series per city
  KX<CITY>SNOWM           monthly snowfall ladders ("above 2 / 4 / 6 inches")
"""
from __future__ import annotations

import time

from . import kalshi

# airport -> Christmas-snow series (each settles at that airport's NWS station)
XMAS = {"ORD": "KXSNOWXMASCHI", "MSP": "KXSNOWXMASMSP", "BOS": "KXSNOWXMASBOS", "DEN": "KXSNOWXMASDEN",
        "DTW": "KXSNOWXMASDET", "PHL": "KXSNOWXMASPHIL", "DCA": "KXSNOWXMASDC", "SEA": "KXSNOWXMASSEA",
        "PIT": "KXSNOWXMASPIT", "MKE": "KXSNOWXMASMKE", "LGA": "KXNYCSNOWXMAS"}
# airports in the same metro share one city market
CITY_MARKET = {**{a: a for a in XMAS}, "MDW": "ORD", "JFK": "LGA", "EWR": "LGA", "IAD": "DCA"}
MONTHLY = {"ORD": "KXCHISNOWM", "BOS": "KXBOSSNOWM", "DEN": "KXDENSNOWM", "DTW": "KXDETSNOWM",
           "PHL": "KXPHILSNOWM", "DCA": "KXDCSNOWM", "SEA": "KXSEASNOWM", "PIT": "KXPITSNOWM",
           "MKE": "KXMKESNOWM", "LGA": "KXNYCSNOWM", "SLC": "KXSLCSNOWM"}


def _row(m):
    r = kalshi.market_row(m)
    mid = r["mid"] if r["mid"] is not None else r["last"]
    return {"label": r["label"], "bid": r["yes_bid"], "ask": r["yes_ask"], "mid": mid, "last": r["last"],
            "volume": r["volume"], "close": r["close_time"], "rules": m.get("rules_primary", "")}


def snapshot() -> dict:
    c = kalshi.KalshiClient()
    out = {"christmas": {}, "monthly": {}}
    for code, s in XMAS.items():
        try:
            ms = c.markets(series_ticker=s, status="open")
            if ms:
                out["christmas"][code] = _row(ms[0])
        except Exception as e:
            print("kalshi", s, e)
        time.sleep(0.35)
    for code, s in MONTHLY.items():
        try:
            ms = [m for m in c.markets(series_ticker=s, status="open") if m.get("strike_type") in ("greater", "greater_or_equal")]
            if ms:
                ms.sort(key=lambda m: m.get("floor_strike") or 0)
                out["monthly"][code] = [{"inches": m.get("floor_strike"), **_row(m)} for m in ms]
        except Exception as e:
            print("kalshi", s, e)
        time.sleep(0.35)
    return out


# market families a traveller might hedge with, and one example series each to check what's open today
FAMILIES = [
    ("snow", "Snow on Christmas Day, by city", ["KXSNOWXMASCHI", "KXSNOWCHRISTMAS"]),
    ("bigsnow", "Monthly snowfall ladders and 8+ inch snow days", ["KXCHISNOWM", "KXMSPDAILYSNOW"]),
    ("rain", "Will it rain today, 70+ cities", ["KXRAIN"]),
    ("freeze", "Daily low temperature, by city", ["KXLOWTCHI"]),
    ("wind", "Highest wind speed this week, by city", ["KXWINDSPEEDCHI"]),
    ("airport", "Cancellations and delays at one airport", ["KXFLIGHTORD", "FLIGHTORD", "KXJFKFLYCAN"]),
    ("nation", "US flight cancellations this week", ["KXUSFLYCAN"]),
    ("oil", "WTI crude oil price, daily", ["KXWTI"]),
    ("tsa", "TSA passenger screenings, daily and weekly", ["KXTSAD", "KXTSAW"]),
]


def open_families() -> dict:
    """{family: {label, open: n markets open now, example: {title, mid}}}"""
    c = kalshi.KalshiClient()
    out = {}
    for key, label, series in FAMILIES:
        n, ex = 0, None
        for s in series:
            try:
                ms = c.markets(series_ticker=s, status="open")
            except Exception:
                ms = []
            n += len(ms)
            if ms and not ex:
                r = kalshi.market_row(ms[0])
                ex = {"series": s, "title": ms[0].get("title"), "label": r["label"], "mid": r["mid"]}
            time.sleep(0.3)
        out[key] = {"label": label, "open": n, "example": ex}
    return out
