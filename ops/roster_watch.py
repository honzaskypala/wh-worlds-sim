#!/usr/bin/env python3
"""Roster summary from the last update cycle (no BCP request): size, group sizes, a watched player, pairings, timer.

    python3 ops/roster_watch.py [PLAYER] [EVENT]   (default event: wu-worlds-2026)
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WATCH = (sys.argv[1] if len(sys.argv) > 1 else "Joep Nijssen").lower()
EVENT = sys.argv[2] if len(sys.argv) > 2 else "wu-worlds-2026"
with open(os.path.join(ROOT, "data", "events", EVENT, "state.json"), encoding="utf-8") as fh:
    st = json.load(fh)
players = st.get("players") or []
groups = {}
for p in players:
    groups[p["group"]] = groups.get(p["group"], 0) + 1
watched = [(p["name"], "group %s" % p["group"], "checked_in" if p["checked_in"] else "NOT checked in",
            "DROPPED" if p["dropped"] else "active") for p in players if WATCH in p["name"].lower()]
print(json.dumps({
    "roster": len(players), "checked_in": sum(1 for p in players if p["checked_in"]),
    "dropped": sum(1 for p in players if p["dropped"]),
    "groups": dict(sorted(groups.items(), key=lambda kv: (kv[0] is None, kv[0]))),
    "watched": watched or "not in roster",
    "pairings": len(st.get("pairings") or []), "timer": bool(st.get("timer") or st.get("timers")),
    "current_round": (st.get("event") or {}).get("current_round"),
}, ensure_ascii=False))
