# Report: does this bot have an edge?

**Maybe a small one, mostly by betting against small caps that have shot up.** Updated December 28, 2026, after round 8.

25 ideas and 236 versions were tested, in eight rounds. Four ideas passed every test on 2016-2024. The first was buying QQQ on a breakout. In its single final run over 2025 and 2026, two years it had never seen, it made just 0.6%.
The other three trade small caps, and each now has a paper account of its own:

| Paper account | 2019-2024 on $25,000, after costs | At the prices really paid | Worst drop | Final test, 2025-2026 |
|---|---|---|---|---|
| **Short bot 2:** shorts, and its model reads the signs from Momentum's articles | **+$23,662** (+94.6%), profit factor 1.57 | +$22,558 | -4.4% | None. Those years were used up. |
| **Dip buyer:** buy orders waiting under the price | **+$6,035** (+24.1%), profit factor 1.61 | +$5,410 | -3.7% | None. Those years were used up. |
| **Short bot 1:** shorts, first version | **+$18,285** (+73.1%), profit factor 1.50 | | -5.3% | +$2,590 (+10.4%), or +$2,069 at the prices really paid |
| SPY, bought and held | +157.6% | | -33.8% | +29.2% |

Read these five things with it:

- **None of them beat holding SPY.** They had much smaller drops, because only 2 to 7% of the account is in a trade.
- **Short bot 2 and the Dip buyer haven't traded a single new day yet.** They were built after looking at the same years twice, so expect less than the table says. Short bot 1 made 9.6% a year in 2019-2024 and 5% a year in the two years it had never seen, all of it in 2025.
- **The shorts need shares to borrow.** The test charges 3% a trade for that. At 7.6% Short bot 2 stops making money. Past fees and availability aren't free data, so this part can't be checked here.
- **Copying Momentum's setups as fixed rules lost money, every time.** That's the flush candle from the videos, the setups from his articles, a plan drawn the night before, and the break-and-dip plans he names each evening. What helped was handing a model the things he looks at, and letting it learn when they matter.
- **It's work for a computer.** Orders are scored and moved every minute. None of this can be traded by hand from a phone.

All three trade on paper only, by the pass and fail marks in [RULES.md](RULES.md). Short bot 1's first session was December 28, 2026. It made no trade: the best score was +5.6%, and it needs +11.0%. The two new accounts start on December 29.

## Before and after

| | Old bot, its own paper record | Short bot 1, 2019-2024 | Its final test, 2025-2026 | The same at the prices really paid |
|---|---|---|---|---|
| Net profit on $25,000 | -$6,045 | +$18,285 | **+$2,590** | **+$2,069** |
| Trades | 16 in 7 weeks | 548 | 85 | 85 |
| Win rate | 25% | 62% | 62% | 61% |
| Average win | +$831 | +$160 | +$144 | +$146 |
| Average loss | -$781 | -$178 | -$158 | -$167 |
| Profit factor | 0.35 | 1.50 | 1.51 | 1.38 |
| Worst drop | -25.3% | -5.3% | -6.0% | -6.8% |
| At double costs | | +$12,412 | +$666 | |
| Borrow fee 5% a trade | | | +$1,568 | |
| Borrow fee 10% a trade | | | -$828 | |
| Without the 5 best trades | | +$15,979 | +$1,340 | |
| Better than random entries | | 100% of 1,000 runs | 100% of 1,000 runs | |
| SPY, bought and held | | +157.6% | +29.2% | +29.2% |

- The two bots trade different things, so the columns show what each did, not a fair race.
- The final test's likely range is -0.9% to +20.7%. When its trades are redrawn at random, 4% of the totals come out at zero or below.
- It trades rarely: 85 times in two years. Cut into 50 blocks of two weeks, 18 made money, 7 lost and 25 had no trade. The best made 2.9%, the worst lost 2.8%
  (`python3 run_round4.py two_weeks`, [output](results/final_f1_two_weeks.txt)).
- Its last trade in the test was on October 8, 2026.

