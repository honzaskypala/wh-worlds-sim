#!/usr/bin/env python3
"""Extract the 2nd-edition Warhammer Underworlds history from the Tourney-stats database (read only)
→ data/history/games.json, aggregates.json, people.json.

    python3 build_history.py [--db PATH] [--until 2026-12-02]

games.json       one record per played round with a known opponent (BCP pairings, Shadeglass rounds):
                 {d: date, src, ev: event id, a, b: person keys, wa, wb: warband keys, s: score of a (1, .5, 0), bo: games per round}
aggregates.json  ChampionsHub has only each player's final W/D/L: {d, src, ev, p: person key, w: warband key, W, D, L, n: field size}
people.json      {person key: {"names": [...], "country": ISO2 or null, "src": source}}
"""
import argparse
import json
import os
import sqlite3
import sys
from collections import defaultdict

from wuw import common

DEFAULT_DB = os.path.join(common.DATA, "tourney-wu.sqlite")   # extract_db.py
SECOND_EDITION = "2024-11-16"             # Embergard (Tourney-stats wu_nemesis.SECOND_EDITION)
GAME = {"bcp": "Z8rcM0GCLw", "shadeglass": "wh_uw", "championshub": "wh_uw"}
SG_FINISHED = 3
EXCLUDE_EVENTS = {"bcp:FMoT8NY2o9qR"}     # Worlds 2026 itself comes from the live data


def rows(db, src, start, until, extra=None):
    q = ("SELECT e.id, e.start, e.raw, d.raw{x} FROM events e JOIN event_details d ON d.source = e.source AND d.event_id = e.id "
         "{j} WHERE e.source = ? AND e.game_id = ? AND e.start >= ? AND e.start < ?")
    if extra:
        q = q.format(x=", x.raw", j="LEFT JOIN event_extra x ON x.source = e.source AND x.event_id = e.id AND x.kind = '%s'" % extra)
    else:
        q = q.format(x="", j="")
    return db.execute(q, (src, GAME[src], start, until))


EVENTS = {}       # "src:id" → {name, d, country, online}


def bcp(db, start, until, games, aggregates, people, stats):
    """Events with pairings → games; events whose pairings BCP no longer serves (before mid-2025) → each player's
    W/D/L from the per-round results of the placings (aggregates, opponents unknown)."""
    for eid, date, ev_raw, det_raw, pairs_raw in rows(db, "bcp", start, until, extra="pairings"):
        ev = json.loads(ev_raw)
        if "bcp:" + eid in EXCLUDE_EVENTS or (ev.get("flags") or {}).get("testEvent"):
            continue
        EVENTS["bcp:" + eid] = {"name": (ev.get("name") or "").strip(), "d": date[:10],
                                "country": (ev.get("location") or {}).get("country"), "online": bool(ev.get("isOnlineEvent"))}
        det = json.loads(det_raw)
        if not pairs_raw or not json.loads(pairs_raw):
            bcp_aggregates(eid, date, det, aggregates, people, stats)
            continue
        plist = (det.get("active") or []) if isinstance(det, dict) else det
        players = {}
        for p in plist:
            user = p.get("user") or {}
            name = " ".join(((user.get("firstName") or "") + " " + (user.get("lastName") or "")).split())
            key = "bcp:" + (p.get("userId") or p.get("id"))
            fac = (p.get("faction") or {}).get("name")
            players[p.get("id")] = (key, common.warband_key(fac) if fac else None)
            rec = people.setdefault(key, {"names": [], "country": None, "src": "bcp"})
            if name and name not in rec["names"]:
                rec["names"].append(name)
        if len(players) < 4:
            continue
        n = 0
        for pr in json.loads(pairs_raw):
            a, b = players.get(pr.get("p1")), players.get(pr.get("p2"))
            try:
                r1, r2 = int(pr.get("r1")), int(pr.get("r2"))
            except (TypeError, ValueError):
                continue
            if not a or not b:
                continue                                    # bye
            score = 1.0 if r1 > r2 else (0.0 if r1 < r2 else 0.5)
            games.append({"d": date[:10], "src": "bcp", "ev": eid, "a": a[0], "b": b[0], "wa": a[1], "wb": b[1], "s": score})
            n += 1
        stats["bcp events"] += 1 if n else 0
        stats["bcp games"] += n


def bcp_aggregates(eid, date, det, aggregates, people, stats):
    plist = (det.get("active") or []) if isinstance(det, dict) else det
    plist = [p for p in plist if p.get("games")]
    if len(plist) < 4:
        return
    for p in plist:
        user = p.get("user") or {}
        name = " ".join(((user.get("firstName") or "") + " " + (user.get("lastName") or "")).split())
        key = "bcp:" + (p.get("userId") or p.get("id"))
        rec = people.setdefault(key, {"names": [], "country": None, "src": "bcp"})
        if name and name not in rec["names"]:
            rec["names"].append(name)
        res = [g.get("gameResult") for g in p["games"] if g.get("gameResult") is not None]
        fac = (p.get("faction") or {}).get("name")
        aggregates.append({"d": date[:10], "src": "bcp", "ev": eid, "p": key, "w": common.warband_key(fac) if fac else None,
                           "W": res.count(2), "D": res.count(1), "L": res.count(0), "n": len(plist)})
    stats["bcp events (W/D/L only)"] += 1


