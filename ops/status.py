#!/usr/bin/env python3
"""Health of the live update for the watchdog: last cycle, errors in the last hour, launchd state. Exit 0 = healthy.

On Linux (the NAS) the updater is a container that the watchdog cannot see: there the heartbeat alone decides.
    python3 ops/status.py [ROOT]   (default: this checkout; the NAS watchdog passes the production checkout)
"""
import json
import os
import subprocess
import sys
import time

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
hb = {}
try:
    with open(os.path.join(ROOT, "data", "heartbeat.json"), encoding="utf-8") as fh:
        hb = json.load(fh)
except (OSError, ValueError):
    pass
age = time.time() - hb.get("at", 0)
errors = []
try:
    with open(os.path.join(ROOT, "logs", "update.log"), encoding="utf-8") as fh:
        lines = fh.readlines()[-400:]
    cutoff = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - 3600))
    errors = [l.strip() for l in lines if l[:19] >= cutoff and (" ERROR " in l or " WARNING " in l)]
except OSError:
    pass
if sys.platform == "darwin":
    agent = subprocess.run(["launchctl", "print", f"gui/{os.getuid()}/wu-worlds-2026.update"], stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL, universal_newlines=True).stdout
    state = next((l.split("=", 1)[1].strip() for l in agent.splitlines() if l.strip().startswith("state =")), "not loaded")
else:
    state = "container"
healthy = hb.get("ok") and age < 300 and state != "not loaded"
print(json.dumps({"healthy": bool(healthy), "last_cycle": hb.get("at_text"), "age_s": round(age), "ok": hb.get("ok"),
                  "error": hb.get("error"), "round": hb.get("round"), "phase": hb.get("phase"),
                  "tables": f"{hb.get('done')}/{hb.get('cards')}", "launchd": state,
                  "errors_last_hour": len(errors), "last_errors": errors[-5:]}, ensure_ascii=False, indent=1))
sys.exit(0 if healthy else 1)
