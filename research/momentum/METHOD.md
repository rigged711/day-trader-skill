# Momentum (@KevOfMomentum / momentum.official): the method, as exact rules

> **Audit, December 28, 2026:** the A+ long results in this log are wrong. The backtest dropped trades that hit the stop inside their entry
> candle, and the stock list left out delisted stocks. After the fixes the long loses money, and the short's results are smaller than shown.
> See [../bot/REPORT.md](../bot/REPORT.md). The rest is kept as a record of what was tried.

Source: the user's TikTok video (3 setups) and X thread (5-filter screener). Kept separate
from every other strategy tested. Each rule below is how the backtest codes it; where his
wording was vague, the choice made is noted so it can be tuned.

## 1. Nightly screener (5 filters, run after the close; finviz.com in his routine)
| # | Filter | Coded as |
|---|---|---|
| 1 | Price under $20 | close of day t < $20 (and >= $1) |
| 2 | Relative volume over 2x | volume_t / 20-day average volume >= 2 |
| 3 | Over 5M shares traded today | volume_t >= 5,000,000 |
| 4 | Float under 20M | SEC shares outstanding < 20M, as filed >= 14 days before t (float <= shares out, so stricter) |
| 5 | Market cap under $2B | close_t x shares outstanding < $2B |
Picks are traded the NEXT session (day t+1).

## 2. The three setups (long only, 5-minute bars, flat by 15:55)
**VWAP reclaim.** Price was below VWAP (2 of the prior 3 bars closed under it); a strong green
bar closes above VWAP (body >= 1.5x the average of the prior 10 bodies, volume >= 1.5x
average bar). Within 6 bars price dips to VWAP / 9 EMA (low within 0.2%) and holds (close
at or above it) = the "manipulation candle". Entry: buy-stop at its high (within 3 bars).
Stop: its low.

**Supply -> demand.** A past supply level (prior-day high, or an earlier high of day) is
broken by a green bar on >= 2x average volume. Within 12 bars price comes back to the
level (low within 0.3%), closes above it, with a bottoming tail (lower wick >= half the
bar's range). Entry: buy-stop at that bar's high. Stop: its low.

**Coiled breakout.** Price ran up (>= 2 average bar ranges in the 6 bars before), then a
shelf of 4-6 bars with a tight range (<= 1.5 average bar ranges) on falling volume; a bar
closes above the shelf high on >= 2x the shelf's average volume, with room above (no
prior-day high within 2R). Entry: next bar open. Stop: shelf low.

Exits tested: 1R, 2R, 3R, +10%, +20%, hold to 15:55.

## 3. Results so far
| Test | Data | Result |
|---|---|---|
| Setups on ALL stocks | 5m, 60 sessions, 2,936 stocks | 0 / 40 setup-exit combos positive in either half. Large caps -0.05 to -0.14%/trade, small caps -0.14 to -0.52% (5 / 20 bps a side) |
| Screener alone, next day | daily from hourly, 5,681 stocks, 2024-2026 | 2,257 picks (513 stocks, 3.6 a day). Buy open->close: 2024-25 +0.05% avg, median -2.5%; 2026 holdout -0.88%, median -1.5% (30 bps a side). Buy open, sell 10:30: -1.3% / -1.5% (t -2.9 / -4.5). Hold overnight into the next open, 2026: -3.9% (t -6.0) |
| Does each filter help? | same | Yes, relatively: dropping the float, relative-volume or 5M-volume filter each makes next-day results worse (e.g. no rvol filter: -1.8% a day in both periods). The filters find stocks that move (next-day high median +7.6% over the open) but they move both ways (low median -8.7%) |
| Screener + setups next day | 5m, 60 sessions | 76 trades; pooled -1.3%/trade, 30% wins. HOD break on picks +1.9% at 1R (n=30, not significant) |