| Number | Command | Output |
|---|---|---|
| Old bot's record | `python3 audit/record.py momentum_bot.json` | [audit_record.txt](results/audit_record.txt) |
| Short bot 1, 2019-2024 | `python3 run_round4.py f1`, then `real` | [f1.txt](results/f1.txt), [f1_real.txt](results/f1_real.txt) |
| Short bot 2, 2019-2024 | `python3 run_round7.py m4`, then `real` | [m4.txt](results/m4.txt), [m4_real.txt](results/m4_real.txt) |
| Dip buyer, 2019-2024 | `python3 run_round7.py m5`, then `late_reports.py slow m5` | [m5.txt](results/m5.txt), [m5_slow.txt](results/m5_slow.txt) |
| Final test | `python3 replay.py --final` | [final_f1.txt](results/final_f1.txt) |
| Its 85 trades, each with its reason | `python3 replay.py --books FOLDER` | [final_f1_trades.csv](results/final_f1_trades.csv) (whole shares, so $1 less) |
| Its real prices, costs and fees | `python3 run_round4.py final` | [final_f1_checks.txt](results/final_f1_checks.txt) |
| SPY | `python3 benchmark.py` | [spy.txt](results/spy.txt) |

## 1. What was broken

Ranked by how much it hurt.

| # | Problem | Kind | Effect | Fixed by |
|---|---|---|---|---|
| 1 | The A+ backtest **dropped losing trades**. If the entry candle hit the buy price and the stop, the code skipped the trade. 55 of 216 trades in 2024-26. | Bug | +66.2R became -16.1R; -13.3R in real print order | `r30.py`, `r31.py`, `r44*.py`, `r46.py`, `aplus_live.py`, `aplus.pine` |
| 2 | The stock list held **only stocks still listed today** (5,677 of 5,681 were trading in the last week). | Bad data | Missed 46% of 2025's big gap-ups, 22% of 2026's | New list from SEC files, `data_fetch.py` |
| 3 | About 30,000 versions were tried on the same years, and the "10% above VWAP" line was set after seeing all of them. | Overfitting | The "unseen" 2026 check wasn't unseen | `PROTOCOL.md`: plan fixed first, locked holdout |
| 4 | `bot.py` **could never trade live.** The free plan refuses full-market prices from the last 15 minutes, which is what it asks for at 10:00 and 10:30. | Design | Every "paper trade" was a replay after the close | Retired; `paper.py` uses the real-time feed |
| 5 | Sizes were too big: the short used 20% of the account behind a 22% average stop. | Risk | About 4.3% at risk a trade | `risk.py`: 0.5% at most |
| 6 | No daily loss limit, kill switch, stale-data check or error halt. | Risk | Nothing to stop a bad day | `risk.py`, `paper.py` |
| 7 | The short's borrow cost was assumed at 1% a trade, for stocks up 60%+ that are often impossible to borrow. | Costs | At 3%, 2024-25 falls from +3.5% to +1.5% a trade | Tested at 3% |
| 8 | A failed data request returned an empty answer that looked like "nothing traded". | Bug | Could pick the wrong stock without a word | Both tools now stop |
| 9 | Before 9:30, `aplus_live.py` read **yesterday's** gainers and their old closing prices. | Bug | Wrong stocks, wrong 60% check | It checks the list's time stamp |
| 10 | The short read the 10:00 candle's close before it closed, and picked its stock among those that later triggered. | Look-ahead | Small: +3.7% became +3.8% on 2024-25 | `r11.py`, `r16.py`, `r20.py` to `r23.py` |
| 11 | No extra slippage on stops, and no half-day closes. | Costs | Small | All new tests |
| 12 | Log files inside the repo broke a test, and another test was tied to a date and stopped working in December. | Tests | 2 of 315 tests failed | Fixed |

Commands and outputs behind these: [audit/README.md](audit/README.md).

**Still not fixable for free:** the free real-time prices come from one exchange (IEX), a small part of the market. On past days they gave the
same trades as the full market 90 to 96% of the time ([iex_check.txt](results/iex_check.txt)).

## 2. How each fix was tested

Before the changes, 2 of the repo's 315 tests failed. Now all 631 pass: `python3 -m pytest tests`.

