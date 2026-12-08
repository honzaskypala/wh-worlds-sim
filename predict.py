#!/usr/bin/env python3
"""Fit the strength model and simulate the rest of the event → data/out/<event>/prediction.json.

    python3 predict.py [--event FMoT8NY2o9qR] [--state PATH] [--sims 50000] [--today YYYY-MM-DD]

Inputs: data/live/<event>/state.json (fetch_live.py), data/history/* (build_history.py), input/players.csv,
input/identity_overrides.csv. A match's prediction is frozen the first time its pairing (with these players) is seen
(data/out/<event>/match_predictions.json), so the hit rate compares with what was predicted before the result.
"""
import argparse
import os
import time
from collections import defaultdict
from datetime import date

from wuw import bcp, common, geo, identity, model, sim

try:
    from wuw import sim_fast                     # Numba (docs/model.md); without it sim.py runs on processes
except ImportError:
    sim_fast = None

GROUP_ROUNDS = 6                 # Thu–Fri; the rest of the event's rounds are the bracket (2026: 5 → 32 players)
PARAMS = {"calib": 0.8, "size_exp": 0.3}       # chosen with backtest.py (docs/model.md)
SIM_THREADS = max(1, (os.cpu_count() or 1) - 1)   # Numba threads: one core stays free (NAS: other containers)
FALLBACK_SIMS = 20000            # at most this many runs with sim.py (about 18 s on the NAS)
ZERO = dict.fromkeys(("p_bracket", "exp_group_wins", "p_title", "p_final", "p_top4", "p_top10", "exp_place",
                      "exp_group_place", "exp_wcp", "cut_wins"), 0.0)          # a dropped player


def tp_of(r):
    """BCP gameResult (2/1/0) → tournament points (3/1/0)."""
    return {2: 3, 1: 1, 0: 0}.get(r, 0)


def load_inputs(event_id, state_path):
    state = common.read_json(state_path or os.path.join(common.DATA, "live", event_id, "state.json"))
    h = os.path.join(common.DATA, "history")
    games = common.read_json(os.path.join(h, "games.json"), [])
    aggs = common.read_json(os.path.join(h, "aggregates.json"), [])
    people = common.read_json(os.path.join(h, "people.json"), {})
    return state, games, aggs, people


