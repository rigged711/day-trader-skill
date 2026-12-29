# The paper trading bot

Pretend money only. There is no order code and no broker login anywhere in this folder, so it can't place a real trade.

**What it does:** it trades small caps that have shot up, in three pretend accounts of $25,000. Of 24 ideas, four passed every test on 2016-2024. Buying QQQ was one of them, and it made only 0.6% on the two years it had never seen. The other three run here,
**on paper only**:

| Account | What it does | Test on 2019-2024, after costs | On years it had never seen |
|---|---|---|---|
| **Short bot 2** (`signs`) | Bets against them. Its model also reads 31 signs from Momentum's articles. | +$23,662, profit factor 1.57 | None left. Only new days can prove it. |
| **Dip buyer** (`bids`) | Keeps buy orders waiting under the price, and sells when it snaps back | +$6,035, profit factor 1.61 | None left. Only new days can prove it. |
| **Short bot 1** (`small`) | Bets against them, first version | +$18,285, profit factor 1.50 | +$2,590 in 2025-2026, all of it in 2025 |

None of them beat holding SPY, which made 157.6% in 2019-2024 and 29.2% in 2025-2026. And the shorts need shares to borrow.

- [REPORT.md](REPORT.md): the results, what was broken, what was fixed, and what could still go wrong
- [RULES.md](RULES.md): how the paper test passes or fails
- [VERSIONS.md](VERSIONS.md): every version ever tested, the failures too
- [PROTOCOL.md](PROTOCOL.md): the test plan, written before any result
- [dashboard/README.md](dashboard/README.md): Breakwater, the page that shows all of it

## The strategies, in plain words

A small company's stock doubles in a morning. The late buyers run out, the company often sells new shares into the spike, and by the afternoon most of these stocks are lower. **The short bots** wait for the moments where that is most likely. On the way there are sudden flushes that snap right back.
**The Dip buyer** waits under the price for those.

| | Short bot 2 | Dip buyer | Short bot 1 |
|---|---|---|---|
| Stocks | Up 30% or more today, $1 to $20, 500,000+ shares traded. No funds, no warrants. | the same | the same |
| When (New York time) | Every five minutes from 8:20 to 10:55 | Every minute from 8:16 to 14:59 | Every five minutes from 9:30 to 10:55 |
| Which | A model scores each stock from 107 facts. Only its best 2% of moments count. | A model scores each waiting order from 108 facts. Only its best 2% count. | A model scores each stock from 76 facts. Only its best 2% of moments count. |
| Trade | Short: sell borrowed shares, buy them back cheaper | Buy, 2.5 average candles under the last price | Short |
| Stop | The high of the day, 5% to 25% away | As far under the buy as the buy was under the price | The high of the day, 5% to 25% away |
| Take profit | At twice the risk | At the price before the flush | At twice the risk |
| Always out by | 3:55 PM (12:55 PM on half days) | 10 minutes after the buy | 3:55 PM |
| Size | 0.5% of the account at risk down to the stop | the same | the same |
| Left out | Stocks that probably can't be borrowed: on Nasdaq's threshold list, or under the short-sale restriction | Buys that the exchange tape doesn't show as filled | Stocks that probably can't be borrowed |

The facts: trend, VWAP, EMAs, volume, the daily chart, SEC filings, and for the first two the signs from his articles, such as being turned away at VWAP, lower highs on the 5-minute chart, topping tails, trading pauses and shares that were sold but never delivered.
Slippage and the borrow fee come on top of the 0.5%: a stopped trade of Short bot 1 cost 0.6% on average in its final test. Usually only 2 to 7% of an account is in a trade.

## Run it

You need Python 3.10+, `numpy` (on Windows also `tzdata`), and free Alpaca **data** keys. Set the keys in the terminal, never in a file here:

```
export APCA_API_KEY_ID=your_key_id          # Windows: set APCA_API_KEY_ID=your_key_id
export APCA_API_SECRET_KEY=your_secret      # Windows: set APCA_API_SECRET_KEY=your_secret
cd research/bot
python3 paper_small.py run                  # any time after 4:20 PM New York time
```

It takes about a minute a day for all three accounts. It fetches the finished day, walks through it minute by minute, lets each rule see only what was known at that minute, and books each trade at the price it would have got. If you miss a few
days, the next run catches up. (Full-market prices are free 15 minutes late, which is why it runs after the close.)