| Tests | What they prove |
|---|---|
| `test_bot_research.py`, `test_bot_old_tools.py` | The old bugs are gone. Run on the original code, 15 of these 17 fail ([output](results/tests_on_old_code.txt)). |
| `test_bot_paper.py` | Every safety rule. Nine rules were broken on purpose, and the tests caught all nine. |
| `test_bot_smallcaps.py` | The small-cap ideas give known answers on made-up prices, and changing the future never changes an entry |
| `test_bot_judge.py` | Each pass/fail rule can really fail |
| `test_bot_coach.py`, `test_bot_flush.py`, `test_bot_resting.py` | Rounds 3 and 4: every fact the model sees was known at that minute, fills and stops follow the rules, worked out by hand on made-up prices |
| `test_bot_late.py`, `test_bot_round4.py` | Late trade reports never count as fills, and stocks that can't be borrowed are left out |
| `test_bot_paper_small.py`, `test_bot_replay.py`, `test_bot_freeze.py` | The paper account makes the backtest's trades, keeps the limits, and the final test opens once |
| `test_bot_tonight.py` | The evening page shows the night plan's own lines, the right averages and VWAP, no old share counts, and scores each plan with the test's code. The TradingView script has the page's numbers on thousands of random plans, and no orders or alerts in it |
| `test_bot_articles.py`, `test_bot_round7.py` | Round 7: his setups and his 31 signs give the answers worked out by hand on made-up prices, and changing the future changes none of them |
| `test_bot_accounts.py` | The three paper accounts trade the same data and keep separate books, a buy nobody filled on an exchange never counts, and Short bot 1's frozen rule hasn't changed |
| `test_bot_dashboard.py` | The dashboard's sums add up, and no other website can press its buttons |

**Are the live bots the same as the tests?** The paper account builds its own data every evening. 24 days of 2026 were rebuilt that way from fresh downloads, 18 with trades and 6 without, and **all 24 gave the test's trades** (`python3 same_trades.py live DAY ...`, [output](results/live_check.txt)). On 4 of them a few of the model's facts were slightly off, because some companies changed their ticker during the year. That changed no trade.
It caught two bugs, both fixed before the first paper trade. The live bot knew the company behind every stock, while the test had found about 7 in 10. And it forgot stocks that vanished from the market overnight, like ORIS after June 23. Each one changed a few trades.
The two new accounts make the test's trades of 2024 as well, 71 of 71 and 59 of 59 ([output](results/same_2024_round7.txt)). Two past days rebuilt from fresh downloads gave the same facts and signs in every cell ([output](results/newday_check_round7.txt)).
The index bot was compared on 5,137 trades, with 0 mismatches ([parity.txt](results/parity.txt)).

**Are the trades worked out right?** The rules for the short and for his flush candle were written a second time, separately and more simply, straight from the protocol. Entry, stop, exit and result were the same on all 6,834 trades of the short's 12 versions, on the 85 of the final test, and on 1,000 random flush candles
sold both ways. None of the shorted stocks was on the no-borrow list ([check_f1.txt](results/check_f1.txt), [check_k1.txt](results/check_k1.txt)).

## 3. Risk controls

| Rule | How it works |
|---|---|
| 0.5% risk a trade | The size is set from the distance to the stop, then rounded down so the risk is never above 0.5% of what the account has at that moment. No margin. Slippage and the borrow fee come on top, so stopped trades in the final test cost 0.6% on average, 0.7% at worst. |
| 2% daily loss | Closes everything and stops until the next session. The worst day of the final test was -2.1%, because a stop can fill past the line. |
| Stop on every trade | An entry without one is refused |
| Flat before the close | 3:55 PM, or 12:55 PM on half days |
| Kill switch | A command or the dashboard. The index bot closes its trades within seconds. The small-cap account never has one open between runs. |
| Late prices | Index bot: over 3 minutes, no new trades, and over 6 with a trade open, close and stop. Small-cap account: a day without complete data isn't traded. |
| Errors | Three in a row: stop. Nothing is booked for that day until a clean run. |

## 4. Round 1: five ideas, any stock or fund

The reasons and the pass rules were written down first ([PROTOCOL.md](PROTOCOL.md)). Tuning used 2016-2024 only. Each year from 2019 to 2024 was
traded with the version that had done best in the years before it. Costs, spread and slippage are in every number.

| Idea | Why it might work | 2019-2024 | Versions that made money | Verdict |
|---|---|---|---|---|
| 1. Buy QQQ when it leaves its normal range | Big funds trade all day in one direction | +$5,225, profit factor 1.50 | 24 of 24 | Passed all 6 rules, then flat in the final test |
| 2. Opening-range breakout in busy stocks | News takes hours to sink in | +$11,391, profit factor 1.03 | 5 of 18 | Fail: -$19,624 at double costs |
| 3. Short stocks up 40%+ at 10:00 | Hype fades | +$4,646, profit factor 1.26 | 4 of 12 | Fail: no better than random entries |
| 4. Momentum's A+ long, bug fixed | Late buyers buy the dip | -$19,583, profit factor 0.49 | 0 of 8 | Fail: lost in all 6 years |
| 5. Buy big gap-downs, short gap-ups | Rushed selling overshoots | -$15,470, profit factor 0.92 | 0 of 8 | Fail |

