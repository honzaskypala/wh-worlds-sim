#!/usr/bin/env python3
"""Download the current state of a BCP event → data/live/<event>/raw.json and state.json.

    python3 fetch_live.py [--event FMoT8NY2o9qR] [--no-timer]
"""
import argparse
import os

from wuw import bcp, common


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--event", default=bcp.EVENT_2026)
    ap.add_argument("--no-timer", action="store_true")
    args = ap.parse_args()
    raw = bcp.fetch_raw(args.event, timer=not args.no_timer)
    state = bcp.normalize(raw)
    out = os.path.join(common.DATA, "live", args.event)
    common.write_json(os.path.join(out, "raw.json"), raw)
    common.write_json(os.path.join(out, "state.json"), state)
    ev = state["event"]
    groups = {}
    for p in state["players"]:
        groups[p["group"]] = groups.get(p["group"], 0) + 1
    done = sum(1 for p in state["pairings"] if p["done"])
    print(f"{ev['name']}: round {ev['current_round']}/{ev['rounds']}, started={ev['started']}, ended={ev['ended']}; "
          f"{len(state['players'])} players, groups {dict(sorted(groups.items(), key=lambda kv: str(kv[0])))}; "
          f"{len(state['pairings'])} pairings ({done} done); timer={state['timer']}")


if __name__ == "__main__":
    main()
