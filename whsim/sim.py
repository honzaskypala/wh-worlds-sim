"""Monte Carlo simulation of the rest of the event (WCW format, docs/event-format.md).

Group stage: rounds 1..G in groups, round 1 tier-seeded (A v D, B v C), then paired by record (random within the
same tournament points, no rematch where possible); a bye counts as a win. Cut: top `cut` of each group by TP,
then Opponent Win %, then random (glory points are not modelled).
Championship Bracket: seeded by group-stage TP, OW %, random; round 1 seed-paired (1 v 32, 16 v 17 …), later rounds
paired within the same bracket record (win path), randomly – as at Worlds 2025. No draws. Places: 1 = 5-0,
2 = loser of the final, 3/4 = semi-final losers (3rd: the one who lost to the champion, or with third_place="match" the
one who won their last-round match against each other), the rest by total TP over the event.
Shadow Rounds (AoS, 40K; not on BCP, not counted in the standings, no draws): group_shadow = the top N of each group
play 1 v N, 2 v N-1 … and the winners go to the bracket; bracket_shadow = after that bracket round the unbeaten play
each other (random pairs) and only the winners stay in the race for the title, the losers play on with the rest.
The game sets the draw rate, the event the WCP table (whsim/events.py).
Real results and published pairings from BCP are always used; only what has not happened yet is simulated.
"""
import multiprocessing
import os
import random
from collections import defaultdict

from .events import WCP_WU_2026, wcp

SEED_ORDER = [1, 32, 16, 17, 8, 25, 9, 24, 4, 29, 13, 20, 5, 28, 12, 21, 2, 31, 15, 18, 7, 26, 10, 23, 3, 30, 14, 19, 6, 27, 11, 22]


def outcome(rng, p, draw_base, draws=True):
    """(score of a, score of b) as tournament points 3/1/0 from a's win probability p (draws counted as half);
    draw_base = the draw probability of an even match."""
    d = draw_base * 4 * p * (1 - p) if draws else 0.0
    u = rng.random()
    if u < p - d / 2:
        return 3, 0
    if u < p + d / 2:
        return 1, 1
    return 0, 3