**About idea 2:** two of its versions made over 220% in nine years, and one (+245.0%) edged past SPY (+236.8%). That was on the tuning years. In the 2019-2024 test the idea made 45.6% against SPY's 157.6%, and won
only $1.03 for every $1 it lost, so slightly worse fills wipe it out. It also only works with one kind of stop.

**About idea 3:** it beat 64% of random entries in the same stocks, short of the 95% bar, and only 4 of its 12 versions made money. The test also
assumes you can always borrow the shares to short, and many of these can't be borrowed.

**Corrected after the first version of this report (December 28):** it said random entries beat idea 3. That was wrong. The random check drew only from
stocks that later triggered, which gave it a peek at the future. It now draws from every stock the idea was watching. A few trades in ideas 3 and 4 also came
from new stocks with a fake earlier price, and those are gone. No verdict changed.

## 5. Round 2: small caps only

The bot is meant for small caps, and round 1's pick is an index fund. So five more ideas were written down first, then tested on 2016-2024. "Small cap" means
$1 to $20 a share and under $100 million traded a day, delisted stocks included. **All five fail.**

| Idea | Why it might work | 2019-2024 | Versions that made money | Verdict |
|---|---|---|---|---|
| C1. Buy a 30%+ gainer when it breaks its high in the afternoon | Trapped short sellers have to buy | -$8,518, profit factor 0.85 | 0 of 8 | Fail |
| C2. Buy the morning after a big, strong day | News spreads slowly in small stocks | -$3,109, profit factor 0.86 | 0 of 8 | Fail |
| C3. Buy the bounce after a 25%+ crash | Panic selling overshoots | -$10,710, profit factor 0.52 | 0 of 8 | Fail |
| C4. Short the first red day after a big run | The last buyers were chasing | -$11,317, profit factor 0.59 | 0 of 8 | Fail |
| C5. Round 1's winning rule on IWM, a small-cap fund | It worked on QQQ | -$1,005, profit factor 0.93 | 1 of 12 | Fail |

**Why:** here is the average trade for every small-cap stock idea, as a share of the money put in ([why_small.txt](results/why_small.txt)).

| Idea | Before costs | Costs | After costs |
|---|---|---|---|
| A+ long | -0.73% | -1.30% | -2.02% |
| C1. Afternoon breakout (long) | +0.19% | -0.95% | -0.76% |
| C2. Day two (long) | +0.23% | -1.11% | -0.88% |
| C3. Panic bounce (long) | -1.10% | -1.14% | -2.24% |
| Gapper short (idea 3) | **+7.90%** | -3.91% | +3.99% |
| C4. First red day (short) | +2.18% | -3.98% | -1.79% |

- **Buying:** none of the four has an edge even with free trading. The two small pluses are too small to tell from luck.
- **Shorting:** small caps that jump do tend to fall, but borrowing the shares costs a lot, and the test only guesses that cost at 3%.
- **The gapper short is the closest thing to a small-cap edge here, and it still fails.** Only the versions that wait for a stock to double overnight made money
  (4 of 12), and its timing is no better than shorting at a random minute.

Commands: `python3 data_fetch.py small`, then `python3 run_small.py c1` to `c5` and `python3 why_small.py`.

## 6. Round 3: Momentum's way, as he says it

All 29 videos were transcribed, and what he does that rounds 1 and 2 hadn't tested was written down first: buying inside the flush candle, trading from 8:00, picking from the day's top
gainers, wanting an old high or VWAP underneath, and selling in pieces. The data has the small caps that were up 30%+ on 500,000+ shares on any day since 2016, delisted ones included.

