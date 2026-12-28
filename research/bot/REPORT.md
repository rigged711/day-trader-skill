# Report: does this bot have an edge?

**No. Nothing here has a proven edge after costs, and in the tests on unseen years nothing beat simply holding SPY.** December 28, 2026.

Ten ideas and 114 versions were tested, in two rounds. The second round was small caps only, and all of it failed. In round 1, one idea passed every test on 2016-2024. On its single final run, over two years it had never seen, it
made **0.6% in total. SPY made 29.2%.** It runs on paper only, for practice.

## Before and after

| | Old bot, its own paper record | New bot, 2019-2024 | New bot, final test 2025-2026 |
|---|---|---|---|
| Net profit on $25,000 | -$6,045 | +$5,225 | **+$159** |
| Trades | 16 in 7 weeks | 429 | 164 |
| Win rate | 25% | 50% | 45% |
| Average win | +$831 | +$73 | +$62 |
| Average loss | -$781 | -$49 | -$49 |
| Profit factor | 0.35 | 1.50 | 1.04 |
| Worst drop | -25.3% | -2.2% | -3.0% |
| At double costs | | +$3,548 | -$373 |
| Without the 5 best trades | | +$3,679 | -$1,227 |
| Better than random entries | | 100% of 1,000 runs | 79% of 1,000 runs |
| SPY, bought and held | | +157.6% | +29.2% |

- The two bots trade different things, so the columns show what each did, not a fair race.
- What clearly improved is the risk: average losses went from $781 to $49, and the worst drop from 25% to 3%.
- The final test's likely range is -7% to +10%, so it can't tell a small edge from none. When the trades are redrawn at random, 46% of the
  totals come out at zero or below.

| Number | Command | Output |
|---|---|---|
| Old bot's record | `python3 audit/record.py momentum_bot.json` | [audit_record.txt](results/audit_record.txt) |
| 2019-2024 | `python3 run_s1.py` | [s1.txt](results/s1.txt) |
| 2025-2026 | `python3 final_s1.py --final "1.0 QQQ long 60"` | [holdout.txt](results/holdout.txt) |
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

Before the changes, 2 of the repo's 315 tests failed. Now all 402 pass: `python3 -m pytest tests`.

| Tests | What they prove |
|---|---|
| `test_bot_research.py`, `test_bot_old_tools.py` | The old bugs are gone. Run on the original code, 15 of these 17 fail ([output](results/tests_on_old_code.txt)). |
| `test_bot_paper.py` | Every safety rule. Nine rules were broken on purpose, and the tests caught all nine. |
| `test_bot_smallcaps.py` | The small-cap ideas give known answers on made-up prices, and changing the future never changes an entry |
| `test_bot_judge.py` | Each pass/fail rule can really fail |
| `test_bot_dashboard.py` | The dashboard's sums add up, and no other website can press its buttons |

The live bot and the backtest are the same rules in separate code, so they were compared: 5,137 trades, 0 mismatches ([parity.txt](results/parity.txt)).

## 3. Risk controls

| Rule | How it works |
|---|---|
| 0.5% risk a trade | The size is set from the stop. No margin. |
| 2% daily loss | Closes everything and stops until the next session |
| Stop on every trade | An entry without one is refused |
| Flat before the close | 3:55 PM, or 12:55 PM on half days |
| Kill switch | A command or the dashboard. It closes trades within seconds. |
| Late prices | Over 3 minutes: no new trades. Over 6 with a trade open: close and stop. |
| Errors | Three in a row: close and stop |

## 4. The five ideas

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

## 6. What could still go wrong

- **It may simply have no edge.** That is the most likely reading of the final test.
- **The idea was published in 2024**, using years that overlap the 2019-2024 test. Edges often shrink once they're public.
- **100 paper trades can't settle it.** A bot with no edge would pass the profit marks about 48% of the time ([limits.txt](results/limits.txt)).
- **Paper fills are kind.** The bot buys at the quoted ask and sells at the bid. Real orders can do worse in fast markets.
- **It hasn't run on a live day yet.** It was tested with past days and a fake clock.
- **It needs your computer on.** If that dies with a trade open, nothing closes the trade until it restarts.

## 7. What to do

1. Don't put real money, or a funded account, behind this bot or the old A+ rules.
2. If you want to watch it work, run it on paper by [RULES.md](RULES.md).
3. Leave 2025-2026 alone. It's used up as a test, so any new idea needs new data: the paper trades from here on.

## Every version tested, 2016-2024

Costs included. $25,000 start, 0.5% risk a trade.

