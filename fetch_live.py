#!/usr/bin/env python3
"""Download the current state of an event from BCP → data/events/<slug>/raw.json and state.json.

    python3 fetch_live.py [--event wu-worlds-2026] [--test] [--no-timer]
"""
import argparse

from whsim import bcp, common, events


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--event", default="wu-worlds-2026", choices=sorted(events.EVENTS))
    ap.add_argument("--test", action="store_true", help="the event's test data (data/events/<slug>-test/)")
    ap.add_argument("--no-timer", action="store_true")
    args = ap.parse_args()
    ev = events.Event(args.event, args.test)
    raw = bcp.fetch_raw(ev.bcp, timer=not args.no_timer)
    state = bcp.normalize(raw)
    common.write_json(ev.path("raw.json"), raw)
    common.write_json(ev.path("state.json"), state)
    e = state["event"]
    groups = {}
    for p in state["players"]:
        groups[p["group"]] = groups.get(p["group"], 0) + 1
    done = sum(1 for p in state["pairings"] if p["done"])
    print(f"{e['name']}: round {e['current_round']}/{e['rounds']}, started={e['started']}, ended={e['ended']}; "
          f"{len(state['players'])} players, groups {dict(sorted(groups.items(), key=lambda kv: str(kv[0])))}; "
          f"{len(state['pairings'])} pairings ({done} done); timer={state['timer']}")


if __name__ == "__main__":
    main()