## 4. Open questions / what would test it properly
- 60 days of 5-minute bars gives ~100 screener picks: too few. Years of 5m/1m bars are needed
  (Alpaca's free market-data API has them; the repo already uses Alpaca for paper trading).
- His routine is "process of elimination, pick the setups that fit": some discretion the rules
  cannot capture. A trade log of picks he (or you) actually take would test that part.
- True float (finviz) vs SEC shares outstanding.

## 5. Running it
After the downloads in `research/backtest` (see `research/README.md`):
`python3 research/momentum/screener.py` (nightly screen, next-day results, filter-by-filter controls),
`python3 research/momentum/setups.py` (the three setups on every stock),
`python3 research/momentum/combo.py` (screener picks traded with the setups the next day).

## Round 2: filters to skip bad trades (mom2.py)

Same picks, at most 1 trade a day, often none. Filters, all known before entry: IWM above its 20-day average the night before, the stock green on the screen day, a close in the top 30% of its range, and the next-day gap (any, no gap-down, 0 to 15%). Entries: first-hour-high break (all day, or by 12:30) and held gap at 10:30. Exits: close, 2R, or a trailing stop under the prior hour's low. 174 versions had enough trades.

- Pre-committed (best 2024-25 t-stat): held gap 10:30, 2R, closed near high, gap 0 to 15%. 2024-25: 26 trades, +7.5% average, t 1.5. 2026: 15 trades, -0.5% average, 33% wins. It did not hold up.
- 2 of the top 10 versions made money in 2026; 76 of 174 were positive in both periods, close to what chance gives with this skew.
- Average effect of each filter across all other choices: the IWM regime filter lowered 2024-25 (+4.6% vs +6.3%) but raised 2026 (+1.7% vs -0.8%); closing near the high raised 2024-25 but lowered 2026. No filter helped in both periods.
- The tighter the filters, the fewer the trades (15 to 30 a year), so one squeeze decides the result. Medians stay negative: most trades lose and a few runners pay for them.

Files: mom_hourly.py (round 1, 192 versions), mom2.py (round 2), sim25k.py ($25k account simulations), page_data.py (page datasets).

## Round 3: learning which picks run (runner.py, fetch_subs.py, anatomy.py)

New inputs: each stock's SEC filing history (offerings such as S-1, S-3 and 424B in the last 90 and 365 days, days since the last one, and 8-K or 6-K filings on the screen day), how many times its share count traded that day, 5- and 20-day momentum, repeat appearances on the screener, the small-cap market trend, the gap, and for a 10:30 entry the first hour. A gradient-boosted model and a logistic model were retrained every month on earlier months only and picked 1 trade a day in 2025 and 2026.

- None of the 24 model versions made money in both 2025 and 2026. Most did about as well as a random pick or the "biggest day-1 gain" rank, or worse.
- The best single line (10:30 entry, model for "trade wins", strongest days only) made +1.2% a trade in 2026 but lost 1.6% a trade in 2025.
- The strongest signal for a runner is a wide first hour, which predicts big moves both ways, not direction.

Why the 500% days are not caught: of 1,174 days when a stock under $20 traded 100% above its prior close, only 50 (4%) were on the screener the night before. About half the move was usually done by the open (median gap +52%). Buying every liquid +30% gap-up at the open and selling at the close lost 2.5% a trade on average (median -7.3%). The runners are clear afterwards; at the open they look like the many gap-ups that fade. Some of the largest "gaps" in this list are reverse splits, not real moves.

## Round 4 and 5: morning gap-and-go and pre-market buying (backtest/gapgo.py, backtest/premarket.py)

Yahoo reports no pre-market volume (0 of 154,885 pre-market bars), so these use how many pre-market bars traded instead.

- Gap-and-go, 55 sessions: 576 versions, 15 made money in both halves. The pre-picked version (gap >= 10%, green first candle, 3R target, 2 a day) made +3.0% a trade in the first half and lost 1.3% in the second.
- Buying inside the pre-market, 58 sessions: 530 versions, 5 made money in both halves. The earlier the entry, the worse: buying from 4:00 lost 3.6% and 7.7% a trade on average; from 9:00 lost 1.7% and 2.3%.

## Round 6: 1-minute bars with real pre-market volume (Alpaca, Jan 2024 - Dec 2026)

- Regular-session entries on 10,450 gap-up stock-days (pre-market high break, 5-minute opening range, first micro-pullback, VWAP reclaim; 6 exits; filters on gap, pre-market dollar volume, pre-market volume vs daily, float under 20M): 10,368 versions. Pre-committed best (micro-pullback, 30-minute exit): +1.42% a trade in 2024-25 (948 trades), -1.58% in 2026 (476 trades, 18% winners). None of the top 10 made money in 2026.
- Buying pre-market breakouts first looked like +6% to +10% a trade, but that test only held stocks that went on to open 10% up: hindsight. On a fair universe (every $1-20 stock that traded 10% up before 9:25, faders included: 6,412 breakouts, of which only 48% still opened 10% up), all 648 versions lost money; the average trade was about -5% in both periods, and the pre-committed version made +2.0% in 2024-25 and lost 6.0% in 2026.

## Round 7: Momentum's 3 setups on 1-minute bars, and the short side (backtest/m1more.py)

- Momentum's setups the day after his screener fires (2,246 picks, 1-minute fills): 210 versions, 2 made money in both periods. Pre-committed best, a coiled breakout by 11:00 with a 5-minute trailing exit: +0.63% a trade in 2024-25 (57 trades), +0.13% in 2026 (62 trades). Roughly breakeven. VWAP reclaim and supply-to-demand lost about 1% a trade in both periods.
- Shorting gap-ups of 40%+ that are under their pre-market high at 9:45 and break the 9:40-9:45 low (stop above the high of day, cover at 2R or 15:55, 1 a day, 0.6% costs plus 1% borrow a trade): +0.81% a trade in 2024-25 (324 trades), +2.04% in 2026 (202 trades); 5 of 6 half-years positive (2025 first half -1.4%). At 25% of the account per trade, $25k became about $70.6k from March 2024 with a 55% worst drop. At 2% borrow a trade it is about breakeven, at 3% it loses. Not modeled: shares that cannot be borrowed, locate fees above 1%, halts that jump past the stop beyond what 1-minute bars show.

## Round 8: hot-market filters (backtest/hot.py)

Eight filters, each known before the trade: gap-ups of 20%+ held over the last 5 or 10 days, today's count of 20%+ gap-ups above the prior 60 days' median or 75th percentile, the version's own last 5 or 10 signals net profitable, IWM above its 20-day average, and a busy screener. Every filter and every pair (37 choices) on all 402 versions (192 hourly, 210 one-minute): 11,525 combinations, 1,115 profitable in both periods.

- Pre-committed best: screener's top pick by close near high, buy at 10:30 if the first hour held green, stop at the first-hour low, sell at +20% or the close, trade only while this rule's own last 10 signals were net profitable. 2024-25: +2.46% a trade (120 trades, t 2.5). 2026: +1.40% a trade (108 trades, t 1.4). 9 of the top 10 combinations made money in 2026.
- $25k at 25% a trade: about $70,500 with a 22% worst drop (without the filter: about $41,400 with a 61% drop). At 50% a trade: about $171,000 with a 39% drop. 4 of 6 half-years positive; the latest (2026 H2) -0.5% a trade.
- Filter effects on the same version: the own-record filters were about neutral in 2024-25 and helped about 80% of versions in 2026, a cold year for this method. The idea came after seeing that the last 6 months were Momentum's worst, so 2026 is not a fully blind check for it. Hourly bars approximate the 10:30 entry and the +20% exit.

## Round 9: the filtered rule on 1-minute bars, walk-forward, sizing, long + short (backtest/mom1m.py)

- On 1-minute bars (2,246 screener picks, 920 with a green first hour), the hot-filter rule (top pick by close near high, buy 10:30, own last 10 signals net positive) made money in 2024, 2025 and 2026 separately with a +20% exit (+1.16%, +1.01%, +1.39% a trade) and more with half sold at +20% and the rest trailed under the last 15 minutes' low (+1.41%, +1.22%, +2.12%). That exit was chosen with all three years in view. 20 of 96 configurations were profitable in every year.
- A walk-forward that re-picked the configuration every quarter from earlier data only made +0.18% a trade over 2025-2026 (201 trades): re-tuning chased noise. Keeping one rule did better.
- Sizing, Jan 2024 - Dec 2026, $25k: long at 25% a trade $56.4k (-18% worst drop); at 50% $108k (-33%). Risking a fixed 3-5% of the account to the stop did worse. Long 25% plus the gap-up short 10%: about $102k (-22%); long 40% plus short 15%: about $194k (-33%), typical 6 months +20%, best +330%.

## Round 10: the playbook, stress tests and a signal-only bot

The best combination found is Momentum's screener long with the hot filter (25% a trade) plus the gap-up short (10% a trade). Over 3 years it turned $25k into about $102k, and its worst drop was −22%.

Stress tests (`research/backtest/robust.py`), 3 years:

| Test | $25k became | Worst drop |
|---|---|---|
| As tested (0.3% a side, 1% borrow) | $101.9k | −22% |
| +0.2% slippage a side | $66.5k | −30% |
| +0.5% slippage a side | $35.0k | −50% |
| Borrow 2% a trade | $60.2k | −35% |
| Borrow 3% a trade | $35.6k | −51% |
| Without the 5 best trades | $64.7k | −26% |
| Without the 20 best trades | $34.0k | −35% |
| Long only / short only | $56.4k / $45.0k | −18% / −25% |

Odds over 6 months, from a bootstrap of 20,000 paths built from 5-day blocks:

- The typical (median) result is about $31.4k.
- Chance of losing money: 17%.
- Chance of losing 20% or more: 3%.
- Chance of doubling: 5%.
- Chance of 10x: none.

`research/momentum/bot.py` encodes the playbook. It is signal-only and never places orders. It has these commands: `screen` (at night), `long` (10:30), `short` (from 9:45), `record`, `status`, and `backfill --days N`. It keeps its paper record in `trader/momentum_bot.json`, which is gitignored.

A replay of Nov 13 to Dec 11, 2026 ran with the float check on:

- Long: the hot filter stayed off, because the last 10 signals were net −47%, so no long trades were taken.
- Short: 17 trades, averaging +2.2%.
- The short picks matched the backtest on 12 of 17 days. The differences come from the bot's universe (symbols listed today) and from exits checked minute by minute.

Run the bot from a working folder outside the repository (for example `cd ~/trading && python3 ~/day-trader-skill/research/momentum/bot.py status`), because a `trader/` folder at the repository root fails `test_root_matches_the_reel`.

## Round 11: a better short, and sizing chosen on 2024-25

`research/backtest/r11.py` tests 1,728 versions of the gap-up short:

- 4 entries: failed pre-market high at 9:45, at 10:00, at 9:45 only under VWAP, or a break of the first 5-minute low.
- 2 stops: the high of day at entry, or 2% above it.
- 6 exits: 1.5R, 2R, 3R, the close, half at 1R with the rest trailed, half at 2R with the rest to the close.
- Gap of 30%, 40% or 60%.
- Ranked by pre-market dollars or by gap size.
- 1 or 2 trades a day.
- Filters: none, under 20M shares, or an open of $3 or more.

Costs were 0.3% a side plus 1% borrow. The version with the best 2024-25 t-statistic was committed before reading 2026:

**Failed pre-market high checked at 10:00. Gap 60%+, open $3+. Short the break of the 9:55-10:00 low, stop above the high of day at entry, cover at 2R or 15:55. 1 a day, most pre-market dollars.**

| | 2024-25 | 2026 |
|---|---|---|
| New short | +2.16% a trade (n=208, t 1.6) | +4.83% (n=128, 65% win, t 3.2) |
| Old short, scored with the same stop | +1.12% (n=324) | +3.27% (n=204) |

All 10 of the top 10 versions by 2024-25 made money in 2026. 598 of the 1,728 versions made money in both periods.

What each choice showed:

- Checking at 10:00 beat 9:45.
- The VWAP condition and the 5-minute-low entry hurt.
- Trailing hurt.
- The float filter did nothing in 2026.

The new short was positive in 13 of 16 periods. November 2026 was −4% a trade, and a replay of the last 20 sessions lost money. 2025 was about flat for both versions.

Stop fix: "above the high of day" now means the high up to the entry minute. Before, it was the 9:30-9:45 high, which made stops too tight on stocks that kept climbing before they broke.

Sizing was chosen on 2024-25 only: the best return with the worst drop under 30%. That gave long 30% and short 20%. 2026 grew x5.4 with a −24% worst drop.

Feb 2024 to Dec 2026, $25k (`robust.py` with `RULES=best_rules2.json FL=0.30 FS=0.20`):

| Test | $25k became | Worst drop |
|---|---|---|
| As tested | $366k | −29% |
| +0.2% slippage a side | $218k | −35% |
| +0.5% slippage a side | $100k | −51% |
| Borrow 2% / 3% | $191k / $100k | −38% / −51% |
| Without the 5 / 20 best trades | $190k / $59k | −43% / −53% |

6-month odds:

- Typical (median) result: $39k.
- Chance of losing money: 8%.
- Chance of doubling: 24%.
- Chance of 10x: none.

`bot.py` now uses this short and these sizes. 2026 has been looked at in many rounds now, so it is no longer a clean holdout. Live paper trading is the next honest test.

## Rounds 12-15: Momentum's VWAP, EMAs and "one candle"

His posts and video, as tested:

- **VWAP:** above it, buyers are in control; below it, sellers are. The flip is the edge, and "my biggest trades are pullbacks off VWAP".
- **EMAs:** 9 under 20 means a downtrend, stay out. 9 over 20 means hunt pullbacks.
- **One candle:** a red candle prints, the next candle breaks its low and closes back above it. The wick should tag VWAP, the 9 EMA, or an old supply level. Enter above it, stop at the wick.
- **Confirmation:** Level 2 and Time & Sales. No history of those is available here, so this part is untested.

| Round | Script | What it tested | Versions | Pre-committed pick | 2024-25 | 2026 | Positive in both |
|---|---|---|---|---|---|---|---|
| 12 | `r12.py` | VWAP and 9 EMA pullbacks, plus the VWAP-flip short, as entries | 768 | 5-min 9 EMA pullback | +1.46% | −0.51% | 26 of 768; shorts 0 of 384 |
| 13 | `r13.py` | The one candle | 924 | n/a | +1.41% | +0.08% | 18 of 924 |
| 14 | `r14.py` | On the stock the 10:30 rule picks: one-candle entry, re-entry, second chance | n/a | n/a | n/a | n/a | n/a |

Round 13: the wick at the pre-market high ("past supply now demand") was the best confluence, at 15 of 156 positive in both, but on small samples.

Round 14: the one-candle entry was rare (15 trades in 3 years) and lost money. The second chance lost money in both periods. The re-entry never fired.

**What worked (`r12b.py`): his rule as a filter on the 10:30 hot-filter long.** Take the trade only if the 10:25 five-minute bar is above VWAP (from 9:30) and the 9 EMA > 20 EMA > 50 EMA.

| Long trades | 2024-25 | 2026 |
|---|---|---|
| All | +1.32% | +2.12% |
| Kept by the filter | +3.59% (n=63) | +5.32% (n=52) |
| Dropped by the filter | −0.96% | −2.03% |

The same rule hurt the short: the shorts that were still in a 9 > 20 uptrend did best.

Round 15 (`r15.py`): the hot filter is still needed. Without it the VWAP-filtered long averages +1.5% and +2.0%. Walking down the list to the first pick that passes, or computing the hot record on filtered signals, did not beat the round 12 rule on 2026.

Sizing (`r12c.py`): chosen on 2024-25, it went to the 60% ceiling of the grid. I stepped back to **long 40%, short 20%**.

Feb 2024 to Dec 2026, from $25k:

- As tested: $887k, worst drop −27%.
- 0.5% extra slippage a side: $294k.
- 3% borrow: $243k.
- Without the 20 best trades: $124k.
- With positions capped at $50k (liquidity): about $499k.

6-month odds:

- Typical (median) result: $45k.
- Chance of losing money: 4%.
- Chance of doubling: 39%.
- Chance of 10x: none.

`bot.py` applies the filter. Signals that fail it still count in the hot filter's record. Sizes are now 40% and 20%.

A replay of the last 40 sessions (Oct to Dec 2026) lost money on both legs, as the backtest also did over that stretch. The bot scored APUS at −10.5%, against −4.8% in the backtest; that exit difference is still to be checked.

## Round 16 and the final version

`r16.py` ran 20 versions of the short: a cap on its stop (25% as now, 15%, 10%), skipping trades whose stop
would be wider than 15% or 10%, and a hot filter on its own last 5, 10 or 20 signals. The current short
(25% cap, no hot filter) had the best 2024-25 t-statistic, so the short is unchanged. Tighter caps cut
2024-25 to about +1.2% a trade. Skipping wide stops left almost no trades.

Exit-time correction: every research script used minute index 685 as "15:55", but index 685 is 15:25. All
backtests therefore closed at 15:25, and the rules now say 15:25. `bot.py` was changed to match. It had been
holding 30 minutes longer, which is why APUS scored -10.5% in the bot and -4.8% in the backtest. After the
change, the bot's trades match the backtest exactly. No result used future data.

The final version and how to run it are in [README.md](README.md).

## Rounds 17-21: more ideas, and a data fix

- **Round 17** (`r17.py`, 321 versions): a wider long (gap-up pools, entry times, ranks, walk-down, exits). The
  version picked on 2024-25 (walk-down, all out at +20%) made +3.90% a trade then and +1.38% on 2026, worse than
  the current long. Long unchanged.
- **Round 18** (`r18.py`, 309 versions): a downtrend short on red stocks below VWAP with 9 < 20 < 50. None made
  money in both periods.
- **Round 19** (`r19.py`): adding half a position on a break of the 10:30 high of day looked best (+3.96% / +6.78%).
  A second long the same day lost money (-2.76% / -1.35%).
- **Round 20** (`r20.py`): $20+ gap-ups for the short. Checking those trades showed that the screener's price,
  volume and cap filters had been applied to split-adjusted prices. 65 of 336 shorts and 36 of 115 longs really
  traded under $1 that day.
- **Round 21** (`pit.py`, `fetch_pit.py`, `r21.py`): both stock lists rebuilt from unadjusted daily bars for all
  5,681 stocks, with 611 more days of 1-minute bars. This is what the bot sees live. Average trade, 2024-25 / 2026:

| Rule | 2024-25 | 2026 |
|---|---|---|
| Long, every 10:30 signal | +0.03% (371) | +0.63% (206) |
| + hot filter | +0.31% (176) | +1.24% (101) |
| + VWAP/EMA rule (current long) | +2.22% (100) | +3.41% (53) |
| + add on the 10:30 high break | +1.81% | +4.38% |
| Hot, but fails the VWAP/EMA rule | -2.21% (76) | -1.16% (48) |
| Short, real prior close $1+ | +3.24% (210) | +5.44% (106) |
| Short, real prior close $1-20 (current) | +3.71% (206) | +6.14% (104) |

The add fails 2024-25 on the corrected lists, so it is dropped. The bot never had it. The long is weaker than it
looked, but his VWAP/EMA rule still splits winners from losers in both periods. The short is stronger. Sizes
re-checked on 2024-25 (`sz4.py`): 40% / 20% stays. From $25k, Feb 2024 to Dec 2026: $1.33M, worst drop -40%;
$655k with no position above $50k; long alone $113k (-35%); short alone $294k (-31%).

## Rounds 22-24: more variants, and a fresh 2022-23 test

- **Round 22** (`r22.py` caches every candidate; `r22a.py`, `r22b.py`, `r22c.py`):
  - Long variants: walking the list to the first VWAP/EMA pass, top-2 or top-3 ranks only, a close-near-high
    floor, and splits by opening gap.
  - Short variants: a second short a day, other exits (1.5R, 3R, close, half 2R), ranking by gap, entry by 10:30,
    stop within 15%, open $5+, gap 100%+, and sizing by stop distance.
  - A second short lost money (-5.9% a trade on 2026). Sizing by stop distance grew less than a flat 20% at the
    same average size. Nothing beat the current rules on both 2024-25 and 2022-23.
- **Round 23** (`r23.py`, `r23a.py`): the short's entry window to 11:30 or 12:00, and shorting gappers it skips
  (above the pre-market high at 10:00) once a close is under VWAP. The later window was worse on 2024-25. The
  VWAP-loss short had too few trades to judge.
- **Round 24** (`fetch_old.py`, `pit_old.py`, `fetch_old_m1.py`, `r24.py`, `r24b.py`): data for Nov 2021 - Dec 2023,
  never used before:
  - Raw and split-adjusted daily bars, SEC share counts for 2021-22, and point-in-time lists (808 picks, 159 short
    candidates).
  - 424 days of 1-minute bars.
  - Delisted stocks are missing, which matters more the further back the data goes.

The frozen rules on this data:

| Rule | 2022 | 2023 |
|---|---|---|
| Short (current) | +5.15% (28) | +3.96% (67) |
| Long (current) | -1.93% (18) | -2.52% (19) |

The long by year, current rule:

| 2022 | 2023 | 2024 | 2025 | 2026 | All five years |
|---|---|---|---|---|---|
| -1.9% | -2.5% | +4.9% | -2.1% | +3.4% | +2.0% (196 trades, t 2.2) |

- Every green 10:30 signal without filters averages 0.0% over 824 trades.
- The VWAP/EMA rule still splits signals: +0.7% when it passes vs -1.0% when it fails, over five years.
- The long's edge is mostly 2024 and 2026. The short made money in every period tested.
- README.md now has a step-by-step guide to the long, with this warning.

## Round 25: market-temperature filters on the long

`r25.py` tested five filters, fixed before looking:
- IWM above its 20-day average.
- IWM above its 50-day average.
- More screener picks than the 60-day median.
- More 60%+ gappers than the 60-day median.
- A green first hour on 6 of the last 10 signals.

Each was tried with and without the hot filter. A filter would count only if the long made money in at least
4 of the 5 years. None did. 2023 and 2025 lost money under every filter.

Alpaca's news feed returned no stories for dates before late 2026, even for AAPL. A news-catalyst filter can't be
tested with it.

## Round 26: the overnight long

`r26.py` buys Momentum's screener picks at the close and sells at the next open. Stocks are picked on raw bars;
returns come from split-adjusted bars, because reverse splits look like huge overnight gains in raw prices.

| Version | Result |
|---|---|
| Every pick | -0.5% a trade |
| Top pick only | -1.1% a trade |
| Holding into the next close | -2.0% a trade |
| Closes within 5% of the high | +9.7% a trade over 556 trades, but see below |

The "within 5% of the high" result:
- It comes from a few overnight news spikes (SBET +405%, WLDS +585%, UPC +480%). The median trade is 0.0%.
- It lost money in 2022 and 2023.

No version made money in 4 of the 5 years, so none was adopted.

## Round 27: stop losses for the long

`r27.py` tried 13 stops on the 10:30 long, 2022-2026, with and without the hot and VWAP/EMA filters:
- fixed 5%, 8%, 10% and 15% stops;
- the low of the 10:25 candle;
- breakeven after +10%;
- exits on a 1-minute close under VWAP, or a 5-minute close under VWAP, the 9 EMA or the 20 EMA;
- two mixes of these.

None made money in 4 of the 5 years. Tighter stops did worse:

| Stop (VWAP/EMA filter, no hot filter) | Losers | Avg trade |
|---|---|---|
| First-hour low, max 20% (current) | 54% | +0.74% |
| Fixed 8% | 58% | +0.14% |
| Fixed 5% | 65% | -0.12% |
| Low of the 10:25 candle | | -0.69% |

These stocks swing 5-10% within minutes, so a tight stop gets shaken out of the trades that later work.
The average loss only falls from -7.0% to -5.0%, while the winners shrink too.

- A 15% stop was about the same as the current one: +2.2% vs +2.0% a trade with both filters, positive in
  3 of 5 years.
- Exiting on a 5-minute close under VWAP made 2023 and 2025 slightly positive but turned 2026 negative.

The current stop stays.

## Round 28: the manipulation candle as the long's entry and stop

`r28.py` works on the day's long signal stock (top pick with a green first hour), from 10:30:
- **The candle:** its low breaks the lowest low of the previous 3 candles (a stop run), and it closes back above
  that level.
- **Entry:** buy the break of its high within 3 candles.
- **Stop:** 1 cent under its low. Only trades with a stop within 5% are taken, so 40% of the account risks at
  most 2%.

128 versions:
- 5-minute or 1-minute candles;
- with or without a close above VWAP;
- entries until 12:00 or 14:30;
- four exits (2R, 3R, the current exit, the close);
- four filter sets.

Two versions made money in 4 of the 5 years, at +0.45% and +0.12% a trade (t 0.8 and 0.3). About that many
would pass by luck out of 128.

The best version: 1-minute candles, close above VWAP, by 12:00, the current exit, with the VWAP/EMA filter.

| Measure | Result |
|---|---|
| Trades | 193 |
| Winners | 21% |
| Avg win / avg loss | +11.6% / -2.5% |
| Avg stop distance | 2.0% |
| Avg trade before / after costs | +1.05% / +0.45% |
| $25k at 40% a trade, 2022-23 | $21,885 |
| $25k at 40% a trade, 2024-26 | $37,021 |
| $25k at 40% a trade, all five years | $32,409, worst drop -28% |

The tight stop keeps losses small. But the 0.6% round-trip cost is about a third of the risk, and 4 trades in 5
lose. Not adopted.

## Round 29: choosing which manipulation-candle longs to take

`r29.py` recorded 417 manipulation-candle longs, 2022-2026, on the day's signal stock:
- 1-minute candles, entries 10:31-14:30;
- stop under the candle, within 10%.

Each trade carries features known at entry:
- stop size, minute, the candle's relative volume, wick, and distance from VWAP;
- 9 EMA vs 20 EMA, and the 10:25 VWAP/EMA check;
- first-hour gain, opening gap, distance below the high of day, and how far the candle swept the lows.

Price was left out: the 1-minute bars are split-adjusted, so a price level leaks later reverse splits. An early
run with price ranked "price above $40" near the top for that reason.

`r29a.py` chose filters on 2022-2024 only and checked them once on 2025-2026. The search covered 374 versions:
single thresholds, the yes/no features, pairs of the best singles, and four exits.

| Version | 2022-24 (train) | 2025-26 (test) |
|---|---|---|
| All trades, current exit | -0.09% | -1.09% |
| Pick: first hour up 8.5%+ and 9 EMA > 20 EMA, current exit | +2.47% (43 trades) | -1.71% (46 trades) |
| Best test result among the top 10 | | -0.38% |

All of the top 10 lost on the test. No way of choosing which trades to take carried over from one period to the
next.

## Rounds 30-31: Momentum's A+ setup from his videos

Four videos from Dec 11-12, 2026 (a daily recap, "Wait for THIS A+ trading setup", a weekend watchlist and a
results clip) showed three differences from the 10:30 long:
- **When:** he trades pre-market and the first 20-30 minutes, not at 10:30.
- **What:** that morning's top % gainers, and only with heavy volume.
- **His setup, on 1-minute candles:**
  1. Trend: higher lows above the 9/20/50 EMAs.
  2. Flush: a candle under the last candle's low and the EMA.
  3. Buy when price is bought back above that level, while it's still a higher low. Stop under the flush.

`r30.py` turns this into rules. It finds his YSXT trade on Dec 11, 2026: flush at 8:12, buy $4.40 at 8:13, stop
$4.27, +3R at 8:15. Buying the break of the flush candle's high instead lost money on the same trade: it entered
21 cents higher, with a stop three times wider.

`r31.py` runs it on every gapper in the 1-minute data, 2022-2026. There are 336 versions:
- trend (close above the 9 or the 20 EMA) and entry (reclaim or break of the flush high);
- window (7:00-10:30, pre-market, 9:30-10:30) and gap (30%+ or 60%+);
- 1 or 3 setups per stock, and 7 exits.

Costs are 0.5% a side for pre-market entries and 0.3% after 9:30. `r31a.py` picked on 2024-25 by t-statistic:
close above the 9 EMA, the reclaim entry, 9:30-10:30, gap 60%+, the first setup per stock, sell at 1.5R.

| Period | Trades | Avg trade | Winners |
|---|---|---|---|
| 2024-25 (chosen on) | 359 | +0.74% (t 2.1) | 52% |
| 2026 (unseen) | 245 | +0.65% (t 1.4) | 49% |
| 2022-23 (unseen, only 60%+ gappers that opened at $3+) | 41 | +0.01% | 37% |

By year it is positive in 4 of 5: 2022 +2.63% (13 trades), 2023 -1.21% (28), 2024 +0.31%, 2025 +1.00%, 2026 +0.65%.

`r31b.py` checks how fragile it is:

| Check | Result |
|---|---|
| +0.2% slippage a side | +0.26% a trade |
| +0.5% slippage a side | -0.34% a trade |
| Without the 10 best trades | +0.42% a trade |
| Median trade | -1.46% |
| Stops within 5% only | +0.40% a trade |
| First trade of the day only | +0.33% a trade |

Account growth from $25k, 2024-2026:
- 1% risk a trade, capped at 40% in a stock: $56k, worst drop -18%.
- 2% risk a trade: $91k, worst drop -25%.

This is the long now shown in the README and on the dashboard, as a paper-trading candidate.

## Round 32: day rules for a green-day streak

The goal was a long run of green days, like the 90-day streak Momentum mentions. `r32.py` takes the A+ setup one
trade at a time, in trigger order, across all of the morning's gappers:
- targets 0.5R, 0.75R, 1R, 1.5R and 2R;
- gap 30%+ or 60%+, window 7:00-10:30 or 9:30-10:30;
- day rules: take every setup, or stop for the day once green, with at most 1, 2, 3 or 5 losses a day.

`r32a.py` picked on 2024-25: the highest green-day rate among versions whose average day was positive. The pick
was 9:30-10:30, gap 60%+, a 0.5R target, stop once green, at most 2 losses a day.

| Period | Days with a setup | Green days | Longest green streak | Avg day |
|---|---|---|---|---|
| 2024-25 | 254 | 73% | 12 | +0.05R |
| 2026 | 153 | 72% | 11 | +0.13R |
| 2022-23 | 38 | 55% | 6 | -0.33R |

No version went above about 73% green days. At that rate, 90 green days in a row has odds of about 0.73^90,
effectively zero. A 90-day streak needs about 97% green days.

`r32b.py` checked "up over 90 days" instead:
- The stop-when-green version ended up in 94% of 90-day stretches in 2026, but only 46% in 2024-25.
- Over the 90 days to Dec 11, 2026: stop-when-green 0.5R made +4.1R (27 of 39 days green). Every-trade 1.5R lost
  -13.0R. Stop-when-green 1.5R lost -1.8R.
- Stopping once green raises the green-day rate but lowers the total. 2024-25 made +11.8R, against about +68R for
  every-trade 1.5R in round 31 (that count allows trades to overlap).

## Round 33: seven more videos (Dec 12, 2026)

What the videos teach (frames only, no audio):
1. **"You've been using a stoploss ALL WRONG":** put the stop under the level that proves you wrong. Control risk
   with a smaller size, not a tighter stop that noise will hit.
2. **"Doing THIS saved me on RED days"** (recap 12/10: LICN, YSXT, CNEY, NXL, ICCM, RCT): most were spikes that
   faded. On a day that isn't working, cut fast and stay small.
3. **Three questions to read a chart:**
   - Who's in control? Higher highs and higher lows above the moving average.
   - Where's the fight? Don't buy right under resistance; buy the break through it.
   - Is anyone showing up? Big volume on the breakout, lighter volume on the pullback.
   - Example: BIYA at the open: above VWAP and the MA, breaks the supply from the night before on volume.
4. **"How do you survive choppy days?"** (recap 12/9: HUBC, GDHG, XHG, MYSE, MOBX, CODX): he draws a falling
   trendline on the pullback, buys only its break, and sits out the chop.
5. **"Squeeze INTO market open"** (WFF): in about $1.50 pre-market, out at $1.72 right at 9:30.
6. **"A REAL 10+ year trader"** (ICCM 9:44-10:02): small scalps, stop at $1.38, "out full", repeated.
7. **"REVERSAL at market open"** (TWG): it sold off pre-market, flushed at the open, then was bought back over
   its levels; "sell it sooner".

`r33.py` tests them on every gapper, 2022-2026, in R after costs:
- (A) the 3 questions and a structure stop, as filters on the A+ setup;
- (B) the open reversal: a gapper 15%+ under its pre-market high and under its 20 EMA at 9:29, flushes after 9:30,
  then is bought back above the 9 EMA or VWAP by 9:45;
- (C) the squeeze into the open: a 9:15-9:29 break of the pre-market high on 2x volume, out by 9:31 or 9:45.

Results for the A+ pick (9:30-10:30, gap 60%+, first setup, 1.5R):

| Version | 2024-25 | 2026 | 2022-23 |
|---|---|---|---|
| A+ as is | +0.19R (359) | +0.13R (245) | -0.27R (41) |
| Above VWAP only | +0.17R | +0.13R | -0.22R |
| Lighter-volume flush only | +0.21R | +0.12R | -0.36R |
| Room of 1.5R+ to the high of day | +0.20R | +0.11R | -0.42R |
| All 3 questions | +0.18R (172) | +0.13R (121) | -0.36R (28) |
| Stop under the higher low, 1.5R | +0.02R | -0.11R | -0.22R |
| Reclaim candle's volume above the flush's (looks great, but see below) | +0.66R | +0.72R | +0.14R |

The last row is a leak: a candle's volume is only known when it closes, and buying inside that candle uses it
early. `r33b.py` buys at that candle's close instead, once its volume is known. That loses with or without the
volume rule: -0.16R/-0.11R with it, +0.03R/-0.22R for all trades. The A+ edge exists only when the buy fills right at
the reclaim level, so the order has to be waiting there.

The open reversal (B) ranged from -0.14R to +0.11R a trade, with no consistent sign. The squeeze into the open (C) lost in 2026 (-0.3R to
-0.4R). Nothing was added to the rules. The README now says to place the buy-stop-limit before the reclaim, not
after the candle closes.

## Round 34: which A+ setups to take

`r34.py` records every A+ setup from 9:30 to 10:30 (gap 30%+, up to 3 per stock), with 12 things known before the buy:
- the gap, the raw price, and the dollar volume so far;
- minutes after 9:30, and the stop distance;
- the flush depth, and the candles since the last high;
- the run from the open, the 5-minute trend, and the distance above VWAP;
- the distance to the pre-market high, and the volume trend.

`r34a.py` tried one- and two-feature rules, with cut points at the 2024-25 terciles, and picked on 2024-25 by
t-statistic. The pick (stop under 2% and rising volume) made +0.53R on 2024-25 but +0.02R on 2026. **Rejected.**

One feature stood out in every period: how far the buy is above VWAP, his "who's in control". `r34b.py` shows a
steady pattern for the first setup per stock, gap 60%+, 1.5R:

| Buy above VWAP by | 2024-25 | 2026 | 2022-23 |
|---|---|---|---|
| 0%+ | +0.12R (232) | +0.10R (145) | -0.26R (38) |
| 3%+ | +0.16R | +0.20R | +0.08R |
| 5%+ | +0.19R | +0.24R | +0.10R |
| 7%+ | +0.25R | +0.32R | +0.30R |
| 10%+ | +0.33R (108) | +0.33R (91) | +0.47R (15) |
| 15%+ | +0.36R (66) | +0.59R (60) | +0.53R (4) |

`r34c.py` checks the 10%+ version:
- Every year was positive: 2022 +1.93R, 2023 +0.10R, 2024 +0.07R, 2025 +0.50R, 2026 +0.33R.
- With +0.2% slippage a side: +0.25R a trade. With +0.5%: +0.12R.
- The median trade is +1.25R. Without the 10 best trades it is still +0.22R. The average stop is 5.6%.
- $25k at 1% risk, 2024-2026: $46,768, worst drop -7%. At 2% risk: $73,180, worst drop -13%.

The 10% line was set after seeing every period, so it is not an out-of-sample result. The evidence for it is
the steady rise across all cut points and all periods, and that it matches his own rule. It is now step 4 of the
A+ setup in the README. Paper trading is the real test. The last 8 signals, Oct 23 - Dec 1, 2026, had 2 winners.

## Round 35: the best version, as one account

The settings check in round 35 tried the VWAP rule with gap 30%/60%, 1 or 3 setups a stock, a 7% or 10% line, and
targets of 1R, 1.5R and 2R. The round 34 choice ranked first on 2024-25: gap 60%+, the first setup, 10%+ above VWAP,
1.5R. It is also the only version positive in all 5 years.

`r35.py` runs it with the 10:00 short (point-in-time trade list) as one account from $25,000, Jan 2024 - Dec 2026:

| Version | End | Worst drop |
|---|---|---|
| Long only, 1% risk | $46,704 | -6% |
| Long only, 2% risk | $72,834 | -13% |
| Short only, 20% | $327,677 | -31% |
| Long 1% + short | $614,575 | -28% |
| Long 2% + short | $961,066 | -27% |

The short drives the total, and most of its gain came in 2026. The README now opens with this version.

The short-only figure here ($327,677) is higher than the $294k in the README's results section. That figure came from an
earlier simulation; this one compounds the point-in-time short list in best_rules4.json through Dec 11, 2026.

## Rounds 36-38: trying to make the best version better

**Round 36, other windows for the long (`r36.py`).** The A+ setup with the VWAP rule, pre-market (7:00-9:30) and
10:30-11:30, the first setup a stock:

| Window, gap 60%+, 10%+ above VWAP | 2024-25 | 2026 | 2022-23 |
|---|---|---|---|
| Pre-market 7:00-9:30 | -0.27R (105) | -0.15R (54) | -0.18R (15) |
| **9:30-10:30 (the rule)** | **+0.33R (108)** | **+0.33R (91)** | **+0.47R (15)** |
| 10:30-11:30 | -0.12R (124) | -0.06R (83) | +0.85R (8) |

The pre-market lost at every VWAP distance and every gap. 10:30-11:30 was about zero. The edge is only in the
first hour.

**Round 37, filters on the short (`r37.py`, `r37a.py`).** The short, rebuilt from the round 22 caches, matches the
trade list exactly: 2024-25 206 trades +3.71%, 2026 104 trades +6.14%. It adds 2022-23: 95 trades, +4.31%.
Every year is positive: 2022 +5.1%, 2023 +4.0%, 2024 +6.7%, 2025 +1.1%, 2026 +6.1%.

Ten features known by 10:00 were tried as filters, cut at the 2024-25 terciles:
- the distance to VWAP and to the pre-market high, and the 9/20 EMA;
- the gap, the fade from the open, and the stop size;
- the time of the high, the entry time, the volume, and the number of candidates.

Several raised the average per trade. For example, 9 EMA under the 20 at 9:59 gave +4.29% / +6.19% / +5.40% a
trade, with every year positive. But the trades each filter removed still made money on average, so total profit
went down. **The short is unchanged.**

The rebuilt record's last 13 shorts (Oct 7 - Dec 3, 2026) averaged +0.9%: 7 winners and three -26.6% stop-outs.

**Round 38, exits for the long (`r38.py`).** On the strong-control trades:

| Exit | 2024-25 | 2026 | 2022-23 | Winners |
|---|---|---|---|---|
| 1R | +0.27R | +0.39R | +0.47R | 64% |
| **1.5R (the rule)** | **+0.33R** | **+0.33R** | **+0.47R** | **55%** |
| 2R | +0.35R | +0.31R | +0.43R | 47% |
| Stop to breakeven at 1R, out at 2R | +0.36R | +0.38R | +0.56R | 41% |
| Half at 1R, rest at 3R | +0.24R | +0.29R | +0.16R | 63% |
| Half at 1.5R, trail the 9 EMA | +0.25R | +0.20R | +2.24R | 55% |
| Out on a close under the 9 EMA | +0.17R | +0.30R | +4.32R | 35% |

Every trade was decided within 15 minutes of the buy: time exits at 15 or 30 minutes changed nothing. Breakeven at
1R then 2R was a little better in all three periods, but by less than the noise, and with fewer winners. The 1.5R
target stays, and the breakeven version is listed as an option.

## Rounds 39-41: more trades and different sizing

**Round 39, more long trades (`r39.py`).** These were judged on total R, not the average per trade:

| Long, 10%+ above VWAP, 1.5R | 2024-25 | 2026 | 2022-23 |
|---|---|---|---|
| Gap 60%+, first setup (the rule) | +35.7R (108) | +30.5R (91) | +7.0R (15) |
| Gap 30%+, first setup | +36.3R (152) | +40.5R (129) | +8.4R (16) |
| Gap 60%+, up to 2 setups | +49.0R (202) | +22.1R (162) | +10.4R (23) |
| Gap 60%+, up to 3 setups | +33.7R (289) | +16.9R (219) | +13.0R (29) |

- The second and third setups on a stock made about zero on their own: -0.01R on 2024-25, -0.11R on 2026.
- The gappers between 30% and 60% added made +0.01R a trade on 2024-25 and +0.26R on 2026.

Neither held up on both periods. The rule is unchanged.

**Round 40, short sizing (`r40.py`).** Risk-based sizing (lose 1-3% of the account at the stop, capped at 20-40%)
made far less than a flat 20%. Most short stops sit near the 25% cap (median 25%, average 21%), so risk-based
positions come out small, and the trades with wide stops are the better ones. A flat 25% or 30% makes more but
loses more on the way: the 2024-25 worst drop goes from -31% to -38% or -44%. **Flat 20% stays.**

**Round 41, the short's second candidate (`r41.py`).** The second-ranked candidate by pre-market dollar volume made
+0.54% a trade on 2024-25, -5.88% on 2026 and +12.5% on 2022-23 (11 trades). Splitting 20% across the top two made
less in 2024-25 and 2026. **The short still takes one stock.**

## Rounds 42-43: the market backdrop and later shorts

**Round 42, the market backdrop (`r42.py`).** Four things known before 9:30:
- hot tape: today's count of 30%+ gap-ups, against its 60-day median;
- SPY and IWM above or below their 20-day average;
- IWM up or down the day before.

| Split | Long 2024-25 | Long 2026 | Short 2024-25 | Short 2026 |
|---|---|---|---|---|
| All | +0.33R | +0.33R | +3.71% | +6.14% |
| IWM above its 20-day | +0.45R | +0.27R | +5.07% | +4.97% |
| IWM below its 20-day | +0.04R | +0.42R | +0.82% | +7.80% |
| Hot tape (1.5x+ normal) | +0.29R | +0.25R | +4.68% | +9.04% |
| Quiet tape | +0.36R | +0.40R | +2.48% | +3.45% |

Every split that helped in one period flipped in another. Both legs made money in most backdrops. **No market
filter.**

**Round 43, the short at other times (`r43.py`).** The same rules with the 5-minute low taken before a later time:

| Short at | 2024-25 | 2026 | 2022-23 |
|---|---|---|---|
| 10:00 (the rule) | +3.71% | +6.14% | +4.31% |
| 10:15 | +3.19% | +3.91% | +4.98% |
| 10:30 | +1.88% | +1.00% | +3.50% |
| 11:00 | +1.57% | +1.19% | +2.67% |
| 11:30 | +0.16% | +1.00% | +0.85% |

The edge fades through the morning, so 10:00 stays.

A second short at 10:15 after the 10:00 one was positive: +4.05% / +3.07% / +4.14%. But it was the same stock 279
times out of 303, so it amounts to a bigger position. Against simply shorting more at 10:00 with the same total
size, it did better in 2024-25 and 2022-23 but worse in 2026. **Not adopted.**

## Round 44: running the long live on the free feed

The free Alpaca plan delays full-market (SIP) data by 15 minutes, which is too late for a setup that resolves in 15
minutes. It does include the real-time IEX feed, which sees part of the volume. `fetch_iex.py` pulled IEX 1-minute
bars for every 60%+ gapper day with an A+ setup, 2024-2026 (563 stock-days).

`r44.py` finds the setup on IEX bars (trend, flush, EMAs, VWAP: what a live free feed shows) and fills and exits on
SIP bars (the real market):

| Setup found on | 2024-25 | 2026 |
|---|---|---|
| SIP (as in round 34) | 107 trades, +0.34R | 91 trades, +0.33R |
| IEX | 85 trades, +0.32R | 53 trades, +0.29R |

The 500k-share check made no difference (`r44b.py`), so the free feed is enough.

**Fills.** Earlier rounds assumed a fill at the candle's open when it opened past the buy-stop. A buy-stop-limit
does not fill there. `r44c.py` skips any entry candle that opens past the limit:

| Limit above the buy-stop | SIP 2024-25 | SIP 2026 | IEX 2024-25 | IEX 2026 |
|---|---|---|---|---|
| None (old assumption) | +0.34R (107) | +0.33R (91) | +0.32R (85) | +0.29R (53) |
| 2 cents | +0.28R (86) | +0.33R (75) | +0.27R (72) | +0.55R (40) |
| 5 cents | +0.40R (86) | +0.39R (73) | +0.31R (73) | +0.59R (42) |
| 10 cents | +0.41R (90) | +0.32R (78) | +0.24R (77) | +0.59R (45) |

The gap-ups past the limit were not the good trades: skipping them costs about 20% of the trades and none of the
edge. The guide now says limit 5 cents above.

A 1-minute bar cannot show a jump past the limit in the middle of a candle, so some fills here are still optimistic.

`aplus_live.py` runs the rule live, signals only. Replays of past days give the same setups at the same minutes as
`r44.py`: CLRO 10:03, JEM 10:16, BKYI 9:33, PEPG 9:40, OMSW 10:00.

## Round 45: the A+ setup on his screener's stocks

His 5-filter screener (run the night before) lists stocks like CABO, NXL and GNLN, which are the kind he shows in
his recaps. `r45.py` runs the A+ setup on that list the next morning, 9:30-10:30, with no gap requirement. It uses
the point-in-time lists, the first setup per stock and 1.5R.

| Stocks | 2024-25 | 2026 | 2022-23 |
|---|---|---|---|
| All screener stocks | -0.08R (363) | -0.16R (351) | -0.12R (89) |
| Top-ranked pick only | -0.07R (106) | -0.19R (79) | +0.13R (50) |
| Up 0-10% at the buy (like CABO and NXL on Dec 14) | -0.38R (88) | -0.33R (73) | -0.12R (27) |
| Up 60%+ at the buy | +0.39R (27) | -0.01R (33) | +0.56R (3) |

On his screener's stocks the setup loses money; it only works on that morning's big gappers. The screener finds
yesterday's movers, while the A+ list needs today's.

## Round 46: 16 more videos (with sound), and his "never more than 10% above VWAP" tip

The 16 videos were transcribed on this machine. What he teaches in them:

- Indicators: only VWAP and the 9, 20 and 50 EMAs. MACD is lagging, RSI is "a waste of your time".
- His 5 boxes for a long: price above VWAP; 9 EMA above the 20 EMA; float 20M shares or less; clean price action;
  range on the daily chart (room up to past rejections).
- Entries: the break of a level (VWAP, the pre-market high, $1, the top of a consolidation). He waits for the
  breakout candle to close above the level and buys the next pullback that shows a wick off the low ("confirmation").
  He never chases the first candle at the open.
- Stops: the bottom of the confirming candle, or the breakout level. Once up, the stop moves to the prior candle low.
- Exits: a target at the daily chart's past rejection; trims in quarters into spikes and halts; done with the stock
  once it makes a lower high.
- Risk: 0.5% to 1% a trade; stop for the day after 3 full-size losses.
- Nightly screener (finviz): market cap small (under $2B), relative volume over 3, volume over 5M, float under 20M.
- In one video he says: "If price is over 10% above VWAP, don't take the trade."

The A+ entry is his pullback with a wick off the low: the flush under the 9 EMA, then the reclaim. His VWAP tip
is the opposite of the A+ rule, so it was checked on round 34's setups (60%+ gap, first setup per stock, stop at
most 10%, 1.5R):

