"""Strength model: a Bradley–Terry (logistic) model of round results with priors (shrinkage).

    logit P(A beats B) = (κ_cA + θ_A + δ_A,wA + ω_wA) − (κ_cB + θ_B + δ_B,wB + ω_wB) + μ_wA,wB

κ   strength of the player's country scene  prior N(0, s_kappa²) – learnt from games between players of different
    countries (in local games it cancels out); without it a player who wins 85 % in a weak scene would rank above
    one who wins 60 % in a very strong one; s_kappa 0 switches it off (Kill Team: the travellers who make the
    cross-country games are not typical of their scene, κ made the Worlds 2026 predictions worse)
θ   player skill relative to the scene  prior N(0, s_theta²)  – few results stay near the scene average (sample size)
δ   player's skill with one warband   prior N(0, s_delta²)  – the Worlds warband counts extra
ω   warband strength                  prior N(0, s_omega²)
μ   warband matchup (antisymmetric)   prior N(0, s_mu²)

Recency: a result of age t days weighs 0.5^(t / half-life) – a short half-life for the warband terms (the meta
moves), a long one for the player terms (skill is stable). The two blocks are fitted in turn (each one a weighted
MAP fit with the other block fixed), one Newton step per parameter and sweep.
ChampionsHub and older BCP events have only each player's W/D/L: those results count as games against the average
strength of the other players of the same event (refreshed every sweep), with a lower weight.
"""
import math
import os
import pickle
from datetime import date

DEFAULTS = {
    "hl_skill": 365.0, "hl_meta": 150.0,
    "s_theta": 0.6, "s_delta": 0.3, "s_omega": 0.35, "s_mu": 0.25, "s_kappa": 0.5,
    "field_weight": 0.6, "sweeps": 60,
    # predictions are made less extreme (logit × calib): Worlds is a field of strong players, its rounds are closer
    # than the history's (backtest on Worlds 2025: best 0.6, Brier 0.243 vs 0.250 of a coin flip)
    "calib": 1.0,
    # bigger events tell more (local minis are often for trying warbands): weight × (players / 16) ^ size_exp,
    # limited to 0.4 … 2
    "size_exp": 0.0,
}
ELO = 400 / math.log(10)          # logit → Elo-like rating points (1500 = average)


def _sig(z):
    if z < -30:
        return 0.0
    if z > 30:
        return 1.0
    return 1.0 / (1.0 + math.exp(-z))


def _age(d, today):
    return max(0, (today - date(int(d[:4]), int(d[5:7]), int(d[8:10]))).days)


