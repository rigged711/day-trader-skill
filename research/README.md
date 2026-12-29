# Research: backtests of day-trading strategies

Every strategy idea gets the same honest test before anyone risks money on it:
real bars, realistic fills (enter at the next bar's open or a buy-stop, never the
close you just saw), costs on every trade, and a fair split: rules are picked on
the first half of the data and graded on a second half they never saw.

Not financial advice. A strategy that passes here can still lose money live.

## Layout

```
research/backtest/   the data downloaders and every test (shared helpers in events.py)
research/bot/        START HERE. The audited rebuild: clean data, 24 ideas tested in seven rounds, the three
                     that now trade on paper, their dashboard and their pass/fail rules
research/momentum/   Momentum's method (@KevOfMomentum), kept as a record. Retired: the audit
                     in research/bot/REPORT.md found its long has no edge
```

## How to run

Python 3.8+, `numpy`; `scikit-learn` only for `learn.py` and `inplay.py`. Data is
downloaded into `research/backtest/` and ignored by git (about 1 GB in all). Run
from `research/backtest/`:

| Step | Script | What it does |
|---|---|---|
| 1 | `fetch.py` | Nasdaq Trader universe (~5,900 stocks), 3-month daily screen, 60 days of 5-minute bars for the ~1,950 liquid ones -> `data/` |
| 2 | `fetch_small.py` | 60 days of 5-minute bars with pre-market for ~1,100 small caps -> `small/` |
| 3 | `fetch_1h.py`, `fetch_1h_rest.py` | ~730 sessions of hourly bars for every stock -> `h1/` |
| 4 | `daily_build.py` | hourly -> `daily3y.json` (open, 10:30, 15:30, close, volume, high, low) plus SPY, QQQ, IWM |
| 5 | `sec_shares.py` | SEC shares outstanding for every company by quarter -> `sec/` (needs a User-Agent with a contact) |

Then any test: `bt.py` + `report.py`, `events.py` + `learn.py`, `inplay.py`, `fade.py`,
`h1test.py`, `scalp.py`, `sweep.py` + `sweep_report.py`, `anomalies.py`, `gapshort5.py`.
Momentum's: `python3 ../momentum/screener.py`, `../momentum/setups.py`, `../momentum/combo.py`.

Hosts needed: query1/query2.finance.yahoo.com, www.nasdaqtrader.com, data.sec.gov, www.sec.gov.

## Results (December 2026)

About 1,300 rule and exit combinations tested. None has a reliable edge after costs.

| Round | Data | Combos | Held up |
|---|---|---|---|
| Large-cap classics: opening-range breakout, gap-and-go / fade, ride or fade the morning move, VWAP stretch, last-half-hour momentum (`bt.py`) | 5m, 1,853 stocks, 59 sessions | 108 | 0 |
| Small-cap ignition (new high on a volume spike), rule filters and a gradient-boosted model (`events.py`, `learn.py`) | 5m, 985 small caps | ~200 | 0 |
| Small caps in play, long and short, 612 rules + model (`inplay.py`) | 5m, 64,724 snapshots | ~620 | 1 (spike fade) |
| The spike fade (short a 3x-volume small cap up 5% in an hour, cover 60 min later) over 3 years (`h1test.py`) | hourly, 1,966 stocks, Feb 2024 - Dec 2026 | 9 | 0: -0.57%/trade, 4 of 12 quarters profitable, worst trade -180% |
| Small-cap break rules with take-profit / stop / time-stop grid (`scalp.py`) | 5m | 180 | 0 |
| Liquidity sweeps and ATR exhaustion (`sweep.py`) | 5m, 2,936 stocks | 92 | 0 |
| Momentum's three setups (`momentum/setups.py`) | 5m, 2,936 stocks | 40 | 0 |
| Documented anomalies, 2026 held out (`anomalies.py`) | daily from hourly, 3 years | 13 | see below |

What keeps showing up: **before costs, the average trade of almost every rule is about
zero.** What a 5-minute chart shows is already priced in by the time the bar closes, and the
spread is charged on every trade.

The one lead still open: **shorting the day's biggest gap-ups** among liquid stocks. It looked
strong on hourly data (+58 bps/day in the 2026 holdout), but (1) half of it comes in the first
five minutes, which is hard to capture; (2) on 5-minute bars with a realistic 9:35 or 9:45
entry it lost 70-180 bps a trade in a rising market and made money in a falling one; and (3) the
re-run on the full 5,681-stock universe made it look even better (+217 bps/day in 2024-25, +92 in
2026, Sharpe near 10). A simple public rule with a Sharpe near 10 is almost always a data artifact,
here most likely the 9:30 opening print, which a real order rarely gets. Treat it as unproven until
it passes on bars where the entry can actually be filled.

Things that do hold in the data: the index's gains came overnight, not during the day
(SPY close-to-open +28% over 2024-25, open-to-close -7%), and SPY's last-half-hour momentum
lost money in both periods.

## Known biases

- Survivorship: only stocks listed today. Delisted stocks (often ones that collapsed) are missing.
- Yahoo serves 5-minute bars for 60 days only, so intraday tests cover one market regime.
- Bars are not ticks: fills inside a bar are approximated; when a stop and a target are both
  inside one bar, the stop is counted.
- Shorting costs (borrow fees, locates, the short-sale restriction) are not modeled.

## 1-minute data from Alpaca (2024-2026)

`fetch_alpaca.py` and `fetch_pm.py` download SIP bars from Alpaca's market data API into `research/backtest/alp/` (ignored by git). They read the two key headers from a file named by the `ALPACA_HDR` environment variable, one `Header: value` per line, kept outside the repo; no key is stored in this repository. `m1test.py` builds the 1-minute stock-day table, `m1grid.py` tests regular-session entries, and `pretest.py` tests buying in the pre-market on a universe chosen only from what was visible at the time.