class Sim:
    def __init__(self, players, pwin, group_rounds=6, bracket_rounds=5, cut=8, draw_base=0.05, third_place="champion",
                 wcp_table=WCP_WU_2026, group_shadow=0, bracket_shadow=0):
        """players: [{id, group, tier}], pwin(a_id, b_id) → probability a beats b; the rest from whsim/events.py."""
        self.draw_base, self.third_place, self.wcp_table = draw_base, third_place, wcp_table
        self.players = [p for p in players if not p.get("dropped")]
        self.ids = [p["id"] for p in self.players]
        self.group = {p["id"]: p["group"] for p in self.players}
        self.tier = {p["id"]: p.get("tier") for p in self.players}
        self.G, self.B, self.cut = group_rounds, bracket_rounds, cut
        self.group_shadow, self.bracket_shadow = group_shadow, bracket_shadow
        self.champ_ids, self.shadow_ids = set(), set()
        self._p = {}
        for a in self.ids:
            for b in self.ids:
                if a != b:
                    self._p[(a, b)] = pwin(a, b)

    # ---- helpers ---------------------------------------------------------------------------------------------------
    def p(self, a, b):
        return self._p.get((a, b), 0.5)

    @staticmethod
    def _ow(pid, opps, tp, played):
        """Opponent win % (wins + draws/2 of the opponents, BCP's metric, byes left out)."""
        # an opponent who dropped out is not in tp (left out of the simulation): counts as the 33 % minimum
        vals = [min(1.0, max(0.33, tp.get(o, 0) / 3 / max(1, played.get(o, 1)))) for o in opps[pid] if o]   # BCP: min. 33 %
        # rounded: equal OW % must tie exactly (the sum's float noise depends on the set's order), ties are random
        return round(sum(vals) / len(vals), 9) if vals else 0.0

    def _pair(self, rng, ids, tp, opps, byes, round_no):
        """Pairs of one group-stage round: tiers in round 1, then by TP (random within equal TP), avoiding rematches."""
        ids = list(ids)
        pairs = []
        bye = None
        if len(ids) % 2:
            cand = [i for i in ids if i not in byes] or ids
            cand.sort(key=lambda i: (tp[i], rng.random()))
            bye = cand[0]
            ids.remove(bye)
        if round_no == 1:
            by_tier = defaultdict(list)
            for i in ids:
                by_tier[self.tier.get(i) or "X"].append(i)
            for t in by_tier.values():
                rng.shuffle(t)
            order = []
            # A v D, B v C: interleave the lists so that adjacent players are from the paired tiers where possible
            a, b, c, d = (by_tier.get(t, []) for t in "ABCD")
            rest = by_tier.get("X", [])
            while a and d:
                order += [a.pop(), d.pop()]
            while b and c:
                order += [b.pop(), c.pop()]
            left = a + b + c + d + rest
            rng.shuffle(left)
            order += left
        else:
            order = sorted(ids, key=lambda i: (-tp[i], rng.random()))
        while order:
            x = order.pop(0)
            j = next((k for k, y in enumerate(order) if y not in opps[x]), 0)
            pairs.append((x, order.pop(j)))
        return pairs, bye

    # ---- one run ---------------------------------------------------------------------------------------------------
    def _wins(self, rng, a, b):
        """A Shadow Round game (no draws): True if a wins."""
        return outcome(rng, self.p(a, b), self.draw_base, draws=False)[0] == 3

    @staticmethod
    def _pair_by_path(rng, ids, bracket_path):
        """Pairs within the same win path (highest first, randomly), a leftover moves down to the next path."""
        by_path = defaultdict(list)
        for i in ids:
            by_path[bracket_path[i]].append(i)
        pairs, left = [], []
        for path in sorted(by_path, reverse=True):
            grp = by_path[path] + left
            rng.shuffle(grp)
            while len(grp) >= 2:
                pairs.append((grp.pop(), grp.pop(), None))
            left = grp
        return pairs

    def run(self, rng, results, pending):
        """results: {round: [(a, b or None, tp_a, tp_b)]} played; pending: {round: [(a, b)]} published, unplayed."""
        tp = dict.fromkeys(self.ids, 0)
        played = dict.fromkeys(self.ids, 0)
        opps = {i: set() for i in self.ids}
        byes = set()
        bracket_wins, bracket_path, bracket_lost_to = {}, {}, {}

        def record(a, b, sa, sb):
            if a in tp:
                tp[a] += sa
                played[a] += 1
            if b is None:
                byes.add(a)
                return
            if b in tp:
                tp[b] += sb
                played[b] += 1
            opps.setdefault(a, set()).add(b)
            opps.setdefault(b, set()).add(a)

        # group stage
        for r in range(1, self.G + 1):
            if r in results and not pending.get(r):
                for a, b, sa, sb in results[r]:
                    record(a, b, sa, sb)
                continue
            done = {(a, b) for a, b, _, _ in results.get(r, [])}
            for a, b, sa, sb in results.get(r, []):
                record(a, b, sa, sb)
            if r in pending or r in results:
                for a, b in pending.get(r, []):
                    if (a, b) in done or a not in tp or b not in tp:
                        continue
                    sa, sb = outcome(rng, self.p(a, b), self.draw_base)
                    record(a, b, sa, sb)
                continue
            for g in {self.group[i] for i in self.ids}:
                members = [i for i in self.ids if self.group[i] == g]
                pairs, bye = self._pair(rng, members, tp, opps, byes, r)
                if bye:
                    record(bye, None, 3, 0)
                for a, b in pairs:
                    sa, sb = outcome(rng, self.p(a, b), self.draw_base)
                    record(a, b, sa, sb)

        # the cut and the seeds
        ow = {i: self._ow(i, opps, tp, played) for i in self.ids}
        key = {i: (tp[i], ow[i], rng.random()) for i in self.ids}
        group_place = {}
        champ = []
        cut_wins = {}                            # group → wins of its last qualifier
        for g in {self.group[i] for i in self.ids}:
            members = sorted((i for i in self.ids if self.group[i] == g), key=lambda i: key[i], reverse=True)
            for k, i in enumerate(members):
                group_place[i] = k + 1
            qual = members[:self.group_shadow or self.cut]
            cut_wins[g] = tp[qual[-1]] / 3
            if self.group_shadow:                # 1 v N, 2 v N-1 …: the winners go through
                qual = [a if self._wins(rng, a, b) else b for a, b in zip(qual[:len(qual) // 2], reversed(qual))]
            champ += qual
        group_tp = dict(tp)
        if self.champ_ids:                       # the real Championship Bracket (BCP pod 1 of the bracket rounds)
            champ = [i for i in self.ids if i in self.champ_ids]
        seeds = sorted(champ, key=lambda i: key[i], reverse=True)

        # championship bracket
        for i in seeds:
            bracket_wins[i], bracket_path[i] = 0, ""
        contenders, shadow_out = None, set()     # after the bracket Shadow Round: who can still win the title
        for br in range(1, self.B + 1):
            if self.bracket_shadow and br == self.bracket_shadow + 1:
                alive = [i for i in seeds if "L" not in bracket_path[i]]
                if self.shadow_ids:              # the real winners (BCP pod 1 of the next round)
                    contenders = set(alive) & self.shadow_ids
                else:
                    rng.shuffle(alive)
                    contenders = {a if self._wins(rng, a, b) else b for a, b in zip(alive[::2], alive[1::2])}
                shadow_out = set(alive) - contenders
            r = self.G + br
            known = results.get(r, []) + [(a, b, None, None) for a, b in pending.get(r, [])]
            known = [x for x in known if x[0] in bracket_wins and x[1] in bracket_wins]
            if known:
                pairs = [(a, b, sa) for a, b, sa, _ in known]
            elif br == 1:
                order = [seeds[s - 1] for s in SEED_ORDER if s <= len(seeds)]
                pairs = [(order[k], order[k + 1], None) for k in range(0, len(order) - 1, 2)]
            elif contenders is None:
                pairs = self._pair_by_path(rng, seeds, bracket_path)
            else:
                pairs = (self._pair_by_path(rng, [i for i in seeds if i in contenders], bracket_path)
                         + self._pair_by_path(rng, [i for i in seeds if i not in contenders], bracket_path))
            for a, b, sa in pairs:
                if sa is None:
                    sa, _ = outcome(rng, self.p(a, b), self.draw_base, draws=False)
                win, lose = (a, b) if sa >= 3 else (b, a)
                bracket_wins[win] += 1
                bracket_path[win] += "W"
                bracket_path[lose] += "L"
                tp[win] += 3
                if bracket_path[lose].count("L") == 1 and bracket_path[lose].endswith("L") and lose not in shadow_out:
                    bracket_lost_to[lose] = (win, br)

        # final places of the championship bracket
        unbeaten = [i for i in seeds if "L" not in bracket_path[i] and i not in shadow_out]
        place = {}
        if unbeaten and len(bracket_path[unbeaten[0]]) == self.B:
            champion = unbeaten[0]
            place[champion] = 1
            finalist = next((i for i, (w, br) in bracket_lost_to.items() if w == champion and br == self.B), None)
            semis = [i for i, (w, br) in bracket_lost_to.items() if br == self.B - 1]
            if finalist:
                place[finalist] = 2
            if self.third_place == "match":           # the semi-final losers play each other in the last round
                semis.sort(key=lambda i: 0 if bracket_path[i].endswith("W") else 1)
            else:
                semis.sort(key=lambda i: 0 if bracket_lost_to[i][0] == champion else 1)
            for k, i in enumerate(semis[:2]):
                place[i] = 3 + k
        rest = sorted((i for i in seeds if i not in place), key=lambda i: (tp[i], ow[i], rng.random()), reverse=True)
        for i in rest:
            place[i] = len(place) + 1

        # World Bracket: the others play the same rounds, paired by record (sub-groups by group-stage wins)
        world = [i for i in self.ids if i not in bracket_wins]
        wset = set(world)
        for br in range(1, self.B + 1):
            r = self.G + br
            known = [(a, b, sa, sb) for a, b, sa, sb in results.get(r, []) if a in wset and (b is None or b in wset)]
            known += [(a, b, None, None) for a, b in pending.get(r, []) if a in wset and b in wset]
            if known:
                pairs = known
            else:
                order = sorted(world, key=lambda i: (-tp[i], rng.random()))
                if len(order) % 2:
                    tp[order.pop()] += 3                         # bye
                pairs = [(order[k], order[k + 1], None, None) for k in range(0, len(order) - 1, 2)]
            for a, b, sa, sb in pairs:
                if b is None:
                    tp[a] += 3
                    continue
                if sa is None:
                    sa, sb = outcome(rng, self.p(a, b), self.draw_base)
                tp[a] += sa
                tp[b] += sb
        for i in sorted(world, key=lambda i: (tp[i], ow[i], rng.random()), reverse=True):
            place[i] = len(place) + 1
        return {"cut_wins": cut_wins, "group_tp": group_tp, "group_place": group_place, "champ": set(champ), "place": place,
                "bracket_wins": bracket_wins}

    # ---- many runs -------------------------------------------------------------------------------------------------
    def _accumulate(self, results, pending, n, seed):
        """n runs with their own random stream; returns the summed counters per player."""
        rng = random.Random(seed)
        acc = {i: defaultdict(float) for i in self.ids}
        for _ in range(n):
            o = self.run(rng, results, pending)
            for i in self.ids:
                a = acc[i]
                a["group_wins"] += o["group_tp"][i] / 3
                a["cut_wins"] += o["cut_wins"][self.group[i]]
                if i in o["champ"]:
                    a["bracket"] += 1
                pl = o["place"][i]
                a["place_sum"] += pl
                a["top10"] += pl <= 10
                a["top4"] += pl <= 4
                a["final"] += pl <= 2
                a["title"] += pl == 1
                a["wcp"] += wcp(self.wcp_table, pl)
                a["gp_sum"] += o["group_place"][i]
        return {i: dict(a) for i, a in acc.items()}

    def simulate(self, results, pending, n=5000, seed=1, champ_ids=None, workers=None, shadow_ids=None):
        """results: {round: [(a, b or None, tp_a, tp_b)]}, pending: {round: [(a, b)]}, champ_ids: the real
        Championship Bracket once BCP has it, shadow_ids: the real winners of the bracket Shadow Round.
        The runs are split over worker processes (default: all cores)."""
        self.champ_ids = set(champ_ids or ())
        self.shadow_ids = set(shadow_ids or ())
        workers = max(1, min(workers or os.cpu_count() or 1, n))
        sizes = [n // workers + (k < n % workers) for k in range(workers)]
        if workers == 1:
            parts = [self._accumulate(results, pending, n, seed)]
        else:
            global _JOB
            _JOB = (self, results, pending)  # inherited by the forked workers, nothing is pickled
            with multiprocessing.get_context("fork").Pool(workers) as pool:
                parts = pool.starmap(_worker, [(sz, seed * 1000 + k) for k, sz in enumerate(sizes)])
        acc = {i: defaultdict(float) for i in self.ids}
        for part in parts:
            for i, counters in part.items():
                for key, v in counters.items():
                    acc[i][key] += v
        out = {}
        for i, a in acc.items():
            out[i] = {"p_bracket": a["bracket"] / n, "exp_group_wins": a["group_wins"] / n,
                      "p_title": a["title"] / n, "p_final": a["final"] / n, "p_top4": a["top4"] / n,
                      "p_top10": a["top10"] / n, "exp_place": a["place_sum"] / n, "exp_group_place": a["gp_sum"] / n,
                      "exp_wcp": a["wcp"] / n, "cut_wins": a["cut_wins"] / n}
        return out


_JOB = None


def _worker(n, seed):
    sim, results, pending = _JOB
    return sim._accumulate(results, pending, n, seed)
