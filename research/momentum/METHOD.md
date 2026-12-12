# Momentum (@KevOfMomentum / momentum.official): the method, as exact rules

Source: the user's TikTok video (3 setups) and X thread (5-filter screener). Kept separate
from every other strategy tested. Each rule below is how the backtest codes it; where his
wording was vague, the choice made is noted so it can be tuned.

## 1. Nightly screener (5 filters, run after the close; finviz.com in his routine)
| # | Filter | Coded as |
|---|---|---|
| 1 | Price under $20 | close of day t < $20 (and >= $1) |
| 2 | Relative volume over 2x | volume_t / 20-day average volume >= 2 |
| 3 | Over 5M shares traded today | volume_t >= 5,000,000 |
| 4 | Float under 20M | SEC shares outstanding < 20M, as filed >= 14 days before t (float <= shares out, so stricter) |
| 5 | Market cap under $2B | close_t x shares outstanding < $2B |
Picks are traded the NEXT session (day t+1).

## 2. The three setups (long only, 5-minute bars, flat by 15:55)
**VWAP reclaim.** Price was below VWAP (2 of the prior 3 bars closed under it); a strong green
bar closes above VWAP (body >= 1.5x the average of the prior 10 bodies, volume >= 1.5x
average bar). Within 6 bars price dips to VWAP / 9 EMA (low within 0.2%) and holds (close
at or above it) = the "manipulation candle". Entry: buy-stop at its high (within 3 bars).
Stop: its low.

**Supply -> demand.** A past supply level (prior-day high, or an earlier high of day) is
broken by a green bar on >= 2x average volume. Within 12 bars price comes back to the
level (low within 0.3%), closes above it, with a bottoming tail (lower wick >= half the
bar's range). Entry: buy-stop at that bar's high. Stop: its low.

**Coiled breakout.** Price ran up (>= 2 average bar ranges in the 6 bars before), then a
shelf of 4-6 bars with a tight range (<= 1.5 average bar ranges) on falling volume; a bar
closes above the shelf high on >= 2x the shelf's average volume, with room above (no
prior-day high within 2R). Entry: next bar open. Stop: shelf low.

Exits tested: 1R, 2R, 3R, +10%, +20%, hold to 15:55.

## 3. Results so far
| Test | Data | Result |
|---|---|---|
| Setups on ALL stocks | 5m, 60 sessions, 2,936 stocks | 0 / 40 setup-exit combos positive in either half. Large caps -0.05 to -0.14%/trade, small caps -0.14 to -0.52% (5 / 20 bps a side) |
| Screener alone, next day | daily from hourly, 5,681 stocks, 2024-2026 | 2,257 picks (513 stocks, 3.6 a day). Buy open->close: 2024-25 +0.05% avg, median -2.5%; 2026 holdout -0.88%, median -1.5% (30 bps a side). Buy open, sell 10:30: -1.3% / -1.5% (t -2.9 / -4.5). Hold overnight into the next open, 2026: -3.9% (t -6.0) |
| Does each filter help? | same | Yes, relatively: dropping the float, relative-volume or 5M-volume filter each makes next-day results worse (e.g. no rvol filter: -1.8% a day in both periods). The filters find stocks that move (next-day high median +7.6% over the open) but they move both ways (low median -8.7%) |
| Screener + setups next day | 5m, 60 sessions | 76 trades; pooled -1.3%/trade, 30% wins. HOD break on picks +1.9% at 1R (n=30, not significant) |

## 4. Open questions / what would test it properly
- 60 days of 5-minute bars gives ~100 screener picks: too few. Years of 5m/1m bars are needed
  (Alpaca's free market-data API has them; the repo already uses Alpaca for paper trading).
- His routine is "process of elimination, pick the setups that fit": some discretion the rules
  cannot capture. A trade log of picks he (or you) actually take would test that part.
- True float (finviz) vs SEC shares outstanding.

## 5. Running it
After the downloads in `research/backtest` (see `research/README.md`):
`python3 research/momentum/screener.py` (nightly screen, next-day results, filter-by-filter controls),
`python3 research/momentum/setups.py` (the three setups on every stock),
`python3 research/momentum/combo.py` (screener picks traded with the setups the next day).
