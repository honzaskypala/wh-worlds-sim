"""The games and events this project simulates, and where each event keeps its data.

A game (GAMES) says where its history comes from and how the model is set; an event (EVENTS) is one tournament on BCP.
update.py runs every event whose `live` window covers today, each in its own process (docs/operations.md).
Data of an event: data/events/<slug>/ (with --test: data/events/<slug>-test/, uploaded to <remote>-test).
History of a game: data/games/<game>/ (extract_db.py, build_history.py).
"""
import os

from . import common

# World Championships of Warhammer 2026, the same in both player packs: local time in Barcelona (CET, UTC+1),
# round → (start, end). Only the fallback: the BCP round timer wins. (The Sunday table of the PDFs is misaligned;
# these are the consistent reading.)
WCW_2026_SCHEDULE = {
    1: ("2026-12-03T10:00:00+01:00", "2026-12-03T13:00:00+01:00"), 2: ("2026-12-03T14:00:00+01:00", "2026-12-03T17:00:00+01:00"),
    3: ("2026-12-03T17:30:00+01:00", "2026-12-03T20:30:00+01:00"), 4: ("2026-12-04T09:00:00+01:00", "2026-12-04T12:00:00+01:00"),
    5: ("2026-12-04T13:00:00+01:00", "2026-12-04T16:00:00+01:00"), 6: ("2026-12-04T16:30:00+01:00", "2026-12-04T19:30:00+01:00"),
    7: ("2026-12-05T09:00:00+01:00", "2026-12-05T12:00:00+01:00"), 8: ("2026-12-05T13:00:00+01:00", "2026-12-05T16:00:00+01:00"),
    9: ("2026-12-05T16:30:00+01:00", "2026-12-05T19:30:00+01:00"), 10: ("2026-12-06T10:00:00+01:00", "2026-12-06T13:00:00+01:00"),
    11: ("2026-12-06T14:30:00+01:00", "2026-12-06T17:30:00+01:00"),
}
# Age of Sigmar and 40K at the same Worlds (both player packs; the Shadow Rounds are not rounds on BCP)
WCW_2026_BATTLE_SCHEDULE = {
    1: ("2026-12-03T10:00:00+01:00", "2026-12-03T14:00:00+01:00"), 2: ("2026-12-03T15:00:00+01:00", "2026-12-03T19:00:00+01:00"),
    3: ("2026-12-04T09:00:00+01:00", "2026-12-04T13:00:00+01:00"), 4: ("2026-12-04T14:00:00+01:00", "2026-12-04T18:00:00+01:00"),
    5: ("2026-12-05T09:00:00+01:00", "2026-12-05T13:00:00+01:00"), 6: ("2026-12-05T14:00:00+01:00", "2026-12-05T18:00:00+01:00"),
    7: ("2026-12-06T09:00:00+01:00", "2026-12-06T13:00:00+01:00"), 8: ("2026-12-06T14:00:00+01:00", "2026-12-06T18:00:00+01:00"),
}

GAMES = {
    "wu": {
        "name": "Warhammer Underworlds",
        "sources": {"bcp": "Z8rcM0GCLw", "shadeglass": "wh_uw", "championshub": "wh_uw"},
        "edition": "2024-11-16",                   # 2nd edition (Embergard): only its results count
        "stats_url": "https://whstats.com/underworlds/",
        "best_of": 3,
        "draw_base": 0.05,                         # draw probability of an even match (history: 4.2 % of all rounds)
        "params": {"calib": 0.8, "size_exp": 0.3},     # chosen with backtest.py (docs/model.md)
    },
    "kt": {
        "name": "Kill Team",
        "sources": {"bcp": "kQGCslQaL7", "championshub": "kt"},
        "edition": "2024-10-05",                   # KT 2024 (Hivestorm), the edition start Tourney-stats uses
        "stats_url": "https://whstats.com/kill-team/",
        "best_of": 1,
        "draw_base": 0.07,                         # draw probability of an even match (history: 6.0 % of all rounds)
        # no country term, no damping: Worlds 2026 rounds Brier 0.207 (with κ 0.239), Worlds 2025 and the monthly
        # rolling test best at calib 1.0 too (docs/model.md)
        "params": {"calib": 1.0, "size_exp": 0.3, "s_kappa": 0},
    },
    # Age of Sigmar and 40K: development and testing only, no production (decision of the user, 2026-12-08)
    "aos": {
        "name": "Age of Sigmar",
        "sources": {"bcp": "OY8FCPBf6O", "championshub": "aos"},
        "edition": "2024-07-13",                   # 4th edition, the edition start Tourney-stats uses
        "stats_url": "https://whstats.com/age-of-sigmar/",
        "best_of": 1,
        "draw_base": 0.04,                         # history: 3.2 % of all rounds
        # as Kill Team: Worlds 2026 Brier 0.216 at calib 1.0 without κ, 0.221 at best with it (docs/model.md)
        "params": {"calib": 1.0, "size_exp": 0.3, "s_kappa": 0},
    },
    "40k": {
        "name": "Warhammer 40,000",
        "sources": {"bcp": "WGMSzfKFYA", "championshub": "wh40k"},
        "edition": "2023-06-24",                   # 10th edition: 11th (2026-06-20) is too short and changed little
        "stats_url": "https://whstats.com/warhammer-40000/",
        "best_of": 1,
        "draw_base": 0.04,                         # history: 3.7 % of all rounds
        # as Kill Team: Worlds 2026 Brier 0.213 at calib 1.0 without κ, 0.230 at best with it (docs/model.md)
        "params": {"calib": 1.0, "size_exp": 0.3, "s_kappa": 0},
    },
}

