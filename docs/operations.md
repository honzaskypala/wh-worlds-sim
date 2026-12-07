# Operations during the event (Thu 3 – Sun 6 Dec 2026)

From 2027 on the NAS instead of launchd: `docs/nas.md` (the fixes in the table below stay the same).

## What runs

- **launchd** `wu-worlds-2026.update` runs `update.py` every 60 s: BCP → `predict.py` (only when pairings/results
  changed, else every 30 min) → `build_site.py` → upload of changed files to `/www/wu-worlds-2026` on whstats.com
  (`wuw/publish.py`, lftp, the FTP login in `secrets/hosting.json`). One line per cycle in `logs/update.log`; the state of the last
  cycle in `data/heartbeat.json`. Install: `ops/install_launchd.sh`, remove after the event: `ops/uninstall_launchd.sh`.
- **launchd** `wu-worlds-2026.awake`: `caffeinate -i -s` keeps the Mac awake (on power).
- **Claude watchdog** (session cron, every ~10 min): `python3 ops/status.py` – exit 0 = healthy. Only when unhealthy:
  diagnose and fix (below). Session-only: it dies with the Claude session.
- Page: https://whstats.com/wu-worlds-2026/ – polls `data.json` every minute, shows "data older than 5 minutes" in red
  when the updates stop.

## Typical problems

| Symptom (`ops/status.py`, `logs/update.log`) | Fix |
|---|---|
| `ServerError` / HTTP 5xx / timeouts from BCP | nothing – the next cycle retries; if it lasts > 15 min check `https://newprod-api.bestcoastpairings.com` by hand |
| HTTP 403 from BCP | User-Agent or client-id changed? see `wuw/bcp.py`, `docs/data-sources.md` |
| `BCP returned no players` | BCP hiccup – keeps the last good data; persistent → the event id or the roster endpoint changed |
| `WARNING new players linked` | a late add: put the player into `input/players.csv` (warband from BCP if shown, else ask the user) |
| `lftp failed` | hosting down or login changed: `secrets/hosting.json` of this project (gitignored); never print the password |
| exception in `predict` / `build_site` | fix the code, test with `python3 update.py --no-upload`, then let launchd continue; log the fix in CLAUDE.md |
| heartbeat older than 5 min, launchd "not loaded" | `ops/install_launchd.sh` again |
| the page shows stale data although cycles are ok | browser cache: `index.html` has `?v=<hash>` on JS/CSS; data.json is fetched with `?t=` |

## Checks after changes

`node --check web/app.js web/i18n.js`, `python3 update.py --no-upload`, then the page in the browser
(local: `python3 -m http.server 8765 --directory data/site`, launch config `site` in `.claude/launch.json`).
Test states of Worlds 2025: `python3 simulate_states.py` writes `data/sim/2025/*/state.json`.
