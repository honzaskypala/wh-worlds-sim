#!/usr/bin/env python3
"""Fit the strength model and simulate the rest of the event → data/events/<slug>/prediction.json.

    python3 predict.py [--event wu-worlds-2026] [--test] [--state PATH] [--sims 50000] [--today YYYY-MM-DD]

Inputs: data/events/<slug>/state.json (fetch_live.py), data/games/<game>/history/* (build_history.py), the event's
input/<slug>/players.csv and identity_overrides.csv. A match's prediction is frozen the first time its pairing (with
these players) is seen (match_predictions.json), so the hit rate compares with what was predicted before the result.
The model fit of several events may run at the same time; the simulation runs one at a time (common.exclusive("sim")).
"""
import argparse
import os
import time
from collections import defaultdict
from datetime import date

from whsim import common, events, geo, identity, model, sim

try:
    from whsim import sim_fast                     # Numba (docs/model.md); without it sim.py runs on processes
except ImportError:
    sim_fast = None

SIM_THREADS = max(1, (os.cpu_count() or 1) - 1)   # Numba threads: one core stays free (NAS: other containers)
WARM_SWEEPS = 10                 # sweeps of a fit that starts from the last one (60 from scratch)
FALLBACK_SIMS = 20000            # at most this many runs with sim.py (about 18 s on the NAS)
ZERO = dict.fromkeys(("p_bracket", "exp_group_wins", "p_title", "p_final", "p_top4", "p_top10", "exp_place",
                      "exp_group_place", "exp_wcp", "cut_wins"), 0.0)          # a dropped player


def tp_of(r):
    """BCP gameResult (2/1/0) → tournament points (3/1/0)."""
    return {2: 3, 1: 1, 0: 0}.get(r, 0)


def load_inputs(ev, state_path=None):
    state = common.read_json(state_path or ev.path("state.json"))
    games = common.read_json(ev.history_file("games.json"), [])
    aggs = common.read_json(ev.history_file("aggregates.json"), [])
    people = common.read_json(ev.history_file("people.json"), {})
    return state, games, aggs, people


