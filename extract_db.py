#!/usr/bin/env python3
"""Copy one game's part of the Tourney-stats database into this project (data/games/<game>/tourney.sqlite).

    python3 extract_db.py [--game wu|kt|aos|40k] [--src PATH]   (default: the Mac checkout, else ~/tourney-stats on the NAS)

The source is opened read only. Only the game's events of the current edition (its source ids in whsim/events.py) with
their details and extras are copied, so build_history.py never reads outside this project. Run it again to refresh.
"""
import argparse
import os
import sqlite3

from whsim import events as wevents

SCHEMA = [
    "CREATE TABLE events (source TEXT, id TEXT, game_id TEXT, start TEXT, version TEXT, raw TEXT, fetched_at TEXT, "
    "PRIMARY KEY (source, id))",
    "CREATE INDEX events_game_start ON events (source, game_id, start)",
    "CREATE TABLE games (source TEXT, id TEXT, name TEXT, raw TEXT, fetched_at TEXT, PRIMARY KEY (source, id))",
    "CREATE TABLE event_details (source TEXT, event_id TEXT, version TEXT, raw TEXT, fetched_at TEXT, "
    "PRIMARY KEY (source, event_id))",
    "CREATE TABLE event_extra (source TEXT, event_id TEXT, kind TEXT, version TEXT, raw TEXT, fetched_at TEXT, "
    "PRIMARY KEY (source, event_id, kind))",
]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mac = os.path.expanduser("~/Developer/Tourney-stats/data/tourney.sqlite")
    nas = os.path.expanduser("~/tourney-stats/data/tourney.sqlite")
    ap.add_argument("--src", default=mac if os.path.exists(mac) else nas)
    ap.add_argument("--game", default="wu", choices=sorted(wevents.GAMES))
    args = ap.parse_args()
    game = wevents.GAMES[args.game]
    ids = tuple(sorted(set(game["sources"].values())))
    out = os.path.join(wevents.history_dir(args.game), "tourney.sqlite")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    tmp = out + ".tmp"
    if os.path.exists(tmp):
        os.remove(tmp)
    db = sqlite3.connect(tmp)
    for s in SCHEMA:
        db.execute(s)
    db.execute("ATTACH DATABASE ? AS src", (f"file:{args.src}?mode=ro",))
    marks = ",".join("?" * len(ids))
    db.execute(f"INSERT INTO games SELECT * FROM src.games WHERE id IN ({marks})", ids)
    db.execute(f"INSERT INTO events SELECT * FROM src.events WHERE game_id IN ({marks}) AND start >= ?", ids + (game["edition"],))
    db.execute("INSERT INTO event_details SELECT d.* FROM src.event_details d JOIN events e "
               "ON e.source = d.source AND e.id = d.event_id")
    db.execute("INSERT INTO event_extra SELECT x.* FROM src.event_extra x JOIN events e "
               "ON e.source = x.source AND e.id = x.event_id")
    db.commit()
    counts = {t: db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in ("games", "events", "event_details", "event_extra")}
    db.execute("DETACH DATABASE src")
    db.execute("VACUUM")
    db.close()
    os.replace(tmp, out)
    print(f"{out}: {counts}, {os.path.getsize(out) / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
