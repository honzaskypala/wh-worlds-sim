#!/usr/bin/env python3
"""Benchmark of the simulation: sim.py (processes) vs sim_fast.py (Numba), on Worlds 2026 (Warhammer Underworlds).

    python3 bench_sim.py [--runs 20000] [--workers 1,4] [--engine py,numba] [--scenario start,groups]

Scenarios from the final 2026 state: "start" = no pairings yet, "groups" = the six group-stage rounds played.
The model is fitted once per scenario (as predict.py does); only the simulation is timed. The two engines use
different random streams, so their numbers are compared by z-scores (difference / Monte Carlo standard error).
"""
import argparse
import math
import os
import time
from datetime import date

import predict
from whsim import events, sim

EVENT = events.Event("wu-worlds-2026")


class _Captured(Exception):
    pass


def capture(state):
    """Runs predict.build up to the simulation and returns the Sim and its inputs (nothing is written)."""
    got = {}

    def grab(self, results, pending, n=5000, seed=1, champ_ids=None, workers=None):
        got.update(s=self, results=results, pending=pending, champ_ids=champ_ids)
        raise _Captured

    orig, fast = sim.Sim.simulate, predict.sim_fast
    sim.Sim.simulate, predict.sim_fast = grab, None      # predict.build must reach sim.Sim.simulate (no Numba there)
    try:
        _, games, aggs, people = predict.load_inputs(EVENT)
        predict.build(EVENT, state, games, aggs, people, date(2026, 12, 3), 1)
    except _Captured:
        pass
    finally:
        sim.Sim.simulate, predict.sim_fast = orig, fast
    return got


def scenario_state(name):
    state, _, _, _ = predict.load_inputs(EVENT)
    if name == "start":
        state["pairings"] = []
    elif name == "groups":
        state["pairings"] = [x for x in state["pairings"] if x["round"] and x["round"] <= EVENT.group_rounds]
    return state


def zscores(a, b, n, key):
    """Largest |z| over players of a probability key between two outputs of n runs each."""
    zs = []
    for i in a:
        p, q = a[i][key], b[i][key]
        se = math.sqrt((p * (1 - p) + q * (1 - q)) / n)
        if se > 0:
            zs.append(abs(p - q) / se)
    return max(zs) if zs else 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=20000)
    ap.add_argument("--workers", default=f"1,{os.cpu_count()}")
    ap.add_argument("--engine", default="py,numba")
    ap.add_argument("--scenario", default="start,groups")
    args = ap.parse_args()
    workers = [int(w) for w in args.workers.split(",")]
    engines = args.engine.split(",")
    print(f"cpu_count {os.cpu_count()}, runs {args.runs}")
    if "numba" in engines:
        t0 = time.time()
        from whsim import sim_fast
        print(f"numba import {time.time() - t0:.1f} s")
    for name in args.scenario.split(","):
        t0 = time.time()
        job = capture(scenario_state(name))
        print(f"\n== {name}: {len(job['s'].ids)} players, setup + fit {time.time() - t0:.1f} s")
        if "numba" in engines:
            t0 = time.time()
            sim_fast.simulate(job["s"], job["results"], job["pending"], n=64, champ_ids=job["champ_ids"])
            print(f"numba first call (compile or cache load) {time.time() - t0:.1f} s")
        out = {}
        for eng in engines:
            for w in workers:
                t0 = time.time()
                if eng == "py":
                    o = job["s"].simulate(job["results"], job["pending"], n=args.runs, champ_ids=job["champ_ids"],
                                          workers=w)
                else:
                    o = sim_fast.simulate(job["s"], job["results"], job["pending"], n=args.runs,
                                          champ_ids=job["champ_ids"], threads=w)
                dt = time.time() - t0
                out[(eng, w)] = o
                print(f"{eng:6s} {w:2d} worker(s): {dt:7.2f} s  ({args.runs / dt:8.0f} runs/s)")
        if "py" in engines and "numba" in engines:
            a, b = out[("py", workers[-1])], out[("numba", workers[-1])]
            for key in ("p_bracket", "p_top10", "p_top4", "p_title"):
                print(f"max |z| {key:10s} {zscores(a, b, args.runs, key):.2f}")
            for key in ("exp_group_wins", "exp_place", "exp_wcp", "cut_wins"):
                d = max(abs(a[i][key] - b[i][key]) for i in a)
                print(f"max |diff| {key:15s} {d:.3f}")
            top = sorted(a, key=lambda i: -a[i]["p_title"])[:8]
            print("p_title top 8 (py / numba): " + ", ".join(f"{a[i]['p_title']:.3f}/{b[i]['p_title']:.3f}"
                                                            for i in top))


if __name__ == "__main__":
    main()
