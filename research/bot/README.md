# The paper trading bot

Pretend money only. There is no order code and no broker login anywhere in this folder, so it can't place a real trade.

**It has no proven edge.** It did well on 2016-2024 and then made only 0.6% on 2025-2026, the two years it had never seen. SPY made 29.2%.
Run it to practice and to watch a careful bot work, not to make money. It trades an index fund because all seven small-cap ideas that were tested failed
([REPORT.md](REPORT.md), part 5).

- [REPORT.md](REPORT.md): what was broken, what was fixed, every version tested, and what could still go wrong
- [RULES.md](RULES.md): how the paper test passes or fails
- [PROTOCOL.md](PROTOCOL.md): the test plan, written before any result
- [dashboard/README.md](dashboard/README.md): Breakwater, the page that shows all of it

## The strategy, in plain words

At any time of day, QQQ is usually within a certain distance of where it opened. The bot works out that normal range from the last 14 days.
When the price closes **above** it, buyers are unusually strong, and that tends to carry on for a few hours.

| | Rule for the `main` account |
|---|---|
| When it looks | 10:00, 11:00, 12:00, 1:00, 2:00 and 3:00 New York time |
| Buy | QQQ is above its normal range for that time of day |
| Size | Loses at most 0.5% of the account if stopped, and never more than the account's cash |
| Stop | Half of a normal day's move below the buy price |
| Sell | At the next hourly look, if QQQ is back inside the range or below VWAP |
| Always out by | 3:55 PM (12:55 PM on half days) |

## Run it

You need Python 3.10+, `numpy` (on Windows also `tzdata`), and free Alpaca **data** keys. Set the keys in the terminal, never in a file here:

```
export APCA_API_KEY_ID=your_key_id          # Windows: set APCA_API_KEY_ID=your_key_id
export APCA_API_SECRET_KEY=your_secret      # Windows: set APCA_API_SECRET_KEY=your_secret
cd research/bot
python3 paper.py check                      # should end with "ready"
python3 paper.py run                        # every trading day, started before 10:00 AM New York time
```

Leave the window open and the computer awake. It stops by itself after the close. In a second window, start the dashboard:

```
cd research/bot/dashboard
python3 serve.py                            # http://127.0.0.1:8750
```

| Command | What it does |
|---|---|
| `python3 paper.py pause` | No new trades. An open trade still follows its rules. |
| `python3 paper.py kill` | Closes everything within seconds and stays out |
| `python3 paper.py resume` | Undoes both |
| `python3 paper.py catchup` | Replays days you missed. They're marked as replayed and don't count as live. |
| `python3 paper.py status` | Open trades and the last log lines |
| `python3 paper.py compare` | Checks live trades against the backtest for the same days |
| `python3 paper.py report` | Pass, fail or too early, rule by rule |

Everything is saved in `~/momentum_paper`: `trades.csv` has every trade with the reason it opened and closed, and `decisions.jsonl` has every
look, including the ones that led to no trade.

## Safety rules (`risk.py`)

- At most 0.5% of the account at risk on a trade. No margin.
- Down 2% on the day: close everything and stop until the next session.
- Every trade has a stop. Every trade is closed 5 minutes before the bell. Nothing is held overnight.
- Prices over 3 minutes old: no new trades. Over 6 minutes with a trade open: close it and stop.
- Three errors in a row: close everything and stop.
- If the computer dies with a trade open, the bot can't close it until it runs again. It then books the trade at that day's price and marks
  it as an error, which fails the test.

## Repeat the tests

```
export ALPACA_HDR=file_with_the_two_key_lines BOT_DATA=folder_to_fill
for s in ftd index daily table gappers first5 picks; do python3 data_fetch.py $s; done     # several hours, about 7 GB
python3 run_s1.py > results/s1.txt
for s in s2 s3 s4 s5; do python3 run_stocks.py $s > results/$s.txt; done
python3 data_fetch.py small                                      # round 2: small caps
for c in c1 c2 c3 c4 c5; do python3 run_small.py $c > results/$c.txt; done
python3 limits.py > results/limits.txt
python3 -m pytest ../../tests
```