| Idea | Why it might work | 2019-2024 | Versions that made money | Verdict |
|---|---|---|---|---|
| K1. Buy his flush candle | Everyone who had to sell has just sold | -$24,988, profit factor 0.44 | 0 of 8 | Fail: every rule |
| K2. A model picks which flush candles to buy | He says skipping the bad ones is the skill | -$11,815, profit factor 0.40 | 0 of 4 | Fail: every rule |
| K3. A model buys at any minute | If the chart says anything about the next move, a model should find it | -$14,414, profit factor 0.85 | 0 of 4 | Fail |
| K4. The same model shorts | Hype fades | +$10,868, profit factor 1.12 | 2 of 4 | Fail: lost 35% in 2019, and -$3,471 at double costs |
| K5. A bid waits under the price for a flush | Paid for the panic instead of paying the spread | -$25,000, profit factor 0.47 | 0 of 8 | Fail |
| K6. A model decides which bids wait | Skipping is the skill, he says | +$1,537, profit factor 1.79 | 4 of 8 | Fail: 79 trades in six years, 3 good years of 6 |

**The model** is a set of decision trees that sees 76 facts a trader could see at that minute: trend, distance to VWAP, the EMAs and old highs, volume, wicks, the daily chart, shares outstanding, and SEC filings. It only
ever learns from the years before the one it trades.

**K6 first looked brilliant, and it was fake.** Its first run made +573%. So the real trades behind it were checked, and 55 of 60 early fills had never happened. Until March 2026, trades made overnight could be
reported between 8:00 and 8:15 at old prices, and those reports pollute the 1-minute candles. Nothing trades before 8:16 now, and the three runs that did were thrown out
([the first run](results/void_k6_first_run.txt)). **If you ever see a candle spike to a strange price at 8:00 to 8:15 in older charts, that's why.**

**K2's model can spot the worst ones, but it can't find good ones** ([output](results/k2.txt)). In years it hadn't seen, the half it liked least lost 1.73% on average and the better half about 1.0%. The best 2%, where it expected a gain,
still lost 1.2% to 1.7%.

**His rules, one at a time** (`python3 his_rules.py`, [output](results/his_rules.txt)). The rule found 13,258 flush candles from 2016 to 2024. Here each one counts as one trade, sold at twice the risk, after costs.
A rule helped only if the gap is at least 3 standard errors, because with this many rules some always look good by luck.

| His rule | Candles that follow it | The rest | Did it help? |
|---|---|---|---|
| Clean candles, small upper wicks | -1.12% (6,629) | -1.65% | Yes |
| Before the open (8:16 to 9:29 New York time) | -1.13% (7,162) | -1.69% | Yes |
| Less volume on the pullback than on the way up | -1.16% (4,334) | -1.42% | Yes |
| No new shares sold in a year | -1.25% (4,845) | -1.48% | Can't tell |
| Not more than 10% over VWAP | -1.28% (10,327) | -1.74% | Yes |
| Yesterday's gainers held up well | -1.31% (6,612) | -1.46% | Can't tell |
| No reverse split in a year | -1.31% (9,736) | -1.59% | Yes |
| Green prints: more buying off the low than usual | -1.31% (6,617) | -1.46% | Can't tell |
| The day's leader, the most traded runner | -1.34% (7,086) | -1.43% | Can't tell |
| Priced $2 to $10 | -1.34% (8,894) | -1.47% | Can't tell |
| VWAP or a broken old high right under it | -1.37% (9,700) | -1.42% | Can't tell |
| Room to run: 5% or more to the next old high | -1.43% (8,522) | -1.29% | Can't tell |
| The tape speeds up off the low | -1.47% (6,325) | -1.34% | Can't tell |
| The stock's first flush of the day | -1.51% (4,411) | -1.32% | Can't tell |
| Under 20 million shares exist | -1.56% (5,775) | -1.10% | No, it hurt |
| New high of the day in the last 10 minutes | -1.58% (6,002) | -1.23% | No, it hurt |
| Up 100% or more on the day | -1.60% (3,244) | -1.32% | Can't tell |

- **At perfect prices** the average is -0.69% (+/- 0.07%). Nobody gets those. The stop is only 2.6% away, so the spread and slippage eat 27% of the money at risk.
- Candles that follow 8 or more of these 16 rules, time of day aside, make -1.33% on average (8,857 of them).
- Candles that follow 10 or more of these 16 rules, time of day aside, make -1.31% on average (3,040 of them).
- Candles that follow 12 or more of these 16 rules, time of day aside, make -1.00% on average (337 of them).
- On the three days whose trades he shows on video (December 9 to 11, 2026), the same rule finds 28 of these candles, and 2 of them reached twice the risk (`python3 his_rules.py days`, [output](results/his_days.txt)).
- **What this can't test:** the order book (level 2), which isn't in the data, and his judgment. He uses both. So this says his rules lose money as written, not that he does.

