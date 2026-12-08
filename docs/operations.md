# Operations during an event

From 2027 on the NAS instead of launchd: `docs/nas.md` (the fixes in the table below stay the same).

## What runs

- **launchd** `wh-worlds-sim.update` runs `update.py` every 60 s. It handles every event of `whsim/events.py` whose
  `live` window covers today, each in its own process (`--event <slug>` picks events by hand). One cycle of an event:
  BCP → `predict.py` (only when pairings/results changed, else every 30 min) → `build_site.py` → upload of changed
  files to the event's `remote` on whstats.com (`whsim/publish.py`, lftp, the FTP login in `secrets/hosting.json`).
  One line per cycle and event in `logs/update.log` (`[slug]` in each line); the state of the event's last cycle in
  `data/events/<slug>/heartbeat.json`. Install: `ops/install_launchd.sh`, remove after the event:
  `ops/uninstall_launchd.sh`.
- **launchd** `wh-worlds-sim.awake`: `caffeinate -i -s` keeps the Mac awake (on power).
- **Claude watchdog** (session cron, every ~10 min): `python3 ops/status.py` – exit 0 = healthy (all live events ok and
  fresh). Only when unhealthy: diagnose and fix (below). Session-only: it dies with the Claude session.
- Pages: the event's `url` (e.g. https://whstats.com/wu-worlds-2026/) – polls `data.json` every minute, shows "data
  older than 5 minutes" in red when the updates stop.

## Several events at once

- Each event has its own folder `data/events/<slug>/` (raw.json, state.json, identity.json, prediction.json,
  match_predictions.json, title_history.json, heartbeat.json, published.json, site/) and its own `.update.lock`: a
  cycle still running makes the next one of the same event skip, other events go on.
- Shared and taken in turn by all events (fcntl locks in the shared folder, `data/` or `$WH_WORLDS_SIM_SHARED`):
  BCP requests (one per 2 s, `.last_request`), the simulation (`.sim.lock`) and the FTP upload (`.ftp.lock`).
  Building the page and fitting the model run in parallel.
- History of a game: `data/games/<game>/` (`tourney.sqlite` from `extract_db.py --game`, `history/` from
  `build_history.py --game`). Hand-made inputs: `input/<slug>/` (or the folder named by the event's `input`).
- A Kill Team fit from scratch takes ~35 s on the Mac and ~50 s on the NAS (66 000 games), started from the last fit
  (`docs/model.md`) ~7 s on the Mac; an Underworlds fit a few seconds; the simulation of 50 000 runs with Numba a few
  seconds. NAS load test 2026-12-08, WU + KT together: an ordinary minute 30 s, a KT cycle with a cold fit 74–86 s, started from the last fit 32–43 s (fit 9 s),
  366 MB per process at most.

## Test mode

`update.py --event <slug> --test` works on a copy: `data/events/<slug>-test/` (seeded from the real event's data on the
first run) and the remote `<remote>-test`. The test page has `noindex, nofollow` and no Google Analytics; never link it
(sitemap, Tourney-stats). Clean up afterwards: `whsim.publish.remove_test("<remote>-test")` (refuses names that do not
end with `-test`) and delete `data/events/<slug>-test/`.

## Typical problems

| Symptom (`ops/status.py`, `logs/update.log`) | Fix |
|---|---|
| `ServerError` / HTTP 5xx / timeouts from BCP | nothing – the next cycle retries; if it lasts > 15 min check `https://newprod-api.bestcoastpairings.com` by hand |
| HTTP 403 from BCP | User-Agent or client-id changed? see `whsim/bcp.py`, `docs/data-sources.md` |
| `BCP returned no players` | BCP hiccup – keeps the last good data; persistent → the event id or the roster endpoint changed |
| `WARNING new players linked` | a late add: put the player into `input/<slug>/players.csv` (warband from BCP if shown, else ask the user) |
| `lftp failed` | hosting down or login changed: `secrets/hosting.json` of this project (gitignored); never print the password |
| exception in `predict` / `build_site` | fix the code, test with `python3 update.py --event <slug> --no-upload`, then let launchd continue; log the fix in CLAUDE.md |
| heartbeat older than 5 min, launchd "not loaded" | `ops/install_launchd.sh` again |
| one event slow, others fine | its cycle waits for the shared sim/FTP lock or fits a big history – normal unless it lasts > 5 min |
| the page shows stale data although cycles are ok | browser cache: `index.html` has `?v=<hash>` on JS/CSS; data.json is fetched with `?t=` |

## Checks after changes

`node --check web/app.js web/i18n.js`, `python3 update.py --event <slug> --no-upload`, then the page in the browser
(local: `python3 -m http.server 8765 --directory data/events`, launch config `site` in `.claude/launch.json`, page at
`/<slug>/site/`). Test states of Worlds 2025: `python3 simulate_states.py` writes `data/sim/2025/*/state.json`. A finished event
round by round: `python3 replay.py --event <slug>`.

## Moving from the old layout

`ops/migrate_layout.py` (idempotent) moves the data of the one-event layout (`data/live`, `data/out`, `data/history`,
`data/site`, …) to `data/events/` and `data/games/`. Run it once in every checkout after the update.
