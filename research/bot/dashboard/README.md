# Breakwater: the paper bot's dashboard

Pretend money only. It shows what the bot in this folder did and why. It has no order code and no broker login, and every screen says PAPER.

## Start it

You need Python 3.10+ with `numpy` (`pip install numpy`). The page is already built, so you don't need Node. On Windows, type `python`
instead of `python3` and also run `pip install tzdata`. It was tested on Linux; the Windows parts are written but not yet tried on Windows.

```
cd research/bot/dashboard
python3 serve.py            # then open http://127.0.0.1:8750
```

| Command | What it does |
|---|---|
| `python3 serve.py` | Shows the three small-cap accounts in `research/bot/books`, with a button for each. If they have no data yet, the index account in `~/momentum_paper`, and if that is empty too, sample data marked DEMO DATA. |
| `python3 serve.py --index` | The index account (QQQ), even when the small-cap accounts have data |
| `python3 serve.py --demo` | Sample data only: the real bot engine on made-up prices |
| `python3 serve.py --lan` | Also lets your phone see the page on your Wi-Fi. It prints the address. Phones can look but not press the controls. |
| `python3 serve.py --state DIR` | Shows another bot folder, such as a practice run |

**Small-cap accounts:** they book each day after the close (`python3 paper_small.py run`), so the page shows finished trades only, never an open one. Their charts are saved next to the books on this computer and need no keys. Git leaves them out, because price data may not be republished, so a fresh copy of the repo shows the trades without their charts.

**Index account:** to see live data, run the bot in a second terminal: `cd research/bot && python3 paper.py run`. For prices on its Chart screen, set the Alpaca data keys in the terminal first (`APCA_API_KEY_ID` and `APCA_API_SECRET_KEY`). They stay in
the Python server and are never sent to the browser. Without them the other screens still work, and the chart says the keys are missing.

## How it's wired

| Part | Address | Can do |
|---|---|---|
| Page and read-only API (`serve.py`, `data.py`) | port 8750, this computer only unless you add `--lan` | Read the bot's files and market prices. It only answers GET. |
| Controls (`serve.py`) | port 8751, always this computer only | Create or remove the `PAUSE` and `KILL` files the bot checks |

- **Pause:** no new trades. An open trade keeps its stop and still closes before the bell.
- **Stop everything** (hold for 1.5 seconds): the bot closes any open trade within seconds and stays out until you turn it off.
- With the three small-cap accounts, both buttons work on all of them at once.
- The control server refuses other websites, other computers, and any press made while the page shows different data from the bot's.
- With `--lan`, anyone on your Wi-Fi can see the page. Don't use it on public Wi-Fi.

## A copy for your phone

`python3 share_page.py FOLDER` writes a read-only copy of the small-cap accounts that needs no server. It says on every screen when it was made, and it doesn't update by itself. Add `all` and a folder made by
`python3 ../replay.py --books FOLDER`, and the final test's trades show up as one more account, marked as a practice run. To update a copy later, give it `copy/accounts.json` of the last copy in place of that
folder. Only the new files are made then, to put over the old ones.

## Change the page

```
cd web
npm install
npm run build               # rebuilds web/dist
npm run dev                 # live editing at http://127.0.0.1:5173; run "python3 serve.py --dev" next to it
```

Tests: `python3 -m pytest tests/test_bot_dashboard.py` from the repo's top folder. Every button in a phone-size browser:
`node e2e.cjs` here, with `python3 serve.py --demo` running and Playwright installed.
