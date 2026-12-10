# Can You Hedge Your Flight Home?

### ▶ [Open the interactive dashboard](https://lshteynblik3.github.io/kalshi_flight_hedging/)

Pick any two of 32 US airports on the map to see cancellation odds, how well each Kalshi market would have hedged, and what it costs. No install needed. [Watch the film full-screen](https://lshteynblik3.github.io/kalshi_flight_hedging/web/#video).

A Christmas lesson in hedging, told through a Georgia Tech student flying home from Atlanta. I fly home to San Juan, where it never snows, so this isn't my problem. But for a lot of my friends, snow decides whether they're home for Christmas.

![film](docs/film.jpg)

Kalshi doesn't sell a contract on your flight. It does sell contracts on the **weather**: "Will it snow at O'Hare on Christmas Day?", monthly snowfall ladders for a dozen cities, and sometimes airport delay and cancellation counts. So can a student hedge a cancelled flight by betting on the snow that causes it?

The repo answers with real data: **every flight from Atlanta to 30 snow-prone cities over the winters of 2022 and 2023, matched to the snow that fell at the destination that day.**

## The three lessons

**1. Basis risk: you can only bet on the cause, not on your flight.**
One inch of snow at the destination makes an Atlanta flight about 11× likelier to be cancelled (12.5% vs 1.1%). But **73% of all cancellations happened on days with no snow** (crews, mechanical problems, storms somewhere else in the network). On the Atlanta–Chicago route with an "any snow" contract, the hedge would have paid for 51% of cancellations and missed the other 49%.

| ATL→ORD, winters 2022–23 | Snow that day | No snow |
|---|---|---|
| **Cancelled** | 33 (hedge pays) | 32 (you lose, hedge pays $0) |
| **Flew** | 585 (hedge pays anyway) | 3,082 |

Where it snows matters as much as how much. One inch cancels **49% of flights to Washington National and 34% to Charlotte, but only 3% to Denver**. Cities that rarely see snow aren't equipped for it.

**2. Timing risk: the market pays on the wrong day.**
The city contracts settle on Christmas Day or on the whole month. A student flies on Dec 20. A blizzard on the 20th pays nothing if the 25th is clear, and the monthly contract can pay for snow that falls after you've landed.

**3. The price tag: insurance has a premium.**
Covering a $400 cancellation takes 400 contracts. At 29¢, that's $116, against an expected loss of about $7 (a 1.7% chance × $400). You'd pay roughly 17× your expected loss to cover about half the ways your trip goes wrong.

**I tested more than snow.** See [REPORT.md](REPORT.md): 8 kinds of market questions on 951,727 flights between 32 airports. The closer the question is to your flight ("will my airport cancel 10% of flights?"), the better it hedges, and those markets are rarely open.

**The takeaway:** prediction markets hedge the storm, not your flight. They make sense when the loss is big and closely tied to the weather (a ski resort, a snow-removal company, an airline). For a $400 ticket, the better hedges are boring: the 7am flight, a nonstop, and a card with trip-delay coverage.

## What's in the repo

```
hedge/data.py      downloads winter flights (BTS on-time records) + NOAA daily snowfall per airport
hedge/stats.py     the 2x2 per route, coverage, hedge math (the Atlanta film)
hedge/hedges.py    every route between 32 airports x 8 kinds of market question (snow, rain, cold, wind, airport and US cancellations, oil)
hedge/markets.py   live Kalshi prices + which market families are open right now
hedge/build.py     -> web/data.json
web/index.html     the film (add #video), a clickable any-route explorer, and the report
web/render_video.js  frame-by-frame MP4 export
```

```bash
pip install -r requirements.txt
python -m pytest -q
python -m hedge.data          # ~80 MB of flights + weather station files
python -m hedge.build         # stats + live Kalshi prices
cd web && python -m http.server 8780      # open http://localhost:8780
node render_video.js --out hedge-your-flight-home.mp4 --seconds 25 --fps 30   # needs playwright + ffmpeg
```

The stats for 1-inch and 3-inch snow thresholds are in web/data.json too, if you want to explore how the "strike" changes the hedge.

## Data

- **Flights:** US DOT BTS Reporting Carrier On-Time Performance, Jan–Feb and Nov–Dec of 2022 and 2023 (via a public mirror on Hugging Face, NunoBatista/bts-ontime-2022-2023).
- **Weather:** NOAA GHCN-Daily station at each airport, daily snowfall.
- **Markets:** Kalshi public API (no key). These series settle on the same airport stations.

Not investment advice. Prediction markets can lose you money.
