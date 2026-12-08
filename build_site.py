#!/usr/bin/env python3
"""Build the web page's data → data/events/<slug>/site/data.json, plus the static files of web/ beside it.

    python3 build_site.py [--event wu-worlds-2026] [--test] [--state PATH] [--out DIR]

Reads the event's state.json, prediction.json, match_predictions.json and identity.json (data/events/<slug>/) and its
game's history (data/games/<game>/history/). Keeps the title-odds history in title_history.json (one snapshot per round
with results). The page (web/app.js) renders everything from data.json; the game and event fill its texts.
"""
import argparse
import hashlib
import os
import shutil
import time
from collections import Counter, defaultdict

from whsim import common, events as wevents
from whsim.eventname import short_name

WEB = os.path.join(common.ROOT, "web")
OW_FLOOR = 0.33   # BCP counts an opponent's win % at least this high
def r1(x, d=3):
    return round(x, d) if isinstance(x, float) else x


def standings(state, G):
    """Per player: W/D/L, TP, opponents, results by round (group stage and whole event)."""
    pid = {p["id"] for p in state["players"]}
    st = {i: {"W": 0, "D": 0, "L": 0, "tp": 0, "gW": 0, "gD": 0, "gL": 0, "gtp": 0, "opp": [], "bye": 0, "glory": 0, "gglory": 0} for i in pid}
    for x in state["pairings"]:
        if not x["done"] or x["r1"] is None or x["p1"] not in pid:
            continue
        g = x["round"] <= G
        for side, gp in ((x["p1"], x.get("gp1")), (x["p2"], x.get("gp2"))):     # glory points, the second tiebreaker
            if side in pid and gp:
                st[side]["glory"] += gp
                if g:
                    st[side]["gglory"] += gp
        if x["p2"] not in pid:                                 # bye = win
            for k in ("W", "gW") if g else ("W",):
                st[x["p1"]][k] += 1
            st[x["p1"]]["tp"] += 3
            st[x["p1"]]["bye"] += 1
            if g:
                st[x["p1"]]["gtp"] += 3
            continue
        for a, b, ra, rb in ((x["p1"], x["p2"], x["r1"], x["r2"]), (x["p2"], x["p1"], x["r2"], x["r1"])):
            res = "W" if ra > rb else ("L" if ra < rb else "D")
            tp = {"W": 3, "D": 1, "L": 0}[res]
            st[a][res] += 1
            st[a]["tp"] += tp
            st[a]["opp"].append(b)
            if g:
                st[a]["g" + res] += 1
                st[a]["gtp"] += tp
    for i, s in st.items():
        vals = []
        for o in s["opp"]:
            so = st[o]
            n = so["W"] + so["D"] + so["L"] - so["bye"]
            vals.append(max(OW_FLOOR, (so["W"] - so["bye"] + so["D"] / 2) / n if n > 0 else 0))   # BCP: min. 33 %
        s["ow"] = sum(vals) / len(vals) if vals else None
    return st


def clinch(p, everybody, cut, champ, G, last=None):
    """"in" / "out" when the place in the Championship Bracket is certain, else None. Before the bracket only tournament
    points are used and a tie is left open (to the other tiebreakers). `last`: the unfinished matches of the last group
    round once it is paired – then it is exact on points; before that each opponent is judged alone, so it errs towards
    "not yet certain"."""
    if champ:
        return "in" if p["id"] in champ else "out"
    if p["dropped"]:
        return "out"
    others = [q for q in everybody if q["group"] == p["group"] and q["id"] != p["id"] and not q["dropped"]]
    if last is None:
        best = lambda q: q["gtp"] + 3 * max(0, G - q["gW"] - q["gD"] - q["gL"])
        if sum(best(q) >= p["gtp"] for q in others) < cut:
            return "in"
        if sum(q["gtp"] > best(p) for q in others) >= cut:
            return "out"
        return None
    gtp = {q["id"]: q["gtp"] for q in others}

    def rivals(mine, to_opponent, strict, pick):
        """Others ending at (strict: above) `mine`; the matches are separate, so each takes its own extreme result."""
        above = lambda i, add: i in gtp and (gtp[i] + add > mine if strict else gtp[i] + add >= mine)
        n, playing = 0, set()
        for a, b in last:
            playing |= {a, b}
            if p["id"] in (a, b):
                n += above(b if a == p["id"] else a, to_opponent)
            else:
                n += pick(above(a, x) + above(b, y) for x, y in ((3, 0), (1, 1), (0, 3)))
        return n + sum(above(i, 0) for i in gtp if i not in playing)

    win = 3 if any(p["id"] in m for m in last) else 0
    if rivals(p["gtp"], win, False, max) < cut:               # even after losing
        return "in"
    if rivals(p["gtp"] + win, 0, True, min) >= cut:           # even after winning
        return "out"
    return None


