# Running on the NAS (from 2027)

The live update and a Claude Code watchdog run on the NAS in two containers (`docker/compose.yml`), so the page
needs neither the Mac nor the user during the event. The machine details are in `CLAUDE.local.md`.

## Layout on the NAS (home `/home/jsk`)

| Path | What |
|---|---|
| `wh-worlds-sim/` | **production** checkout: only `git pull` (read-only deploy key), never edited by hand; its `data/`, `logs/`, `secrets/` are the live ones |
| `wh-worlds-sim-env/` | `deploy_ro` (read-only deploy key) + `known_hosts` for production |
| `wh-worlds-sim-dev/` | **development** copy: changes, tests, commits, pushes (own `data/`, `secrets/`) |
| `wh-worlds-sim-claude/config/` | `CLAUDE_CONFIG_DIR` of the container: login, settings, session history |
| `wh-worlds-sim-claude/keys/` | `deploy_rw` (deploy key with write access) + `known_hosts` for the development copy |
| `wh-worlds-sim-claude/watchdog-on` | flag file: the watchdog acts only while it exists |
| `wh-worlds-sim-shared/` | files shared by both checkouts (`WH_WORLDS_SIM_SHARED`): `.last_request` (one BCP request per 2 s in total), `.sim.lock` and `.ftp.lock` (one simulation and one upload at a time) |

## Containers

- **wh-worlds-sim-update** (`docker/update`, Python 3.13 + lftp + git): `ops/update-loop.sh` runs `update.py` every minute and
  `git pull --ff-only` every 5 minutes, so a pushed fix is live within ~5 min. Runs **only for the event**
  (`up -d wh-worlds-sim-update` before, `stop wh-worlds-sim-update` after – `restart: unless-stopped` keeps it across reboots meanwhile).
  Logs: `logs/update.log`, `logs/loop.log`, `logs/git-pull.log` of the production checkout.
- **wh-worlds-sim-claude** (`docker/claude`, Claude Code + Python 3.13 + Node + tmux): non-root user, egress firewall
  (`init-firewall.sh`: Anthropic, claude.ai, GitHub, BCP, whstats.com; refreshed every 10 min), production mounted read
  only. Main process `ops/watchdog.sh`: every 10 min `ops/status.py <production>`; when unhealthy (and the flag file
  exists) a headless `claude -p` fixes it in the development copy, **one commit per fix**, pushes; at most one run per
  30 min. Reports in `wh-worlds-sim-dev/logs/watchdog/`. Runs **only** (a) during an event, to watch the live update, and
  (b) while developing or testing on the NAS (git of the development copy runs only here); otherwise it is stopped
  (`stop wh-worlds-sim-claude`; `restart: unless-stopped` brings a running one back after a reboot, a stopped one stays stopped).
- Docker needs `sudo` on the NAS: the user runs those commands (`ssh -t nas.local 'sudo …'`).

## Commands (in `~/wh-worlds-sim`)

```sh
sudo docker compose -f docker/compose.yml build              # after a change in docker/ (both images install Numba)
sudo docker compose -f docker/compose.yml up -d wh-worlds-sim-claude   # event or work on the NAS
sudo docker exec -it wh-worlds-sim-claude tmux new -A -s main           # interactive work; detach with Ctrl-b d
sudo docker compose -f docker/compose.yml stop wh-worlds-sim-claude     # when done
```

Without ssh: the UGOS Docker app (Container → wh-worlds-sim-claude → Terminal) opens a shell as the image's user
`worlds` in the development copy (tried 2026-12-07) – run `tmux new -A -s main` there. (Images without a `USER`
open as root; never run `claude` as root: it refuses `--dangerously-skip-permissions`.)

```sh
sudo docker compose -f docker/compose.yml up -d wh-worlds-sim-update    # event start
sudo docker compose -f docker/compose.yml stop wh-worlds-sim-update     # event end
sudo docker compose -f docker/compose.yml run --rm wh-worlds-sim-update python3 update.py --event wu-worlds-2026 --no-upload   # one test cycle
```

## Before travelling to the event

1. `touch ~/wh-worlds-sim-claude/watchdog-on`, `up -d wh-worlds-sim-claude wh-worlds-sim-update`, check `python3 ops/status.py` is healthy.
2. In tmux of wh-worlds-sim-claude, in the development copy: `claude remote-control` (Remote Control from the phone app;
   needs the claude.ai login, not an API key). Leave tmux with Ctrl-b d – the process keeps running; the same
   `tmux new -A -s main` attaches again. A restart of the container or the NAS ends it: start it again.
3. After the event: `stop wh-worlds-sim-update`, `rm ~/wh-worlds-sim-claude/watchdog-on`, end Remote Control,
   `stop wh-worlds-sim-claude`.

## First setup (done once)

1. Folders and two ed25519 keys (`deploy_ro`, `deploy_rw`), `known_hosts` from `ssh-keyscan github.com`.
2. Deploy keys on GitHub (`honzaskypala/wh-worlds-sim`): `deploy_ro` read only, `deploy_rw` with write access.
3. Both checkouts copied from the Mac with `tar` over ssh (UGOS refuses rsync/scp; repository incl. `.git`, `data/`, `secrets/`); no git
   on the host – git runs only in the containers.
4. `build`, `up -d wh-worlds-sim-claude`; in tmux `claude`, `/login` (the user), trust the folder, `git config user.name/email`
   in the development copy.
5. A test cycle with `--no-upload`; a watchdog test with a stale heartbeat.
