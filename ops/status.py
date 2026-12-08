#!/usr/bin/env python3
"""Health of the live update for the watchdog: last cycle of every live event, errors in the last hour, launchd state.
Exit 0 = healthy (also when no event is live today).

On Linux (the NAS) the updater is a container that the watchdog cannot see: there the heartbeats alone decide.
    python3 ops/status.py [ROOT]   (default: this checkout; the NAS watchdog passes the production checkout)
"""
import json
import os
import subprocess
import sys
import time

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from whsim import events  # noqa: E402 – the events of the checkout that is checked

LABEL = "wh-worlds-sim.update"
live = events.live_slugs(time.strftime("%Y-%m-%d"))
report = {}
for slug in live:
    hb = {}
    try:
        with open(os.path.join(ROOT, "data", "events", slug, "heartbeat.json"), encoding="utf-8") as fh:
            hb = json.load(fh)
    except (OSError, ValueError):
        pass
    age = time.time() - hb.get("at", 0)
    report[slug] = {"healthy": bool(hb.get("ok") and age < 300), "last_cycle": hb.get("at_text"), "age_s": round(age),
                    "error": hb.get("error"), "round": hb.get("round"), "phase": hb.get("phase"),
                    "tables": f"{hb.get('done')}/{hb.get('cards')}"}
errors = []
try:
    with open(os.path.join(ROOT, "logs", "update.log"), encoding="utf-8") as fh:
        lines = fh.readlines()[-800:]
    cutoff = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - 3600))
    errors = [l.strip() for l in lines if l[:19] >= cutoff and (" ERROR " in l or " WARNING " in l)]
except OSError:
    pass
if sys.platform == "darwin":
    agent = subprocess.run(["launchctl", "print", f"gui/{os.getuid()}/{LABEL}"], stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL, universal_newlines=True).stdout
    state = next((l.split("=", 1)[1].strip() for l in agent.splitlines() if l.strip().startswith("state =")), "not loaded")
else:
    state = "container"
healthy = all(r["healthy"] for r in report.values()) and (not live or state != "not loaded")
print(json.dumps({"healthy": healthy, "live_events": report or "none today", "launchd": state,
                  "errors_last_hour": len(errors), "last_errors": errors[-5:]}, ensure_ascii=False, indent=1))
sys.exit(0 if healthy else 1)
