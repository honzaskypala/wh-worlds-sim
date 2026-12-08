#!/usr/bin/env python3
"""Link every player of an event to their history (person keys of BCP, Shadeglass, ChampionsHub) and guess the country
→ data/events/<slug>/identity.json, and print a report to review.

    python3 match_players.py [--event wu-worlds-2026] [--test]

BCP: the player's BCP account (userId) directly. Shadeglass and ChampionsHub have no shared id, so their accounts are
matched by name: the BCP name, the real name and the aliases of input/<slug>/players.csv (column hidden_aliases: only for
the page's search, never shown). Manual corrections: input/<slug>/identity_overrides.csv (bcp_name, add_keys,
remove_keys, country; keys separated by ";").
"""
import argparse
import csv
import os
import sys
from collections import Counter, defaultdict

from whsim import common, events

from whsim import countries  # copy of Tourney-stats countries.py: country names in many languages → ISO2


# BCP regions (groupName) → countries that belong to them; a player's country must be in their region
REGIONS = {
    "Eastern Europe": {"PL", "CZ", "SK", "HU", "UA", "RO", "BG", "LT", "LV", "EE", "RS", "HR", "SI", "BY", "RU", "GR", "TR"},
    "Western Europe": {"FR", "DE", "NL", "BE", "AT", "CH", "LU", "IE"},
    "Southern Europe": {"ES", "IT", "PT", "MT", "SM", "AD", "GR", "CY"},
    "Northern Europe": {"DK", "SE", "NO", "FI", "IS"},
    "United Kingdom": {"GB"},
    "Northern America": {"US", "CA"},
    "Central America": {"MX", "GT", "CR", "PA", "SV", "HN", "NI"},
    "South America": {"AR", "BR", "CL", "CO", "PE", "UY", "VE", "EC", "BO", "PY"},
    "Australia and New Zealand": {"AU", "NZ"},
    "Eastern Asia": {"JP", "CN", "KR", "TW", "HK", "MO", "MN"},
    "South-eastern Asia": {"SG", "MY", "TH", "PH", "ID", "VN"},
    "Caribbean": {"PR", "DO", "JM", "TT", "CU", "BS", "BB"},
    "Melanesia": {"FJ", "PG", "NC", "SB", "VU"},
    "Southern Africa": {"ZA", "NA", "BW", "ZW"},
}
REGION_DEFAULT = {"United Kingdom": "GB", "Central America": "MX", "Northern America": "US"}
# the world championship gathers players of every country: no evidence of a player's home country
INTERNATIONAL = ("world championship",)


