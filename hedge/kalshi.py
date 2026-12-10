"""Read-only Kalshi market-data client plus helpers to turn a strike ladder
into an implied probability distribution.

Only public market-data endpoints are used, which need no API key.
This module never places orders.

Docs: https://docs.kalshi.com/getting_started/quick_start_market_data
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass

import requests

BASE_URL = "https://api.elections.kalshi.com/trade-api/v2"


class KalshiClient:
    def __init__(self, base_url: str = BASE_URL, timeout: float = 15.0, session=None):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.s = session or requests.Session()

    def _get(self, path: str, params: dict | None = None) -> dict:
        backoff = 1.0
        for _ in range(6):
            r = self.s.get(f"{self.base_url}{path}", params=params, timeout=self.timeout)
            if r.status_code == 429:  # token bucket refills continuously; just wait
                time.sleep(backoff)
                backoff = min(backoff * 2, 30)
                continue
            r.raise_for_status()
            return r.json()
        raise RuntimeError(f"Kalshi rate limit persisted for {path}")

    def series_list(self, category: str | None = None) -> list[dict]:
        params = {"category": category} if category else None
        return self._get("/series", params).get("series", []) or []

    def find_series(self, keywords: list[str], category: str | None = None) -> list[dict]:
        kws = [k.lower() for k in keywords]
        out = []
        for s in self.series_list(category):
            text = f"{s.get('ticker', '')} {s.get('title', '')}".lower()
            if any(k in text for k in kws):
                out.append(s)
        return out

    def markets(self, series_ticker: str | None = None, event_ticker: str | None = None,
                status: str | None = None, limit: int = 1000) -> list[dict]:
        params = {"limit": limit}
        if series_ticker:
            params["series_ticker"] = series_ticker
        if event_ticker:
            params["event_ticker"] = event_ticker
        if status:
            params["status"] = status
        out, cursor = [], None
        while True:
            if cursor:
                params["cursor"] = cursor
            data = self._get("/markets", params)
            out.extend(data.get("markets", []) or [])
            cursor = data.get("cursor")
            if not cursor:
                return out

    def candlesticks(self, series_ticker: str, ticker: str, start_ts: int, end_ts: int,
                     period_minutes: int = 60) -> list[dict]:
        data = self._get(
            f"/series/{series_ticker}/markets/{ticker}/candlesticks",
            {"start_ts": start_ts, "end_ts": end_ts, "period_interval": period_minutes},
        )
        return data.get("candlesticks", []) or []


# ---------------------------------------------------------------- parsing

def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def market_row(m: dict, ts: float | None = None) -> dict:
    """Flatten a market object into one snapshot row (prices in dollars, 0..1)."""
    bid, ask = _f(m.get("yes_bid_dollars")), _f(m.get("yes_ask_dollars"))
    # an empty side of the book shows as 0 bid / 1 ask; treat as missing
    if bid is not None and bid <= 0:
        bid = None
    if ask is not None and ask >= 1:
        ask = None
    mid = (bid + ask) / 2 if bid is not None and ask is not None else None
    return {
        "ts": ts if ts is not None else time.time(),
        "ticker": m.get("ticker"),
        "event_ticker": m.get("event_ticker"),
        "status": m.get("status"),
        "label": m.get("yes_sub_title"),
        "strike_type": m.get("strike_type"),
        "floor_strike": _f(m.get("floor_strike")),
        "cap_strike": _f(m.get("cap_strike")),
        "yes_bid": bid,
        "yes_ask": ask,
        "mid": mid,
        "last": _f(m.get("last_price_dollars")),
        "volume": _f(m.get("volume_fp")),
        "open_interest": _f(m.get("open_interest_fp")),
        "close_time": m.get("close_time"),
        "result": m.get("result"),
        "expiration_value": m.get("expiration_value"),
    }


# ------------------------------------------------- implied distributions

def pav_nonincreasing(values: list[float], weights: list[float] | None = None) -> list[float]:
    """Pool-adjacent-violators: closest non-increasing sequence (weighted LS).

    Thin markets often quote P(X>60) above P(X>57.5); a survival function
    cannot do that, so we repair the ladder before reading it."""
    w = list(weights) if weights else [1.0] * len(values)
    blocks = []  # [mean, weight, count]
    for v, wi in zip(values, w):
        blocks.append([v, wi, 1])
        while len(blocks) > 1 and blocks[-2][0] < blocks[-1][0]:
            m2, w2, c2 = blocks.pop()
            m1, w1, c1 = blocks.pop()
            wt = w1 + w2
            blocks.append([(m1 * w1 + m2 * w2) / wt, wt, c1 + c2])
    out = []
    for m, _, c in blocks:
        out.extend([m] * c)
    return out


@dataclass
class ImpliedDist:
    strikes: list[float]      # ascending thresholds k_i
    survival: list[float]     # repaired P(X > k_i)
    raw: list[float]          # market probabilities before repair

    def prob_above(self, x: float) -> float:
        """Piecewise-linear interpolation of the survival curve."""
        k, s = self.strikes, self.survival
        if x <= k[0]:
            return s[0]
        if x >= k[-1]:
            return s[-1]
        for i in range(len(k) - 1):
            if k[i] <= x <= k[i + 1]:
                t = (x - k[i]) / (k[i + 1] - k[i])
                return s[i] + t * (s[i + 1] - s[i])
        return s[-1]

    def quantile(self, q: float) -> float:
        """x such that P(X <= x) = q (linear between strikes, clipped at ends)."""
        target = 1 - q
        k, s = self.strikes, self.survival
        if target >= s[0]:
            return k[0]
        for i in range(len(k) - 1):
            if s[i] >= target >= s[i + 1] and s[i] != s[i + 1]:
                t = (s[i] - target) / (s[i] - s[i + 1])
                return k[i] + t * (k[i + 1] - k[i])
        return k[-1]

    def mean(self) -> float:
        """Bucket mean using bucket midpoints; tails get half a step beyond."""
        k, s = self.strikes, self.survival
        step = (k[-1] - k[0]) / max(len(k) - 1, 1)
        total = (1 - s[0]) * (k[0] - step / 2)
        for i in range(len(k) - 1):
            total += (s[i] - s[i + 1]) * (k[i] + k[i + 1]) / 2
        total += s[-1] * (k[-1] + step / 2)
        return total


def implied_distribution(rows: list[dict], price: str = "mid") -> ImpliedDist | None:
    """Build an implied distribution from one event's 'Above X' ladder."""
    pts = []
    for r in rows:
        if r.get("strike_type") not in ("greater", "greater_or_equal"):
            continue
        k = r.get("floor_strike")
        p = r.get(price)
        if p is None:
            p = r.get("last")
        if k is None or p is None:
            continue
        vol = r.get("open_interest") or r.get("volume") or 1.0
        pts.append((k, min(max(p, 0.0), 1.0), max(vol, 1.0)))
    if len(pts) < 2:
        return None
    pts.sort()
    strikes = [p[0] for p in pts]
    raw = [p[1] for p in pts]
    weights = [math.log1p(p[2]) for p in pts]  # liquid strikes count more
    return ImpliedDist(strikes, pav_nonincreasing(raw, weights), raw)


