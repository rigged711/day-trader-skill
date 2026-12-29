# Test plan (written and committed before any strategy result was seen)

Goal: find out whether any day-trading rule here makes money after costs, without fooling ourselves again.

## Data

- **Stocks:** every ticker in the SEC fails-to-deliver files, year by year, mapped with Alpaca's `asof` date. This
  includes stocks that were later delisted or renamed. The old tests used only stocks still listed in December 2026.
- **Tuning data:** January 2016 to December 2024.
- **Walk-forward:** for each test year 2019 to 2024, the version is chosen on all earlier years (best daily Sharpe after
  costs, at least 50 trades) and traded in that year. The six test years are joined into one record.
- **Holdout:** January 2025 to December 24, 2026. The code refuses to load it without `--final`, and logs every time it is used.
  It is opened once, for one final pick.
- **Known contamination:** strategies S3 and S4 come from the old bot, whose 47 rounds already looked at 2022-2026. For
  them the clean evidence is 2016-2021 and the delisted stocks. If one of them wins, the holdout isn't a clean test, and
  the report must say so. S1, S2 and S5 were never tested on these years. (Similar ideas were tried on 60 days of 5-minute
  bars and on hourly bars from 2024-2026, and failed.)

## Account rules for every backtest

- Start $25,000. Risk at most 0.5% of equity a trade. Total position value never above 1x equity (no margin).
- No new trades after the day's loss reaches 2%, counting open trades. Open trades are closed at that point.
- Every trade has a stop. Everything is flat by 15:55 ET (12:55 on early closes).
- A signal seen on a closed bar trades at the next bar's open or later.
- If a bar touches both the entry and the stop, or both the stop and the target, the trade counts as stopped.

## Costs

| Instrument | Each side | Extra on stops | Borrow |
|---|---|---|---|
| SPY, QQQ | 1 bp all in (spread, slippage and fees) | 1 bp | none |
| Stocks over $5 with 1M+ average volume | $0.005 a share + the larger of 1 cent or 5 bp | 5 bp | none |
| Small-cap gappers | 0.3% | 1% | 3% a trade (shorts) |

Every finalist is also run at double these costs.

## The five ideas, and why each might work

**S1. Index noise-area momentum (SPY, QQQ).** On most days price wanders inside a band set by the average move from the
open at that time of day. A move outside it means real one-sided flow (large orders split over the day, dealers hedging
options by buying rises and selling falls), which tends to last into the close. Costs are tiny, which kills most other ideas.
Published by Zarattini, Aziz and Barbon in 2024. Checks every 30 minutes from 10:00 to 15:30; long above the band, short below;
exit when price closes a check back inside the band or through VWAP, or at the end of the day. Hard stop at half the 14-day
average range.
Grid (24): band width 0.75, 1.0, 1.25 x symbol SPY, QQQ x sides both, long only x checks every 30, 60 minutes.

**S2. Opening-range breakout on stocks in play.** Stocks trading far above normal volume in the first five minutes have
news that big holders need days to trade on, so the first push tends to continue. Published by Zarattini, Barbon and Aziz in 2024.
Price over $5, 1M+ average volume, average range over $0.50, first-five-minute volume at least equal to its 14-day average;
take the top N by that ratio; buy the break of a green first candle's high (short the break of a red one's low); exit at the end of the day.
Grid (18): N 5, 10, 20 x stop 10% of the average range, 25%, other side of the candle x sides both, long only.

