#!/usr/bin/env python3
"""Move the data of the single-event layout (before 2026-12-08) into the multi-event one; safe to run again.

    python3 ops/migrate_layout.py [ROOT]   (default: this checkout)

data/tourney-wu.sqlite, data/history/        → data/games/wu/tourney.sqlite, data/games/wu/history/
data/live/<bcp id>/, data/out/<bcp id>/      → data/events/<slug>/ (Worlds 2026 and 2025)
data/identity.json, data/heartbeat.json      → data/events/wu-worlds-2026/
data/site/<bcp id>/, data/published/state.json → data/events/wu-worlds-2026/site/, published.json
"""
import os
import shutil
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
SLUGS = {"FMoT8NY2o9qR": "wu-worlds-2026", "IaDn1zzGAq5b": "wu-worlds-2025"}


def move(src, dst):
    src, dst = os.path.join(DATA, src), os.path.join(DATA, dst)
    if not os.path.exists(src):
        return
    if os.path.exists(dst):
        print(f"kept {dst} (exists), left {src}")
        return
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.move(src, dst)
    print(f"{src} → {dst}")


def main():
    move("tourney-wu.sqlite", "games/wu/tourney.sqlite")
    move("history", "games/wu/history")
    for bcp_id, slug in SLUGS.items():
        for sub in ("live", "out"):
            folder = os.path.join(DATA, sub, bcp_id)
            if os.path.isdir(folder):
                for name in sorted(os.listdir(folder)):
                    move(os.path.join(sub, bcp_id, name), os.path.join("events", slug, name))
                if not os.listdir(folder):
                    os.rmdir(folder)
    move("identity.json", "events/wu-worlds-2026/identity.json")
    move("heartbeat.json", "events/wu-worlds-2026/heartbeat.json")
    move("site/FMoT8NY2o9qR", "events/wu-worlds-2026/site")
    move("published/state.json", "events/wu-worlds-2026/published.json")
    for empty in ("live", "published"):
        path = os.path.join(DATA, empty)
        if os.path.isdir(path) and not os.listdir(path):
            os.rmdir(path)
    lock = os.path.join(DATA, ".update.lock")
    if os.path.exists(lock):
        os.remove(lock)


if __name__ == "__main__":
    main()