| Command | What it does |
|---|---|
| `python3 paper_small.py status` | The accounts now, and the last log lines |
| `python3 paper_small.py report` | Pass, fail or too early, rule by rule |
| `python3 paper_small.py kill` | Kill switch: no new days are traded until `resume` |
| any of these with `--account signs` | Only that account (`signs`, `bids` or `small`) |
| `python3 dashboard/serve.py` | The dashboard, at http://127.0.0.1:8750 |
| `python3 dashboard/share_page.py FOLDER` | A read-only copy of the accounts for a phone |

Everything is saved in [books](books), one folder for each account: `trades.csv` has every trade with the reason it opened and closed, `decisions.jsonl` has every day's log, including days without a trade.

## Safety rules (`risk.py`)

- At most 0.5% of the account at risk on a trade, measured to the stop. Slippage and fees come on top. No margin.
- Down 2% on the day: nothing new until the next session.
- Every trade has a stop. Every trade is closed 5 minutes before the bell. Nothing is held overnight.
- A day whose data isn't complete isn't traded. After three errors in a row it stops and books nothing.

## The index bot (optional, for practice)

The first round's pick buys QQQ when it leaves its normal range. It passed on 2016-2024 and then made only 0.6% on 2025-2026, so **it has no proven edge.** It runs live during the day, with real-time prices from one exchange (IEX).

At any time of day, QQQ is usually within a certain distance of where it opened. The bot works out that normal range from the last 14 days. When the price closes above it at 10:00, 11:00, 12:00, 1:00, 2:00 or 3:00, it buys. It sells
at the next hourly look if QQQ is back inside the range or below VWAP, at the stop (half of a normal day's move), or at 3:55 PM.

```
python3 paper.py check                      # should end with "ready"
python3 paper.py run                        # every trading day, started before 10:00 AM New York time; leave the window open
python3 dashboard/serve.py --index          # its dashboard
```

| Command | What it does |
|---|---|
| `python3 paper.py pause` | No new trades. An open trade still follows its rules. |
| `python3 paper.py kill` | Closes everything within seconds and stays out |
| `python3 paper.py resume` | Undoes both |
| `python3 paper.py catchup` | Replays days you missed. They're marked as replayed and don't count as live. |
| `python3 paper.py status`, `compare`, `report` | The account, live against the backtest, and pass or fail |

It also stops on old prices (over 3 minutes: no new trades, over 6 with a trade open: close and stop) and after three errors in a row. If the computer dies with a trade open, the bot can't close it until it runs again. Its books are
in `~/momentum_paper`.

## Repeat the tests

Needs `scikit-learn` too. The downloads take most of a day and about 12 GB.

```
export ALPACA_HDR=file_with_the_two_key_lines BOT_DATA=folder_to_fill
Y="--years 2016-2024"
for s in ftd index daily table gappers first5 picks small; do python3 data_fetch.py $s $Y; done             # rounds 1 and 2
python3 run_s1.py > results/s1.txt
for s in s2 s3 s4 s5; do python3 run_stocks.py $s > results/$s.txt; done
for c in c1 c2 c3 c4 c5; do python3 run_small.py $c > results/$c.txt; done
for s in cheap early history prints spread; do python3 data_fetch.py $s $Y; done                             # rounds 3 and 4
python3 shares.py fetch && python3 shares.py match && python3 filings.py fetch && python3 data_fetch.py facts $Y && python3 spread.py && python3 regsho.py fetch 2018-2024
for k in k1 k2 k3 k4 k5 k6; do python3 run_round3.py $k > results/$k.txt; done
python3 check_k1.py > results/check_k1.txt && python3 his_rules.py > results/his_rules.txt                    # his flush candle: is the code right, and what does each of his rules do
python3 run_round4.py f1 > results/f1.txt && python3 run_round4.py real > results/f1_real.txt
python3 check_f1.py > results/check_f1.txt                                                                    # the short's trades, worked out a second time by separate, simpler code
python3 run_small.py n1 > results/n1.txt && python3 night_signs.py > results/n1_signs.txt                      # round 5: a plan drawn the night before
python3 his_way.py > results/h1.txt                                                                          # round 6: his way, from his own articles
python3 fails.py build && python3 signs.py past 2016-2024 && for m in m1 m2 m3; do python3 articles.py $m > results/$m.txt; done      # round 7: the rest of his articles. His setups as fixed rules...
python3 run_round7.py m4 > results/m4.txt && python3 run_round7.py real > results/m4_real.txt                 # ...and his signs, handed to the models
python3 run_round7.py m5 > results/m5.txt && python3 late_reports.py real m5 > results/m5_real.txt && python3 run_round7.py tape > results/m5_tape.txt
python3 same_trades.py signs && python3 same_trades.py bids                                                   # after freeze.py: the paper account's code makes the test's trades
python3 versions.py                                                                                          # writes VERSIONS.md
python3 -m pytest ../../tests
```