def current_round(state):
    rounds = sorted({x["round"] for x in state["pairings"] if x["round"]})
    if not rounds:
        return 0
    open_r = [r for r in rounds if any(not x["done"] for x in state["pairings"] if x["round"] == r)]
    return max(open_r) if open_r else max(rounds)


def table_card(x, players, frozen, best_of):
    """A table card; best of one: the score is the points (no count of games won), no separate glory."""
    fz = frozen.get(x["id"]) or {}
    p = fz.get("p")
    done = bool(x["done"] and x["r1"] is not None)
    winner = None
    if done and x["p2"] in players:
        winner = "a" if x["r1"] > x["r2"] else ("b" if x["r1"] < x["r2"] else "d")
    hit = None
    if done and p is not None and winner in ("a", "b") and not fz.get("late"):
        hit = (winner == "a") == (p >= 0.5)
    points = f"{x['gp1']}:{x['gp2']}" if done and x.get("gp1") is not None and x.get("gp2") is not None else None
    games = f"{x['g1']}:{x['g2']}" if done and x.get("g1") is not None else None
    return {"id": x["id"], "round": x["round"], "table": x["table"], "a": x["p1"],
            "b": x["p2"] if x["p2"] in players else None, "p": p, "done": done, "w": winner,
            "score": points if best_of == 1 else games, "glory": None if best_of == 1 else points,
            "hit": hit, "pod": x.get("pod")}


def bracket_columns(state, champ, rounds, G, shadow_after=0):
    """Championship Bracket by rounds; each column ordered so that the two matches feeding a match of the next column
    sit next to each other (BCP pairs the winners randomly, so the tree is built backwards from the pairings).
    shadow_after: the bracket Shadow Round after that bracket round (not on BCP). Returns (columns, shadow): shadow = its
    winners in the order of the next column's players (empty until that round is paired); the column before it is
    ordered so that the match of the k-th winner comes 2k-th, followed by a match of an unknown opponent."""
    by_round = defaultdict(list)
    for x in state["pairings"]:
        # pod 1 only where BCP marks it: the bracket Shadow Round losers play on in pod 2 still unbeaten on BCP
        if x["round"] > G and x["p1"] in champ and x["p2"] in champ and x.get("pod") in (None, 1):
            by_round[x["round"]].append(x)
    cols = [sorted(by_round.get(G + k, []), key=lambda x: x["table"] or 0) for k in range(1, rounds + 1)]

    def winner(x):
        if not x["done"] or x["r1"] is None:
            return None
        return x["p1"] if x["r1"] > x["r2"] else x["p2"]

    # winners' path only: column k holds the matches of players still unbeaten at its start
    unbeaten = set(champ)
    title_cols = []
    for k, col in enumerate(cols):
        title_cols.append([x for x in col if x["p1"] in unbeaten and x["p2"] in unbeaten])
        for x in col:
            w = winner(x)
            if w and x["p1"] in unbeaten and x["p2"] in unbeaten:
                unbeaten.discard(x["p2"] if w == x["p1"] else x["p1"])
    # order backwards: the last paired column keeps its table order, earlier ones follow their children
    shadow = []
    for k in range(len(title_cols) - 1, 0, -1):
        nxt, prev = title_cols[k], title_cols[k - 1]
        if not nxt:
            continue
        order, used = [], set()
        for m in nxt:
            for pl in (m["p1"], m["p2"]):
                src = next((x for x in prev if pl in (x["p1"], x["p2"]) and x["id"] not in used), None)
                if src:
                    order.append(src)
                    used.add(src["id"])
        if shadow_after and k == shadow_after:
            shadow = [pl for m in nxt for pl in (m["p1"], m["p2"])]
            rest = [x for x in prev if x["id"] not in used]
            order = [x for pair in zip(order, rest + [None] * len(order)) for x in pair if x]
        title_cols[k - 1] = order + [x for x in prev if x["id"] not in {y["id"] for y in order}]
    return [[x["id"] for x in c] for c in title_cols], shadow


