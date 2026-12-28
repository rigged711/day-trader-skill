# Momentum's method: the old rules (retired)

> **Read this first (December 28, 2026 audit).** The profits on this page are wrong. Don't trade these rules with money.
>
> - **The A+ long has no edge.** The backtest dropped every trade whose entry candle also hit the stop, instead of counting it
>   as a loss. Replayed tick by tick, the 2024-26 result is **-0.08R a trade (178 trades, -13.3R)**, not +0.33R.
> - **The stock list left out delisted stocks.** It missed 46% of 2025's big gap-ups and 22% of 2026's.
> - **The bot's own paper record lost 24%** (16 trades, 25% winners, profit factor 0.35).
> - **Sizes were too big.** The short put about 4% of the account at risk a trade. The limit is now 0.5%.
> - What replaced it, with every result and how to run the paper trader: [../bot/README.md](../bot/README.md) and
>   [../bot/REPORT.md](../bot/REPORT.md).
>
> Everything below is kept as a record of what was tested. Its numbers come from before the fixes.

This is the outcome of 47 rounds of tests, about 30,000 versions, on 1-minute bars from Jan 2024 to Dec 2026
(Alpaca, all US exchanges). Every rule was chosen on 2024-25 and then checked on 2026.
All results use the stock lists as they really were each day (unadjusted prices and volumes, SEC share counts
filed at the time), which is what the bot sees live. See round 21 in [METHOD.md](METHOD.md).
The full research log is in [METHOD.md](METHOD.md). The live results page is the dashboard artifact.

## The best version (round 35)

One account, two trades a day at most: Momentum's A+ long in the first hour and the 10:00 short.

**Before 9:30: the list.**
- Top gainers up 60% or more from yesterday's close.
- Yesterday's close $1-20.
- At least 500,000 shares traded today.
- Chart each on 1-minute candles, extended hours on, with EMA 9, 20, 50 and VWAP.

**Long, 9:30-10:30 (the A+ setup).**
1. **Trend:** 9 EMA > 20 EMA > 50 EMA, and the last candle closed above the 9 EMA.
2. **Flush:** a candle dips under the previous candle's low and under the 9 EMA, but stays above the lowest low of
   the 10 candles before it.
3. **Strong control:** the buy price is at least 10% above VWAP. Only the first setup on each stock.
   For a prop account, also: **busy stock**, at least $40M traded since 4:00 (VWAP x shares traded). Same total
   profit with a quarter fewer trades, so a better average trade (round 47).
4. **Buy:** a buy-stop-limit waiting at the higher of the previous candle's low and the 9 EMA, plus 1 cent (limit 5
   cents above), good for the next 3 candles. If it gaps past the limit, let it go (round 44). Cancel it if price makes a new low under the flush candle first.
5. **Stop:** 1 cent under the flush candle's low, at most 10% away.
6. **Sell:** everything at 1.5R (entry + 1.5 x risk). Otherwise sell at 3:25 pm. In the tests every trade hit
   the stop or the target within 15 minutes. Option, about as good: move the stop to breakeven at 1R and sell at 2R.
7. **Size:** risk 0.5% of the account at most. Never more than 40% of the account in it.

**Short, from 10:00, 20% of the account.**
1. A 60%+ gapper (prior close $1-20) that opened at $3 or more and is under its pre-market high at 10:00. If several
   qualify, take the one with the most pre-market dollar volume.
2. Short the break of the 9:55-10:00 low. Stop above the high of day, 3% to 25% away.
3. Cover at 2R or 3:25 pm. Only if shares can be borrowed at about 1%.

**Results from $25,000, Jan 2024 - Dec 2026 (`r35.py`, after costs):**

| Version | End | Worst drop | Green days |
|---|---|---|---|
| Long only, 1% risk | $46,704 | -6% | 55% |
| Long only, 2% risk | $72,834 | -13% | 55% |
| Short only | $327,677 | -31% | 61% |
| **Long 1% + short** | **$614,575** | **-28%** | **60%** |
| Long 2% + short | $961,066 | -27% | 60% |