def build(ev, state, games, aggs, people, today, sims, out_dir=None):
    """ev: events.Event; out_dir: where prediction.json and match_predictions.json go (default: the event's folder)."""
    t0 = time.time()
    G = ev.group_rounds
    linker = identity.Linker(people, ev.input)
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
    # the history before the day, without the event itself (its results are the live ones)
    hist = [g for g in games if g["d"] < today.isoformat() and g["ev"] != ev.bcp]
    hagg = [a for a in aggs if a["d"] < today.isoformat() and a["ev"] != ev.bcp]
    hevents = common.read_json(ev.history_file("events.json"), {})
    known = geo.known_countries([events.Event(s).path("state.json") for s, c in events.EVENTS.items()
                                 if c["game"] == ev.game_code])
    pc = geo.person_countries(hist, hagg, hevents, people, known)
    # everybody's Shadeglass / ChampionsHub account joins their BCP account; the event's players join their merged id
    for k, target in identity.global_key_map(people, pc).items():
        km.setdefault(k, km.get(target, target))
    country = geo.model_countries(pc, km)
    for p in players:                                  # countries confirmed by the user win
        _, _, ov = linker.link(p)
        if ov.get("country"):
            country["w:" + p["id"]] = ov["country"]
    # warm start: during an event only a few results come in between two fits, so the last fit (same params, history and
    # earlier live games) is a good start and WARM_SWEEPS sweeps reach the same result as a cold fit (Kill Team: max
    # |Δp| 0.0005 after 10 sweeps, as between 60 and 120 cold ones; 6 s instead of 34 s on the Mac)
    fit_path = os.path.join(out_dir or ev.dir, "fit_state.pickle")
    sig = {"params": ev.game["params"], "hist": len(hist), "aggs": len(hagg)}
    seen = {(g["a"], g["b"]) for g in live}
    prev = common.read_json(fit_path + ".live.json", [])
    m = model.Model(ev.game["params"])
    warm = all(tuple(x) in seen for x in prev) and m.warm_start(fit_path, sig)
    if warm:
        m.p["sweeps"] = WARM_SWEEPS
    m.fit(hist, hagg, key_map=km, today=today, live=live, country=country)
    m.save_state(fit_path, sig)
    common.write_json(fit_path + ".live.json", sorted(seen))
    # manual corrections agreed with the user (input/<slug>/rating_adjustments.csv: bcp_name, points, reason)
    adjust = {}
    for row in identity.load_csv(ev.input_file("rating_adjustments.csv")):
        for p in players:
            if common.name_key(p["name"]) == common.name_key(row["bcp_name"]):
                adjust[p["id"]] = float(row["points"]) / model.ELO
                m.theta["w:" + p["id"]] = m.theta.get("w:" + p["id"], 0.0) + adjust[p["id"]]
    t_fit = time.time() - t0

    def pwin(a, b):
        return m.p_win("w:" + a, warband[a], "w:" + b, warband[b])

    # real results and published pairings
    results, pending, champ, pod1 = defaultdict(list), defaultdict(list), set(), defaultdict(set)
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
        if r > G and x.get("pod") == 1:
            champ |= {x["p1"], x["p2"]}
            pod1[r] |= {x["p1"], x["p2"]}
    bracket_rounds = max(1, (state["event"]["rounds"] or 11) - G)
    bracket_size = state["event"].get("bracket_size") or 2 ** bracket_rounds
    groups = {p["group"] for p in players if p.get("group")}
    cut = state["event"].get("qualifiers") or bracket_size // max(1, len(groups))      # BCP's setting wins
    gshadow, bshadow = ev.cfg.get("group_shadow", 0), ev.cfg.get("bracket_shadow", 0)
    s = sim.Sim(players, pwin, G, bracket_rounds, cut, ev.game["draw_base"], ev.cfg["third_place"], ev.cfg["wcp"],
                gshadow, bshadow)
    champ_ids = champ if len(champ) == bracket_size else None
    # the bracket Shadow Round is not on BCP: its winners are pod 1 of the next round (the semi-finals)
    shadow = pod1.get(G + bshadow + 1, set()) if bshadow else set()
    shadow_ids = shadow if len(shadow) == bracket_size >> (bshadow + 1) else None
    t_wait = time.time()
    with common.exclusive("sim"):                     # one simulation at a time: it takes all cores but one
        t_wait = time.time() - t_wait
        t1 = time.time()
        if sim_fast:
            engine = "numba"
            res = sim_fast.simulate(s, dict(results), dict(pending), n=sims, champ_ids=champ_ids, threads=SIM_THREADS,
                                    shadow_ids=shadow_ids)
        else:
            engine = "python"
            sims = min(sims, FALLBACK_SIMS)
            print(f"numba not available: sim.py with {sims} runs")
            res = s.simulate(dict(results), dict(pending), n=sims, champ_ids=champ_ids, shadow_ids=shadow_ids)
        t_sim = time.time() - t1

    # frozen match predictions
    out_dir = out_dir or ev.dir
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
           "sims": sims, "engine": engine, "timing": {"fit_s": round(t_fit, 1), "warm": warm, "wait_s": round(t_wait, 1), "sim_s": round(t_sim, 1)},
           "players": {}, "warbands": {}}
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
    ap.add_argument("--event", default="wu-worlds-2026", choices=sorted(events.EVENTS))
    ap.add_argument("--test", action="store_true", help="the event's test data (data/events/<slug>-test/)")
    ap.add_argument("--state", help="a state.json other than the live one (simulated states)")
    ap.add_argument("--sims", type=int, default=50000)
    ap.add_argument("--today", help="date of the prediction (default: today)")
    args = ap.parse_args()
    today = date.fromisoformat(args.today) if args.today else date.today()
    ev = events.Event(args.event, args.test)
    state, games, aggs, people = load_inputs(ev, args.state)
    out, _ = build(ev, state, games, aggs, people, today, args.sims)
    rows = sorted(out["players"].values(), key=lambda r: -r["p_title"])
    print(f"fit {out['timing']['fit_s']} s, simulation {out['timing']['sim_s']} s ({out['sims']} runs, {out['engine']})")
    for r in rows[:15]:
        print(f"  G{r['group']} {r['name']:26.26} {str(r['warband']):26.26} rating {r['rating']} "
              f"bracket {r['p_bracket']:.0%} title {r['p_title']:.1%} top4 {r['p_top4']:.0%}")


if __name__ == "__main__":
    main()