def history_profile(identity, games, aggs, events, worlds_key):
    """Per Worlds player: 2nd-edition events and win %, with the Worlds warband, and head-to-head with other Worlds players."""
    key_owner = {}
    for pid, r in identity.items():
        for k in r["keys"]:
            key_owner[k] = pid
    prof = {pid: {"ev": set(), "W": 0.0, "n": 0, "evw": set(), "Ww": 0.0, "nw": 0} for pid in identity}
    h2h = defaultdict(lambda: defaultdict(lambda: [0, 0, 0, ""]))
    for g in games:
        for side, other, s in (("a", "b", g["s"]), ("b", "a", 1 - g["s"])):
            pid = key_owner.get(g[side])
            if not pid:
                continue
            pr = prof[pid]
            ev = g["src"] + ":" + g["ev"]
            pr["ev"].add(ev)
            pr["W"] += s
            pr["n"] += 1
            if g["w" + side] and g["w" + side] == worlds_key.get(pid):
                pr["evw"].add(ev)
                pr["Ww"] += s
                pr["nw"] += 1
            opp = key_owner.get(g[other])
            if opp and opp != pid:
                h = h2h[pid][opp]
                h[0 if s == 1 else (1 if s == 0.5 else 2)] += 1
                if g["d"] >= h[3]:
                    h[3] = g["d"] + "|" + short_name((events.get(ev) or {}).get("name", ""))
    for a in aggs:
        pid = key_owner.get(a["p"])
        if not pid:
            continue
        pr = prof[pid]
        ev = a["src"] + ":" + a["ev"]
        n = a["W"] + a["D"] + a["L"]
        pr["ev"].add(ev)
        pr["W"] += a["W"] + a["D"] / 2
        pr["n"] += n
        if a["w"] and a["w"] == worlds_key.get(pid):
            pr["evw"].add(ev)
            pr["Ww"] += a["W"] + a["D"] / 2
            pr["nw"] += n
    out = {}
    for pid, pr in prof.items():
        out[pid] = {"events": len(pr["ev"]), "wr": r1(pr["W"] / pr["n"]) if pr["n"] else None, "games": pr["n"],
                    "eventsW": len(pr["evw"]), "wrW": r1(pr["Ww"] / pr["nw"]) if pr["nw"] else None,
                    "h2h": sorted(([o, h[0], h[1], h[2], h[3].split("|", 1)[0], h[3].split("|", 1)[1] if "|" in h[3] else ""]
                                   for o, h in h2h[pid].items()), key=lambda t: -(t[1] + t[2] + t[3]))}
    return out