**1. Index breakout** (band, fund, sides, minutes): 24 versions, 24 made money

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| 0.75 SPY both 30 | 2,759 | +$1,257 | +0.5% | 33% | 1.02 | -18.1% |
| 0.75 SPY both 60 | 1,996 | +$3,881 | +1.6% | 39% | 1.07 | -12.6% |
| 0.75 SPY long 30 | 1,408 | +$3,648 | +1.5% | 37% | 1.12 | -6.8% |
| 0.75 SPY long 60 | 1,047 | +$5,620 | +2.3% | 43% | 1.21 | -4.1% |
| 0.75 QQQ both 30 | 2,703 | +$10,137 | +3.9% | 36% | 1.14 | -12.9% |
| 0.75 QQQ both 60 | 1,999 | +$11,932 | +4.4% | 42% | 1.18 | -9.2% |
| 0.75 QQQ long 30 | 1,358 | +$7,090 | +2.8% | 39% | 1.21 | -4.7% |
| 0.75 QQQ long 60 | 1,025 | +$7,802 | +3.1% | 46% | 1.25 | -3.5% |
| 1.0 SPY both 30 | 2,172 | +$4,208 | +1.7% | 36% | 1.08 | -15.3% |
| 1.0 SPY both 60 | 1,589 | +$4,619 | +1.9% | 41% | 1.10 | -12.8% |
| 1.0 SPY long 30 | 1,104 | +$4,020 | +1.7% | 40% | 1.18 | -5.0% |
| 1.0 SPY long 60 | 826 | +$4,753 | +2.0% | 46% | 1.24 | -5.2% |
| 1.0 QQQ both 30 | 2,134 | +$11,746 | +4.4% | 38% | 1.20 | -8.6% |
| 1.0 QQQ both 60 | 1,567 | +$13,163 | +4.8% | 43% | 1.25 | -5.6% |
| 1.0 QQQ long 30 | 1,077 | +$7,113 | +2.8% | 42% | 1.29 | -4.0% |
| 1.0 QQQ long 60 | 805 | +$9,445 | +3.6% | 47% | 1.43 | -2.9% |
| 1.25 SPY both 30 | 1,669 | +$5,953 | +2.4% | 37% | 1.14 | -7.3% |
| 1.25 SPY both 60 | 1,225 | +$6,631 | +2.7% | 43% | 1.18 | -6.1% |
| 1.25 SPY long 30 | 819 | +$3,884 | +1.6% | 41% | 1.23 | -3.2% |
| 1.25 SPY long 60 | 614 | +$5,334 | +2.2% | 49% | 1.36 | -3.7% |
| 1.25 QQQ both 30 | 1,699 | +$9,056 | +3.5% | 39% | 1.20 | -7.0% |
| 1.25 QQQ both 60 | 1,239 | +$10,706 | +4.0% | 44% | 1.26 | -5.3% |
| 1.25 QQQ long 30 | 863 | +$5,012 | +2.1% | 42% | 1.27 | -3.2% |
| 1.25 QQQ long 60 | 625 | +$6,945 | +2.8% | 49% | 1.45 | -2.2% |

**2. Opening-range breakout** (stocks a day, stop, sides): 18 versions, 5 made money

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| 5 10% ATR both | 8,682 | -$24,964 | -51.8% | 7% | 0.46 | -99.9% |
| 5 10% ATR long | 4,244 | -$24,109 | -31.0% | 7% | 0.40 | -96.4% |
| 5 25% ATR both | 8,680 | -$23,339 | -26.0% | 23% | 0.85 | -93.6% |
| 5 25% ATR long | 4,243 | -$21,662 | -20.1% | 23% | 0.75 | -86.8% |
| 5 candle both | 8,680 | +$55,147 | +13.8% | 44% | 1.07 | -24.0% |
| 5 candle long | 4,244 | +$115 | +0.1% | 43% | 1.00 | -33.0% |
| 10 10% ATR both | 17,433 | -$24,900 | -45.9% | 9% | 0.51 | -99.6% |
| 10 10% ATR long | 8,661 | -$23,378 | -26.2% | 9% | 0.47 | -93.5% |
| 10 25% ATR both | 17,428 | -$22,999 | -24.5% | 24% | 0.86 | -92.3% |
| 10 25% ATR long | 8,660 | -$20,471 | -17.3% | 24% | 0.79 | -82.3% |
| 10 candle both | 17,413 | +$61,256 | +14.8% | 44% | 1.05 | -26.9% |
| 10 candle long | 8,661 | +$992 | +0.4% | 43% | 1.00 | -31.7% |
| 20 10% ATR both | 35,066 | -$24,847 | -43.3% | 10% | 0.51 | -99.4% |
| 20 10% ATR long | 17,676 | -$22,921 | -24.2% | 10% | 0.51 | -91.7% |
| 20 25% ATR both | 35,062 | -$23,317 | -25.9% | 26% | 0.85 | -93.5% |
| 20 25% ATR long | 17,675 | -$19,539 | -15.6% | 26% | 0.81 | -78.7% |
| 20 candle both | 35,050 | +$1,806 | +0.8% | 43% | 1.00 | -37.2% |
| 20 candle long | 17,676 | -$9,308 | -5.1% | 42% | 0.96 | -47.6% |