## 7. Round 4: the best shorts, made as real as free data allows

K4's model was right about its best 2% of moments and wrong about the rest. So round 4 keeps only the best 1%, 2% or 4%, and leaves out stocks that probably can't be borrowed: those on Nasdaq's
threshold list, and those under the short-sale restriction. Picking this after seeing K4 is hindsight, so the bar was raised (a t-statistic of 3 instead of 2.5), a seventh rule was added, and only the final test counts as proof.

| Rule | Result on 2019-2024 | |
|---|---|---|
| 1. Profit factor 1.10+ and t-statistic 3.0+ | 1.50 and 4.3 | Pass |
| 2. Profitable in 4 of 6 years | 5 of 6 | Pass |
| 3. 60% of versions make money | 12 of 12 | Pass |
| 4. Still profitable without the 5 best trades | +$15,979 | Pass |
| 5. Better than 95% of random entries | 100% | Pass |
| 6. Profitable at double costs | +$12,412 | Pass |
| 7. Profit factor 1.10+ at the prices really paid (best version, 2018-2024) | 1.71 | Pass |

**What it does now:** small caps up 30% or more on the day, $1 to $20, on 500,000+ shares. Every five minutes from 9:30 to 10:55 New York time the model scores each one. Over the bar, it shorts, with the stop at the day's
high, and buys back at twice the risk or at 3:55 PM. About 2% of the account goes into a trade, because the stop is about 25% away.

**What its trades have in common** ([output](results/f1_facts.txt)): the stock is up about 116%, only about 6 million shares exist, it usually trades about $300,000 a day but is now the most traded of all the
big gainers, it's 23% under the day's high and a little under VWAP, and it's about 20 minutes after the open.

**Is the paper account the same as the test?** For 2024 it makes the same 76 trades, to the cent (`python3 same_trades.py 2024 "top 2%" "until 11:00" 2R`).

## 8. Round 5: a plan drawn the night before

The entry, stop and target have to be known in the evening, so they can be drawn on tomorrow's chart. The stocks: small caps that closed up 20% or 40%+, near their high, on 5 times their normal volume. Buy when the price passes yesterday's high, from 9:30 to 11:00 New York time.

**All 8 versions lost money** ([output](results/n1.txt)). In the walk-forward test, 347 trades lost $2,391 (-9.6%, profit factor 0.88), no better than random entries. Without fees and spread it's about zero.
None of ten signs known by the open told the better trades from the worse ones ([output](results/n1_signs.txt)).

Commands: `python3 run_small.py n1`, `python3 night_signs.py`.

**Round 8: the plans he names each evening.** He gives three stocks, each with a price to break, a price to hold and one or two targets. The levels are drawn by eye, so only the shape can be tested: a stock that ran 50%+ in a few days breaks yesterday's high,
the dip back to that line is bought while it's over VWAP, the stop is 5% or 10% under it, and it's sold at 1.5 times the risk, at 3 times, or half and half.
**All 6 versions lost money** ([output](results/n2.txt)), and the ones with the 5% stop lost more than twice as much. In the walk-forward test, 587 trades lost $5,788 (-23.2%, profit factor 0.81, 31% won), no better than random entries. Before the spread, the versions with the 10% stop come out at about zero a trade: buying the dip is a coin flip, and the costs do the rest.
His first targets are also rarer than they look. A plain count of 17,764 days after a 20%+ jump ([output](results/next_day.txt)): 34 of 100 small caps traded 10% over the close the next day, 11 traded 30% over it, and 2 doubled.

The evening page (`tonight.py`) draws his levels or the plan above for up to three stocks, with the stop, the number of shares, the filings, these counts and these results next to them, and writes down how each plan went.

The page also hands over `chart/breakwater.pine`, a TradingView indicator that draws the same plan. It's added once and then gets one new line a night. It was played through 40 made-up mornings in two open-source Pine emulators, and seven mistakes put in on purpose were all caught ([output](results/indicator_check.txt)).
It has not run on TradingView itself, which can't be reached from here. And it draws plans that lost money in the tests above: it makes them easier to follow, not better.

Commands: `python3 run_small.py n2`, `python3 next_day.py > results/next_day.txt`, `python3 tonight.py FOLDER TICKER TICKER TICKER`, `node chart/check.cjs`.