# ------------------------------------------------------------- edge math

def kalshi_fee(price: float, contracts: int = 1, rate: float = 0.07) -> float:
    """Taker fee, rounded up to the cent: ceil(rate * C * P * (1-P)).
    Rate varies by series; check kalshi.com/fee-schedule."""
    return math.ceil(rate * contracts * price * (1 - price) * 100 - 1e-9) / 100


def edge_table(model_prob_above, rows: list[dict], min_edge: float = 0.03) -> list[dict]:
    """Compare a model's P(X > k) to the quotes. Positive edge = model thinks
    the side is cheap after fees. Signals only; nothing is traded."""
    out = []
    for r in sorted(rows, key=lambda r: r.get("floor_strike") or 0):
        k = r.get("floor_strike")
        if k is None or r.get("strike_type") not in ("greater", "greater_or_equal"):
            continue
        p = model_prob_above(k)
        yes_ask, yes_bid = r.get("yes_ask"), r.get("yes_bid")
        row = {"ticker": r["ticker"], "strike": k, "model_p": round(p, 3),
               "yes_bid": yes_bid, "yes_ask": yes_ask, "signal": ""}
        if yes_ask is not None:
            row["edge_yes"] = round(p - yes_ask - kalshi_fee(yes_ask), 3)
        if yes_bid is not None:  # buying NO costs (1 - yes_bid)
            no_ask = 1 - yes_bid
            row["edge_no"] = round((1 - p) - no_ask - kalshi_fee(no_ask), 3)
        best = max(row.get("edge_yes", -1), row.get("edge_no", -1))
        if best >= min_edge:
            row["signal"] = "YES" if row.get("edge_yes", -1) >= row.get("edge_no", -1) else "NO"
        out.append(row)
    return out