| Buy vs VWAP | 2022-23 | 2024-25 | 2026 |
|---|---|---|---|
| Below VWAP | -1.19R (2) | +0.31R (56) | +0.06R (42) |
| 0-5% above | -0.96R (13) | -0.10R (59) | -0.65R (23) |
| 5-10% above | -0.44R (10) | -0.03R (65) | -0.03R (31) |
| 10-20% above | +0.58R (14) | +0.24R (65) | +0.19R (57) |
| 20-40% above | -1.13R (1) | +0.42R (33) | +0.46R (25) |
| 40%+ above | - | +0.66R (10) | +0.90R (9) |

On 60%+ gappers, buys within 10% of VWAP lost in every period, and the further above VWAP the better. VWAP counted
from 4:00 trails far behind a stock that gapped 60%, so "far above VWAP" here means buyers are in strong control,
not that the buy is stretched. The A+ already buys the pullback to the 9 EMA, which covers his "don't buy far above
the 9" point. The rule stays: buy at least 10% above VWAP.

### Round 46 tests: his video rules as strategies (`r46.py`)

Gappers 9:30-10:30, first setup per stock, 1-minute bars, 0.3% a side. Each strategy is his rule as he says it:
price above VWAP, 9 EMA above the 20, the level broken by a candle that closes above it, then the pullback with a
wick off the low ("confirmation"), bought on the break of that candle's high. Stop under that candle (or under the
level). Results in R a trade at 1.5R; the other exits (1R, 2R, his daily-range target, his trims) tell the same story.

