#!/usr/bin/env python3
"""Backtest of the strength model on a finished event (default Worlds 2025, Atlanta): fit on the history before the
event, predict all its rounds; --rolling: monthly rolling test on the event's game history instead.

    python3 backtest.py [--event wu-worlds-2025] [--grid] [--rolling]
"""
import argparse
import itertools
import math
import os
import time
from datetime import date

from whsim import common, events, geo, identity, model


def load(ev):
    games = [g for g in common.read_json(ev.history_file("games.json")) if g["ev"] != ev.bcp]
    aggs = [a for a in common.read_json(ev.history_file("aggregates.json")) if a["ev"] != ev.bcp]
    state = common.read_json(ev.path("state.json"))
    return games, aggs, state


def evaluate(m, state, key_of):
    pl = {p["id"]: p for p in state["players"]}
    n = hits = 0
    brier = ll = 0.0
    for x in state["pairings"]:
        a, b = pl.get(x["p1"]), pl.get(x["p2"])
        if not a or not b or x["r1"] is None:
            continue
        wa, wb = common.warband_key(a["faction"]), common.warband_key(b["faction"])
        p = m.p_win(key_of(a), wa, key_of(b), wb)
        y = 1.0 if x["r1"] > x["r2"] else (0.0 if x["r1"] < x["r2"] else 0.5)
        brier += (p - y) ** 2
        ll -= y * math.log(max(p, 1e-9)) + (1 - y) * math.log(max(1 - p, 1e-9))
        n += 1
        if y != 0.5:
            hits += (p > 0.5) == (y == 1.0)
    decisive = sum(1 for x in state["pairings"] if x["r1"] is not None and x["r1"] != x["r2"] and pl.get(x["p1"]) and pl.get(x["p2"]))
    return {"n": n, "acc": hits / decisive, "brier": brier / n, "logloss": ll / n}


def rolling(games, aggs, grid):
    """Fit on everything before each month, predict that month's rounds (players with at least 3 earlier results)."""
    months = ["2026-%02d" % m for m in range(5, 12)]
    params = [{}]
    if grid:
        params = [dict(hl_meta=a, hl_skill=b, s_theta=c, s_omega=d, s_mu=e)
                  for a, b, c, d, e in itertools.product((90, 180), (365, 730), (0.5, 0.8), (0.25, 0.4), (0.25,))]
    for prm in params:
        n = hits = dec = 0
        brier = ll = 0.0
        t = time.time()
        for m in months:
            cut = m + "-01"
            hist = [g for g in games if g["d"] < cut]
            hagg = [a for a in aggs if a["d"] < cut]
            mdl = model.Model(prm).fit(hist, hagg, today=date(int(m[:4]), int(m[5:]), 1))
            seen = {}
            for g in hist:
                seen[g["a"]] = seen.get(g["a"], 0) + 1
                seen[g["b"]] = seen.get(g["b"], 0) + 1
            for g in games:
                if not g["d"].startswith(m) or seen.get(g["a"], 0) < 3 or seen.get(g["b"], 0) < 3:
                    continue
                p = mdl.p_win(g["a"], g["wa"], g["b"], g["wb"])
                y = g["s"]
                brier += (p - y) ** 2
                ll -= y * math.log(max(p, 1e-9)) + (1 - y) * math.log(max(1 - p, 1e-9))
                n += 1
                if y != 0.5:
                    dec += 1
                    hits += (p > 0.5) == (y == 1.0)
        print(f"{prm} acc {hits / dec:.3f} brier {brier / n:.4f} logloss {ll / n:.4f} ({n} rounds, {time.time() - t:.0f} s)", flush=True)
    print("coin flip: brier 0.2500 logloss 0.6931")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--event", default="wu-worlds-2025", choices=sorted(events.EVENTS))
    ap.add_argument("--grid", action="store_true")
    ap.add_argument("--rolling", action="store_true", help="monthly rolling test on 2026-05 … 2026-11 instead of the event")
    args = ap.parse_args()
    ev = events.Event(args.event)
    games, aggs, state = load(ev)
    if args.rolling:
        return rolling(games, aggs, args.grid)
    cut = ev.cfg["dates"][0]
    hist = [g for g in games if g["d"] < cut]
    hagg = [a for a in aggs if a["d"] < cut]
    people = common.read_json(ev.history_file("people.json"))
    km = identity.Linker(people, ev.input).key_map(state["players"], "w:")
    hevents = common.read_json(ev.history_file("events.json"))
    country = geo.model_countries(geo.person_countries(hist, hagg, hevents, people), km)
    key_of = lambda p: "w:" + p["id"]
    today = date.fromisoformat(cut)
    grid = [{}, ev.game["params"]]                  # the model's defaults and the game's settings
    if args.grid:
        grid = [dict(hl_meta=a, hl_skill=b, s_theta=c, s_omega=d)
                for a, b, c, d in itertools.product((90, 150, 300), (180, 365, 730), (0.4, 0.6, 0.8), (0.2, 0.35))]
    for prm in grid:
        t = time.time()
        m = model.Model(prm).fit(hist, hagg, key_map=km, today=today, country=country)
        r = evaluate(m, state, key_of)
        print(f"{prm} acc {r['acc']:.3f} brier {r['brier']:.4f} logloss {r['logloss']:.4f} ({r['n']} rounds, {time.time() - t:.1f} s)", flush=True)
    # baselines
    flat = model.Model(dict(s_theta=1e-6, s_delta=1e-6)).fit(hist, hagg, key_map=km, today=today, country=country)
    r = evaluate(flat, state, key_of)
    print(f"warbands only:  acc {r['acc']:.3f} brier {r['brier']:.4f} logloss {r['logloss']:.4f}")
    nowb = model.Model(dict(s_omega=1e-6, s_mu=1e-6, s_delta=1e-6)).fit(hist, hagg, key_map=km, today=today, country=country)
    r = evaluate(nowb, state, key_of)
    print(f"players only:   acc {r['acc']:.3f} brier {r['brier']:.4f} logloss {r['logloss']:.4f}")
    print("coin flip:      brier 0.2500 logloss 0.6931")


if __name__ == "__main__":
    main()
