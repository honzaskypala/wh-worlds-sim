#!/bin/sh
# Installs two LaunchAgents of the current user for the events (update.py runs every live event of the day):
#   wh-worlds-sim.update – runs update.py every 60 s (log: logs/launchd.log)
#   wh-worlds-sim.awake  – caffeinate: the Mac does not sleep while the event runs (on power)
# Remove both after the event: ops/uninstall_launchd.sh
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="$ROOT/.venv/bin/python"                       # with Numba (docs/model.md), else the plain python3
[ -x "$PY" ] || PY="$(command -v python3)"
AGENTS="$HOME/Library/LaunchAgents"
mkdir -p "$AGENTS" "$ROOT/logs"
cat > "$AGENTS/wh-worlds-sim.update.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>wh-worlds-sim.update</string>
  <key>ProgramArguments</key><array><string>$PY</string><string>$ROOT/update.py</string></array>
  <key>WorkingDirectory</key><string>$ROOT</string>
  <key>StartInterval</key><integer>60</integer>
  <key>RunAtLoad</key><true/>
  <key>StandardOutPath</key><string>$ROOT/logs/launchd.log</string>
  <key>StandardErrorPath</key><string>$ROOT/logs/launchd.log</string>
  <key>EnvironmentVariables</key><dict><key>PATH</key><string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string></dict>
</dict></plist>
PLIST
cat > "$AGENTS/wh-worlds-sim.awake.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>wh-worlds-sim.awake</string>
  <key>ProgramArguments</key><array><string>/usr/bin/caffeinate</string><string>-i</string><string>-s</string></array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
</dict></plist>
PLIST
for a in update awake; do
  launchctl bootout "gui/$(id -u)/wh-worlds-sim.$a" 2>/dev/null || true
  launchctl bootstrap "gui/$(id -u)" "$AGENTS/wh-worlds-sim.$a.plist"
done
launchctl print "gui/$(id -u)/wh-worlds-sim.update" | grep -E "state|run interval" || true
echo "installed"