def shadeglass(db, start, until, games, people, stats):
    g = db.execute("SELECT raw FROM games WHERE source = 'shadeglass' AND id = 'wh_uw'").fetchone()
    names = {f.get("Code"): (f.get("Name") or "").strip() for f in (json.loads(g[0]).get("factions") or [])} if g else {}
    for eid, date, ev_raw, det_raw in rows(db, "shadeglass", start, until):
        ev = json.loads(ev_raw)
        if ev.get("Status") != SG_FINISHED:
            continue
        det = json.loads(det_raw)
        country = (ev.get("City") or "").partition(" - ")[0].strip()
        EVENTS["shadeglass:" + eid] = {"name": (ev.get("Name") or "").strip(), "d": date[:10], "country": country,
                                       "online": bool(ev.get("IsOnline"))}
        bo = det.get("NumberGamesInRound") or 1
        players = {}
        for p in det.get("Players") or []:
            if not p.get("name"):
                continue
            key = "sg:" + p["_uid"] if p.get("_uid") else "sgn:" + common.name_key(p["name"])
            band = (p.get("band") or "").strip()
            wb = common.warband_key(names.get(band) or band) if band and band.lower() != "none" else None
            players[p.get("uid")] = (key, wb)
            rec = people.setdefault(key, {"names": [], "country": None, "src": "shadeglass", "event_countries": []})
            if p["name"] not in rec["names"]:
                rec["names"].append(p["name"])
            rec.setdefault("event_countries", []).append(country)
        if len(players) < 4:
            continue
        n = 0
        for rnd in det.get("Rounds") or []:
            for pair in rnd.get("pairs") or []:
                a, b = players.get(pair.get("A")), players.get(pair.get("B"))
                if not a or not b:
                    continue
                marks = [pair.get("Winner%d" % i) for i in (1, 2, 3)][:bo]
                wa, wbn = marks.count("A"), marks.count("B")
                if not any(marks):
                    continue
                score = 1.0 if wa > wbn else (0.0 if wa < wbn else 0.5)
                games.append({"d": date[:10], "src": "shadeglass", "ev": eid, "a": a[0], "b": b[0], "wa": a[1], "wb": b[1],
                              "s": score, "bo": bo})
                n += 1
        stats["shadeglass events"] += 1 if n else 0
        stats["shadeglass games"] += n


def championshub(db, start, until, aggregates, people, stats):
    for eid, date, ev_raw, det_raw in rows(db, "championshub", start, until):
        det = json.loads(det_raw)
        e = det.get("event") or {}
        EVENTS["championshub:" + eid] = {"name": (e.get("name") or "").strip(), "d": date[:10],
                                         "country": ((e.get("city") or {}).get("country")), "online": False}
        ppl = [p for p in ((det.get("submission") or {}).get("people") or []) if p.get("status") == "APPROVED"]
        if len(ppl) < 4:
            continue
        n = 0
        for p in ppl:
            fr = p.get("finalResult") or {}
            user = p.get("user") or {}
            if not user.get("id") or fr.get("wins") is None:
                continue
            key = "ch:" + user["id"]
            name = " ".join(((user.get("firstName") or "") + " " + (user.get("lastName") or "")).split())
            rec = people.setdefault(key, {"names": [], "country": user.get("country"), "src": "championshub"})
            for nm in (name, user.get("displayName")):
                if nm and nm not in rec["names"]:
                    rec["names"].append(nm)
            army = (p.get("army") or {}).get("name")
            aggregates.append({"d": date[:10], "src": "championshub", "ev": eid, "p": key,
                               "w": common.warband_key(army) if army else None,
                               "W": fr.get("wins") or 0, "D": fr.get("draws") or 0, "L": fr.get("loss") or 0, "n": len(ppl)})
            n += 1
        stats["championshub events"] += 1 if n else 0
        stats["championshub results"] += n


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", default=DEFAULT_DB)
    ap.add_argument("--until", default="2026-12-02", help="first day NOT included (default: the day before Worlds)")
    args = ap.parse_args()
    if not os.path.exists(args.db):
        sys.exit(f"database not found: {args.db}")
    db = sqlite3.connect(f"file:{args.db}?mode=ro", uri=True)
    games, aggregates, people, stats = [], [], {}, defaultdict(int)
    bcp(db, SECOND_EDITION, args.until, games, aggregates, people, stats)
    shadeglass(db, SECOND_EDITION, args.until, games, people, stats)
    championshub(db, SECOND_EDITION, args.until, aggregates, people, stats)
    for rec in people.values():
        ec = rec.pop("event_countries", None)
        if ec and not rec["country"]:
            rec["countries_seen"] = sorted(set(c for c in ec if c))
    out = os.path.join(common.DATA, "history")
    games.sort(key=lambda g: (g["d"], g["src"], g["ev"]))
    common.write_json(os.path.join(out, "games.json"), games, compact=True)
    common.write_json(os.path.join(out, "aggregates.json"), aggregates, compact=True)
    common.write_json(os.path.join(out, "people.json"), people, compact=True)
    common.write_json(os.path.join(out, "events.json"), EVENTS, compact=True)
    print(", ".join(f"{k}: {v}" for k, v in sorted(stats.items())), f"; people: {len(people)}")


if __name__ == "__main__":
    main()