| Strategy (60%+ gap, buy 10%+ above VWAP) | 2024-25 | 2026 | 2022-23 |
|---|---|---|---|
| Break of the pre-market high, confirmation pullback | +0.03R (76) | -0.33R (52) | +0.39R (7) |
| Break of the 9:30-9:34 high, confirmation pullback | +0.26R (84) | -0.11R (46) | +0.12R (6) |
| VWAP reclaim at the open, confirmation pullback | +0.22R (23) | -0.12R (13) | - |
| The A+ (flush under the 9 EMA, reclaim) | +0.31R (104) | +0.34R (80) | +0.47R (15) |

Without the VWAP filter, or with 30%+ gappers, every breakout version lost in 2024-25 and 2026.

Filters from the videos on the A+:
- Room to the nearest past daily high (his "range on the daily chart"): no pattern. Setups with under 1R of room
  made +0.30R / +0.32R / +0.75R, as much as the rest.
- Wick off the low on the flush candle (close in its top half): better in 2024-25 and 2022-23, worse in 2026. Not used.
- His trims (half at 1.5R, stop to breakeven, the rest trails the prior candle's low) against a full exit at 1.5R:
  +0.39R against +0.33R over 199 trades, t 0.7, with the gap from one 13.5R trade in 2023. About the same. On a
  prop account with a 50% single-position cap, the full exit at 1.5R is the safer choice.

Nothing from these videos beat the A+. It stays as it is.

## Round 47: which A+ setups are best (features from round 34)

The A+ as traded (60%+ gap, first setup per stock, stop at most 10%, buy 10%+ above VWAP, 1.5R), split into thirds
on 2024-25 by each of 12 features known before the buy. Most splits flipped between periods. Two held in 2024-25
and 2026:
- Dollar volume since 4:00 (the "is anyone showing up" question): the bottom third (under about $40M) made +0.06R
  and +0.04R; the other two thirds +0.45R to +0.49R and +0.37R to +0.48R.
- Pullback length (candles since the high of the last 15): 2 or fewer made +0.21R and -0.03R; more than 5 made
  +0.55R and +0.59R.

| Rule | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|
| A+ as now | +0.10R (12) | +0.07R (42) | +0.50R (66) | +0.33R (91) |
| $40M+ traded since 4:00 | -0.06R (6) | +0.09R (25) | +0.74R (45) | +0.43R (69) |
| Pullback 3+ candles | +0.39R (8) | +0.01R (18) | +0.59R (44) | +0.54R (51) |
| Both | +0.16R (3) | +0.61R (9) | +0.65R (31) | +0.63R (38) |

The $40M filter keeps the total (2025 +33.5R against +32.8R, 2026 +29.5R against +30.5R) with a quarter fewer
trades. On the $5k prop account ($25 risk, pass at +$300, fail at -$200, best trade at most half the profit,
every start date 2024-2026), the median trades to pass fell from 29 to 21 at the same speed in months, because
there are fewer setups. Both filters together leave about 2 trades a month, too few for a 14-day activity rule.

Twelve features were looked at in both periods, so some of this can be luck. The dollar-volume rule is kept as an
option for prop accounts, where the average trade matters more than the count.
