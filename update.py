#!/usr/bin/env python3
"""One update cycle (run every minute by launchd): BCP → prediction → site data → upload of changed files.

    python3 update.py [--no-upload] [--sims 50000] [--force-predict]

- the prediction is recomputed only when the event changed (players, pairings, results), else at most every 30 min
- a new player not in input/players.csv is linked (match_players.py) and reported as a warning (no warband)
- logs/update.log gets one line per cycle; data/heartbeat.json says when the last cycle ended and how
- never two cycles at once (a lock file); a failing step is logged and the next cycle tries again
"""
import argparse
import fcntl
import hashlib
import json
import os
import subprocess
import sys
import time
import traceback
from datetime import date

from wuw import bcp, common, publish

LOCK = os.path.join(common.DATA, ".update.lock")
HEARTBEAT = os.path.join(common.DATA, "heartbeat.json")
LOG = os.path.join(common.LOGS, "update.log")
PREDICT_EVERY = 30 * 60


def log(msg):
    os.makedirs(common.LOGS, exist_ok=True)
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + msg
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")
    print(line, flush=True)


def fingerprint(state):
    """What changes the prediction: roster, groups, pairings and results (not the timer)."""
    core = {"players": [(p["id"], p["group"], p["dropped"], p.get("faction")) for p in state["players"]],
            "pairings": [(x["id"], x["round"], x["p1"], x["p2"], x["r1"], x["r2"], x["done"]) for x in state["pairings"]],
            "round": state["event"]["current_round"], "ended": state["event"]["ended"]}
    return hashlib.sha1(json.dumps(core, sort_keys=True).encode()).hexdigest()


def cycle(args):
    t0 = time.time()
    ev = args.event
    raw = bcp.fetch_raw(ev)
    state = bcp.normalize(raw)
    if not state["players"]:
        raise RuntimeError("BCP returned no players – keeping the last good data")
    live = os.path.join(common.DATA, "live", ev)
    common.write_json(os.path.join(live, "raw.json"), raw)
    common.write_json(os.path.join(live, "state.json"), state)
    fp = fingerprint(state)
    hb = common.read_json(HEARTBEAT, {})
    identity = common.read_json(os.path.join(common.DATA, "identity.json"), {})
    new = [p["name"] for p in state["players"] if p["id"] not in identity]
    if new:
        subprocess.run([sys.executable, "match_players.py", "--event", ev], cwd=common.ROOT,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
        log(f"WARNING new players linked: {', '.join(new)} – add their warbands to input/players.csv")
    predicted = False
    if args.force_predict or fp != hb.get("fingerprint") or time.time() - hb.get("predicted_at", 0) > PREDICT_EVERY:
        import predict
        _, games, aggs, people = predict.load_inputs(ev, None)
        predict.build(ev, state, games, aggs, people, date.today(), args.sims)
        hb["predicted_at"] = time.time()
        predicted = True
    import build_site
    out, data = build_site.build(ev)
    uploaded = []
    if not args.no_upload:
        uploaded = publish.publish(out)
    done = sum(1 for c in data["cards"] if c["done"])
    hb.update(fingerprint=fp, ok=True, at=time.time(), at_text=time.strftime("%Y-%m-%d %H:%M:%S"), error=None,
              round=data["currentRound"], phase=data["phase"], cards=len(data["cards"]), done=done)
    common.write_json(HEARTBEAT, hb)
    log(f"ok round {data['currentRound']} phase {data['phase']} tables {done}/{len(data['cards'])}"
        f"{' predicted' if predicted else ''} uploaded {','.join(uploaded) or '-'} ({time.time() - t0:.0f} s)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--event", default=bcp.EVENT_2026)
    ap.add_argument("--no-upload", action="store_true")
    ap.add_argument("--sims", type=int, default=50000)
    ap.add_argument("--force-predict", action="store_true")
    args = ap.parse_args()
    os.chdir(common.ROOT)
    sys.path.insert(0, common.ROOT)
    os.makedirs(common.DATA, exist_ok=True)
    with open(LOCK, "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            log("skip: the previous cycle is still running")
            return 0
        try:
            cycle(args)
            return 0
        except Exception as e:                      # noqa: BLE001 – every failure is logged, the next cycle retries
            hb = common.read_json(HEARTBEAT, {})
            hb.update(ok=False, at=time.time(), at_text=time.strftime("%Y-%m-%d %H:%M:%S"), error=f"{type(e).__name__}: {e}"[:500])
            common.write_json(HEARTBEAT, hb)
            log(f"ERROR {type(e).__name__}: {e}")
            with open(LOG, "a", encoding="utf-8") as fh:
                traceback.print_exc(file=fh)
            return 1


if __name__ == "__main__":
    sys.exit(main())
