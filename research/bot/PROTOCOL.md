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