def build(event_id, state, games, aggs, people, today, sims):
    t0 = time.time()
    linker = identity.Linker(people)
    players = [p for p in state["players"]]
    pid = {p["id"]: p for p in players}
    km, warband, info = {}, {}, {}
    for p in players:
        keys, row, _ = linker.link(p)
        for k in keys:
            km[k] = "w:" + p["id"]
        wb = p.get("faction") or row.get("warband")
        warband[p["id"]] = common.warband_key(wb) if wb else None
        info[p["id"]] = {"name": row.get("real_name") or p["name"].replace(" .", "").strip(), "warband": wb,
                         "keys": sorted(keys)}
    # results of the event so far feed the model too (weight of today)
    live = []
    for x in state["pairings"]:
        if x["done"] and x["p1"] in pid and x["p2"] in pid and x["r1"] is not None:
            s = 1.0 if x["r1"] > x["r2"] else (0.0 if x["r1"] < x["r2"] else 0.5)
            live.append({"d": today.isoformat(), "a": "w:" + x["p1"], "b": "w:" + x["p2"],
                         "wa": warband[x["p1"]], "wb": warband[x["p2"]], "s": s})
    hist = [g for g in games if g["d"] < today.isoformat()]
    hagg = [a for a in aggs if a["d"] < today.isoformat()]
    events = common.read_json(os.path.join(common.DATA, "history", "events.json"), {})
    known = geo.known_countries([os.path.join(common.DATA, "live", e, "state.json") for e in (bcp.EVENT_2025, bcp.EVENT_2026)])
    pc = geo.person_countries(hist, hagg, events, people, known)
    # everybody's Shadeglass / ChampionsHub account joins their BCP account; the event's players join their merged id
    for k, target in identity.global_key_map(people, pc).items():
        km.setdefault(k, km.get(target, target))
    country = geo.model_countries(pc, km)
    for p in players:                                  # countries confirmed by the user win
        _, _, ov = linker.link(p)
        if ov.get("country"):
            country["w:" + p["id"]] = ov["country"]
    m = model.Model(PARAMS).fit(hist, hagg, key_map=km, today=today, live=live, country=country)
    # manual corrections agreed with the user (input/rating_adjustments.csv: bcp_name, points, reason)
    adjust = {}
    for row in identity.load_csv(os.path.join(common.INPUT, "rating_adjustments.csv")):
        for p in players:
            if common.name_key(p["name"]) == common.name_key(row["bcp_name"]):
                adjust[p["id"]] = float(row["points"]) / model.ELO
                m.theta["w:" + p["id"]] = m.theta.get("w:" + p["id"], 0.0) + adjust[p["id"]]
    t_fit = time.time() - t0

    def pwin(a, b):
        return m.p_win("w:" + a, warband[a], "w:" + b, warband[b])

    # real results and published pairings
    results, pending, champ = defaultdict(list), defaultdict(list), set()
    for x in state["pairings"]:
        r = x["round"]
        if not r or x["p1"] not in pid:
            continue
        if x["p2"] not in pid:                              # bye
            results[r].append((x["p1"], None, 3, 0))
            continue
        if x["done"] and x["r1"] is not None:
            results[r].append((x["p1"], x["p2"], tp_of(x["r1"]), tp_of(x["r2"])))
        else:
            pending[r].append((x["p1"], x["p2"]))
        if r > GROUP_ROUNDS and x.get("pod") == 1:
            champ |= {x["p1"], x["p2"]}
    bracket_rounds = max(1, (state["event"]["rounds"] or 11) - GROUP_ROUNDS)
    bracket_size = 2 ** bracket_rounds
    groups = {p["group"] for p in players if p.get("group")}
    cut = bracket_size // max(1, len(groups))
    s = sim.Sim(players, pwin, GROUP_ROUNDS, bracket_rounds, cut)
    champ_ids = champ if len(champ) == bracket_size else None
    if sim_fast:
        engine = "numba"
        res = sim_fast.simulate(s, dict(results), dict(pending), n=sims, champ_ids=champ_ids, threads=SIM_THREADS)
    else:
        engine = "python"
        sims = min(sims, FALLBACK_SIMS)
        print(f"numba not available: sim.py with {sims} runs")
        res = s.simulate(dict(results), dict(pending), n=sims, champ_ids=champ_ids)
    t_sim = time.time() - t0 - t_fit

    # frozen match predictions
    out_dir = os.path.join(common.DATA, "out", event_id)
    mp_path = os.path.join(out_dir, "match_predictions.json")
    frozen = common.read_json(mp_path, {})
    for x in state["pairings"]:
        # BCP can change the players of a pairing and keep its id – then it is a new match and is predicted again
        pair = [x["p1"], x["p2"]]
        if x["p1"] in pid and x["p2"] in pid and frozen.get(x["id"], {}).get("pair", pair if x["id"] in frozen else None) != pair:
            frozen[x["id"]] = {"pair": pair, "p": round(pwin(x["p1"], x["p2"]), 4), "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                               "late": bool(x["done"])}      # late = first seen with its result already in
    common.write_json(mp_path, frozen)

    out = {"event": state["event"], "generated": time.strftime("%Y-%m-%dT%H:%M:%S"), "cut_per_group": cut,
           "sims": sims, "engine": engine, "timing": {"fit_s": round(t_fit, 1), "sim_s": round(t_sim, 1)}, "players": {}, "warbands": {}}
    for p in players:
        i = p["id"]
        st = m.strength("w:" + i, warband[i])
        out["players"][i] = dict(info[i], group=p["group"], tier=p["tier"], region=p["region"],
                                 country=country.get("w:" + i), scene=model.rating(m.kappa.get(country.get("w:" + i), 0.0)) - 1500,
                                 rating=model.rating(st), skill=model.rating(m.theta.get("w:" + i, 0.0)),
                                 skill_sd=round(model.ELO * m.theta_sd("w:" + i)), n_results=round(m.n.get("w:" + i, 0), 1),
                                 dropped=bool(p.get("dropped")),
                                 exp_wr_field=round(sum(pwin(i, j) for j in pid if j != i) / max(1, len(pid) - 1), 4),
                                 **{k: round(v, 4) for k, v in res.get(i, ZERO).items()})
    for wb, v in m.omega.items():
        out["warbands"][wb] = model.rating(v) - 1500
    out["scenes"] = {c: model.rating(v) - 1500 for c, v in m.kappa.items()}
    common.write_json(os.path.join(out_dir, "prediction.json"), out)
    return out, m


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--event", default=bcp.EVENT_2026)
    ap.add_argument("--state", help="a state.json other than the live one (simulated states)")
    ap.add_argument("--sims", type=int, default=50000)
    ap.add_argument("--today", help="date of the prediction (default: today)")
    args = ap.parse_args()
    today = date.fromisoformat(args.today) if args.today else date.today()
    state, games, aggs, people = load_inputs(args.event, args.state)
    out, _ = build(args.event, state, games, aggs, people, today, args.sims)
    rows = sorted(out["players"].values(), key=lambda r: -r["p_title"])
    print(f"fit {out['timing']['fit_s']} s, simulation {out['timing']['sim_s']} s ({out['sims']} runs, {out['engine']})")
    for r in rows[:15]:
        print(f"  G{r['group']} {r['name']:26.26} {str(r['warband']):26.26} rating {r['rating']} "
              f"bracket {r['p_bracket']:.0%} title {r['p_title']:.1%} top4 {r['p_top4']:.0%}")


if __name__ == "__main__":
    main()