# Generalship World Championship Points by placing: [(last place of the band, points)], None = everybody after
WCP_WU_2026 = [(3, None), (16, 4), (32, 3), (50, 2), (None, 1)]       # 1st–3rd: 9 / 8 / 7 (10 − place)
WCP_KT_2026 = [(1, 10), (2, 9), (3, 8), (4, 7), (16, 6), (32, 5), (64, 4), (100, 3), (150, 2), (None, 1)]

EVENTS = {
    "wu-worlds-2026": {
        "game": "wu", "bcp": "FMoT8NY2o9qR", "year": 2026, "place": "Barcelona", "dates": ("2026-12-03", "2026-12-06"),
        "live": ("2026-12-01", "2026-12-07"),      # update.py runs it on these days (inclusive)
        "remote": "/www/wu-worlds-2026", "url": "https://whstats.com/wu-worlds-2026/",
        "group_rounds": 6, "schedule": WCW_2026_SCHEDULE, "wcp": WCP_WU_2026,
        "third_place": "champion",                 # rulespack: 3rd = the semi-final loser to the champion
    },
    "wu-worlds-2025": {                            # Atlanta: history and backtests only (backtest.py, simulate_states.py)
        "game": "wu", "bcp": "IaDn1zzGAq5b", "year": 2025, "place": "Atlanta", "dates": ("2025-11-06", "2025-11-09"),
        "input": "wu-worlds-2026", "group_rounds": 6, "wcp": WCP_WU_2026, "third_place": "champion",
    },
    "kt-worlds-2026": {
        "game": "kt", "bcp": "OCYmsVJfUvMj", "year": 2026, "place": "Barcelona", "dates": ("2026-12-03", "2026-12-06"),
        "live": ("2026-12-01", "2026-12-07"),
        "remote": "/www/kt-worlds-2026", "url": "https://whstats.com/kt-worlds-2026/",
        "group_rounds": 6, "schedule": WCW_2026_SCHEDULE, "wcp": WCP_KT_2026,
        "third_place": "match",                    # BCP 2026: the semi-final losers play each other in the last round
    },
    # development only: never live, no upload except --test
    "aos-worlds-2026": {
        "game": "aos", "bcp": "9E5emIC0LgQo", "year": 2026, "place": "Barcelona", "dates": ("2026-12-03", "2026-12-06"),
        "remote": "/www/aos-worlds-2026", "url": "https://whstats.com/aos-worlds-2026/",
        "group_rounds": 4, "schedule": WCW_2026_BATTLE_SCHEDULE, "wcp": WCP_KT_2026, "third_place": "match",
        "bracket_shadow": 2,                       # Saturday night: the 8 unbeaten → 4 (semi-finals)
    },
    "40k-worlds-2026": {
        "game": "40k", "bcp": "ej81ECrIXoRh", "year": 2026, "place": "Barcelona", "dates": ("2026-12-03", "2026-12-06"),
        "remote": "/www/40k-worlds-2026", "url": "https://whstats.com/40k-worlds-2026/",
        "group_rounds": 4, "schedule": WCW_2026_BATTLE_SCHEDULE, "wcp": WCP_KT_2026, "third_place": "match",
        "group_shadow": 4,                         # Friday night: the top 4 of each group, the 2 winners → bracket
        "bracket_shadow": 2,
    },
}


def wcp(table, place):
    """World Championship Points of a Generalship placing from an event's table."""
    for last, pts in table:
        if last is None or place <= last:
            return 10 - place if pts is None else pts
    return 0


class Event:
    """One event with its game and paths. test=True: its own data folder and upload folder (<slug>-test)."""

    def __init__(self, slug, test=False):
        if slug not in EVENTS:
            raise SystemExit(f"unknown event {slug!r}; known: {', '.join(EVENTS)}")
        self.slug, self.test = slug, test
        self.cfg = EVENTS[slug]
        self.game_code = self.cfg["game"]
        self.game = GAMES[self.game_code]
        self.bcp = self.cfg["bcp"]
        self.name = slug + ("-test" if test else "")
        self.dir = os.path.join(common.DATA, "events", self.name)
        self.remote = self.cfg["remote"] + "-test" if test and self.cfg.get("remote") else self.cfg.get("remote")
        self.history = os.path.join(common.DATA, "games", self.game_code, "history")
        self.input = os.path.join(common.INPUT, self.cfg.get("input", slug))
        self.group_rounds = self.cfg.get("group_rounds", 6)

    def path(self, *parts):
        return os.path.join(self.dir, *parts)

    def input_file(self, name):
        return os.path.join(self.input, name)

    def history_file(self, name):
        return os.path.join(self.history, name)

    def wcp(self, place):
        return wcp(self.cfg["wcp"], place)


def live_slugs(today):
    """Events whose live window covers `today` (ISO date)."""
    return [s for s, c in EVENTS.items() if c.get("live") and c["live"][0] <= today <= c["live"][1]]


def history_dir(game_code):
    return os.path.join(common.DATA, "games", game_code)