**S3. The 10:00 gap-up short (the old bot's short, corrected).** Small caps up 60%+ on hype are often used by the company or
insiders to sell shares, and late buyers get trapped when the pre-market high fails. Corrected: the stock is picked at 9:59 from
what was known then; delisted stocks are included; 3% borrow.
Grid (12): gap 40%, 60%, 100% x minimum open $3, $5 x exit 2R, end of day.

**S4. The A+ long (the old bot's long, corrected).** Dips in a strong gapper are bought by traders who missed the move.
Corrected: an entry candle that also hits the stop counts as a loss; stop slippage is charged.
Grid (8): gap 30%, 60% x buy 10%+ over VWAP or no VWAP rule x target 1.5R, 2R.

**S5. Large-cap gap reversal.** A liquid stock that gaps down overnight without the market has often been pushed too far by
forced or hurried selling at the open, and whoever provides liquidity gets paid as it settles. The 500 stocks with the most dollar volume, over $10;
buy the biggest gap-downs (net of SPY's gap) at 9:35 (and short the biggest gap-ups); stop one average daily range away; exit at
the end of the day.
Grid (8): N 5, 10 x gap at least 2%, 4% x sides both, long only.

70 versions in all. Every one is reported.

## Pass rules (all needed)

1. Walk-forward record 2019-2024: profit factor at least 1.10 and t-statistic of daily returns at least 1.5.
2. Profitable in at least 4 of the 6 walk-forward years.
3. At least 60% of the strategy's versions are profitable on 2016-2024 (so it is not one exact setting).
4. Still profitable without its 5 best trades.
5. Beats at least 95% of 1,000 random-entry runs with the same times, stops, exits, sizes and costs.
6. Still profitable at double costs.

If several pass, the final pick is the one with the best walk-forward Sharpe. If none passes, the report says so, the best failure
may still be paper traded as a data-gathering exercise, and it is labelled as unproven.

## After the plan: what changed, and the pick

Written before opening 2025-2026.

- Before any S2 or S5 result was seen, stocks that open a minute or two late were let in. The first code dropped them by mistake.
- S2 and S5 were compared with 200 random runs, not 1,000, because they have over 10,000 trades each.
- **Results: S1 passes all six rules. S2, S3, S4 and S5 fail.**
- **Final pick: S1, version "1.0 QQQ long 60"**: band width 1.0, QQQ, buys only, checks every 60 minutes. It has the best Sharpe of S1's 24
  versions on all of 2016-2024, which is the same rule the walk-forward test used each year.
- It gets one run on January 2025 to December 24, 2026. Whatever that shows is reported, and nothing is changed after it.

# Round 2: small caps only

Written on December 28, 2026, before any of these results. Round 1's pick was an index fund. The owner wants small-cap stocks, so this round only
tests those. The two small-cap ideas in round 1 (S3 and S4) failed and stay failed.

**A small cap here** is a stock (not a fund) that closed yesterday at $1 to $20 and traded under $100 million a day on average over the last
14 days. Entries under $2 are skipped. The lists include delisted stocks and use only what was known at the time.

**Costs:** 0.3% or 1 cent a share a side, whichever is more; 1% extra slippage on stops; 3% borrow on shorts. A stop inside the entry candle counts as
a loss. **Size:** 0.5% risk a trade, at most 40% of the account in one stock, no margin, 2% daily loss stop, flat 5 minutes before the close.
Every stop is at least 3% away, so noise alone doesn't hit it. All trades within an idea are taken in time order, first come first served.

**C1. Afternoon breakout (long).** A stock up 30%+ that still sits near its high at midday has buyers who won't sell and short sellers who are stuck.
When it breaks the high, the stuck sellers have to buy.
At noon or 1:00 PM the stock is up 30%+, has traded $5 million+, and is within 20% or 10% of its high of the day (pre-market included). Buy the break of that
high until 3:00. Stop: the low of the last hour, at most 15% away. Sell at 2 times the risk, or at the end of the day. Up to 3 stocks a day.
Grid (8): start 12:00, 1:00 x within 20%, 10% x exit 2R, close.

**C2. Day two (long).** Few people follow small companies, so big news can take more than a day to sink in.
Yesterday the stock closed up 20%+ or 40%+, in the top quarter of its range, on 5 times its normal volume and 1 million+ shares. The five with the most dollar volume.
Buy from 9:35 to 11:00 when it breaks the first 5 minutes' high, or both that and yesterday's high. Stop: today's low so far, at most 10% away.
Grid (8): up 20%, 40% x first-5-minute high, yesterday's high x exit 2R, close.

**C3. Panic bounce (long).** When holders rush out of a thin stock, the price can fall too far, and whoever buys from them gets paid for it.
The stock is down 25%+ or 40%+ from yesterday's close on 1 million+ shares and $2 million+. Buy when a 5-minute candle closes above the previous one's high.
Stop: today's low, at most 10% away. One try a stock, up to 3 a day.
Grid (8): down 25%, 40% x entries 9:45-11:00, 11:00-2:00 x exit 2R, close.

**C4. First red day (short).** After a run of several days, the last buyers are chasing, and small companies often sell new shares into the spike.
Yesterday's close was 1.5 or 2 times the lowest of the five closes before it, with $5 million+ traded. The five with the most dollar volume. Short from 9:35 to 11:30 when the price breaks
under both yesterday's close and the first 5 minutes' low. Stop: today's high so far, 5% to 20% away.
Grid (8): run 1.5x, 2x x any open, only opens above yesterday's close x exit 2R, close.

**C5. Small-cap index breakout.** Round 1's S1 rule on IWM, the fund that holds 2,000 small companies, with S1's costs. This checks if the one idea that passed also
works for small caps.
Grid (12): band 0.75, 1.0, 1.25 x sides both, long only x checks every 30, 60 minutes.

44 versions, 114 with round 1.

**Pass rules:** the same six as round 1, except that the t-statistic must be at least **2.0**, because this is a second round of tries.

**Changed before any C1 to C4 result was seen:** some tickers hold a flat placeholder price, with no volume, before an IPO. That made new stocks look like
they were up 70%. A stock must now have really traded on the earlier days it is compared with.

**Final test:** if anything passes, the version with the best Sharpe on 2016-2024 gets one run on 2025-2026 small-cap data. That is a weaker check than round 1's,
because the old project looked at small caps in those years. The paper test would be the real one. If nothing passes, 2025-2026 stays closed.

## Round 2 result

**C1 to C5 all fail.** 1 of the 44 versions made money (a $77 gain in nine years). No final test was run, so 2025-2026 small-cap data stays closed for these rules.
Outputs: `results/c1.txt` to `results/c5.txt`, and `results/why_small.txt`.

The random-entry check was fixed in this round, for both rounds: it now draws from every stock an idea was watching, not only from those that later triggered.

# Round 3: Momentum's way, as he says it

Written on December 28, 2026, before any of these results. The owner asked to go back to every video and learn the method properly. All 29 videos were
transcribed; 13 of them had only been looked at before, never listened to. The trades he shows from December 9 to 11, 2026 were matched to real
candles. They were used to understand the rule, not to test it, so those three days are left out of any final test.

**What he does that rounds 1 and 2 didn't test**

| In the videos | In the old tests |
|---|---|
| Buys inside the flush candle, as soon as it is back over the last candle's low and the 9 EMA | Bought one to three candles later |
| Trades 8:00 to 10:00 ET, half of it before the open | 9:30 to 10:30 |
| Picks from the day's top gainers, many of which closed under $1 the day before | Needed a close of $1 or more |
| Wants something under the flush: VWAP, or an old high that price has since broken | Not tested on clean data |
| Sells in pieces on the way up | One exit |

**Stocks:** not a fund, yesterday's close under $20. At the time of the signal: up 30%+ on yesterday's close, $1 to $20, and 500,000+ shares traded since 4:00.
Delisted stocks are included.

**K1. The flush candle (long).** Why it might work: a dip under the last low sets off a crowd of stop orders at once. If buyers take all of that and price comes back
inside the same minute, the sellers are used up, and the ones who just sold may have to buy back higher.
On 1-minute candles, 8:00 to 9:59: at the last close the 9 EMA is over the 20 EMA and price is over VWAP. This minute trades under both the last candle's low and the
9 EMA, then back over both. Buy at that moment. Stop: 1 cent under this minute's low so far, at most 10% away. Up to 3 tries a stock. Everything is sold by 11:00.
Grid (8): any flush candle, only with support (VWAP or a broken old swing high within 2% of the low) x every stock, only the leader (most dollars traded so far) x sell all at 2R,
sell in pieces (half at 1R, then stop at the entry price, rest at 3R).

**K2. The coach (long).** Why it might work: he says he skips most flush candles, and that knowing which ones to skip is the skill. A model can learn that from thousands of past ones.
It scores every K1 flush candle with what the chart shows at that moment: trend, distances to VWAP, the EMAs and old highs, volume on the way up and down, wicks, the daily chart, shares outstanding,
time, and how well yesterday's gainers held up. It learns only from years before the one it trades.
Grid (4): buy when it expects a profit after costs, buy its top 2% x 2R, pieces.

**K3. The coach, any minute (long).** The same model, but free to buy at any minute from 8:00 to 10:59, not only on a flush candle. Stop: the low of the last 5 candles, 2% to 10% away.
This is the widest test of buying these stocks from the chart alone: if it finds nothing, no simple chart rule will.
Grid (4): expects a profit, top 2% x 2R (flat by 11:30), no target (flat by the close).

**K4. The coach, short.** Shorting big gainers is the only small-cap idea so far that made money before costs. The model picks the minute, 9:30 to 2:59.
Stop: the high of the day so far, 5% to 25% away. 3% borrow a trade. Shares to borrow may not exist in real life, so a pass here would still need that checked.
Grid (4): expects a profit, top 2% x 2R, no target (flat by the close).

**K5. The waiting bid (long).** Added after K1 to K4 were written but before any result of this round was seen. Why it might work: K1 to K3 pay the spread to get in and again to get out, about 0.75% a trade, which is
more than most of these moves. A flush is a crowd of stop orders that have to sell at any price, and the ones who are paid for it are the bids already waiting underneath. So wait there instead of chasing the bounce.
- Every minute from 8:00 to 14:59, for each stock on the list with no open trade: a buy limit order for that minute only, at the last close minus a multiple of the average 1-minute range (high minus low of the last 10 candles), rounded down
  to the cent, at least 1% under the last close. Filled only if a trade prints at least 1 cent lower than the order, and then at the order's price, never better.
- Stop: as far under the buy as the buy was under the last close. Target: a sell limit part of the way back to the last close, filled at that price only if a trade prints 1 cent higher, and not in the minute of the buy.
  Still open after 10 minutes: sold at the market (if the stock is halted then, at the first price after the halt). Stop first when a candle touches both, the minute of the buy included. After two stop-outs a stock is dropped for the day (his rule).
- Limit fills pay no spread. Stops pay 1% slippage and half the spread, time exits half the spread. Double costs doubles both.
- Random entries: a market buy at the open of a random minute in which that version had an order waiting, same stop, target and time limit in %, same size, half the spread to get in.
- Grid (8): 1.5 or 2.5 ranges down x any stock or only in his uptrend (9 EMA over 20 EMA, price over VWAP) x target halfway back or all the way back.

**K6. The coach places the bids (long).** Also written before any result of this round was seen. K5 catches every flush, the good and the bad ones. He says the skill is in skipping. So the model decides which bids go out:
it learns from every K5 bid of earlier years that would have been hit (any stock on the list), what the chart and filings showed when the order was placed, and how it ended. It can't know if a bid will be hit, so it predicts
the result if it is hit.
- Same orders, fills, stops, targets, 10-minute limit and costs as K5. Each minute the bids with the best scores go out first, and only as long as the account has the money for them (open trades count).
- Grid (8): 1.5 or 2.5 ranges down x target halfway or all the way back x every bid it expects to make money, or only the top 2% of last year's scores.

36 versions, 150 with rounds 1 and 2.

**The model (K2 to K4):** gradient-boosted trees from scikit-learn, one fixed setting, no tuning: 300 trees, learning rate 0.05, at most 31 leaves, at least 200 examples a leaf (50 for K2), the average of 3 random seeds.
It predicts the trade's result after costs, in percent of the money put in, cut off at plus or minus 50%. For each year from 2017 on it is trained on all earlier years. "Top 2%" is measured on the predictions for the year
before. Trades from 2018 on are therefore all out of sample.

**Fills and costs**
- K1 and K2 use every real trade print of the entry minute. Buy at the highest print in the second after the signal. A stop in that minute sells at the lowest print in the second after it is hit.
  Prints that don't count for the official high and low (odd lots, late reports) are ignored.
- After the entry minute, 1-minute candles: stop first, stops filled worse by the average slip measured on real prints. A limit sell fills only if price trades 1 cent past it.
- K3, K4 and random entries pay half the usual bid-ask spread on each side, measured on real quotes for a random sample of these stocks at these times before any result, plus 1% extra on stops.
- No buying in a minute without trades (halts).
- Double costs means twice the slip and twice the spread.

**Size:** as in round 2: 0.5% risk a trade, at most 40% of the account in one stock, no margin, 2% daily loss stop.

**Pass rules:** the same six, except that the t-statistic must be at least **2.5**, because this is the third round. For K2 to K4, "60% of versions profitable" counts 2018 to 2024.

**Final test:** if anything passes, the version with the best Sharpe up to 2024 gets one run on small caps from January 2025 to December 24, 2026, without December 9 to 11, 2026. As in round 2, that is a weaker check, and live paper trades
are the real one. If nothing passes, those years stay closed, and the best version may still be paper traded, labelled as unproven.

**Settled while writing the code, before any K1 to K4 result was seen**
- Stocks that closed between $0.05 and $1 the day before are in (he often trades those). Rounds 1 and 2 needed $1. A stock with no trading in the 14 sessions before is out: there is no real "yesterday's close" to compare with.
- The candle before a signal must have had trades, so a signal never uses a stale candle from before a halt.
- A buy counts only if the highest print in the next second is what we pay. If the stop is hit while still buying, the loss counts in full.
- Each tree split looks at a random half of the facts, otherwise the 3 random seeds would give 3 copies of the same model.
- K3 learns from every third minute (neighbouring minutes are nearly the same trade) but scores and trades every minute. K4 learns, scores and trades every fifth minute.
- The coach sees 76 facts (`NAMES` in coach.py), plus 8 about the flush candle for K2. Each one is known when the candle before the buy closes; a test changes the future and checks that no fact moves.
- Shares outstanding come from SEC filings and are known for about 7 in 10 of these stock-days. Where they're missing the model is told so. That is all shares, not the float: the real float isn't free.
- Spread: a line in logs on price, dollars traded in the last 5 minutes, and before or after the open, fitted to 1,600 random quotes so that the average cost is right. Never under half a cent a side.
- "Top 2%" of 2018 is measured on the scores for 2017, and so on. The score for a year never uses that year's results.
- **A bias in my own data, found and fixed before any result.** The list of big gainers was made from the daily bar's high, and that high leaves out pre-market trades. So a stock that was up 40% at 8:30,
  faded, and never got back to +30% after the open wasn't on the list. Those are the worst stocks to have bought at 8:30, and leaving them out would have made every pre-market buy look better than it was.
  The first K3 and K4 runs were stopped before they printed anything. `data_fetch.py early` now checks every small stock with 500,000+ shares that day in half-hour bars from 4:00 to 9:30 and adds the missing ones.
  Rounds 1 and 2 only traded after 9:30, so they aren't affected. The spread sample was drawn before this fix.
- **A mismatch between the test and the live version, found and fixed before any result.** `newday_check.py` rebuilds past days the way the paper account will see them and compares. Same stocks and identical candles, but for companies that had
  changed their ticker the test data only knew the time since the change (highs of the last 60 and 250 days, sessions listed, share mergers). `data_fetch.py history` now adds the year before under the new ticker, as on a live chart.
- When several moments come in the same minute and there isn't money for all of them, the highest score goes first.
- Warrants, rights and units are out (five-letter tickers ending in W, R or U, 3% of the list). They aren't shares, he never trades them, and many brokers don't offer them.
- 17 of the 76 facts come from SEC filings and split records, added before any result: deals to sell new shares in the last 30 and 365 days, prospectuses for resale, registrations, listing warnings, late reports,
  fresh 8-K or 6-K reports by the minute they became public, foreign or Chinese company, biotech, blank-check company, years public, and reverse splits in the last year. Why: a company that is ready to sell shares
  can sell them into a spike, and that is one of the main reasons spikes fade. Historical news isn't available for free, so there is no news fact. No version is added by this.

**K6 passed all six rules, and it was fake. The mistake, the fix, and what is run again** (December 28, 2026, after K3 to K6 were seen)
- The first run of K6 made +573% in the walk-forward test with a profit factor of 3.90. That is too good, so before believing it the real trades behind its fills were downloaded (`late_reports.py`).
- 835 of the 1,069 trades of its best version were between 8:00 and 8:15. In 55 of 60 of those picked at random, nothing traded under the bid on any exchange. The low of the candle came from off-exchange trades that were made
  earlier, at another price, and reported late: until March 2026 those systems were closed overnight, and FINRA let firms report the trades of the night until 8:15. From 8:16 on the fills were real (13 of 13 before the open, 58 of 60 after).
- Measured on 70 stock-days (`results/late_minutes.txt`): 66% of the off-exchange reports at 8:00, and up to 45% in the minutes to 8:14, are more than 1% away from every exchange price of the minute before. From 8:15 on it is about 0%.
- So the model had learned to spot reporting errors, not trades. **The first runs of K3, K5 and K6 are void.** K4, and everything in rounds 1 and 2, only trades after 9:30 and isn't affected.
- **Fix, for K1, K2, K3, K5 and K6: nothing is bought, stopped out or sold before 8:16.** Facts and candles before that stay as they are, because a live chart shows the same thing. Nothing else changes. K1 and K2 have not been run yet.
- The versions stay the same 36. Because this kind of mistake can hide in candles, **a K idea that passes now also has to pass rule 7** (real fills): every trade is replayed on the trades made on exchanges only. A bid counts as hit when one of them is at
  least 1 cent under it, a target when one is at least 1 cent over it, a stop sells at the lowest price of the second after it's hit, a time exit at the lowest price of the first second. The sell order counts from 1 second after the buy. The profit factor must still be at least 1.10.

## Round 3 result

| Idea | 2019-2024, after costs | Versions that made money | Verdict |
|---|---|---|---|
| K1. The flush candle (long) | -$24,988 on 2,838 trades, profit factor 0.44, worst drop -100% | 0 of 8 | Fail: every rule |
| K2. The coach picks flush candles (long) | -$11,815 on 245 trades, profit factor 0.40, worst drop -48% | 0 of 4 | Fail: every rule |
| K3. The coach, any minute (long) | -$14,414, profit factor 0.85, worst drop -66% | 0 of 4 | Fail: only the random-entry rule passes |
| K4. The coach, short | +$10,868, profit factor 1.12, worst drop -37% | 2 of 4 | Fail: rules 1, 3 and 6 |
| K5. The waiting bid (long) | -$25,000, profit factor 0.47 | 0 of 8 | Fail: only the random-entry rule passes |
| K6. The coach places the bids (long) | +$1,537 on 79 trades, profit factor 1.79 | 4 of 8 | Fail: rules 1 (t 2.3, 2.5 needed), 2 and 3 |

- A dry run of K1 on the data up to November 2022, only meant to catch crashes, showed part of its result before the full run. The rules were committed before it, and nothing in the test was changed after it.
- `his_rules.py` then shows what each of his rules did to the flush candle, one at a time (`results/his_rules.txt`). It describes the past and picks nothing. The two rules about the tape were added after that dry run, but were fixed before their own results were seen.
- K3 to K6 are the runs after the fix for late reports. The first runs of K3, K5 and K6 are void, and K6's is kept in `results/void_k6_first_run.txt`.
- **What it says about buying:** K3's model does tell better moments from worse ones (it beats 99% of random entries), but even its best moments lose money after costs. Buying at a random minute loses far more. K2's model is the same: it can spot the worst flush candles, but its best 2% still lose.
- **What it says about shorting:** K4's scores are right about the extremes and wrong about the middle. Round 4 follows from that, and it was written down as hindsight.

# Round 4: the model's best shorts, made as real as free data allows

Written on December 28, 2026, after K3, K4 and K5 were seen (K6, K1 and K2 were still running) and before anything in this part was run.

**What round 3 showed.** K4 fails its own rules. The walk-forward test had only 2018 to choose from in 2019, took the version that shorts everything with a positive score, and lost 35% that year. But the two versions that short
only the top 2% of scores made money in 6 of 7 years, after costs, with t-statistics of 4.7 and 4.2. Picking them now is picking after seeing the answer, so 2018-2024 can no longer prove them. It can still break them. The
years 2025-2026 are unopened for small caps, and this idea gets the one look.

**F1. The best shorts.** Why it might work: a small company that doubles overnight often sells new shares into the spike, the late buyers run out, and most people who would bet against it can't borrow the shares, so the price
goes higher than it should. That last part is also the danger: if we can't borrow them either, the profit isn't real.
- The model, its 76 facts, the stop, the costs and the size are K4's. Nothing is retrained, added or tuned.
- Grid (12): the top 1%, 2% or 4% of last year's scores x last entry before 11:00 or before 15:00 x cover at 2R or at 15:55.
- **Not traded:** stocks on Nasdaq's threshold list the evening before (too many undelivered shares, so probably nothing to borrow), and stocks under the short-sale restriction (they fell 10% under the last close yesterday, or
  today before the entry), because a short order must then wait for an uptick. Stocks listed on the NYSE or NYSE American have no free list, so for them this check is missing.
- Random entries, costs and account limits as in K4, on the same stocks and hours, with the same stocks left out.

12 versions, 162 in all four rounds.

**Pass rules:** the same six, with a t-statistic of at least **3.0**. And a seventh:

7. **Real fills.** For every trade of the version with the best Sharpe on 2018-2024, the real trades of the minutes it gets in and out are downloaded. Short at the lowest price paid in the first second of the minute (or the next
   trade after it). A stop buys back at the highest price paid in the second after it's hit, a close at 15:55 at the highest price in that minute's first second. No other spread or slippage, the same 3% borrow. The profit factor must still be at
   least 1.10.

**Also reported, not a rule:** the result with a borrow fee of 5% and 10%, by year, and with the best 5% of days taken out.

**Final test:** only if all seven pass, that one version runs once on small caps from January 2025 to December 24, 2026, without December 9 to 11, through the paper account's own code (`replay.py --final`). Whatever comes out is
reported and nothing is changed after it. The old project looked at small caps in those years, so live paper trades stay the real test.

**Before the final test was opened** (December 28, 2026)
- All seven rules passed. The version with the best Sharpe is the top 2% of scores, last entry before 11:00, cover at 2R. Its walk-forward profit factor is 1.50, with real prices it is 1.71 over all seven years.
- An extra check that wasn't a rule: 53 of its 54 profit targets really traded at least a cent past the target on an exchange (in the final test 12 of 13, `results/f1_targets.txt`).
- The first run used borrow lists with 572 days missing, because the website sometimes answers with a page instead of the file. It was thrown away unread. All 2,258 days are there now, and round 4 refuses to run without them.
- The rule and the model were frozen and committed first (`paper_small.json`). For 2024 the paper account's own code makes the same 76 trades as the test, to the cent (`same_trades.py`, `results/same_2024.txt`).
- K1 and K2 are still waiting for their data. Their rules were fixed before any of this and won't change. If one of them passes on 2016-2024, its best version also runs once on 2025-2026.
- Also reported for the final test: real fills (rule 7), double costs, and borrow fees of 5% and 10%.

**The final test** (December 28, 2026, 19:05 UTC, opened once; `results/holdout_log.jsonl`)
- 494 sessions, 85 trades, **+$2,590 (+10.4%)**, profit factor 1.51, worst drop -6.0%, better than all 1,000 runs of random entries. SPY made 29.2%. Output: `results/final_f1.txt`.
- At the prices really paid: +$2,069 (+8.3%), profit factor 1.38. At double costs: +$666. With a borrow fee of 5% a trade: +$1,568, with 10%: -$828. Output: `results/final_f1_checks.txt`.
- 2025 made 11.0%, 2026 lost 0.5%. The likely range for the true total is -0.9% to +20.7%, so this is encouraging, not proof.
- Nothing was changed after it. The rule, the model and the pass marks for paper trading are the ones frozen before.

**Checking the live version against it, before the first paper trade** (December 28, 2026)
- Whole days of 2026 were rebuilt from scratch the way the paper account does it, and compared with the test trade by trade and fact by fact. August 18 came out different, with two trades instead of three. Two causes:
- **The live bot knew more than the tested one.** It looked each ticker up in the SEC's list and found nearly every company. The test had gone by company names and found about 7 in 10 (64% in 2026), so its model never saw any filings for the rest.
  Fixed on the live side: the paper account now uses the test's own company list (`paper_small_companies.csv`) and takes share counts from the same SEC tables. The rule, the model and the test weren't touched.
- **Did those gaps hide a peek at the future?** No (`results/company_links.txt`). Companies that still exist and companies that are gone were found about equally often (75% and 74% in 2020, 73% and 75% in 2024), and in 2018-2024 the rule made the same on found
  ones (+0.14% of the account a trade) as on missing ones (+0.15%).
- **After a change of ticker, a company is in the test's list twice for a while**, about 2% of the big gainers. No trade was booked twice, but it nudges two facts, how many stocks are running and how well the last gainers held up. A live run sees every company once.
  Counted that way, the final test makes **+10.0% on 83 trades** instead of +10.4% on 85, and 75 of the 85 trades are the same (`replay.py --once`, `results/final_f1_once.txt`). This was a second look at 2025-2026, but nothing was chosen with it.
- **A stock that vanishes overnight.** ORIS was one of June 23's big gainers and was gone from the market the next day. The test counts it among "yesterday's gainers". The live bot asked only for tickers that still exist, missed it, and that
  changed a trade on June 24 and on June 29. Each evening the paper account now writes down that day's gainers, and on the days after, the longer of the two lists counts. It starts from the test's own last ten sessions (`paper_small_evenings.json`).
- **The 0.5% risk limit is now a hard cap.** In the final test's books 13 of the 85 trades risked a hair more than 0.5% of what the account had at that moment (0.506% at most): the stop is rounded up to a whole cent after the size is
  worked out, and a trade after a loss was still sized on the morning's account. The paper account now rounds the shares down until it fits. That can only make a trade smaller. The final test keeps its 85 trades and ends 43 cents higher.
  The pass/fail report measured this rule with the wrong account value and would have failed a healthy bot. It's fixed, and the limit itself didn't move.
- **The trades were worked out a second time** by separate, simpler code written straight from these rules (`check_f1.py`, `results/check_f1.txt`): 6,834 trades of all 12 versions and the 85 of the final test. Entry, stop, exit and result are
  the same every time, none of the stocks was on the no-borrow list, and with any one rule broken on purpose the check reports differences. `check_k1.py` does the same for the flush candle (`results/check_k1.txt`).
- The paper account builds its own data every evening. 24 days of 2026 were rebuilt that way from fresh downloads, 18 with trades and 6 without, and **all 24 gave the test's trades** (`python3 same_trades.py live DAY ...`, [output](results/live_check.txt)). On 4 of them a few of the model's facts were slightly off, because some companies changed their ticker during the year. That changed no trade.

**The first paper session** (December 28, 2026)
- The first try, at 4:20 PM New York time, was refused. A request for "today" reaches into the last 15 minutes, and the free data plan doesn't sell those. Nothing was booked. Requests on the day itself now end 16 minutes earlier, and the second try went through.
- 23 big gainers, 8 of them inside the rule's limits before 11:00. The best score was +5.56% (COOT at 9:40), and a trade needs +11.00%, so there was no trade. The refused try counts as a day with data errors in the pass/fail rules.
- Six minutes later the day's open, high, low and close were the same for all 23 stocks. Only the volume grows with trades after the close, and no entry or exit uses that.

# Round 5: the night plan

Written on December 28, 2026, before its result. The owner picks up to three stocks each evening and wants the entry and the exit drawn on the chart the night before. So the plan has to be known the night before, and it should be tested before anyone trades it.
C2 already showed that buying the day after a big day loses money, least so for stocks that were up 40%+ and break yesterday's high. This round tests that same idea with lines that can be drawn in the evening.

**N1. The night plan (long).** The stocks are C2's: small caps at $1 to $20 that closed up 20%+ or 40%+ yesterday, in the top quarter of their range, on 5 times their normal volume and 1 million+ shares. The three with the most dollar volume.
Buy when the price passes yesterday's high by a cent, from 9:30 to 11:00, at most 2% over that line. If it opens more than 2% over the line, there's no trade. If it jumps over the line later, the order waits at the 2% limit. Stop: 5% or 10% under the entry.
Sell at 1.5 or 3 times the risk, or at 3:50 PM (Trade The Pool closes everything ten minutes before the bell). One try a stock.
Grid (8): up 20%, 40% x stop 5%, 10% x target 1.5R, 3R.

Costs, size and pass rules are round 2's, but the t-statistic must be at least **3.0**, because this is a fifth round of tries. 2025-2026 is used up as a test, so even a pass would only earn a paper test. 170 versions in all five rounds.

**What the result is used for:** the owner's evening page shows this plan with its real track record next to it. `night_signs.py` then looks at what separated the better trades from the worse ones, at ten things known by the open and written down here first:
up 80%+ yesterday, usually under $1 million a day, under $5, $50 million+ traded yesterday, closed within 5% of the high, up on the day before that too, a reverse split in the last year, opens over yesterday's close, passes the line in the first 15 minutes, and SPY up on the day before.
As with `his_rules.py`, a sign only counts if the gap is at least 3 standard errors. It describes the past and doesn't make a new version.

*Note:* these rules were saved to git a few minutes after the first run, because one of the project's tests needed an example for N1 first. Nothing in them was changed after the result was seen; the paragraph on the signs was written after N1's result and before the signs' own.

## Round 5 result

**N1 fails every rule.** All 8 versions lost money. The walk-forward test lost 9.6% (347 trades, profit factor 0.88, better than 46% of random entries). None of the ten signs separated good trades from bad ones. Outputs: `results/n1.txt`, `results/n1_signs.txt`.

# Round 6: his way, from his own articles

Written on December 28, 2026, before any of these results. The owner asked to read all of Momentum's articles and learn his way. All 186 on trademomentum.org were downloaded. For this round 38 were read, most of them to the end, and the
other 148 were searched for sentences in which he states a rule or a trade. (They were all read to the end after this round and before round 7.) The articles add things the videos didn't make clear, and that no earlier round tested.

**What is new in the articles**

| In the articles | In the old tests |
|---|---|
| He now puts trading after the bell first, because pre-market moves "pop and drop" | K1 to K3 also bought before the open |
| Usually one stock a day, the most obvious runner | Most versions took every stock on the list |
| Three setups he ranks first: the flush that comes back, the pullback to the moving average that holds, the pre-market high that breaks and then holds | K1 bought any one-candle dip under the 9 EMA, S2 and C1 bought breakouts at the break |
| Never the first candle of the open. At least 2 to 1 room. Done after 3 losses, and by 11:00 | Not required |
| Stop to the entry as soon as price breaks the last candle's high, part sold at the old high, the rest trailed under each 1-minute low, everything out at a topping tail | 2R, two pieces, or no target |

**Changed before any result was seen.** The first version of these rules (git history, commit 5a8a8b4) used his "90 EMA" on 1-minute candles. Before running it, the rules were checked on 14 stocks from his articles that he traded after the bell, on 10 days, only to see if a signal comes where he bought.
None did. So his 10-second and 5-second charts were rebuilt from the real trades of those days:
- In 5 of the 6 places where he names a price for his 90 EMA, it fits a 5-second chart within about a cent. On a 1-minute chart it fits in none of them, because the line is 2 to 45% lower.
- On the six of those stocks that were rebuilt from 9:00 on, the 1-minute 9 EMA was typically 0.3 to 1.7% away from his line between 9:32 and 9:45. So on 1-minute candles his "90 EMA" is the 9 EMA, which is the line K1 used too.
- He gets in while the candle is still moving, with the stop under the last candle. Waiting for the next open came too late.

With the rules below, a signal comes within 2 minutes and 3% of 7 of his 27 trades after the bell (ZYBT: he bought 1.28 with a stop at 1.21, the rule says 1.29 and 1.20). So they catch his setups, but far from all of his trades. No result was looked at in this check, and those days are in 2025 and 2026, outside the test.

**H1. His way after the bell (long).** Why it might work: people place their stops under obvious lows, and a dip there fills everyone who wanted to sell. If the price then turns up again at a line that many traders watch, the sellers are done and the ones who were shaken out may buy back.

A setup is read when candle j has closed, on 1-minute candles:
- **Flush:** in the last 3 candles the price went under the lowest low of the 5 candles before them, and under the 9 EMA.
- **Pullback:** in the last 2 candles the price came back to 1% over the 9 EMA or lower. Both closed over the 20 EMA, and the last lows held (so it is not a flush).
- **Retest:** a candle from 9:31 on closed over the pre-market high on more volume than the candle before it (the first one that does). No candle has closed under that line since, and within 15 candles one of the last 2 candles is back at 1% over it or lower.

**The order, the same for all three:** a buy stop 1 cent over candle j's high, and over the 9 EMA, that waits during the next candle only. Skipped if it would fill more than 2% higher, or if that candle opens at the stop or lower.
The stop goes 1 cent under candle j's low, at least 1% and at most 10% away.

**Around it**
- Round 3's stocks: up 30%+ on yesterday's close, $1 to $20, 500,000+ shares since 4:00, not a fund, warrant, right or unit, yesterday's close under $20, delisted stocks included. Of those only the day's leader at that minute (most dollars traded so far).
- The front side: the last close over VWAP, and the 9 EMA over the 20 EMA.
- Buys from 9:32 to 10:44, so the first candle of the day is never bought. One position at a time in a stock, 3 tries a stock, no new trades after 3 losing trades that day. Everything is sold at 11:00.

**Exits**
- *2R:* everything at twice the risk.
- *His:* once a finished candle has traded over the high of the one before it and closed over the entry price, the stop moves to the entry price. Half is sold at the first level that is at least the risk away: the high of the day before the buy, or a whole or half dollar.
  After that sale the stop follows 1 cent under the low of each finished candle and never moves down. A topping tail, which is a finished candle that made a new high of the day and closed in the lowest third of its range, sells everything at the next open.

Grid (12): flush, pullback, retest x any room, or at least 2R of room to the day's high x 2R, his. 182 versions in all six rounds.

**Costs:** half the usual bid-ask spread (measured in round 3) on the buy. Stops: 1% worse than the stop, or than the open if it opens under it, plus half the spread. Limit sells pay no spread but need a trade 1 cent higher. Market sells pay half the spread. Double costs doubles all of it.
A stop touched in the minute of the buy counts as a loss, as in every round, although the dip may have come first. The result at perfect prices, and the result without those unclear trades, are shown too, so it is clear whether the idea or the assumptions decide.
**Size:** 0.5% risk a trade, at most 40% of the account in one stock, no margin, 2% daily loss stop.

**Random entries:** each trade is replaced by a random minute of the same year, from 9:32 to 10:44, in which the day's leader was on the front side, with the same stop distance in %, the same exit and the same size.

**Pass rules:** the same six, with a t-statistic of at least **3.0**. Anything that passes also needs rule 7 of round 3 (real fills). 2025-2026 is used up as a test, so even a pass would only earn a paper test.

**Described, not tested as versions** (as in `his_rules.py`: a gap only counts if it is at least 3 standard errors): his filters one at a time on all these signals, every stock on the list included. The day's leader, before or after 10:00, under 20 million shares, today's volume already
5 times a normal day's, at most 10% over VWAP, $2 to $10, 5%+ to the next old high on the daily chart, less volume on the pullback than on the way up, clean candles, and yesterday's gainers held up well (his "hot cycle").
His news filter can't be tested: old headlines aren't free.

*Note:* these corrected rules were saved to git after the first run, not before it. The command that should have saved them stopped because a project test found a leftover cache folder, and the run started anyway. Nothing in the rules was changed after the result was seen, except the count above:
the text first said "about half of his trades", which was a guess. Counted, it is 7 of 27. Three lines were added to the output: the result without the unclear trades (promised above), the result with the smaller stop slippage measured in round 3, and signals that meet many of his filters at once.

## Round 6 result

**H1 fails every rule.** All 12 versions lost money, and the walk-forward test lost 55.3% (232 trades, profit factor 0.35, better than 0.7% of random entries). Output: `results/h1.txt`.
Before costs the setups are close to a coin flip: -0.99% to -0.20% a trade when an unclear candle counts as a loss, -0.58% to +0.26% without the unclear ones. Costs then take 1.1 to 1.5% a trade.
With the smaller stop slippage measured on real trades, and without the unclear ones, it is still -0.58% to -1.27% a trade.

# Round 7: what the rest of his articles add

Written on December 28, 2026, before any of these results. The owner asked to make the bot profitable with everything the articles say. By now all 186 have been read to the end. Most of it was already tested in rounds 3 to 6. This is what was not:

| In the articles | In the old tests |
|---|---|
| A stock that was halted: never buy the first tick of the reopening. Wait for a dip, then for the price to take back its level, with the stop under the low. "No reclaim, no trade" | Never tested. Nothing was bought in the minute a halt ended |
| "No wick, no entry": the trigger he demands is a candle with a long lower wick at the 9 EMA or VWAP | Round 6 bought over the last candle's high, wick or not |
| The 5-minute chart is his main chart. The 1-minute chart is only for timing | Every rule read 1-minute candles |
| Leave it alone if the spread is a real share of the stop distance, if the company has just filed to sell shares, or if the last days' gainers didn't follow through | Spread and share sales were never used as a rule |
| A stock that lost VWAP, comes back to it with more volume, fails there and makes a lower high is the one short his site describes | F1's model sees how far VWAP is, not how often the price was turned away there |
| "Virtually all individual trading losses can be traced to their aggressive orders" (a study he quotes) | K5 and K6 used waiting orders. Only K6's deepest and pickiest ones were good |

**M1. After a pause (long).** Why it might work: during a trading pause nobody can get out. At the reopening everyone who wants out sells at once. When that is used up and the price takes back the level it reopened at, the forced sellers are gone.
- A pause, seen on candles: 4 to 60 minutes in a row without a trade in regular hours, in a stock on the list that was busy just before (trades in 5 of the last 6 minutes, $100,000+ in the last 5). On 45 random days, 111 of 117 of these are on Nasdaq's own
  list of halts, all 111 with the same reopening minute (`python3 pauses.py check 5`, [output](results/pause_check.txt)). There are 4,383 of them.
- *First tick,* what he never does: buy at the reopening price, stop 10% under it.
- *Reclaim,* his way: within 15 minutes the price has been at least 1% under the reopening price, and then a candle closes back over it. Buy at the next minute's open, at most 2% over that close. Stop a cent under the lowest price since the reopening,
  at least 3% and at most 15% away. If the stock is paused again first, there's no trade.
- *Quick:* sell at 1 times the risk, or after 10 minutes. *2R:* sell at twice the risk, or after 30 minutes (his time stop). A stock that is paused at that moment is sold at the first price after it.
- Buys from 9:31 to 14:59, up to 3 a stock and day.
- Costs: the real spread after 200 random pauses was measured first ([pause_spread.txt](results/pause_spread.txt)). It's 2.1 to 2.5 times as wide as just before the pause, for at least half an hour. So M1 pays 2.4 times the usual spread, on the way in and out.

Grid (8): paused on the way up, on the way down x first tick, reclaim x quick, 2R.

**M2. The wick (long).** Why it might work: a long wick under a line that many traders watch shows that the price was pushed through it and buyers took all of that back within one candle. The low of the wick is a clear place for the stop.
On the 5-minute chart the wick and the stop are bigger, so the spread is a smaller part of the risk.
- Candles of 1 or of 5 minutes. The first one that counts starts at 9:35, the last buy is at 10:59, and everything is sold at 11:30.
- The candle: its low reaches the 9 EMA or VWAP (at most 0.3% over it), it closes over that line, the wick under its body is at least half the candle and twice the body, and the candle is at least 1% high. The 9 EMA is over the 20 EMA and the close is over VWAP.
- Buy at the next open if that is over the wick's low and at most 2% over the close. Stop a cent under the wick, 1% to 15% away. 3 tries a stock, and done for the day after 3 losing trades, as in round 6.
- *His checks,* at least 4 of these 5: the 9 EMA is over the 20 on the 5-minute chart; the SEC's files on the company are known and show no sale of new shares in the last 30 days and no registration or effective shelf in the last 90; the whole spread is at most a fifth
  of the stop distance; yesterday's gainers closed at 84%+ of their highs on average (his hot market); the upper wicks of the last five 1-minute candles average at most 0.75% of the price (clean candles).
  The last two did better in round 6 on these same years, and their numbers are the middle values of round 6's signals. So they're picked with hindsight. All five at once is met only 294 times in nine years, too rare to test.
- Exits: *2R,* or *his:* round 6's exits read on candles of the same length, plus his time stop: everything is sold if nothing could be sold at a profit within 30 minutes.

Grid (8): 1-minute, 5-minute x every stock on the list, his checks x 2R, his.

**M3. The failed bounce (short).** Why it might work: under VWAP the average buyer of the day is losing money. When the price comes back to it, many of them sell to get out even. If that turns the price down again at a lower high, the buyers are used up.
- On 5-minute candles, the first one starting at 9:35: a red candle gets to within 1% of VWAP or over it, and closes under it in its lower half. The 9 EMA is under the 20. The highest price of the last three candles is at least 3% under the day's high.
- Short at the next open, last one at 10:59. Stop a cent over that bounce's high (or over VWAP if that is higher), or at the day's high so far. Both 5% to 25% away. Buy back at 2R or at 15:55.
- Left out: stocks on Nasdaq's threshold list (known from 2018 on) and under the short-sale restriction. 3% borrow a trade.

Grid (8): any volume, more volume than the candle before x stop over the bounce, at the day's high x 2R, close.

**M4. The best shorts, second edition (short).** Why it might work: F1's model is the only rule that passed. It never saw the things he watches to decide that the easy part is over. Three changes:
- *His signs as facts.* 31 new ones next to the 76 old ones (`NAMES` in signs.py): the 5-minute chart (distance to its 9 EMA, 9 over 20, 20 over 50, body, wicks, volume, lower highs and higher lows in a row), how often VWAP turned the price away or held it and how long it has been on that side,
  topping tails, failed breaks of the pre-market high, pushes to a new high, how much of the drop a bounce took back and on what volume, pauses so far and their direction, the share of volume before the open, the gap, the fade before the open, the spread, the next half dollar,
  how often this stock ran 30%+ in the last year and how much of it it kept, yesterday's volume, and undelivered shares (a free sign of heavy shorting).
- *Before the open too.* He says pre-market gainers "pop and drop". So the model also learns from every fifth minute from 8:20 to 9:25, and half of the versions may short there.
- *Scored in units of risk.* F1 ranks moments by the expected result in percent of the money put in. The account sizes every trade by its stop, so what it earns is the result divided by the stop distance. Half of the versions learn and rank by that, cut off at plus or minus 3 times the risk.
- The rest is F1's: stop at the day's high so far, 5% to 25% away, last short before 11:00, 2R or 15:55, no stocks from the threshold list or under the short-sale restriction, 3% borrow, same kind of model.

Grid (12): scored in percent, in units of risk x from 9:30, from 8:20 x the top 1%, 2%, 4% of last year's scores.

**M5. The waiting bids, second edition (long).** Why it might work: a flush is a crowd of stop orders that sell at any price, and the ones who get paid are the bids already waiting underneath. In K6 the results rose with the depth of the bid and with the score,
and only the deepest bids with the best scores made money. This goes one step further in both directions.
- K6's orders, fills, stops, 10-minute limit and costs. The bids wait 2.5 or 4 average candles under the last price. The model gets the 31 new facts and is scored in units of risk.

Grid (12): 2.5, 4 ranges down x sold halfway, all the way back x the top 1%, 2%, 4% of last year's scores.

48 versions, 230 in all seven rounds.

**Costs, size and account rules** are those of rounds 3 to 6: half the usual spread on each market order, 1% extra on stops, 3% borrow on shorts, 0.5% risk a trade, at most 40% of the account in one stock, no margin, 2% daily loss stop, flat 5 minutes before the close.

**Random entries:** each trade is replaced by a random minute of the same year that the idea was watching, with the same stop distance in %, the same exit and the same size. M1: any minute from 9:31 to 14:59 in which a stock on the list traded.
M2: such a minute from 9:40 to 10:59 on the front side (9 EMA over 20 EMA, over VWAP). M3 and M4: every fifth minute in the version's hours in which the stock could be shorted. M5: a minute in which the version had an order waiting.

**Pass rules:** the same six, with a t-statistic of at least **3.0**. Anything that passes also needs rule 7 (every trade again at the prices really paid, profit factor still 1.10+).
M4 replaces F1's rule only if its walk-forward test also beats F1's on the same years, in profit (+$18,285) and in Sharpe (1.74).

**What a pass would mean:** M4 and M5 are second tries on years in which F1 and K6 were already seen, so a pass is weaker evidence than it looks. 2025-2026 is used up as a test. Whatever passes gets a paper account of its own, and only that can prove it.

**Described, not tested as versions:** every signal of M1 to M3 as one trade, at perfect prices and after costs, and for M4 how well its scores sort the moments of years it had never seen, next to F1's.

## Round 7 result

| Idea | Walk-forward 2019-2024, after costs | Versions that made money | Random entries beaten | Verdict |
|---|---|---|---|---|
| M1. After a pause (long) | -$17,844 on 1,750 trades, profit factor 0.73, t -4.9 | 0 of 8 | 8% | Fail: every rule |
| M2. The wick (long) | -$17,744 on 598 trades, profit factor 0.51, t -6.5 | 0 of 8 | 56% | Fail: every rule |
| M3. The failed bounce (short) | -$7,414 on 481 trades, profit factor 0.63, t -4.1 | 0 of 8 | 20% | Fail: every rule |
| M4. The best shorts, second edition | **+$23,662** on 543 trades, profit factor 1.57, t 5.2, worst drop -4.4% | 12 of 12 | 100% | **Pass, all six rules and rule 7. Beats F1 on the same years** |
| M5. The waiting bids, second edition (long) | **+$6,035** on 250 trades, profit factor 1.61, t 3.3, worst drop -3.7% | 12 of 12 | 100% | **Pass, all six rules and rule 7. The first long rule in small caps that does** |

Outputs: `results/m1.txt` to `m5.txt`. Rule 7: `m4_real.txt`, `m5_real.txt`, `m5_slow.txt`.

**His setups as fixed rules lose, all 24 versions.**
- M1: his rule, waiting for the dip and the reclaim, did worse than the first tick he warns about, in all four pairs, before and after costs. The best of the eight at perfect prices is that first tick after a pause on the way up, sold within 10 minutes: +0.90% a trade
  (+/- 0.39%). The spread is twice as wide then and turns it into -0.58%. Looked at afterwards: with the buy filled in the reopening auction without any spread it's +0.16% (+/- 0.41%), which can't be told from zero.
- M2: at perfect prices the wick loses 0.2 to 0.4% a trade. His checks and the 5-minute chart made the loss a little smaller, not a profit.
- M3: these stocks do fall afterwards, +0.9% to +1.9% a trade at perfect prices. Borrowing and the spread cost about 4%.

**What he looks at, handed to a model, helps.**
- M4 against F1, walk-forward on the same years: +$23,662 against +$18,285, Sharpe 2.12 against 1.74. So it replaces F1's rule, as written above. But **the gap itself could be luck:** the difference between the two has a t-statistic of 0.9.
  They're often in different stocks (the correlation of their daily results is 0.48).
- M4 at the prices really paid: +$22,558 on the walk-forward trades (profit factor 1.52), +$20,910 for the version with the best Sharpe (1.89). A 5% borrow fee leaves that version +$12,549 of its +$20,544, and at 10% it loses $1,848.
- M5 on trades really made on exchanges: 22 of the 250 walk-forward buys were never filled, and the rest made +$5,410 (profit factor 1.60, t 3.1). For the version with the best Sharpe it's 24 of 256, and +$6,509 of +$8,374. With orders that reach the market 10 seconds late it's
  +$4,986 and +$6,338.
- M5 trades rarely, 0.7 times a week, and not once in 2021. Two years, 2020 and 2024, made most of the money. Its results have nothing to do with those of the shorts (correlation 0.03).

**How much this proves:** both are second tries on years in which F1 and K6 were already seen, and 230 versions have been tried by now. M4's t-statistic of 5.2 is far above what luck gives with that many tries. M5's 3.3 is not: about one in ten times, 230 useless versions would bring at least one like it.

**What happens now:** each gets a paper account of its own, with the version that has the best Sharpe on 2018-2024: *in units of risk, from 8:20, top 2%* for M4, and *2.5 ranges down, all the way back, top 2%* for M5. F1's account stays as it is. New days decide.

**Frozen on the evening of December 28, 2026, before either had seen a new day** (`freeze.py m4`, `freeze.py m5`):
- Short bot 2: `paper_signs.json`, config `0c2bafdc`. Dip buyer: `paper_bids.json`, config `f151980d`. Both models learned from all of 2016-2024, and the bar for a score comes from 2024, scored by a model that hadn't seen it. Freezing M4 twice gave the same model, bit for bit.
- The Dip buyer's account goes one step further than its test: while trading, a buy counts only when the exchange tape shows somebody sold under the bid. On 2018-2024 that gives the 232 trades of rule 7 (`results/m5_tape.txt`).
- The paper account's own code makes the test's trades of 2024: 71 of 71 and 59 of 59 (`results/same_2024_round7.txt`). Two past days built from fresh downloads gave the same facts and signs in every cell (`results/newday_check_round7.txt`).
- Their first session is December 29, 2026. December 28 was over before the freeze, so it was only a dry run and isn't in the books. Neither would have traded: the best short scored 0.19 of the 0.39 it needs, and none of the 43 bids good enough to send was hit.
- Nothing about them was run on 2025 or 2026. Those years are used up.

# Round 8: his evening plan

Written on the evening of December 28, 2026, before its result. Each evening he names three stocks with a price to break, a price to hold (always "+ VWAP") and one or two targets. His drawings show the same path every time: over the line, a dip back to it that holds, then up to the target.
The owner follows these plans. The levels are drawn by eye, so they can't be tested one by one, but the shape can.

**N2. Break, dip, hold (long).** Why it might work: a line that stopped a runner yesterday often becomes the place where buyers wait once it's broken, and buying the dip costs less than chasing the break.
- **Stocks:** C4's list, because all three of the evening's names fit it and none fits N1's: small caps at $1 to $20 that closed at least 50% over their lowest close of the five sessions before, on $5 million+ yesterday. The three with the most dollar volume.
- **Entry:** wait until the price trades a cent over yesterday's high, between 9:30 and 11:00. From the next minute an order to buy waits at that line until 11:00. It counts as filled when a later minute trades a cent under the line while the line is at or over VWAP (counted from 4:00).
- **Stop:** 5% or 10% under the line. His own holds that evening were 4%, 10% and 10% under the break.
- **Exit:** all at 1.5 times the risk; or half there and the rest at 3 times the risk with the stop moved to the price paid (he sells 50 to 75% at 1.5 to 2 times the risk and moves the stop to breakeven); or all at 3 times the risk. His first targets that evening were 3 to 5 times the risk away. What's left is sold at 3:50 PM.
- **Grid (6):** stop 5%, 10% x exit 1.5R, half, 3R. No version waits for his wick, because M2 already tested that.

Costs, size and pass rules are round 5's, with a t-statistic of at least **3.0**. 236 versions in all eight rounds. 2025-2026 stays closed. Next to it, a plain count for the owner's page: how far small caps got the day after a 20%+ or 50%+ jump, 2016-2024 (`results/next_day.txt`).

**Result (December 28, 2026, 10:12 PM Central).** N2 fails all six rules ([output](results/n2.txt)). All 6 versions lose, from -19.7% (10% stop, all at 3 times the risk) to -67.1% (5% stop, half and half). Walk-forward 2019-2024: 587 trades, -$5,788, profit factor 0.81, 31% won, better than 40% of random entries.
The tighter stop is the bigger loser at every exit, by a factor of 2.6 to 3.1. Before the spread, a trade makes -0.03% to +0.15% (+/- 0.3 to 0.4%) with the 10% stop and -0.46% to -0.66% (+/- 0.2%) with the 5% stop. One reading of the rules was settled in the code before the run: when one minute trades at the half target and at the price paid, the rest counts as stopped.
