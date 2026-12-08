#!/bin/sh
# Watchdog on the NAS (container wh-worlds-sim-claude): every 10 min `ops/status.py` on the production checkout, no tokens.
# Only when it is unhealthy, a headless Claude (`claude -p`) diagnoses and fixes it in the development copy, commits
# each fix on its own and pushes; wh-worlds-sim-update pulls it within ~5 min. At most one Claude run per 30 min.
# Active only while the flag file $WATCHDOG_FLAG exists (touch it before the event, remove it after).
PROD="${PROD:-/home/jsk/wh-worlds-sim}"
DEV="${DEV:-/home/jsk/wh-worlds-sim-dev}"
FLAG="${WATCHDOG_FLAG:-/home/jsk/wh-worlds-sim-claude/watchdog-on}"
LOGDIR="$DEV/logs/watchdog"
COOLDOWN=1800
mkdir -p "$LOGDIR"
last=0
while true; do
  if [ -e "$FLAG" ]; then
    now=$(date +%s)
    status=$(python3 "$PROD/ops/status.py" "$PROD" 2>&1)
    if [ $? -ne 0 ] && [ $((now - last)) -ge "$COOLDOWN" ]; then
      last=$now
      out="$LOGDIR/$(date '+%Y%m%d-%H%M%S').log"
      echo "$(date '+%Y-%m-%d %H:%M:%S') unhealthy, starting Claude → $out" >> "$LOGDIR/watchdog.log"
      cd "$DEV" && git pull --ff-only >> "$out" 2>&1
      claude -p --dangerously-skip-permissions --output-format text "The live update of the Worlds pages on the NAS is \
unhealthy. ops/status.py of the production checkout says:

$status

The production checkout $PROD is mounted read only (logs/update.log, logs/loop.log, logs/git-pull.log,
data/events/<event>/heartbeat.json). You work in the development copy $DEV. Follow CLAUDE.md and docs/operations.md: diagnose,
fix the cause in the development copy, test with 'python3 update.py --no-upload', commit every fix as its own commit
and push it (allowed during the event without asking); production pulls it within 5 minutes. If nothing in the code
is wrong (BCP or hosting down), change nothing and say so. End with a short report." >> "$out" 2>&1
      echo "$(date '+%Y-%m-%d %H:%M:%S') Claude finished (exit $?)" >> "$LOGDIR/watchdog.log"
    fi
  fi
  sudo /usr/local/bin/init-firewall.sh --refresh >/dev/null 2>&1 || true
  sleep 600
done