**3. Gapper short** (gap, minimum price, exit): 12 versions, 4 made money

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| 1.4 3.0 2R | 918 | -$9,015 | -4.9% | 53% | 0.78 | -36.1% |
| 1.4 3.0 close | 918 | -$9,211 | -5.0% | 53% | 0.78 | -36.8% |
| 1.4 5.0 2R | 681 | -$8,671 | -4.6% | 51% | 0.74 | -35.8% |
| 1.4 5.0 close | 681 | -$8,606 | -4.6% | 51% | 0.74 | -35.4% |
| 1.6 3.0 2R | 645 | -$818 | -0.4% | 57% | 0.98 | -17.7% |
| 1.6 3.0 close | 645 | -$896 | -0.4% | 57% | 0.97 | -16.0% |
| 1.6 5.0 2R | 471 | -$1,627 | -0.7% | 57% | 0.94 | -15.6% |
| 1.6 5.0 close | 471 | -$1,679 | -0.8% | 57% | 0.93 | -14.5% |
| 2.0 3.0 2R | 328 | +$4,768 | +2.0% | 60% | 1.27 | -5.1% |
| 2.0 3.0 close | 328 | +$5,167 | +2.1% | 60% | 1.29 | -5.1% |
| 2.0 5.0 2R | 239 | +$3,428 | +1.4% | 61% | 1.27 | -4.3% |
| 2.0 5.0 close | 239 | +$3,600 | +1.5% | 61% | 1.28 | -5.1% |

**4. A+ long** (gap, VWAP rule, target): 8 versions, 0 made money

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| 1.3 1.1 1.5 | 894 | -$22,671 | -23.2% | 33% | 0.51 | -90.8% |
| 1.3 1.1 2.0 | 894 | -$23,096 | -24.9% | 27% | 0.53 | -92.5% |
| 1.3 0.0 1.5 | 4,209 | -$25,000 | -74.4% | 34% | 0.43 | -100.0% |
| 1.3 0.0 2.0 | 4,188 | -$25,000 | -74.5% | 30% | 0.47 | -100.0% |
| 1.6 1.1 1.5 | 651 | -$20,425 | -17.2% | 32% | 0.50 | -82.0% |
| 1.6 1.1 2.0 | 651 | -$21,428 | -19.5% | 25% | 0.51 | -86.0% |
| 1.6 0.0 1.5 | 1,529 | -$24,696 | -38.8% | 31% | 0.49 | -98.8% |
| 1.6 0.0 2.0 | 1,528 | -$24,765 | -40.5% | 27% | 0.52 | -99.1% |

**5. Gap reversal** (stocks a side, gap, sides): 8 versions, 0 made money

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| 5 0.02 both | 20,334 | -$23,679 | -27.9% | 46% | 0.85 | -94.9% |
| 5 0.02 long | 10,130 | -$24,291 | -32.7% | 44% | 0.72 | -97.3% |
| 5 0.04 both | 12,257 | -$22,217 | -21.7% | 45% | 0.83 | -89.3% |
| 5 0.04 long | 5,995 | -$23,249 | -25.6% | 42% | 0.68 | -93.1% |
| 10 0.02 both | 33,362 | -$21,991 | -21.0% | 47% | 0.89 | -89.2% |
| 10 0.02 long | 16,567 | -$23,895 | -29.3% | 45% | 0.81 | -95.9% |
| 10 0.04 both | 15,296 | -$18,395 | -13.8% | 46% | 0.88 | -75.6% |
| 10 0.04 long | 7,404 | -$21,269 | -19.1% | 43% | 0.77 | -85.4% |

**C1. Afternoon breakout** (start, distance from the high, exit): 8 versions, 0 made money

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| 12:00 0.8 2R | 1,270 | -$6,031 | -3.0% | 41% | 0.91 | -31.4% |
| 12:00 0.8 close | 1,270 | -$8,629 | -4.6% | 38% | 0.88 | -41.2% |
| 12:00 0.9 2R | 1,001 | -$7,177 | -3.7% | 41% | 0.87 | -32.1% |
| 12:00 0.9 close | 1,001 | -$9,350 | -5.1% | 38% | 0.83 | -41.8% |
| 1:00 0.8 2R | 1,154 | -$6,418 | -3.2% | 41% | 0.90 | -36.1% |
| 1:00 0.8 close | 1,154 | -$9,789 | -5.4% | 38% | 0.85 | -46.1% |
| 1:00 0.9 2R | 973 | -$7,676 | -4.0% | 40% | 0.86 | -36.6% |
| 1:00 0.9 close | 973 | -$11,093 | -6.3% | 37% | 0.79 | -48.3% |