## 9. Round 6: his way, from his own articles

All 186 articles on trademomentum.org were downloaded. For this round 38 were read, most of them to the end, and the other 148 were searched for his rules and trades. (All of them were read to the end afterwards, for round 7.) They say more clearly than the videos which setups come first, that he now trades mostly after the bell, and how he gets out.

**A mistake caught before the test.** He calls the 90 EMA his key support line. His trades were laid over the real candles, and his line turned out to be on a 5-second chart. On a 1-minute chart it's almost the same as the **9 EMA**. A 90 EMA on a 1-minute chart was 8 to 25% too low on five of the six stocks checked.

The three setups he ranks first were tested from 9:32 to 10:44 New York time, on the day's most traded runner only, over VWAP, with the 9 EMA over the 20 EMA. **All 12 versions lost money**, between 19% and 100% of the account ([output](results/h1.txt)).
The walk-forward test lost $13,824 (-55.3%) in 232 trades, and random entries did better 99% of the time.

Every signal as one trade, on every stock on the list, in % of the money put in:

| Setup | Exit | Signals | Won | At perfect prices | After costs |
|---|---|---|---|---|---|
| Flush under the last lows, then back up | Twice the risk | 8,124 | 31% | -0.37% | -1.53% |
| | His exits | 8,124 | 15% | -0.22% | -1.68% |
| Pullback to the 9 EMA that holds | Twice the risk | 38,006 | 30% | -0.48% | -1.68% |
| | His exits | 38,006 | 16% | -0.20% | -1.65% |
| Pre-market high breaks, then holds | Twice the risk | 1,566 | 27% | -0.99% | -2.18% |
| | His exits | 1,566 | 16% | -0.37% | -1.70% |

- **Before costs it's close to a coin flip.** The spread and slippage then take 1.1 to 1.5% a trade.
- **The kindest reading loses too.** Without the trades where a candle leaves doubt, and with the smaller slippage measured on real stops, it's still -0.6% to -1.3% a trade.
- **Being pickier didn't save it.** Signals that meet 8 or more of 10 of his filters lost 1.6 to 1.7% on average (2,963 of them).
- **Clean candles helped with both exits,** as with the flush candle in round 3. A hot market helped only when selling at twice the risk. Stocks at 5 times their normal volume did worse with both exits.
- **His exits were better than a fixed target before costs,** in all three setups. After costs only the third setup shows a clear difference.
- **What this can't test:** news, the order book, and his judgment. On 1-minute candles the rules come within 2 minutes and 3% of only 7 of the 27 trades he shows after the bell. So this says his rules lose money as written, not that he does.
  His own site says that trades shown on stream or in chat "may be simulated, are not tracked or verified, and are not typical results."

Command: `python3 his_way.py`.

## 10. Round 7: the rest of his articles

All 186 articles were read to the end. They gave three more setups, and a list of things he checks before a trade. The rules were written down first, 2025 and 2026 stayed closed, and the bar was a t-statistic of 3.

| Idea | 2019-2024 | Versions that made money | Verdict |
|---|---|---|---|
| M1. Buy after a trading pause, once the price takes back the level it reopened at | -$17,844, profit factor 0.73 | 0 of 8 | Fail: every rule |
| M2. Buy the wick at the 9 EMA or VWAP, with his checklist | -$17,744, profit factor 0.51 | 0 of 8 | Fail: every rule |
| M3. Short a bounce that fails at VWAP | -$7,414, profit factor 0.63 | 0 of 8 | Fail: every rule |
| M4. Short bot 1's model, plus 31 signs he looks at | **+$23,662**, profit factor 1.57 | 12 of 12 | **Pass** |
| M5. The waiting bids of round 3, plus the same signs | **+$6,035**, profit factor 1.61 | 12 of 12 | **Pass** |

