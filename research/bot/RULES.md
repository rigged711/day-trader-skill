# Paper test: pass or fail

These rules were set before the first paper trade of each account, and nothing in them changes while the test runs. Changing a strategy starts a new test.

## The three small-cap accounts

Each has its own pretend $25,000, its own books and its own verdict ([README.md](README.md)). Each day is traded after the close, minute by minute, on that day's real prices.

| Account | What it does | Rule and model frozen | First session |
|---|---|---|---|
| **Short bot 2** (`signs`) | Bets against small caps that have shot up. Its model also reads 31 signs from Momentum's articles. | Evening of December 28, 2026 (`paper_signs.json`, config `0c2bafdc`) | December 29, 2026 |
| **Dip buyer** (`bids`) | Keeps buy orders waiting under the price of the same stocks, placed by the same kind of model. | Evening of December 28, 2026 (`paper_bids.json`, config `f151980d`) | December 29, 2026 |
| **Short bot 1** (`small`) | The first version of the short, without the signs. | December 28, 2026 (`paper_small.json`, config `0e7cee6a`) | December 28, 2026 |

**How long:** at least **100 trades and at least 6 weeks** for each account. No verdict before both. At the pace of the tests that takes about **1.7 years** for Short bot 2, **3 years** for the Dip buyer and **2 years** for Short bot 1.
Looser versions would get to 100 sooner, but they'd need more trades to tell a real edge from luck, so in the end they'd take longer ([f1_facts.txt](results/f1_facts.txt), [m4.txt](results/m4.txt), [m5.txt](results/m5.txt)).

**Stop an account at once if any of these happens**

| Rule | Short bot 2 | Dip buyer | Short bot 1 |
|---|---|---|---|
| Risk on one trade, measured to the stop. Slippage and the borrow fee come on top. | Never above 0.5% of the account | the same | the same |
| Loss in one day (the 2% stop plus slippage) | Never worse than 2.2% | the same | the same |
| Trades left open past 15:56 New York time, or 12:56 on half days | None | None | None |
| Total loss, adding up each trade's % result | Never past -11.9% | Never past -8.9% | Never past -11.9% |

The first three would mean the bot is broken. The fourth is a worse run than 95 out of 100 tests of a bot with no edge at all.

**At the end, all of these must hold**

| Rule | Short bot 2 | Dip buyer | Short bot 1 |
|---|---|---|---|
| Days with a data error | At most 5% | At most 5% | At most 5% |
| Total result | Above zero | Above zero | Above zero |
| Profit factor | At least 1.00 | At least 1.00 | At least 1.00 |
| Total without the 5 best trades | At least +6.2% | At least +4.5% | At least +2.8% |

**What a pass means:** a bot as good as it was in 2019-2024 would pass about 90% of the time. A bot with **no edge** would still pass sometimes: 3% of the time as Short bot 2, 5% as the Dip buyer, 10% as Short bot 1
([freeze_m4.txt](results/freeze_m4.txt), [freeze_m5.txt](results/freeze_m5.txt), [freeze_f1.txt](results/freeze_f1.txt)). Three accounts are also three chances to get lucky: if none of them had an edge, at least one would still pass about 17% of the time.
So a pass is good news, not proof.

**Before any real money, whatever the result:**
- **The shorts:** a broker has to show that these shares can really be borrowed, and for less than 5% a trade. Short bot 1 stopped making money at 8.3% in its final test, Short bot 2 at 7.6% in its test on 2019-2024.
- **The Dip buyer:** it needs a broker that lets a program move its orders every minute, before the open too. Nobody can do this by hand.

```
python3 paper_small.py run         # any time after 4:20 PM New York time, all three accounts; it also catches up on days you missed
python3 paper_small.py report      # every rule above, account by account: PASS, FAIL or too early
```

## The index account (optional, for practice)

**This one has no proven edge.** On its final test, 2025-2026, it made 0.6% in two years while SPY made 29.2% ([REPORT.md](REPORT.md)). A pass only means the bot works as designed.

Three pretend $25,000 accounts trade the same idea (`paper_config.json`):

| Account | Trades | Why |
|---|---|---|
| `main` | QQQ, buys only, checks every hour | The pick. This is the one to judge. |
| `test-qqq` | QQQ, buys and shorts, checks every 30 minutes | Gets to 100 trades sooner |
| `test-spy` | SPY, buys and shorts, checks every 30 minutes | Gets to 100 trades sooner |

At least **100 trades** across the three **and** at least **6 weeks**. That should take about 9 weeks. The same first three limits stop it at once, and so does a total loss past -8.9% (all three added up).

| At the end | Mark |
|---|---|
| Trades taken live, not replayed later | At least 80% |
| Live trades that match the backtest's trades for the same days | At least 75% |
| Live result behind that backtest | No more than 0.015% of the account a trade |
| Days with a data error | At most 5% |
| Total result | Above zero |
| Profit factor | At least 1.00 |
| Total without the 5 best trades | No worse than -7.1% |

The matching marks come from comparing the free data feed with the full market in 2023-24 (`results/iex_check.txt`). The others come from `results/limits.txt`. A bot with no edge would still pass
the profit marks about 48% of the time, and one as good as this was in 2016-2024 about 65%. Telling the two apart takes about 2,400 trades.

```
python3 paper.py compare     # checks the live trades against the backtest
python3 paper.py report      # every rule above: PASS, FAIL or too early
```
