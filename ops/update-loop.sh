#!/bin/sh
# The live update on the NAS (container wh-worlds-sim-update): update.py every minute, `git pull` every 5 minutes, so a pushed
# fix reaches production within ~5 min. Replaces launchd of the Mac. Each cycle is a new Python process: new code
# needs no restart. Output of git goes to logs/git-pull.log; update.py logs to logs/update.log itself.
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT" || exit 1
mkdir -p logs
n=0
while true; do
  if [ $((n % 5)) -eq 0 ]; then
    { date '+%Y-%m-%d %H:%M:%S'; git pull --ff-only 2>&1; } >> logs/git-pull.log
  fi
  start=$(date +%s)
  python3 update.py "$@" >> logs/loop.log 2>&1
  n=$((n + 1))
  left=$((60 - ($(date +%s) - start)))
  [ "$left" -gt 0 ] && sleep "$left"
done
