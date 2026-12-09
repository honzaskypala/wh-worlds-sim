# Warhammer Worlds Simulation (wh-worlds-sim)

Live standings, table-by-table results, bracket and win predictions for tournaments at the **World Championships of
Warhammer**. It started with **Warhammer Underworlds** at the 2026 championships (Barcelona, 3–6 December 2026) and
also handles **Kill Team** (Age of Sigmar and Warhammer 40,000 for development: their Worlds format with Shadow
Rounds); several events run side by side. A statistical model estimates every player's strength
from their earlier results, simulates the rest of the event thousands of times and publishes the chances on a web
page that refreshes itself every minute while the event runs.

[![Python 3](https://img.shields.io/badge/python-3-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Numba](https://img.shields.io/badge/simulation-Numba-00A3E0?logo=numba&logoColor=white)](https://numba.pydata.org/)
[![JavaScript](https://img.shields.io/badge/web-vanilla%20JS-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/en-US/docs/Web/JavaScript)
[![Docker](https://img.shields.io/badge/runs%20in-Docker-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)
[![Data: BCP](https://img.shields.io/badge/data-Best%20Coast%20Pairings-orange)](https://www.bestcoastpairings.com)
[![License: WTFPL](https://img.shields.io/badge/license-WTFPL-brightgreen)](http://www.wtfpl.net/)

**Pages:** Underworlds 2026 <https://whstats.com/wu-worlds-2026/> · long-term statistics:
<https://whstats.com/underworlds/>, <https://whstats.com/kill-team/>

> Not affiliated with or endorsed by Games Workshop. Predictions are a statistical estimate made for fun, not a
> certainty. This project is not meant for betting on games or tournaments and does not encourage it.

![The default tab of the page before the start: the round clock and the four groups with each player's chance to reach the bracket](docs/img/screenshot.png)

## What you get

- **Now** – the round clock (countdown from the BCP round timer), a card for every table of the current round with
  the pre-match win chances and a hit/miss mark once it is played, the groups side by side (Thu–Fri) or the
  bracket with its connector lines (Sat–Sun).
- **Statistics** – title odds over time, predicted top 10, prediction accuracy (hit rate and Brier score), performance
  against expectation, group strength ("group of death").
- **Warbands** (Kill teams) and **Countries** – results against expectation, best player, matchups; country score
  by the rulespack (top 5 players' World Championship Points).
- **Players** – pre-event profile, every Worlds match with the chance before it was played, head-to-head.
- Czech and English (follows the browser), light and dark theme (follows the OS), works on desktop, iPad and phone.

## How it works

```
BCP API ──► fetch ──► state.json ─┐
                                  ├─► predict (fit + simulate) ─► build_site ─► data.json + web/ ─► FTP upload
history (BCP, Shadeglass,         │
ChampionsHub, current edition) ───┘
```

1. **Live data** – the roster (with each player's current group, which can change), pairings, results and the round
   timer are read from the Best Coast Pairings API on every cycle. BCP is the source of truth; the rulespack is only
   the fallback for the schedule.
2. **Strength model** (`whsim/model.py`) – a Bradley–Terry model with shrinkage priors: player strength, a bonus for
   the warband the player brings to Worlds, warband strength, matchup terms and a country (scene) term. Newer
   results weigh more, few results are pulled towards the average, only games of the current edition count.
3. **Simulation** (`whsim/sim.py`, `whsim/sim_fast.py`) – plays out the group stage, the cut, the 32-player bracket (paired randomly within
   the win path, as BCP does) and the World Bracket following the rulespack; real results are never simulated.
4. **Web page** (`web/`) – static HTML/CSS/JS reading one `data.json`; no backend.
5. **Unattended operation** (`update.py`, `ops/`) – one cycle every minute (launchd or a container), the prediction is
   recomputed only when the event changed, only changed files are uploaded, the page shows a warning when the data
   gets stale. Events whose live window covers today run in parallel, one process each; the BCP downloads, the
   simulations and the FTP uploads of all events still take turns (file locks).

Events and games are configured in `whsim/events.py`. Backtests (Underworlds): the monthly rolling test of 2026 gets
65.6 % of rounds right (Brier score 0.207, a coin flip is 0.250); on Worlds 2025 57 % (Brier 0.242). Pre-event odds are uncertain by nature and firm up after the first rounds. More
in [`docs/model.md`](docs/model.md).

## Running it yourself

Requirements: Python 3 (developed on 3.15; the standard library is enough, [Numba](https://numba.pydata.org/) in a
`.venv` makes the simulation much faster) and, for the upload, [`lftp`](https://lftp.yar.ru/).

```bash
python3 update.py --no-upload                          # one cycle of every live event, without the FTP upload
python3 update.py --event kt-worlds-2026 --no-upload   # one cycle of one event → data/events/kt-worlds-2026/
python3 update.py --event wu-worlds-2026 --test        # a test copy → data/events/wu-worlds-2026-test/, uploaded to
                                                       # /www/wu-worlds-2026-test (noindex, no analytics)
python3 replay.py --event kt-worlds-2026               # replay a finished event round by round (honest predictions)
```

What is **not** in this repository:

- **Tournament history.** The model needs the current edition's results of past events of the game. They come from a
  separate crawler's SQLite database (not published). `extract_db.py --game wu|kt` copies the game's part of it to
  `data/games/<game>/tourney.sqlite`, `build_history.py --game wu|kt` turns that into `data/games/<game>/history/`.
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
| `whsim/` | library: games and events, BCP client, model, simulation, identity matching, countries, FTP publishing |
| `fetch_live.py`, `predict.py`, `build_site.py`, `update.py` | the live pipeline |
| `extract_db.py`, `build_history.py`, `match_players.py` | history and player identity |
| `backtest.py`, `replay.py`, `simulate_states.py`, `report.py` | evaluation: backtests, replay of a finished event, simulated states, data report |
| `web/` | the page (`index.html`, `app.js`, `i18n.js`, `style.css`) |
| `design/` | sources of the approved design canvas |
| `input/<event>/` | hand-maintained inputs: players and warbands, identity corrections |
| `ops/` | launchd install and uninstall, health check, watchdog, data layout migration |
| `docker/` | the containers for unattended operation on a NAS |
| `docs/` | event format, data sources, model, web design, operations, NAS |

## Documentation

- [`docs/event-format.md`](docs/event-format.md) – rounds, schedule, groups, bracket, tiebreaks
- [`docs/data-sources.md`](docs/data-sources.md) – BCP endpoints and fields, the history database
- [`docs/model.md`](docs/model.md) – scripts, strength model, simulation, backtests
- [`docs/web-design.md`](docs/web-design.md) – agreed look and behaviour of the page
- [`docs/operations.md`](docs/operations.md) – running unattended, several events, typical problems and fixes
- [`docs/nas.md`](docs/nas.md) – running in containers on a NAS
- [`INITIAL-INSTRUCTIONS.md`](INITIAL-INSTRUCTIONS.md) – the original brief
- [`CLAUDE.md`](CLAUDE.md) – working notes for the AI assistant that helped build this

## Data and fair use

Data comes from [Best Coast Pairings](https://www.bestcoastpairings.com/), Shadeglass and ChampionsHub, and the
Worlds 2026 player packs. The code sends at most one request every two seconds to these services, identifies itself
honestly with its own `User-Agent`, and never stores or prints access tokens. Player names are the ones published on the
event pages.

## Status and contributing

Built for the 2026 championships and run by one person; it is meant to run unattended at the next ones. Issues and
suggestions are welcome. Pages of finished events stay online as an archive of the result.

## License

Released under the [WTFPL](http://www.wtfpl.net/) – Do What The F*ck You Want To Public License, see [LICENSE](LICENSE).

*Warhammer Underworlds, Kill Team, Warhammer 40,000, Warhammer Age of Sigmar and Games Workshop are trademarks of Games Workshop Limited. This is an unofficial fan
project.*
