"""Best Coast Pairings API (unofficial, spec: github.com/honzaskypala/bcp-api) → our event state."""
import re

from . import common

API = "https://newprod-api.bestcoastpairings.com"
HEADERS = {"client-id": "web-app"}


def _get(path, **query):
    return common.request(API + path, query=query, headers=HEADERS)


def fetch_raw(event_id, timer=True):
    """Raw responses of one update: event, players (with placings) and all pairings, plus the current round's timer."""
    event = _get(f"/v2/events/{event_id}")
    if not event:
        raise common.ServerError(f"event {event_id} not found")
    # the roster always; placings (metrics, per-round games) only when the event shows them – with hidden placings
    # (2026) `placings=true` returns no players at all
    players = _get(f"/v1/events/{event_id}/players") or {}
    placed = _get(f"/v1/events/{event_id}/players", placings="true") or {}
    if placed.get("active"):
        players = placed
    pairings, next_key = [], None
    for _ in range(20):
        d = _get("/v1/pairings", eventId=event_id, pairingType="Pairing", limit=500, nextKey=next_key) or {}
        pairings += d.get("data") or []
        next_key = d.get("nextKey")
        if not next_key or not d.get("data"):
            break
    raw = {"event": event, "players": players, "pairings": pairings}
    rnd = ((event.get("status") or {}).get("currentRound")) or 0
    if timer:
        # the timer of the current round and of the one after it (the TO may set it before the round is paired); before
        # the start the one of round 1. BCP answers {} for a round without a timer.
        rounds = (event.get("status") or {}).get("numberOfRounds") or 999
        raw["timers"] = [{"round": r, "data": _get(f"/v1/events/{event_id}/timer", round=r)}
                         for r in sorted({max(1, rnd), rnd + 1}) if r <= rounds]
    return raw


def _metric(metrics, name):
    for m in metrics or []:
        if m.get("name") == name:
            return m.get("value")
    return None


def _int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _first_int(*vals):
    for v in vals:
        n = _int(v)
        if n is not None:
            return n
    return None


def parse_group(group_name):
    """"Southern Europe : Tier A" → ("Southern Europe", "A"); 2025 had only a country ("Poland"). Worlds 2026 uses a plain
    region plus a numeric `tier` field (see normalize), which wins."""
    m = re.match(r"\s*(.*?)\s*:\s*Tier\s*([A-D])\s*$", group_name or "")
    if m:
        return m.group(1), m.group(2)
    return (group_name or "").strip() or None, None


def normalize(raw):
    """Our event state from the raw responses (source-independent shape used by everything after)."""
    ev = raw["event"]
    st = ev.get("status") or {}
    # the format as BCP has it set up (WCW 2026: a group phase and a pod phase with a 32-player Championship Bracket)
    phase = {ph.get("type"): ph.get("config") or {} for ph in ev.get("phases") or []}
    event = {
        "id": ev.get("id"), "name": ev.get("name"),
        "start": (ev.get("dates") or {}).get("start"), "end": (ev.get("dates") or {}).get("end"),
        "started": bool(st.get("started")), "ended": bool(st.get("ended")),
        "current_round": st.get("currentRound") or 0, "rounds": st.get("numberOfRounds") or 0,
        "pod_round": st.get("podRound") or ev.get("podRound"),
        "updated_at": ev.get("updated_at"),
        "qualifiers": _int(phase.get("group_phase", {}).get("qualifiersPerPool")),
        "bracket_size": _int((phase.get("pod_phase", {}).get("championship") or {}).get("size")),
    }
    players = []
    for p in (raw.get("players") or {}).get("active") or []:
        user = p.get("user") or {}
        region, tier = parse_group(p.get("groupName"))
        if p.get("tier") in (1, 2, 3, 4):   # since the 2026 Worlds BCP has a numeric `tier` (1 = A … 4 = D) and a plain region name
            tier = "ABCD"[p["tier"] - 1]
        players.append({
            "id": p.get("id"), "user_id": p.get("userId"),
            # "(R)" is a mark BCP puts after the name of a player added as a reserve, not a part of the name
            "name": re.sub(r"\s*\(R\)$", "", " ".join(((user.get("firstName") or "") + " " + (user.get("lastName") or "")).split())),
            "group": _int(p.get("groupID")), "region": region, "tier": tier,
            "team": (p.get("team") or {}).get("name"), "country_code": p.get("countryCode"),
            "faction": (p.get("faction") or {}).get("name"), "pod": p.get("podNum"),
            "dropped": bool(p.get("dropped")), "checked_in": bool(p.get("checkedIn")),
            "placing": p.get("placing"),
            "wins": _metric(p.get("metrics"), "Wins"), "tp": _metric(p.get("metrics"), "Tournament Points"),
            "ow": _metric(p.get("metrics"), "Oppt. Game Win %"), "glory": _metric(p.get("metrics"), "Glory Points"),
        })
    pairings = []
    for x in raw.get("pairings") or []:
        m = x.get("metaData") or {}
        r1, r2 = _int(m.get("p1-gameResult")), _int(m.get("p2-gameResult"))
        pairings.append({
            "id": x.get("id"), "round": x.get("round"), "table": x.get("table"),
            "p1": x.get("player1Id"), "p2": x.get("player2Id"),
            "r1": r1, "r2": r2,                                        # 2 win, 1 draw, 0 loss
            "g1": _first_int(m.get("in-p1-numberOfWins"), m.get("p2-numberOfLosses")),             # games of the Bo3; BCP leaves
            "g2": _first_int(m.get("in-p2-numberOfWins"), m.get("p1-numberOfLosses")),             # a 0 empty, so the other's losses count
            "gp1": _int(m.get("p1-gamePoints")), "gp2": _int(m.get("p2-gamePoints")),           # glory
            "done": bool(x.get("isDone")) or (r1 is not None and r2 is not None),
            "published": bool(x.get("published", True)), "pod": x.get("podNum"),
        })
    pairings.sort(key=lambda p: (p["round"] or 0, p["table"] or 0))
    # A player BCP left without a group (the organisers' spare, added to even out a group) takes the group of the
    # first opponent he is paired with; the group BCP gives him later always wins.
    by_id = {p["id"]: p for p in players}
    for x in pairings:
        for a, b in ((x["p1"], x["p2"]), (x["p2"], x["p1"])):
            pa, pb = by_id.get(a), by_id.get(b)
            if pa and pb and pa["group"] is None and pb["group"] is not None:
                pa["group"] = pb["group"]
                pa["region"] = pa["region"] or pb["region"]
    # a group nobody played round 1 in is not a playing group: a player added during the bracket gets such a number
    # from BCP (16, 2026-12-05) – he has no group
    played = {by_id[i]["group"] for x in pairings if x["round"] == 1 for i in (x["p1"], x["p2"]) if i in by_id}
    if played:
        for p in players:
            if p["group"] not in played:
                p["group"] = None
    timers = {}
    for t in raw.get("timers") or []:
        d = t.get("data") or {}
        if d.get("endTime"):
            timers[t["round"]] = {"round": t["round"], "start": d.get("startTime"), "end": d.get("endTime"),
                                  "length": d.get("timerLength"), "paused": bool(d.get("timerPaused")),
                                  "paused_remaining": d.get("pausedTimeRemaining")}
    cur = event["current_round"]
    return {"event": event, "players": players, "pairings": pairings, "timers": timers,
            "timer": timers.get(max(1, cur))}
