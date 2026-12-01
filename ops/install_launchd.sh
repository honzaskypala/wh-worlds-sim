#!/bin/sh
# Installs two LaunchAgents of the current user for the event:
#   wu-worlds-2026.update – runs update.py every 60 s (log: logs/launchd.log)
#   wu-worlds-2026.awake  – caffeinate: the Mac does not sleep while the event runs (on power)
# Remove both after the event: ops/uninstall_launchd.sh
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="$(command -v python3)"
AGENTS="$HOME/Library/LaunchAgents"
mkdir -p "$AGENTS" "$ROOT/logs"
cat > "$AGENTS/wu-worlds-2026.update.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>wu-worlds-2026.update</string>
  <key>ProgramArguments</key><array><string>$PY</string><string>$ROOT/update.py</string></array>
  <key>WorkingDirectory</key><string>$ROOT</string>
  <key>StartInterval</key><integer>60</integer>
  <key>RunAtLoad</key><true/>
  <key>StandardOutPath</key><string>$ROOT/logs/launchd.log</string>
  <key>StandardErrorPath</key><string>$ROOT/logs/launchd.log</string>
  <key>EnvironmentVariables</key><dict><key>PATH</key><string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string></dict>
</dict></plist>
PLIST
cat > "$AGENTS/wu-worlds-2026.awake.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>wu-worlds-2026.awake</string>
  <key>ProgramArguments</key><array><string>/usr/bin/caffeinate</string><string>-i</string><string>-s</string></array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
</dict></plist>
PLIST
for a in update awake; do
  launchctl bootout "gui/$(id -u)/wu-worlds-2026.$a" 2>/dev/null || true
  launchctl bootstrap "gui/$(id -u)" "$AGENTS/wu-worlds-2026.$a.plist"
done
launchctl print "gui/$(id -u)/wu-worlds-2026.update" | grep -E "state|run interval" || true
echo "installed"
