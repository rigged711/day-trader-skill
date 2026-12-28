# Paper test: pass or fail

These rules were set before the first live paper trade. Changing the strategy in `paper_config.json` starts a new test.

**This bot has no proven edge.** On its final test, 2025-2026, it made 0.6% in two years while SPY made 29.2% ([REPORT.md](REPORT.md)). The
paper test is for practice and for checking that the bot works. A pass is not a reason to use real money.

## What runs

Three pretend $25,000 accounts trade the same idea (see [README.md](README.md)):

| Account | Trades | Why |
|---|---|---|
| `main` | QQQ, buys only, checks every hour | The pick. This is the one to judge. |
| `test-qqq` | QQQ, buys and shorts, checks every 30 minutes | Gets to 100 trades sooner |
| `test-spy` | SPY, buys and shorts, checks every 30 minutes | Gets to 100 trades sooner |

`main` alone makes about 85 trades a year, so it would take over a year to reach 100. All three together should take about 9 weeks.

## How long

At least **100 trades** across the three accounts **and** at least **6 weeks**. No verdict before both.

## Stop at once if any of these happens

| Rule | Limit |
|---|---|
| Risk on one trade | Never above 0.5% of the account |
| Loss in one day, per account | Never worse than 2.2% (the 2% stop plus slippage) |
| Trades left open | None past 15:56 New York time, or 12:56 on half days |
| Total loss, all three added up | Never past -8.9% (adding each trade's % result) |

The first three would mean the bot is broken. The fourth is a worse run than 97 out of 100 tests
of a bot with no edge at all.

## At the end, all of these must hold

| Rule | Mark |
|---|---|
| Trades taken live, not replayed later | At least 80% |
| Live trades that match the backtest's trades for the same days | At least 75% |
| Live result behind that backtest | No more than 0.015% of the account a trade |
| Days with a data error | At most 5% |
| Total result | Above zero |
| Profit factor | At least 1.00 |
| Total without the 5 best trades | No worse than -7.1% |

The matching marks come from comparing the free data feed with the full market in 2023-24 (`results/iex_check.txt`). A healthy bot misses
each about 1 time in 100. The other marks come from `results/limits.txt`.

## What a pass means, and what it doesn't

**A pass means the bot works as designed. It doesn't prove it makes money.** The edge per trade is small next to the luck in each trade:

- A bot as good as this one was in 2016-2024 would pass the profit marks about 65% of the time.
- A bot with **no edge** would still pass them about 48% of the time.
- Telling the two apart for sure takes about 2,400 trades.

After a pass, keep it on paper and keep counting. After a fail, stop and find out why. Don't change the settings and try again on the same trades.

## Each week

```
python3 paper.py compare     # checks the live trades against the backtest
python3 paper.py report      # every rule above: PASS, FAIL or too early
```
