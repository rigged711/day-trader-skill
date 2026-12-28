# Audit scripts

They rerun the old backtests on the old data to show what each bug did. `entry_candle.py`, `tick_replay.py` and `short.py` reuse the
old research code, so run them inside that data folder (`$OLD_DATA`, the one with `alp/`). Outputs are in `../results/`.

| Command | Output | What it shows |
|---|---|---|
| `python3 record.py momentum_bot.json` | `audit_record.txt` | the old bot's paper results |
| `python3 entry_candle.py` | `audit_entry_candle.txt` | the A+ long with and without the dropped losses |
| `python3 fetch_ticks.py`, `python3 tick_replay.py` | `audit_tick_replay.txt` | the same trades in real print order |
| `python3 short.py` | `audit_short.txt` | the short with its look-ahead removed |
| `python3 missing_stocks.py 2025 2026` | `audit_missing_stocks.txt` | big gap-ups the old stock list never had |
