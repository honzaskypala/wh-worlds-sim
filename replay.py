#!/usr/bin/env python3
"""Replay a finished event round by round as if it were running → data/events/<slug>/ (or <slug>-test with --test).

    python3 replay.py --event kt-worlds-2026 [--test] [--sims 20000] [--fetch]

For an event that was not followed live (Kill Team 2026): before each round the prediction is made from the results
so far, so the page gets the pre-match predictions (frozen as when the pairings were published) and the title odds over
time; the last step is the real final state. The history is cut at the event's first day. The previous
match_predictions.json and title_history.json of the event are replaced. --fetch reads the event from BCP again.
"""
import argparse
import os
import subprocess
import sys
import time
from datetime import date

import build_site
import predict
from simulate_states import cut_state
from whsim import bcp, common, events


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--event", required=True, choices=sorted(events.EVENTS))
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--sims", type=int, default=20000)
    ap.add_argument("--fetch", action="store_true", help="read the event from BCP again")
    args = ap.parse_args()
    ev = events.Event(args.event, args.test)
    if args.fetch or not os.path.exists(ev.path("state.json")):
        raw = bcp.fetch_raw(ev.bcp)
        common.write_json(ev.path("raw.json"), raw)
        common.write_json(ev.path("state.json"), bcp.normalize(raw))
    full = common.read_json(ev.path("state.json"))
    if not full["event"]["ended"]:
        sys.exit(f"{ev.slug} has not ended: nothing to replay")
    subprocess.run([sys.executable, "match_players.py", "--event", ev.slug] + (["--test"] if ev.test else []),
                   cwd=common.ROOT, check=True, stdout=subprocess.DEVNULL)
    _, games, aggs, people = predict.load_inputs(ev)
    today = date.fromisoformat(ev.cfg["dates"][0])
    for name in ("match_predictions.json", "title_history.json", "fit_state.pickle", "fit_state.pickle.live.json"):
        if os.path.exists(ev.path(name)):
            os.remove(ev.path(name))
    tmp = ev.path("replay-state.json")
    for r in range(1, full["event"]["rounds"] + 1):
        st = cut_state(full, rounds_done=r - 1, paired_round=r)
        common.write_json(tmp, st)
        t = time.time()
        out, _ = predict.build(ev, st, games, aggs, people, today, args.sims)
        build_site.build(ev, state_path=tmp)
        fav = max(out["players"].values(), key=lambda p: p["p_title"])
        print(f"round {r} paired: favourite {fav['name']} {fav['p_title']:.1%} ({time.time() - t:.0f} s)", flush=True)
    os.remove(tmp)
    predict.build(ev, full, games, aggs, people, today, args.sims)
    out_dir, data = build_site.build(ev)
    acc = data["accuracy"]
    n, hit = sum(a["n"] for a in acc), sum(a["hit"] for a in acc)
    brier = sum(a["brier"] * a["n"] for a in acc) / max(1, n)
    print(f"{out_dir}: {hit} of {n} winners right ({hit / max(1, n):.1%}), Brier {brier:.3f}")


if __name__ == "__main__":
    main()
