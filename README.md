# WU Worlds 2026 – live standings and predictions

Live standings, table-by-table results, bracket and win predictions for the **Warhammer Underworlds** tournament at
the **2026 World Championships of Warhammer** (Barcelona, 3–6 December 2026). A statistical model estimates every
player's strength from their earlier results, simulates the rest of the event thousands of times and publishes the
chances on a web page that refreshes itself every minute while the event runs.

**Live page:** <https://whstats.com/wu-worlds-2026/> · long-term statistics: <https://whstats.com/underworlds/>

> Not affiliated with or endorsed by Games Workshop. Predictions are a statistical estimate made for fun, not a
> certainty. This project is not meant for betting on games or tournaments and does not encourage it.

![The default tab of the page before the start: the round clock and the four groups with each player's chance to reach the bracket](docs/img/screenshot.png)

## What you get

- **Now** – the round clock (countdown from the BCP round timer), a card for every table of the current round with
  the pre-match win chances and a hit/miss mark once it is played, the four groups side by side (Thu–Fri) or the
  bracket with its connector lines (Sat–Sun).
- **Statistics** – title odds over time, predicted top 10, prediction accuracy (hit rate and Brier score), performance
  against expectation, group strength ("group of death").
- **Warbands** and **Countries** – results against expectation, best player, matchups; country score by the
  rulespack (top 5 players' World Championship Points).
- **Players** – pre-event profile, every Worlds match with the chance before it was played, head-to-head.
- Czech and English (follows the browser), light and dark theme (follows the OS), works on desktop, iPad and phone.

## How it works

```
BCP API ──► fetch ──► state.json ─┐
                                  ├─► predict (fit + simulate) ─► build_site ─► data.json + web/ ─► FTP upload
history (BCP, Shadeglass,         │
ChampionsHub, 2nd edition) ───────┘
```

1. **Live data** – the roster (with each player's current group, which can change), pairings, results and the round
   timer are read from the Best Coast Pairings API on every cycle. BCP is the source of truth; the rulespack is only
   the fallback for the schedule.
2. **Strength model** (`wuw/model.py`) – a Bradley–Terry model with shrinkage priors: player strength, a bonus for
   the warband the player brings to Worlds, warband strength, matchup terms and a country (scene) term. Newer
   results weigh more, few results are pulled towards the average, only 2nd-edition games count.
3. **Simulation** (`wuw/sim.py`) – plays out the group stage, the cut, the 32-player bracket (paired randomly within
   the win path, as BCP does) and the World Bracket following the rulespack; real results are never simulated.
4. **Web page** (`web/`) – static HTML/CSS/JS reading one `data.json`; no backend.
5. **Unattended operation** (`update.py`, `ops/`) – one cycle every minute (launchd), the prediction is recomputed only
   when the event changed, only changed files are uploaded, the page shows a warning when the data gets stale.

Backtests: the monthly rolling test of 2026 gets 65.6 % of rounds right (Brier score 0.207, a coin flip is 0.250);
on Worlds 2025 57 % (Brier 0.242). Pre-event odds are uncertain by nature and firm up after the first rounds. More
in [`docs/model.md`](docs/model.md).

## Running it yourself

Requirements: Python 3 (developed on 3.15, standard library only) and, for the upload, [`lftp`](https://lftp.yar.ru/).

```bash
python3 fetch_live.py                 # download the live event from BCP → data/live/
python3 predict.py                    # fit the model and simulate → data/out/
python3 build_site.py                 # build the page → data/site/
python3 update.py --no-upload         # the whole cycle in one go, without the FTP upload
```

What is **not** in this repository:

- **Tournament history.** The model needs the 2nd-edition results of past Underworlds events. They come from a
  separate crawler's SQLite database (not published). `extract_db.py` copies the Underworlds part of it to
  `data/tourney-wu.sqlite`, `build_history.py` turns that into `data/history/`.
- **Credentials.** Uploading needs an FTP login in `secrets/hosting.json` (`host`, `user`, `password`, optional
  `port`); the folder is gitignored. Reading BCP needs no login.

During an event (macOS):

```bash
ops/install_launchd.sh      # update every minute + keep the Mac awake
python3 ops/status.py       # health check, exit code 0 = healthy
ops/uninstall_launchd.sh    # remove both agents after the event
```

## Repository layout

| Path | What |
|---|---|
| `wuw/` | library: BCP client, model, simulation, identity matching, countries, FTP publishing |
| `fetch_live.py`, `predict.py`, `build_site.py`, `update.py` | the live pipeline |
| `extract_db.py`, `build_history.py`, `match_players.py` | history and player identity |
| `backtest.py`, `simulate_states.py`, `report.py` | evaluation: backtests, replay of Worlds 2025, data report |
| `web/` | the page (`index.html`, `app.js`, `i18n.js`, `style.css`) |
| `design/` | sources of the approved design canvas |
| `input/` | hand-maintained inputs: players and warbands, identity corrections |
| `ops/` | launchd install and uninstall, health check |
| `docs/` | event format, data sources, model, web design, operations |

## Documentation

- [`docs/event-format.md`](docs/event-format.md) – rounds, schedule, groups, bracket, tiebreaks
- [`docs/data-sources.md`](docs/data-sources.md) – BCP endpoints and fields, the history database
- [`docs/model.md`](docs/model.md) – scripts, strength model, simulation, backtests
- [`docs/web-design.md`](docs/web-design.md) – agreed look and behaviour of the page
- [`docs/operations.md`](docs/operations.md) – running unattended, typical problems and fixes
- [`INITIAL-INSTRUCTIONS.md`](INITIAL-INSTRUCTIONS.md) – the original brief
- [`CLAUDE.md`](CLAUDE.md) – working notes for the AI assistant that helped build this

## Data and fair use

Data comes from [Best Coast Pairings](https://www.bestcoastpairings.com/), Shadeglass and ChampionsHub, and the
Worlds 2026 player pack. The code sends at most one request every two seconds to these services, identifies itself
honestly with its own `User-Agent`, and never stores or prints access tokens. Player names are the ones published on the
event pages.

## Status and contributing

Built for one event and run by one person. Issues and suggestions are welcome; there is no roadmap beyond the event.
After Sunday 6 December 2026 the page stays online as an archive of the result.

## License

No license has been chosen yet, which means all rights are reserved until one is added.

*Warhammer Underworlds and Games Workshop are trademarks of Games Workshop Limited. This is an unofficial fan
project.*