| Rule | M4, now Short bot 2 | M5, now the Dip buyer |
|---|---|---|
| 1. Profit factor 1.10+ and t-statistic 3.0+ | 1.57 and 5.2 | 1.61 and 3.3 |
| 2. Profitable in 4 of 6 years | 5 of 6 (it didn't trade in 2019) | 4 of 6 |
| 3. 60% of versions make money | 12 of 12 | 12 of 12 |
| 4. Still profitable without the 5 best trades | +$21,404 | +$5,211 |
| 5. Better than 95% of random entries | 100% | 100% |
| 6. Profitable at double costs | +$17,275 | +$3,431 |
| 7. Profit factor 1.10+ on real trades | 1.52 | 1.60 |

- **His reclaim after a pause did worse than the first tick he warns about.** The spread is twice as wide after a pause, and that eats what's there.
- **Is Short bot 2 really better than Short bot 1?** It made more in the same years (+$23,662 against +$18,285), but the gap could be luck (t-statistic 0.9). They're often in different stocks, so both keep running.
- **The Dip buyer is the first way of buying small caps that passed here.** It's a weak pass: 3.3 is just over the bar, and about one in ten times 230 useless versions would bring at least one like it. It trades 0.7 times a week, and two years, 2020 and 2024, made most of the money.
- **Its fills are real.** Every buy was checked against the trades made on exchanges that second. 22 of 250 were never filled, and without them it still made +$5,410. With orders that reach the market 10 seconds late it made +$4,986.
- **What its trades look like:** a stock at about $3.40, a buy 6% under the last price, 7% of the account, sold 6 minutes later. Most come between 11 AM and 3 PM New York time.
- **Shorts and dips don't move together** (correlation 0.03). Half the money in each would have made 55.9% with a worst drop of 2.2%. That was worked out afterwards, so it's not a test.

Commands: `python3 articles.py m1` to `m3`, `python3 run_round7.py m4`, `m5`, `real` and `tape`.

## 11. Useful even if you never short: the warning signs

Of all small caps up 30%+ at 9:45 New York time, most end the day lower than they are right then ([2018-2024](results/warning_signs.txt), [2025-2026](results/warning_signs_final.txt)).

| At 9:45 | 2018-2024: ended lower | Average change to the close | 2025-2026: ended lower | Average change to the close |
|---|---|---|---|---|
| All of them | 69% of 3,828 | -4.0% | 64% of 2,085 | -2.2% |
| Up 80%+ on the day | | -10.9% | | -6.1% |
| Under 10 million shares exist | | -7.4% | | -4.3% |
| Usually trades under $1 million a day | | -4.7% | | -3.3% |
| All five signs | 85% of 93 | -17.7% | 78% of 37 | -6.6% |

- The first two signs held up in both periods, at 9:45 and at 10:30. "Under the 9 EMA" and "15% under the day's high" did not hold up at 9:45 in 2025-2026.
- About half of these stocks still went up another 10% first. That's what makes them so tempting to buy, and so dangerous to short.

## 12. What could still go wrong

- **The edge may be gone.** 2026 was flat for Short bot 1, and June to August lost 4%. The two new accounts could turn out the same.
- **You may not get the shares.** Hot small caps are often impossible to borrow, or cost more than the 3% charged here. The two free checks catch only part of that.
- **A squeeze can jump over the stop.** In the final test, real stops filled 1.9% worse than assumed. A trading halt can make that much worse.
- **236 versions were tried.** With that many, some look good by luck. The rules and the raised bar guard against it, but they can't rule it out. Short bot 2 and the Dip buyer didn't even get a final test, because 2025 and 2026 were used up. For them only the paper account counts.
- **The older project had already looked at small caps in 2025-2026**, so the final test isn't perfectly clean. The paper trades from now on are.
- **The test data has small gaps.** It found the SEC filings of about 7 in 10 stocks, and lists a company twice for a while after a change of ticker. With every company counted once, the final test makes +10.0% instead of
  +10.4% ([final_f1_once.txt](results/final_f1_once.txt)). The gaps don't give away the future ([company_links.txt](results/company_links.txt)).
- **It trades after the close, on paper.** The bot takes each finished day and walks through it minute by minute. Real orders can do worse.

## 13. What to do

1. Don't put real money, or a funded account, behind this. Not before 100 paper trades pass, and not before a broker shows you real borrow fees.
2. Let the paper accounts run by [RULES.md](RULES.md). At this pace 100 trades take 2 to 3 years. That's slow, but a looser rule trades more and proves less.
3. Don't buy these stocks by hand with the old A+ rules, the flush candle, the setups from his articles, or any other fixed rule tested here. Each of them lost money or failed its rules. The one way of buying that passed needs a computer.
4. Leave 2025-2026 alone. It's used up as a test, for the index bot and for small caps.

**Every version tested:** [VERSIONS.md](VERSIONS.md).
