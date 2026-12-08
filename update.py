#!/usr/bin/env python3
"""One update cycle (run every minute by launchd or the NAS loop): for every live event, BCP → prediction → site data →
upload of changed files.

    python3 update.py [--event SLUG ...] [--test] [--no-upload] [--sims 50000] [--force-predict]

- without --event: every event whose live window covers today (whsim/events.py); outside them nothing happens
- the events run in parallel, each in its own process; what must not run in parallel takes turns across all our
  processes: BCP requests (one every 2 s, common.request), the simulation and the FTP upload (common.exclusive)
- --test: the event's test copy – data in data/events/<slug>-test/ (started from a copy of the real event's data),
  uploaded to <remote>-test, without analytics and marked noindex; never linked from anywhere
- per event: the prediction is recomputed only when the event changed (players, pairings, results), else at most every
  30 min; a new player is linked (match_players.py); data/events/<slug>/heartbeat.json says when its last cycle ended and
  how; never two cycles of one event at once (a lock file); a failing step is logged and the next cycle tries again
- logs/update.log gets one line per event and cycle, marked with the event
"""
import argparse
import fcntl
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import traceback
from datetime import date

from whsim import bcp, common, events, publish

LOG = os.path.join(common.LOGS, "update.log")
PREDICT_EVERY = 30 * 60


def log(name, msg):
    os.makedirs(common.LOGS, exist_ok=True)
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + f"[{name}] " + msg
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")
    print(line, flush=True)


def fingerprint(state):
    """What changes the prediction: roster, groups, pairings and results (not the timer)."""
    core = {"players": [(p["id"], p["group"], p["dropped"], p.get("faction")) for p in state["players"]],
            "pairings": [(x["id"], x["round"], x["p1"], x["p2"], x["r1"], x["r2"], x["done"]) for x in state["pairings"]],
            "round": state["event"]["current_round"], "ended": state["event"]["ended"]}
    return hashlib.sha1(json.dumps(core, sort_keys=True).encode()).hexdigest()


def seed_test(ev):
    """A test copy starts from the real event's data (frozen predictions, title-odds history), not its uploads."""
    real = events.Event(ev.slug).dir
    if ev.test and not os.path.exists(ev.dir) and os.path.isdir(real):
        shutil.copytree(real, ev.dir, ignore=shutil.ignore_patterns("site", "published.json", "heartbeat.json", ".*"))


def cycle(ev, args):
    t0 = time.time()
    raw = bcp.fetch_raw(ev.bcp)
    state = bcp.normalize(raw)
    if not state["players"]:
        raise RuntimeError("BCP returned no players – keeping the last good data")
    common.write_json(ev.path("raw.json"), raw)
    common.write_json(ev.path("state.json"), state)
    fp = fingerprint(state)
    hb = common.read_json(ev.path("heartbeat.json"), {})
    identity = common.read_json(ev.path("identity.json"), {})
    new = [p for p in state["players"] if p["id"] not in identity]
    if new:
        subprocess.run([sys.executable, "match_players.py", "--event", ev.slug] + (["--test"] if ev.test else []),
                       cwd=common.ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300)
        if identity:
            log(ev.name, f"WARNING new players linked: {', '.join(p['name'] for p in new)}"
                         f"{'' if all(p.get('faction') for p in new) else ' – a faction is missing: input/' + ev.slug + '/players.csv'}")
        else:
            log(ev.name, f"players linked: {len(new)}")
    predicted = False
    if args.force_predict or fp != hb.get("fingerprint") or time.time() - hb.get("predicted_at", 0) > PREDICT_EVERY:
        import predict
        _, games, aggs, people = predict.load_inputs(ev)
        predict.build(ev, state, games, aggs, people, date.today(), args.sims)
        hb["predicted_at"] = time.time()
        predicted = True
    import build_site
    out, data = build_site.build(ev)
    uploaded = []
    if not args.no_upload and ev.remote:
        uploaded = publish.publish(out, ev.remote, ev.path("published.json"))
    done = sum(1 for c in data["cards"] if c["done"])
    hb.update(fingerprint=fp, ok=True, at=time.time(), at_text=time.strftime("%Y-%m-%d %H:%M:%S"), error=None,
              round=data["currentRound"], phase=data["phase"], cards=len(data["cards"]), done=done)
    common.write_json(ev.path("heartbeat.json"), hb)
    log(ev.name, f"ok round {data['currentRound']} phase {data['phase']} tables {done}/{len(data['cards'])}"
                 f"{' predicted' if predicted else ''} uploaded {','.join(uploaded) or '-'} ({time.time() - t0:.0f} s)")


def one(slug, args):
    """One cycle of one event, under its own lock."""
    ev = events.Event(slug, args.test)
    seed_test(ev)
    os.makedirs(ev.dir, exist_ok=True)
    with open(ev.path(".update.lock"), "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            log(ev.name, "skip: the previous cycle is still running")
            return 0
        try:
            cycle(ev, args)
            return 0
        except Exception as e:                      # noqa: BLE001 – every failure is logged, the next cycle retries
            hb = common.read_json(ev.path("heartbeat.json"), {})
            hb.update(ok=False, at=time.time(), at_text=time.strftime("%Y-%m-%d %H:%M:%S"), error=f"{type(e).__name__}: {e}"[:500])
            common.write_json(ev.path("heartbeat.json"), hb)
            log(ev.name, f"ERROR {type(e).__name__}: {e}")
            with open(LOG, "a", encoding="utf-8") as fh:
                traceback.print_exc(file=fh)
            return 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--event", action="append", choices=sorted(events.EVENTS), help="default: the live events of today")
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--no-upload", action="store_true")
    ap.add_argument("--sims", type=int, default=50000)
    ap.add_argument("--force-predict", action="store_true")
    args = ap.parse_args()
    os.chdir(common.ROOT)
    sys.path.insert(0, common.ROOT)
    slugs = args.event or events.live_slugs(date.today().isoformat())
    if len(slugs) == 1:
        return one(slugs[0], args)
    # several events: one process each, so that they do not wait for each other (the model fit is plain Python)
    flags = [f for f, on in (("--test", args.test), ("--no-upload", args.no_upload), ("--force-predict", args.force_predict)) if on]
    procs = [subprocess.Popen([sys.executable, os.path.abspath(__file__), "--event", s, "--sims", str(args.sims)] + flags,
                              cwd=common.ROOT) for s in slugs]
    return max([p.wait() for p in procs], default=0)


if __name__ == "__main__":
    sys.exit(main())