Checked and rejected in rounds 36-43:
- The same long pre-market or at 10:30-11:30: it lost or broke even.
- Filters on the short: each one cut total profit.
- Trailing exits on the long.
- More long trades (30%+ gappers, second setups), risk-based short sizing, and a second short (rounds 39-41).
- Market filters (SPY, IWM, how hot the tape is) and later short times (rounds 42-43).

Read these with care:
- The short makes most of the money, and most of that came in 2026. In the bot's live record its last 13 signals lost 5.4% on average; in the backtest record (to Dec 3) the
  last 13 trades averaged +0.9%.
- The long's 10% VWAP line was set after seeing every year (see round 34).
- Fills are the biggest risk: these are small, fast stocks.
- Paper-trade both for a few weeks before using real money.

## The older rules (the 10:30 long, replaced by the A+ long above)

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

## The long to paper-trade: Momentum's A+ setup (round 31)

From his video "Wait for THIS A+ trading setup", turned into exact rules and tested on every big gapper,
2022-2026. It is the first long that made money in years it wasn't tuned on. The edge is thin and depends on
good fills, so paper-trade it first.

**1. Before 9:30: the list.**
- Open a top gainers scanner.
- Keep stocks up 60% or more from yesterday's close.
- Yesterday's close between $1 and $20.
- At least 500,000 shares traded today.
- Chart each one on 1-minute candles, extended hours on, with EMA 9, 20 and 50.

**2. 9:30 to 10:30: wait for the setup.**
1. **Trend:** 9 EMA above the 20, 20 above the 50, and the last candle closed above the 9 EMA.
2. **Flush:** a candle drops below the previous candle's low and below the 9 EMA, but stays above the lowest low
   of the 10 candles before it (still a higher low).
3. Only the first setup on each stock. If you miss it, let it go.
4. **Strong control (round 34):** only take it if the buy price is at least 10% above VWAP (VWAP from 4:00 am,
   extended hours). Example: VWAP $4.00, so buy only at $4.40 or higher.

**3. The buy and the stop.**
1. **Buy** when price trades back above the higher of the previous candle's low and the 9 EMA, plus 1 cent,
   within the next 3 candles.
2. If it makes a new low under the flush candle first, skip it.
   - Have the order waiting: a buy-stop-limit at the reclaim level, limit 5 cents above. Don't wait for the
     candle to close. Buying at the reclaim candle's close turned the edge into a loss in the tests (round 33),
     even when that candle had more volume than the flush.
3. **Stop:** 1 cent under the flush candle's low. Skip the trade if that's more than 10% away.

**4. The exit.**
- Sell everything at 1.5R: entry + 1.5 x (entry - stop).
- If neither the stop nor the target is hit, sell at 3:25 pm.

**5. Size.**
- Risk 1% of the account a trade: shares = (1% of account) / (entry - stop).
- Never put more than 40% of the account in one stock.
- Use limit orders.

**Example: YSXT, Friday Dec 11 (a pre-market trade; the tested rule trades 9:30-10:30 only).**
- The flush came at 8:12 (low $4.28) and price was bought back at 8:13.
- Buy $4.40, stop $4.27, risk $0.13. Target $4.60.
- In a $25,000 account, risk $250, which is 1,923 shares ($8,460, 34% of the account).
- It hit $4.60 at 8:14 and ran to $5.20.

| Year | Trades | Avg trade after costs |
|---|---|---|
| 2022 (thin data) | 13 | +2.63% |
| 2023 (thin data) | 28 | -1.21% |
| 2024 | 137 | +0.31% |
| 2025 | 222 | +1.00% |
| 2026 (not used to choose the rules) | 245 | +0.65% |
| All | 645 | +0.66% (about +0.15R), 50% winners |

**With the 10%-above-VWAP rule (round 34), 1.5R target, after costs:**

| Period | Trades | Avg trade | Winners |
|---|---|---|---|
| 2022-23 (thin data) | 15 | +0.47R | 53% |
| 2024-25 | 108 | +0.33R | 56% |
| 2026 | 91 | +0.33R | 54% |

