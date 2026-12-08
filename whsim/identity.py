"""Linking event players to their history: person keys of BCP (account id), Shadeglass and ChampionsHub (by name)."""
import csv
import os
from collections import defaultdict

from . import common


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


def global_key_map(people, person_country):
    """Shadeglass / ChampionsHub account → the BCP account of the same person, for everybody (not only the event's
    players): an exact full name (at least two words) shared with exactly one BCP account, countries not in conflict.
    Links the scenes: e.g. a Polish player's Shadeglass results and their BCP results at an international event."""
    bcp_by_name = defaultdict(set)
    for key, rec in people.items():
        if key.startswith("bcp:"):
            for nm in rec["names"]:
                k = common.name_key(nm)
                if len(k.split()) >= 2:
                    bcp_by_name[k].add(key)
    km = {}
    for key, rec in people.items():
        if key.startswith("bcp:"):
            continue
        cands = set()
        for nm in rec["names"]:
            k = common.name_key(nm)
            if len(k.split()) >= 2:
                cands |= bcp_by_name.get(k, set())
        if len(cands) != 1:
            continue
        target = cands.pop()
        a, b = person_country.get(key), person_country.get(target)
        if a and b and a != b:
            continue
        km[key] = target
    return km


class Linker:
    def __init__(self, people, input_dir):
        """input_dir: the event's input folder (input/<slug>/: players.csv, identity_overrides.csv)."""
        self.by_name = defaultdict(set)              # name key → Shadeglass / ChampionsHub person keys
        for key, rec in people.items():
            if key.startswith("bcp:"):
                continue
            for nm in rec["names"]:
                self.by_name[common.name_key(nm)].add(key)
        self.info = {common.name_key(r["bcp_name"]): r for r in load_csv(os.path.join(input_dir, "players.csv"))}
        self.overrides = {common.name_key(r["bcp_name"]): r
                          for r in load_csv(os.path.join(input_dir, "identity_overrides.csv"))}

    def link(self, player):
        """(person keys, row of the event's players.csv or {}, override row or {}) of one BCP event player."""
        nk = common.name_key(player["name"])
        row = self.info.get(nk) or {}
        ov = self.overrides.get(nk) or {}
        real = row.get("real_name") or player["name"].replace(" .", "").strip()
        aliases = [a for a in (row.get("aliases") or "").split(";") if a.strip()]
        keys = set()
        if player.get("user_id"):
            keys.add("bcp:" + player["user_id"])
        for nm in [player["name"], real] + aliases:
            for v in name_variants(nm):
                keys |= self.by_name.get(v, set())
        keys |= {k for k in (ov.get("add_keys") or "").split(";") if k}
        keys -= {k for k in (ov.get("remove_keys") or "").split(";") if k}
        return keys, row, ov

    def key_map(self, players, prefix):
        """person key → merged id (prefix + event player id) for all players of an event."""
        km = {}
        for p in players:
            keys, _, _ = self.link(p)
            for k in keys:
                km[k] = prefix + p["id"]
        return km