def load_csv(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def name_variants(name):
    k = common.name_key(name)
    out = {k}
    parts = k.split()
    if len(parts) == 2:
        out.add(parts[1] + " " + parts[0])          # "Kwasniewski Jaroslaw"
    return {v for v in out if v}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--event", default="wu-worlds-2026", choices=sorted(events.EVENTS))
    ap.add_argument("--test", action="store_true", help="the event's test data (data/events/<slug>-test/)")
    args = ap.parse_args()
    ev = events.Event(args.event, args.test)
    state = common.read_json(ev.path("state.json"))
    people = common.read_json(ev.history_file("people.json"), {})
    games = common.read_json(ev.history_file("games.json"), [])
    aggs = common.read_json(ev.history_file("aggregates.json"), [])
    hevents = common.read_json(ev.history_file("events.json"), {})
    if not state or not people:
        sys.exit("run fetch_live.py and build_history.py first")

    info = {common.name_key(r["bcp_name"]): r for r in load_csv(ev.input_file("players.csv"))}
    overrides = {common.name_key(r["bcp_name"]): r for r in load_csv(ev.input_file("identity_overrides.csv"))}

    by_name = defaultdict(set)                        # name key → person keys (Shadeglass, ChampionsHub)
    for key, rec in people.items():
        if key.startswith("bcp:"):
            continue
        for nm in rec["names"]:
            by_name[common.name_key(nm)].add(key)

    def home_country(e):
        """Country of an event that says something about where its players live (not online, not international)."""
        if e.get("online") or any(w in (e.get("name") or "").lower() for w in INTERNATIONAL):
            return None
        return countries.lookup(e.get("country") or "")

    # votes: one per event played (not per game), so one long event does not outweigh many local ones
    n_games, ev_countries, seen = Counter(), defaultdict(Counter), set()
    for g in games:
        e = hevents.get(g["src"] + ":" + g["ev"]) or {}
        c = home_country(e)
        for k in (g["a"], g["b"]):
            n_games[k] += 1
            if c and (k, g["ev"]) not in seen:
                seen.add((k, g["ev"]))
                ev_countries[k][c] += 1
    for a in aggs:
        n_games[a["p"]] += a["W"] + a["D"] + a["L"]
        c = home_country(hevents.get(a["src"] + ":" + a["ev"]) or {})
        if c:
            ev_countries[a["p"]][c] += 1

    identity, report = {}, []
    for p in state["players"]:
        nk = common.name_key(p["name"])
        row = info.get(nk) or {}
        ov = overrides.get(nk) or {}
        real = row.get("real_name") or p["name"].replace(" .", "").strip()
        aliases = [a for a in (row.get("aliases") or "").split(";") if a.strip()]
        keys = set()
        if p.get("user_id"):
            keys.add("bcp:" + p["user_id"])
        for nm in [p["name"], real] + aliases:
            for v in name_variants(nm):
                keys |= by_name.get(v, set())
        keys |= {k for k in (ov.get("add_keys") or "").split(";") if k}
        keys -= {k for k in (ov.get("remove_keys") or "").split(";") if k}
        votes = Counter()
        for k in keys:
            votes.update(ev_countries.get(k, {}))
            if people.get(k, {}).get("country"):
                votes[people[k]["country"]] += 5               # ChampionsHub account country
        allowed = REGIONS.get(p["region"])
        if allowed:
            votes = Counter({c: v for c, v in votes.items() if c in allowed})
        top = votes.most_common(2)
        country = ov.get("country") or (top[0][0] if top else REGION_DEFAULT.get(p["region"]))
        unsure = not ov.get("country") and (not top or (len(top) > 1 and top[1][1] * 2 > top[0][1]))
        identity[p["id"]] = {
            "name": real, "bcp_name": p["name"], "user_id": p.get("user_id"), "warband": row.get("warband"),
            "aliases": aliases, "hidden": [a for a in (row.get("hidden_aliases") or "").split(";") if a.strip()], "keys": sorted(keys), "games": sum(n_games[k] for k in keys), "country": country,
            "country_unsure": unsure,
            "country_votes": dict(votes.most_common(4)), "group": p["group"], "region": p["region"], "tier": p["tier"],
            "team": p.get("team"),
        }
        report.append((p["group"], real, identity[p["id"]]))
        if not row and not p.get("faction"):
            print(f"WARNING: {p['name']!r} has no faction on BCP and is not in {ev.input_file('players.csv')}", file=sys.stderr)

    common.write_json(ev.path("identity.json"), identity)
    for grp, real, r in sorted(report, key=lambda t: (t[0] or 0, -t[2]["games"])):
        srcs = Counter(k.split(":")[0] for k in r["keys"])
        print(f"G{grp} {real:28.28} {r['tier'] or '-'} {r['region'] or '':24.24} games {r['games']:4d} "
              f"{dict(srcs)} country {r['country']}{'?' if r['country_unsure'] else ''} {r['country_votes']}")
    none = [r["name"] for r in identity.values() if not r["games"]]
    unsure = [f"{r['name']} ({r['country']}?)" for r in identity.values() if r["country_unsure"]]
    print(f"\n{len(identity)} players, {len(none)} without history: {', '.join(none)}")
    print(f"country unsure ({len(unsure)}): {', '.join(unsure)}")


if __name__ == "__main__":
    main()