- Every year 2022-2026 was positive.
- $25,000 at 1% risk a trade: $46,768 over 2024-2026, worst drop -7%. At 2% risk: $73,180, worst drop -13%.
- About 1 trade a week.
- With 0.5% worse fills each way it still made +0.12R a trade.
- The 10% line was chosen after seeing all the years. What makes it believable is the pattern: the further above
  VWAP, the better, in every period. Paper-trade it to confirm.
- The last 8 signals (Oct 23 - Dec 1, 2026) had 2 winners.

The numbers below are for the setup without the VWAP rule.

**What to expect.**
- $25,000 at 1% risk a trade: $56,263 over 2024-2026, worst drop -18%. 2026 alone: $32,824.
- About 4 trades a week, sometimes 2-4 on the same morning.
- Costs used: 0.3% each way. With 0.2% worse fills each way the average falls to +0.26%; with 0.5% worse it
  loses money.
- The week of Dec 7-11, 2026 had three signals (VEEA, SMX, CODX), and all three lost.
- The bot can't run this live, because the free data plan is 15 minutes behind. Do it by hand.

## The older 10:30 long (replaced by the A+ setup above)

### Your day with the 10:30 long, in five steps

Check the hot filter first (`bot.py status`). On Saturday, Dec 12, 2026 it was **OFF**: the last 10 long signals
added up to -40.8%. That means no real long trade until it turns back on. Follow the steps on paper anyway.

1. **The night before:** run `python3 bot.py status`. The first line says `Hot filter: ON` or `OFF`. OFF means
   paper only.
2. **9:30 to 10:30:** open a 5-minute chart of each watchlist stock, with extended hours on. Add VWAP, EMA 9,
   EMA 20 and EMA 50. Don't buy yet.
3. **10:31:** run `python3 bot.py long`. It names the stock and prints TAKE or SKIP with the reason.
   SKIP means do nothing: no exceptions, and don't pick another stock. TAKE means buy at once with at most 10% of
   your account, and place the stop it prints right away.
4. **If you bought:** at the "sell half" price (+20%), sell half and move the stop to your buy price. After that,
   raise the stop to the lowest price of the last 15 one-minute candles, never lower. Sell the rest at 3:25 pm.