**C2. Day two** (up yesterday, breakout of, exit): 8 versions, 0 made money

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| 1.2 first 5 2R | 1,632 | -$18,247 | -13.6% | 38% | 0.75 | -74.5% |
| 1.2 first 5 close | 1,632 | -$20,526 | -17.4% | 31% | 0.69 | -87.0% |
| 1.2 yesterday 2R | 1,008 | -$12,684 | -7.6% | 38% | 0.78 | -52.9% |
| 1.2 yesterday close | 1,008 | -$13,890 | -8.6% | 32% | 0.75 | -69.3% |
| 1.4 first 5 2R | 685 | -$10,543 | -5.9% | 37% | 0.75 | -47.2% |
| 1.4 first 5 close | 685 | -$10,529 | -5.9% | 28% | 0.74 | -61.5% |
| 1.4 yesterday 2R | 372 | -$3,221 | -1.5% | 40% | 0.88 | -21.7% |
| 1.4 yesterday close | 372 | -$939 | -0.4% | 30% | 0.97 | -38.9% |

**C3. Panic bounce** (drop, time, exit): 8 versions, 0 made money

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| 0.25 early 2R | 1,220 | -$19,622 | -15.7% | 35% | 0.62 | -78.5% |
| 0.25 early close | 1,220 | -$21,405 | -19.4% | 31% | 0.56 | -85.6% |
| 0.25 midday 2R | 2,090 | -$22,812 | -23.7% | 36% | 0.60 | -91.9% |
| 0.25 midday close | 2,090 | -$23,466 | -26.7% | 33% | 0.55 | -94.4% |
| 0.4 early 2R | 375 | -$9,325 | -5.1% | 33% | 0.64 | -37.3% |
| 0.4 early close | 375 | -$11,457 | -6.6% | 29% | 0.57 | -45.8% |
| 0.4 midday 2R | 617 | -$15,922 | -10.7% | 31% | 0.52 | -64.9% |
| 0.4 midday close | 617 | -$15,712 | -10.4% | 28% | 0.56 | -63.8% |

**C4. First red day** (run, open, exit): 8 versions, 0 made money

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| 1.5 any 2R | 4,348 | -$24,999 | -68.6% | 33% | 0.36 | -100.0% |
| 1.5 any close | 4,348 | -$25,000 | -70.2% | 31% | 0.36 | -100.0% |
| 1.5 gap up 2R | 1,437 | -$23,287 | -25.8% | 36% | 0.42 | -93.2% |
| 1.5 gap up close | 1,437 | -$23,554 | -27.2% | 34% | 0.40 | -94.3% |
| 2.0 any 2R | 2,126 | -$24,373 | -33.7% | 40% | 0.52 | -97.5% |
| 2.0 any close | 2,125 | -$24,538 | -35.9% | 37% | 0.53 | -98.2% |
| 2.0 gap up 2R | 641 | -$13,023 | -7.9% | 43% | 0.61 | -52.6% |
| 2.0 gap up close | 641 | -$14,173 | -8.9% | 41% | 0.58 | -57.2% |

**C5. Small-cap index breakout** (band, fund, sides, minutes): 12 versions, 1 made money

| Version | Trades | Net on $25,000 | A year | Win | Profit factor | Worst drop |
|---|---|---|---|---|---|---|
| 0.75 IWM both 30 | 3,157 | -$6,989 | -3.6% | 35% | 0.90 | -33.0% |
| 0.75 IWM both 60 | 2,262 | -$4,333 | -2.1% | 38% | 0.93 | -23.5% |
| 0.75 IWM long 30 | 1,558 | -$5,455 | -2.7% | 35% | 0.84 | -24.8% |
| 0.75 IWM long 60 | 1,128 | -$3,671 | -1.8% | 38% | 0.88 | -18.7% |
| 1.0 IWM both 30 | 2,436 | -$4,635 | -2.3% | 35% | 0.92 | -24.9% |
| 1.0 IWM both 60 | 1,734 | -$1,744 | -0.8% | 40% | 0.97 | -14.2% |
| 1.0 IWM long 30 | 1,171 | -$2,641 | -1.2% | 36% | 0.91 | -13.4% |
| 1.0 IWM long 60 | 848 | -$463 | -0.2% | 41% | 0.98 | -10.1% |
| 1.25 IWM both 30 | 1,841 | -$5,962 | -3.0% | 35% | 0.87 | -25.2% |
| 1.25 IWM both 60 | 1,345 | -$3,258 | -1.5% | 41% | 0.92 | -14.3% |
| 1.25 IWM long 30 | 866 | -$2,384 | -1.1% | 38% | 0.89 | -11.9% |
| 1.25 IWM long 60 | 636 | +$77 | +0.0% | 44% | 1.00 | -6.2% |
