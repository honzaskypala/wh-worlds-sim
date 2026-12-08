#!/bin/sh
# Removes the LaunchAgents of ops/install_launchd.sh (after the event).
for a in update awake; do
  launchctl bootout "gui/$(id -u)/wh-worlds-sim.$a" 2>/dev/null || true
  rm -f "$HOME/Library/LaunchAgents/wh-worlds-sim.$a.plist"
done
echo "removed"