5. **After 4:00 pm:** run `python3 bot.py record` (keeps the hot filter up to date), then `python3 bot.py screen`
   (the next day's watchlist). Write down what happened.

The full rules and the evidence for and against them are in the next section.

### The 10:30 long, step by step

**Read this first.** Nothing here can promise a profit. On a fresh test (2022-23, data none of the research had
touched), this long lost money: -1.9% a trade in 2022 and -2.5% in 2023. It also lost in 2025 (-2.1%). It made
money in 2024 (+4.9%) and 2026 (+3.4%). Over all five years it averaged +2.0% a trade after costs (196 trades,
52% winners), but most of that came from two years. Paper-trade it until it shows a profit over at least 30
trades, then start small.

**1. The night before (after 4:00 pm ET).**
1. Find every stock that closed between $1 and $20.
2. Keep those that traded at least 5M shares, and at least 2x their 20-day average volume.
3. Keep those with under 20M shares outstanding and a market cap under $2B.
4. Rank them by where they closed in the day's range, (close - low) / (high - low). Closest to the high goes first.
5. Or run `bot.py screen`, which does all of this.

**2. At 10:30 am: pick the one stock.**
1. Go down the list from the top. Take the first stock whose 10:29 price is above its 9:30 open (a green first hour).
2. That is the day's signal. Only that one: if it fails a check below, there is no trade today. Skipping down
   to the next stock tested worse.

**3. Three checks before buying.**
1. **VWAP:** on a 5-minute chart, the 10:25 candle closed above VWAP (VWAP starting at 9:30).
2. **EMAs:** on the same 5-minute chart, with pre-market included, the 9 EMA is above the 20 and the 20 is above the 50.
3. **Hot filter:** add up the results of the last 10 signals (step 2, traded or not). Trade only if the total is
   above zero. The bot keeps this record (`bot.py record`, `bot.py status`).

**4. The trade.**
1. Buy at 10:31.
2. Set the stop right away at the lowest price from 9:30 to 10:30, but never more than 20% below your entry.
3. If it reaches +20% from your entry, sell half and move the stop on the rest up to your entry price.
4. After that, keep raising the stop to the lowest low of the last 15 one-minute candles. Only up, never down.
5. Sell whatever is left at 3:25 pm. Never hold overnight.

**5. Size and your own rules.**
- The backtest used 40% of the account a trade. Start with 10% or less: in 2022-23, 40% a trade took $25,000
  down to $17,500.
- Expect about 1 trade every 1-2 weeks, about half of them losers. The average win was +10.4%, the average loss
  -7.0%, and the worst was -22% (a gap through the stop). Losing streaks of 8 happened.
- Under $25,000 in a margin account, US rules allow 3 day trades in 5 business days. In a cash account, wait for
  the money to settle (1 business day) before reusing it.
- If you're behind after 20 real trades, stop and re-check.

| Year | Trades | Avg trade after costs |
|---|---|---|
| 2022 (fresh test) | 18 | -1.9% |
| 2023 (fresh test) | 19 | -2.5% |
| 2024 | 75 | +4.9% |
| 2025 | 31 | -2.1% |
| 2026 | 53 | +3.4% |
| All five years | 196 | +2.0% |

$25,000 at 10% a trade over all five years: $36,677, worst drop -10%. At 40%: $96,282, worst drop -35%.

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
- From his Dec 12 videos (round 33), as filters on the A+ setup or as setups of their own:
  - his "3 questions" (above VWAP, room to the high of day, a lighter-volume flush);
  - a stop under the higher low with a smaller size;
  - a reversal at the open;
  - a squeeze into the open.

His Level 2 and Time & Sales confirmation can't be tested without order-book history.

## Read before trading it

- **Sizing:** chosen on 2024-25, it hit the 60% ceiling of the grid. 40% is a deliberate step back.
  Positions above about $50k are hard to fill in these stocks.
- **Drawdowns are deeper than first thought:** -40% for the full version once the price fix is in. The long alone
  fell 35%. Expect long losing stretches.
- **Fresh test, 2022-23:** the short held up (+5.2% and +4.0% a trade). The long lost (-1.9% and -2.5%).
- **Data reuse:** 2026 has been looked at in many rounds, so it is no longer a clean test.
- **Not modeled:** delisted stocks, shares that can't be borrowed, and halts.
- **Next step:** paper-trade it live.

## Run the bot (signals only, never places orders)

**The A+ long, live (`aplus_live.py`).** It runs on the free plan: the movers screener for the list and the
real-time IEX feed for the 1-minute bars. From 9:30 to 10:30 ET it prints each setup with the exact buy-stop, limit,
stop, target and share count, then follows the order. It never places one.

```
ALPACA_HDR=/path/to/alpaca.hdr python3 research/momentum/aplus_live.py --account 25000
ALPACA_HDR=/path/to/alpaca.hdr python3 research/momentum/aplus_live.py --replay 2026-10-26 --symbols CLRO
```

**On TradingView (`aplus.pine`).** Paste it into the Pine Editor and add it to a 1-minute chart with extended hours
on. It draws EMA 9/20/50 and VWAP, marks each A+ setup with the buy-stop, stop and target, and can send an alert.

IEX sees part of the volume, so the tool catches about 80% of the setups. On the ones it catches, the backtest held
up: +0.31R a trade on 2024-25 and +0.59R on 2026, filled on the full market with the 5-cent limit (round 44).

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

`bot.py` is retired: on the free plan full-market prices are 15 minutes late, so it could never act at 10:00 or 10:30. It
only replays past days now. Both tools keep their files in `~/momentum_paper` (set `MOMENTUM_BOT` or `MOMENTUM_PAPER` to change it).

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