def aggregate(groups, cards, players, pred, key):
    """Warband or country rows: players, W/D/L at Worlds, win %, expectation (frozen pre-match chances of its played
    matches; before any match the average chance against the field), bracket players expected, best player."""
    rows = defaultdict(lambda: {"n": 0, "W": 0, "D": 0, "L": 0, "exp": 0.0, "m": 0, "adv": 0.0, "field": 0.0, "wcp": [],
                                "best": None})
    for pid, p in players.items():
        k = key(p)
        if not k:
            continue
        r = rows[k]
        r["n"] += 1
        pp = pred["players"].get(pid) or {}
        r["adv"] += pp.get("p_bracket", 0)
        r["field"] += pp.get("exp_wr_field", 0.5)
        r["wcp"].append(pp.get("exp_wcp", 0))
        # best = by results at Worlds: tournament points, then opponents' win %, then glory-free tie → rating
        if r["best"] is None or (p["tp"], p["ow"] or 0, p["rating"] or 0) > (players[r["best"]]["tp"], players[r["best"]]["ow"] or 0, players[r["best"]]["rating"] or 0):
            r["best"] = pid
    for c in cards:
        if not c["done"] or not c["b"] or c["p"] is None:
            continue
        for side, other, pr in (("a", "b", c["p"]), ("b", "a", 1 - c["p"])):
            k = key(players[c[side]])
            if not k:
                continue
            r = rows[k]
            res = "D" if c["w"] == "d" else ("W" if c["w"] == side else "L")
            r[res] += 1
            r["exp"] += pr
            r["m"] += 1
    out = []
    for k, r in rows.items():
        played = r["W"] + r["D"] + r["L"]
        wr = (r["W"] + r["D"] / 2) / played if played else None
        exp = r["exp"] / r["m"] if r["m"] else r["field"] / r["n"]
        out.append({"key": k, "n": r["n"], "W": r["W"], "D": r["D"], "L": r["L"], "wr": r1(wr), "exp": r1(exp),
                    "adv": r1(r["adv"], 2), "best": r["best"], "wcp": round(sum(sorted(r["wcp"], reverse=True)[:5]), 1)})
    return out


# GA4 measurement ID of whstats.com (the same as in Tourney-stats' dashboards.json); a public ID, not a secret
GA_ID = "G-Y4WE5VWB8J"
GA_TAG = ('<script async src="https://www.googletagmanager.com/gtag/js?id=%s"></script>\n'
          "<script>window.dataLayer = window.dataLayer || []; function gtag() { dataLayer.push(arguments); }\n"
          "gtag('js', new Date()); gtag('config', '%s');</script>\n" % (GA_ID, GA_ID))


