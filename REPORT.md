# Can any prediction market hedge a cancelled flight?

**Short answer: not there yet, but the pieces are showing up.** Travel insurance covers a flight directly. Prediction markets don't trade on your flight, only on things near it. We tested every kind of question that Kalshi trades and that plausibly moves with cancellations.

## Setup

- **Flights:** 951,727 flights between 32 major US airports in Jan, Feb, Nov and Dec of 2022 and 2023 (BTS on-time data). 2.9% were cancelled.
- **Weather:** NOAA daily records at each airport station.
- **The test:** for each flight, would a bet on the question have paid that day, and was the flight cancelled?
- **The score: "protects you, per $100".** Put $100 on the bet: this is how much of it pays out on the day your flight is actually cancelled.
  - It assumes the bet is bought at a fair price, meaning the share of days it historically paid.
  - A perfect hedge returns about $100.
  - Everything else the bet pays out lands on days you flew fine. That money is a side bet, not protection.

## Results (all routes; weather at the destination)

| Bet on | Pays on | Catches this share of cancellations | Protects you, per $100 | Open on Kalshi this week |
|---|---|---|---|---|
| 3+ inches of snow | 1 in 100 flights | 11% | $29 | yes (monthly ladders, 8-inch snow day) |
| The airport cancels 10%+ of flights that day | 8 in 100 | 64% | $24 | no |
| 5%+ of all US flights cancelled that day | 15 in 100 | 73% | $14 | no |
| Any snow | 9 in 100 | 31% | $10 | yes (Christmas Day, 24 cities) |
| Gusts of 35 mph+ | 3 in 100 | 8% | $10 | yes (weekly max wind, 4 cities) |
| Low of 20°F or colder | 15 in 100 | 41% | $8 | yes (daily lows) |
| Rain | 33 in 100 | 55% | $5 | yes (daily, 70+ cities) |
| Oil price jumps 2%+ (control) | 13 in 100 | 21% | $5 | yes (daily WTI) |

## What it means

1. **Weather is a weak proxy.** Snow makes a cancellation several times more likely. But a bet on any snow only catches about a third of cancellations, and most of its payouts land on days you flew fine.
2. **The closer the question is to your flight, the better the hedge.** "Will my airport cancel 10% of its flights?" catches two thirds of cancellations. It's the best real hedge here, and Kalshi only lists it occasionally (FLIGHTORD, KXJFKFLYCAN). Big snowstorms return more per dollar but miss nearly 9 in 10 cancellations.
3. **Oil is noise.** Fuel prices change what tickets cost, not whether your flight leaves.
4. **Timing matters.** The Christmas snow markets pay on December 25 only. This test is generous because it checks the day you fly.
5. **For comparison,** travel insurance averages about 5.9% of trip cost ([NerdWallet](https://www.nerdwallet.com/article/travel/how-much-is-travel-insurance)).

## Where this is going

The most promising contract is airport-level cancellations, and it's exactly what's missing most weeks. If prediction markets broaden into delays and cancellations airport by airport, this kind of hedge gets a lot more realistic.

## Caveats

- Two winters of data.
- Fair prices, not real ones: real markets add a margin.
- The airport-cancellation indicator includes your own flight. With hundreds of flights per airport-day, that has little effect.
- Not investment advice.

Reproduce: `python -m hedge.hedges`.