class Model:
    def __init__(self, params=None):
        self.p = dict(DEFAULTS, **(params or {}))
        self.theta, self.delta, self.omega, self.mu, self.kappa = {}, {}, {}, {}, {}
        self.country = {}            # player → country (scene)
        self.theta_h = {}            # curvature (information) of θ: sd ≈ 1 / sqrt(h)
        self.n = {}                  # effective number of results per player

    # ---- warm start ----------------------------------------------------------------------------------------------
    TERMS = ("theta", "delta", "omega", "mu", "kappa")

    def save_state(self, path, signature):
        """The fitted terms, so that the next fit on almost the same data can start from them."""
        tmp = path + ".tmp"
        with open(tmp, "wb") as fh:
            pickle.dump({"signature": signature, **{t: getattr(self, t) for t in self.TERMS}}, fh)
        os.replace(tmp, path)

    def warm_start(self, path, signature):
        """Start from a saved fit with the same signature; True when it did."""
        try:
            with open(path, "rb") as fh:
                st = pickle.load(fh)
        except (OSError, pickle.PickleError, EOFError):
            return False
        if st.get("signature") != signature:
            return False
        for t in self.TERMS:
            setattr(self, t, st[t])
        return True

    # ---- fitting -------------------------------------------------------------------------------------------------
    def fit(self, games, aggregates=(), key_map=None, today=None, live=(), country=None):
        """games: [{d, a, b, wa, wb, s}], aggregates: [{d, p, w, W, D, L}], key_map: person key → merged id,
        live: games of the running event (same shape, weight 1), country: player (merged id) → country."""
        km = key_map or {}
        self.country = dict(country or {})
        today = today or date.today()
        P = self.p
        rows = []           # (a, b, wa, wb, y, w_skill, w_meta, field event or None)
        size = {}
        for g in games:
            size.setdefault((g.get("src"), g.get("ev")), set()).update((g["a"], g["b"]))
        for a in aggregates:
            size[(a.get("src"), a.get("ev"))] = set(range(a.get("n") or 8))

        def sw(src, ev):
            if not P["size_exp"]:
                return 1.0
            n = len(size.get((src, ev), ())) or 16
            return max(0.4, min(2.0, (n / 16) ** P["size_exp"]))
        for g in list(games) + list(live):
            age = _age(g["d"], today)
            s = sw(g.get("src"), g.get("ev")) if g.get("ev") else 1.0
            rows.append((km.get(g["a"], g["a"]), km.get(g["b"], g["b"]), g.get("wa"), g.get("wb"), g["s"],
                         s * 0.5 ** (age / P["hl_skill"]), s * 0.5 ** (age / P["hl_meta"]), None))
        self.fields = {}    # event → [(player, warband)]
        for a in aggregates:
            age = _age(a["d"], today)
            k = km.get(a["p"], a["p"])
            ev = a["src"] + ":" + a["ev"]
            self.fields.setdefault(ev, []).append((k, a.get("w")))
            s = P["field_weight"] * sw(a["src"], a["ev"])
            for y, cnt in ((1.0, a["W"]), (0.5, a["D"]), (0.0, a["L"])):
                for _ in range(cnt):
                    rows.append((k, None, a.get("w"), None, y, s * 0.5 ** (age / P["hl_skill"]),
                                 s * 0.5 ** (age / P["hl_meta"]), ev))
        self.rows = rows
        self._field = {}
        for _ in range(int(P["sweeps"])):
            self._update_fields()
            self._sweep(rows, block="player")
            self._sweep(rows, block="meta")
        self._update_fields()
        self._sweep(rows, block="player", final=True)
        return self

    def _update_fields(self):
        """Sum and size of each W/D/L-only event's field strength (an opponent = the average of the others)."""
        self._field = {}
        for ev, members in self.fields.items():
            self._field[ev] = (sum(self.strength(k, w) for k, w in members), len(members))

    def _k(self, pid):
        return self.kappa.get(self.country.get(pid), 0.0)

    def _z(self, a, b, wa, wb, ev=None):
        z = self._k(a) + self.theta.get(a, 0.0) + self.delta.get((a, wa), 0.0) + self.omega.get(wa, 0.0)
        if b is not None:
            z -= self._k(b) + self.theta.get(b, 0.0) + self.delta.get((b, wb), 0.0)
        elif ev is not None:
            total, n = self._field.get(ev, (0.0, 1))
            own = self.strength(a, wa)
            return z - (total - own) / max(1, n - 1)
        z -= self.omega.get(wb, 0.0)
        return z + self.matchup(wa, wb)

    def matchup(self, wa, wb):
        if not wa or not wb or wa == wb:
            return 0.0
        return self.mu.get((wa, wb), 0.0) if wa < wb else -self.mu.get((wb, wa), 0.0)

    def _sweep(self, rows, block, final=False):
        P = self.p
        g1, h1, g2, h2, g3, h3 = {}, {}, {}, {}, {}, {}
        n = {}
        for a, b, wa, wb, y, ws, wm, ev in rows:
            p = _sig(self._z(a, b, wa, wb, ev))
            v = p * (1 - p)
            r = y - p
            if block == "player":
                w = ws
                if b is not None:
                    ca, cb = self.country.get(a), self.country.get(b)
                    if ca and cb and ca != cb:                 # only games between scenes tell their strength
                        for c, sgn in ((ca, 1), (cb, -1)):
                            g3[c] = g3.get(c, 0.0) + sgn * w * r
                            h3[c] = h3.get(c, 0.0) + w * v
                for k, sgn, wk in ((a, 1, wa), (b, -1, wb)):
                    if k is None:
                        continue
                    g1[k] = g1.get(k, 0.0) + sgn * w * r
                    h1[k] = h1.get(k, 0.0) + w * v
                    n[k] = n.get(k, 0.0) + w
                    if wk:
                        g2[(k, wk)] = g2.get((k, wk), 0.0) + sgn * w * r
                        h2[(k, wk)] = h2.get((k, wk), 0.0) + w * v
            else:
                w = wm
                for wk, sgn in ((wa, 1), (wb, -1)):
                    if wk:
                        g1[wk] = g1.get(wk, 0.0) + sgn * w * r
                        h1[wk] = h1.get(wk, 0.0) + w * v
                if wa and wb and wa != wb:
                    key, sgn = ((wa, wb), 1) if wa < wb else ((wb, wa), -1)
                    g2[key] = g2.get(key, 0.0) + sgn * w * r
                    h2[key] = h2.get(key, 0.0) + w * v
        if block == "player":
            self._newton(self.theta, g1, h1, P["s_theta"])
            self._newton(self.delta, g2, h2, P["s_delta"])
            if P["s_kappa"]:
                self._newton(self.kappa, g3, h3, P["s_kappa"])
            if final:
                self.theta_h = {k: h1[k] + 1 / P["s_theta"] ** 2 for k in h1}
                self.n = n
        else:
            self._newton(self.omega, g1, h1, P["s_omega"])
            self._newton(self.mu, g2, h2, P["s_mu"])

    @staticmethod
    def _newton(x, g, h, sigma):
        prec = 1 / sigma ** 2
        for k in g:
            cur = x.get(k, 0.0)
            step = (g[k] - cur * prec) / (h[k] + prec)
            x[k] = cur + max(-1.0, min(1.0, step))

    # ---- prediction ----------------------------------------------------------------------------------------------
    def strength(self, pid, warband):
        """Total strength of a player with a warband (logit units, 0 = average player with an average warband)."""
        return self._k(pid) + self.theta.get(pid, 0.0) + self.delta.get((pid, warband), 0.0) + self.omega.get(warband, 0.0)

    def p_win(self, a, wa, b, wb):
        """Probability that a beats b in one round (draws counted as half)."""
        return _sig(self.p["calib"] * (self.strength(a, wa) - self.strength(b, wb) + self.matchup(wa, wb)))

    def theta_sd(self, pid):
        return 1 / math.sqrt(self.theta_h.get(pid, 1 / self.p["s_theta"] ** 2))


def rating(logit):
    return round(1500 + ELO * logit)
