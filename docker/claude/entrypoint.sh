#!/bin/sh
# Firewall first, then the watchdog of the development copy as the main process (it also refreshes the firewall).
sudo /usr/local/bin/init-firewall.sh || echo "firewall FAILED – outbound traffic is not restricted" >&2
exec /home/jsk/wh-worlds-sim-dev/ops/watchdog.sh
