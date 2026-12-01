#!/usr/bin/env python3
"""Replay Worlds 2025 (Atlanta) as if it were running: cut its final state into the states the live event goes
through, run the prediction on each and compare with what really happened → data/sim/2025/summary.json.

    python3 simulate_states.py [--sims 3000]

Stages: before the start (roster only), round 1 paired, round 3 half played, group stage over with bracket round 1
paired, bracket round 3 half played, the end.
"""
import argparse
import copy
import math
import os
import time
from datetime import date

import predict
from wuw import bcp, common

TODAY = date(2025, 11, 6)        # the history is cut here: the event's own games come only from its state


def cut_state(full, rounds_done, partial_round=None, partial_share=0.0, paired_round=None):
    """The state when `rounds_done` rounds are over, `partial_round` has `partial_share` of its results in and
    `paired_round` is paired without results."""
    s = copy.deepcopy(full)
    keep = []
    for x in s["pairings"]:
        r = x["round"]
        if r <= rounds_done:
            keep.append(x)
        elif r == partial_round:
            rows = [y for y in s["pairings"] if y["round"] == r]
            if rows.index(x) >= int(len(rows) * partial_share):
                x.update(r1=None, r2=None, g1=None, g2=None, gp1=None, gp2=None, done=False)
            keep.append(x)
        elif r == paired_round:
            x.update(r1=None, r2=None, g1=None, g2=None, gp1=None, gp2=None, done=False)
            keep.append(x)
    s["pairings"] = keep
    cur = max([rounds_done] + [r for r in (partial_round, paired_round) if r])
    s["event"].update(current_round=cur, started=cur > 0, ended=False)
    for p in s["players"]:
        p.update(placing=None)
    return s


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sims", type=int, default=3000)
    args = ap.parse_args()
    full = common.read_json(os.path.join(common.DATA, "live", bcp.EVENT_2025, "state.json"))
    _, games, aggs, people = predict.load_inputs(bcp.EVENT_2025, os.path.join(common.DATA, "live", bcp.EVENT_2025, "state.json"))
    pl = {p["id"]: p for p in full["players"]}
    bracket16 = {x[k] for x in full["pairings"] if x["round"] >= 7 and x.get("pod") == 1 for k in ("p1", "p2")}
    final_place = {p["id"]: p["placing"] for p in full["players"]}
    champion = min(final_place, key=lambda i: final_place[i] or 999)
    stages = [
        ("before the start", dict(rounds_done=0)),
        ("round 1 paired", dict(rounds_done=0, paired_round=1)),
        ("round 3 half played", dict(rounds_done=2, partial_round=3, partial_share=0.5)),
        ("group stage over, bracket round 1 paired", dict(rounds_done=6, paired_round=7)),
        ("bracket round 3 half played", dict(rounds_done=8, partial_round=9, partial_share=0.5)),
        ("the end", dict(rounds_done=10)),
    ]
    summary = []
    for label, kw in stages:
        st = cut_state(full, **kw)
        path = os.path.join(common.DATA, "sim", "2025", label.replace(" ", "-").replace(",", ""), "state.json")
        common.write_json(path, st)
        t = time.time()
        out, _ = predict.build("sim2025", st, games, aggs, people, TODAY, args.sims)
        secs = time.time() - t
        P = out["players"]
        brier16 = sum((P[i]["p_bracket"] - (1.0 if i in bracket16 else 0.0)) ** 2 for i in P) / len(P)
        ll_title = -math.log(max(P[champion]["p_title"], 1e-4))
        top10_pred = sorted(P, key=lambda i: P[i]["exp_place"])[:10]
        overlap = len(set(top10_pred) & {i for i in P if (final_place[i] or 99) <= 10})
        fav = max(P, key=lambda i: P[i]["p_title"])
        row = {"stage": label, "seconds": round(secs, 1), "brier_bracket": round(brier16, 4),
               "p_bracket_real16_mean": round(sum(P[i]["p_bracket"] for i in bracket16) / len(bracket16), 3),
               "champion": pl[champion]["name"], "champion_p_title": round(P[champion]["p_title"], 4),
               "favourite": P[fav]["name"], "favourite_p_title": round(P[fav]["p_title"], 4),
               "top10_overlap": overlap}
        summary.append(row)
        print(row, flush=True)
    common.write_json(os.path.join(common.DATA, "sim", "2025", "summary.json"), summary)


if __name__ == "__main__":
    main()
