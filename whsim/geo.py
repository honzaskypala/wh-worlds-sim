"""Home country of every person in the history: the country of most of their (not online, not world-championship)
events. Used by the model's country (scene) term."""
from collections import Counter, defaultdict

from . import countries  # copy of Tourney-stats countries.py: country names in many languages → ISO2

INTERNATIONAL = ("world championship",)


def event_country(e):
    if not e or e.get("online") or any(w in (e.get("name") or "").lower() for w in INTERNATIONAL):
        return None
    return countries.lookup(e.get("country") or "")


def known_countries(paths):
    """{BCP person key: ISO2} from events whose BCP roster carried a country (Worlds 2025: countryCode)."""
    import json
    out = {}
    for path in paths:
        try:
            with open(path, encoding="utf-8") as fh:
                state = json.load(fh)
        except (OSError, ValueError):
            continue
        for p in state.get("players") or []:
            c = (p.get("country_code") or "").upper()
            if p.get("user_id") and len(c) == 2:
                out["bcp:" + p["user_id"]] = c
    return out


def person_countries(games, aggregates, events, people=None, known=None):
    """{person key: ISO2} – one vote per event; a ChampionsHub account country counts 5 votes, a country an event
    roster states (`known`) 10."""
    votes, seen = defaultdict(Counter), set()
    for k, c in (known or {}).items():
        votes[k][c] += 10
    for g in games:
        c = event_country(events.get(g["src"] + ":" + g["ev"]))
        if not c:
            continue
        for k in (g["a"], g["b"]):
            if (k, g["ev"]) not in seen:
                seen.add((k, g["ev"]))
                votes[k][c] += 1
    for a in aggregates:
        c = event_country(events.get(a["src"] + ":" + a["ev"]))
        if c:
            votes[a["p"]][c] += 1
    for k, rec in (people or {}).items():
        if rec.get("country"):
            votes[k][rec["country"]] += 5
    return {k: v.most_common(1)[0][0] for k, v in votes.items() if v}


def model_countries(person_country, key_map):
    """Countries keyed as the model sees players: a merged id takes the most common country of its accounts."""
    out = dict(person_country)
    merged = defaultdict(Counter)
    for k, mid in key_map.items():
        if person_country.get(k):
            merged[mid][person_country[k]] += 1
    for mid, c in merged.items():
        out[mid] = c.most_common(1)[0][0]
    return out
