#!/bin/sh
# Removes the LaunchAgents of ops/install_launchd.sh (after the event).
for a in update awake; do
  launchctl bootout "gui/$(id -u)/wu-worlds-2026.$a" 2>/dev/null || true
  rm -f "$HOME/Library/LaunchAgents/wu-worlds-2026.$a.plist"
done
echo "removed"
