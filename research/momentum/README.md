# Momentum's method: the best version found

This is the outcome of 21 rounds of tests, about 30,000 versions, on 1-minute bars from Jan 2024 to Dec 2026
(Alpaca, all US exchanges). Every rule was chosen on 2024-25 and then checked on 2026.
All results use the stock lists as they really were each day (unadjusted prices and volumes, SEC share counts
filed at the time), which is what the bot sees live. See round 21 in [METHOD.md](METHOD.md).
The full research log is in [METHOD.md](METHOD.md). The live results page is the dashboard artifact.

## The rules

**Each night: Momentum's screener.** Price $1-20. Volume at least 5M and at least 2x the 20-day average. Under 20M
shares outstanding (SEC). Market cap under $2B. Rank by how close each stock closed to its high.

**Long at 10:30, 40% of the account.**
1. Take the top pick whose first hour (9:30-10:30) closed green. Buy at the 10:31 open.
2. Stop at the first-hour low, at most 20% away.
3. Sell half at +20%, then trail the rest under the last 15-minute low. Close everything by 15:25.
4. **Hot filter:** trade only while the last 10 long signals, taken or not, are net positive.
5. **His VWAP and EMA rule:** trade only if the 10:25 five-minute bar is above VWAP (from 9:30), with the
   9 EMA > 20 EMA > 50 EMA on 5-minute bars.

**Short from 10:00, 20% of the account.**
1. Look for a gap of 60%+ from a prior close of $1-20 that opened at $3 or more and is under its pre-market high at 10:00. If several
   qualify, take the one with the most pre-market dollar volume.
2. Short the break of the 9:55-10:00 low.
3. Stop above the high of day at entry, 3% to 25% away.
4. Cover at 2R or 15:25.
5. Only take it if shares can be borrowed, at about 1%.

## What each part adds

Average trade after costs (0.3% a side, plus 1% borrow on shorts):

| Step | 2024-25 | 2026 |
|---|---|---|
| Screener, every pick, open to close | +0.05% | -0.88% |
| Top pick at 10:31, half at +20% and trail, hot filter | +1.32% (126 trades) | +2.12% (92) |
| + his VWAP and 9/20/50 EMA rule | +3.59% (63) | +5.32% (52) |
| Short, 9:45 version | +1.12% (324) | +3.27% (204) |
| Short, reworked (10:00, 60% gap, $3+) | +2.16% (208) | +4.83% (128) |
| Fix: real (unadjusted) prices, long | +2.22% (100) | +3.41% (53) |
| Fix: real (unadjusted) prices, short | +3.71% (206) | +6.14% (104) |

The rows above the fix used split-adjusted prices, which let in stocks that really traded under $1. The last two
rows are the current rules on the corrected lists.

## Results from $25,000, Feb 2024 to Dec 2026

| Version | Ends at | Worst drop |
|---|---|---|
| Long 40% + short 20% | $1.33M | -40% |
| Same, no position above $50k | $655k | -33% |
| Long leg alone | $113k | -35% |
| Short leg alone | $294k | -31% |

Stress tests:

| Test | Ends at | Worst drop |
|---|---|---|
| +0.5% slippage a side | $405k | -50% |
| 3% borrow | $407k | -53% |
| Without the 20 best trades | $198k | -53% |

Any 6 months (20,000 simulated stretches): typical result $49k. 4% chance of losing money, 48% chance of
doubling, and $250k almost never (0.02%).

## What did not work

These were tested as entries and none held up on 2026. Two of them helped only as filters:

- Momentum's three setups.
- His VWAP and 9 EMA pullbacks.
- The VWAP-flip short.
- His "one candle" stop-run reclaim.
- Pre-market buying.
- Gap-and-go.
- Machine-learning pick models.
- Re-tuning every quarter.
- A hot filter on the short.
- Tighter short stops.
- Adding to the long on a break of the 10:30 high (helped on adjusted prices, failed 2024-25 on real ones).
- A second long the same day.
- A downtrend short (red, below VWAP, 9 < 20 < 50).

His Level 2 and Time & Sales confirmation can't be tested without order-book history.

## Read before trading it

- **Sizing:** chosen on 2024-25, it hit the 60% ceiling of the grid. 40% is a deliberate step back.
  Positions above about $50k are hard to fill in these stocks.
- **Drawdowns are deeper than first thought:** -40% for the full version once the price fix is in. The long alone
  fell 35%. Expect long losing stretches.
- **Data reuse:** 2026 has been looked at in many rounds, so it is no longer a clean test.
- **Not modeled:** delisted stocks, shares that can't be borrowed, and halts.
- **Next step:** paper-trade it live.

## Run the bot (signals only, never places orders)

Run it from a folder outside the repo; its record goes in `./trader/momentum_bot.json`.

```
export APCA_API_KEY_ID=...  APCA_API_SECRET_KEY=...     # Alpaca market data (free plan)
export SEC_USER_AGENT="your-name your-email"             # SEC asks for a contact in the User-Agent
python3 path/to/research/momentum/bot.py backfill --days 40   # seed the hot-filter record
python3 path/to/research/momentum/bot.py screen               # each night after the close
python3 path/to/research/momentum/bot.py short                # at or after 10:01
python3 path/to/research/momentum/bot.py long                 # at or after 10:31
python3 path/to/research/momentum/bot.py record               # after the close
python3 path/to/research/momentum/bot.py status
```

The bot reproduces the backtest's trades. Over the last 40 sessions, every trade both of them took has the same
result. To act on a signal, use /trader-risk and /trader-broker, which ask for your yes and default to paper trading.

## Files

| File | What it does |
|---|---|
| `bot.py` | The rules above, day by day. |
| `../backtest/mom1m.py` | The 10:30 long on 1-minute bars. |
| `../backtest/r11.py` | The reworked short. |
| `../backtest/r12b.py` | The VWAP/EMA filter. |
| `../backtest/r16.py` | The last short checks. |
| `../backtest/pit.py`, `r21.py` | Point-in-time stock lists, and the final rules re-run on them. |
| `../backtest/robust.py` | Stress tests and odds. |
| `../backtest/page_final2.py` | The page's data. |
| `../backtest/fetch_alpaca.py`, `fetch_pm.py` | Download the data. |
