# Paper test: pass or fail

These rules were set before the first paper trade, and nothing in them changes while the test runs. Changing the strategy starts a new test.

## The small-cap account

**What runs:** one pretend $25,000 account that bets against small caps ([README.md](README.md)). The rule and the model were frozen on December 28, 2026 (`paper_small.json`, config `0e7cee6a`).
Each day is traded after the close, minute by minute, on that day's real prices.

**How long:** at least **100 trades and at least 6 weeks**. No verdict before both. In the final test it made 85 trades in two years, so expect this to take **about two years**. A looser
version would get to 100 sooner, but it would need three to six times as many trades to tell a real edge from luck, so it would take longer in the end ([f1_facts.txt](results/f1_facts.txt)).

**Stop at once if any of these happens**

| Rule | Limit |
|---|---|
| Risk on one trade | Never above 0.5% of the account, measured to the stop. Slippage and the borrow fee come on top: stopped trades in the final test cost 0.6% on average, 0.7% at worst. |
| Loss in one day | Never worse than 2.2% (the 2% stop plus slippage) |
| Trades left open | None past 15:56 New York time, or 12:56 on half days |
| Total loss, adding up each trade's % result | Never past -11.9% |

The first three would mean the bot is broken. The fourth is a worse run than 95 out of 100 tests of a bot with no edge at all.

**At the end, all of these must hold**

| Rule | Mark |
|---|---|
| Days with a data error | At most 5% |
| Total result | Above zero |
| Profit factor | At least 1.00 |
| Total without the 5 best trades | At least +2.8% |

**What a pass means:** a bot as good as this one was in 2019-2024 would pass about 90% of the time. A bot with **no edge** would still pass about 10% of the time
([freeze_f1.txt](results/freeze_f1.txt)). So a pass is good news, not proof.

**Before any real money, whatever the result:** a broker has to show that these shares can really be borrowed, and for less than 5% a trade. In the final test it stopped making money at 8.3%.

```
python3 paper_small.py run         # any time after 4:20 PM New York time; it also catches up on days you missed
python3 paper_small.py report      # every rule above: PASS, FAIL or too early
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