def build(ev, state_path=None, out_dir=None):
    """ev: events.Event. out_dir: a local test build (no analytics); default the event's site/ folder for the upload."""
    G = ev.group_rounds
    state = common.read_json(state_path or ev.path("state.json"))
    pred = common.read_json(ev.path("prediction.json"))
    frozen = common.read_json(ev.path("match_predictions.json"), {})
    identity = common.read_json(ev.path("identity.json"), {})
    st = standings(state, G)
    players = {}
    for p in state["players"]:
        i = p["id"]
        pp = pred["players"].get(i) or {}
        idn = identity.get(i) or {}
        s = st[i]
        players[i] = {
            "id": i, "name": pp.get("name") or p["name"], "country": idn.get("country") or pp.get("country"),
            "group": p["group"], "tier": p["tier"], "region": p["region"], "team": p.get("team"),
            "warband": pp.get("warband"), "wb": common.warband_key(pp.get("warband")), "aliases": idn.get("aliases") or [], "hidden": idn.get("hidden") or [],
            "sources": sorted({k.split(":")[0] for k in idn.get("keys") or []}), "dropped": bool(p.get("dropped")),
            "rating": pp.get("rating"), "skill": pp.get("skill"), "nRes": pp.get("n_results"),
            "W": s["W"], "D": s["D"], "L": s["L"], "tp": s["tp"], "gW": s["gW"], "gD": s["gD"], "gL": s["gL"],
            "gtp": s["gtp"], "ow": r1(s["ow"]), "glory": s["glory"], "gglory": s["gglory"],
            "pBracket": r1(pp.get("p_bracket", 0)), "pTitle": r1(pp.get("p_title", 0), 4), "pFinal": r1(pp.get("p_final", 0)),
            "pTop4": r1(pp.get("p_top4", 0)), "pTop10": r1(pp.get("p_top10", 0)), "expPlace": r1(pp.get("exp_place", 0), 1),
            "expWins": r1(pp.get("exp_group_wins", 0), 2), "expWcp": r1(pp.get("exp_wcp", 0), 2),
            "cutWins": r1(pp.get("cut_wins", 0), 2),
            "fieldWr": r1(pp.get("exp_wr_field", 0.5)), "placing": p.get("placing"),
        }
    # group places: BCP's tiebreakers (TP, opponents' win %, glory; the prediction instead of BCP's random), with games played (during a round a player who has not played yet has not lost anything,
    # and OW % of a single loss is meaningless: a loser must not jump above players still to play), OW %, prediction
    for g in {p["group"] for p in players.values()}:
        mem = sorted((p for p in players.values() if p["group"] == g),
                     key=lambda p: (-p["gtp"], p["W"] + p["D"] + p["L"], -(p["ow"] or 0), -p["gglory"], -p["pBracket"]))
        for k, p in enumerate(mem):
            p["gPlace"] = k + 1
    cards = [table_card(x, players, frozen, ev.game["best_of"]) for x in state["pairings"] if x["p1"] in players]
    cur = current_round(state)
    champ = {c[s] for c in cards if c["round"] > G and c["pod"] == 1 for s in ("a", "b") if c[s]}
    # mathematically certain qualification / elimination (the page shows 100 % / 0 % only then)
    last = None
    if any(x["round"] == G for x in state["pairings"]):
        last = [(x["p1"], x["p2"]) for x in state["pairings"]
                if x["round"] == G and not (x["done"] and x["r1"] is not None)]
    gshadow = ev.cfg.get("group_shadow", 0)
    for p in players.values():
        p["clinch"] = clinch(p, players.values(), gshadow or pred.get("cut_per_group") or 8, champ, G, last)
        if gshadow and p["clinch"] == "in" and not champ:        # still has to win the group Shadow Round
            p["clinch"] = None
    bracket_rounds = max(1, (state["event"]["rounds"] or 11) - G)
    # performance vs expectation: actual wins − sum of the frozen chances of the played matches
    for p in players.values():
        p["expW"], p["actW"], p["mPlayed"] = 0.0, 0.0, 0
    for c in cards:
        if c["done"] and c["b"] and c["p"] is not None:
            for side, pr in (("a", c["p"]), ("b", 1 - c["p"])):
                pl = players[c[side]]
                pl["expW"] += pr
                pl["actW"] += 1.0 if c["w"] == side else (0.5 if c["w"] == "d" else 0.0)
                pl["mPlayed"] += 1
    for p in players.values():
        p["expW"], p["actW"] = round(p["expW"], 2), round(p["actW"], 2)
    # prediction accuracy by round
    acc = defaultdict(lambda: {"n": 0, "hit": 0, "brier": 0.0})
    for c in cards:
        if c["hit"] is None:
            continue
        a = acc[c["round"]]
        a["n"] += 1
        a["hit"] += int(c["hit"])
        y = 1.0 if c["w"] == "a" else 0.0
        a["brier"] += (c["p"] - y) ** 2
    accuracy = [{"round": r, "n": a["n"], "hit": a["hit"], "brier": round(a["brier"] / a["n"], 4)} for r, a in sorted(acc.items())]
    # title odds over time: one snapshot per round (0 = before the event), updated while its results come in and left
    # alone once the next round has a result
    th_path = ev.path("title_history.json")
    hist = common.read_json(th_path, [])
    stage = max((c["round"] for c in cards if c["done"] and c["b"]), default=0)
    snap = {"round": stage, "odds": {i: p["pTitle"] for i, p in players.items() if p["pTitle"] >= 0.002}}
    hist = [x for x in hist if x["round"] != stage] + [snap]
    hist.sort(key=lambda x: x["round"])
    common.write_json(th_path, hist)
    wb_names = {p["wb"]: p["warband"] for p in players.values() if p["wb"]}
    warbands = aggregate(None, cards, players, pred, lambda p: p["wb"])
    for w in warbands:
        w["name"] = wb_names.get(w["key"], w["key"])
        w["strength"] = pred["warbands"].get(w["key"], 0)
    countries = aggregate(None, cards, players, pred, lambda p: p["country"])
    for c in countries:
        c["scene"] = pred.get("scenes", {}).get(c["key"])
    # the players' profile before the event (the history may already hold later events)
    start = (ev.cfg.get("dates") or ("9999",))[0]
    games = [g for g in common.read_json(ev.history_file("games.json"), []) if g["ev"] != ev.bcp and g["d"] < start]
    aggs = [a for a in common.read_json(ev.history_file("aggregates.json"), []) if a["ev"] != ev.bcp and a["d"] < start]
    prof = history_profile(identity, games, aggs, common.read_json(ev.history_file("events.json"), {}),
                           {i: p["wb"] for i, p in players.items()})
    e = state["event"]
    bracket, shadow = bracket_columns(state, champ, bracket_rounds, G, ev.cfg.get("bracket_shadow", 0))
    phase = "pre" if not cards else ("done" if e.get("ended") else ("groups" if cur <= G else "bracket"))
    cfg = ev.cfg
    data = {
        "generated": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "phase": phase, "currentRound": cur,
        "event": {"name": e["name"], "rounds": e["rounds"], "groupRounds": G, "bracketRounds": bracket_rounds,
                  "cut": gshadow or pred.get("cut_per_group"), "started": e["started"], "ended": e["ended"], "bcpRound": e["current_round"],
                  "url": f"https://www.bestcoastpairings.com/event/{e['id']}",
                  "slug": ev.slug, "game": ev.game_code, "gameName": ev.game["name"], "statsUrl": ev.game["stats_url"],
                  "bestOf": ev.game["best_of"], "year": cfg.get("year"), "place": cfg.get("place"),
                  "dates": cfg.get("dates"), "bracketSize": e.get("bracket_size") or 2 ** bracket_rounds,
                  "thirdPlace": cfg.get("third_place"), "groups": len({p["group"] for p in players.values() if p["group"]})},
        "timer": state.get("timer"), "timers": state.get("timers") or {},
        "schedule": {str(k): v for k, v in (cfg.get("schedule") or {}).items()},
        "players": list(players.values()), "cards": cards, "bracket": bracket, "shadow": shadow,
        "shadowAfter": ev.cfg.get("bracket_shadow", 0),
        "champ": sorted(champ), "accuracy": accuracy, "titleHistory": hist, "warbands": warbands, "countries": countries,
        "profiles": prof, "sims": pred.get("sims"), "predicted": pred.get("generated"),
    }
    out = out_dir or ev.path("site")
    os.makedirs(out, exist_ok=True)
    # static files with cache busting: ?v=<hash> in index.html
    ver = {}
    for name in ("app.js", "style.css", "i18n.js"):
        src = os.path.join(WEB, name)
        with open(src, "rb") as fh:
            ver[name] = hashlib.sha1(fh.read()).hexdigest()[:10]
        shutil.copyfile(src, os.path.join(out, name))
    with open(os.path.join(WEB, "index.html"), encoding="utf-8") as fh:
        page = fh.read()
    for name, v in ver.items():
        page = page.replace(f'"{name}"', f'"{name}?v={v}"')
    title = f"{ev.game['name']} – Worlds {cfg.get('year')}"
    page = (page.replace("{{title}}", title).replace("{{game}}", ev.game_code).replace("{{stats}}", ev.game["stats_url"])
            .replace("{{description}}", f"Live standings, tables, bracket and predictions of the {ev.game['name']} tournament "
                                        f"at the {cfg.get('year')} World Championships of Warhammer in {cfg.get('place')}."))
    if ev.test:          # a test upload: never indexed, never linked
        page = page.replace("</head>", '<meta name="robots" content="noindex, nofollow">\n</head>', 1)
    elif out_dir is None:   # Google Analytics only in the uploaded page, not in test builds (--out, --test)
        page = page.replace("</head>", GA_TAG + "</head>", 1)
    with open(os.path.join(out, "index.html.tmp"), "w", encoding="utf-8") as fh:
        fh.write(page)
    os.replace(os.path.join(out, "index.html.tmp"), os.path.join(out, "index.html"))
    common.write_json(os.path.join(out, "data.json"), data, compact=True)
    return out, data


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--event", default="wu-worlds-2026", choices=sorted(wevents.EVENTS))
    ap.add_argument("--test", action="store_true", help="the event's test data (data/events/<slug>-test/)")
    ap.add_argument("--state")
    ap.add_argument("--out")
    args = ap.parse_args()
    out, data = build(wevents.Event(args.event, args.test), args.state, args.out)
    print(f"{out}: phase {data['phase']}, round {data['currentRound']}, {len(data['cards'])} tables, "
          f"{os.path.getsize(os.path.join(out, 'data.json'))} bytes")


if __name__ == "__main__":
    main()
