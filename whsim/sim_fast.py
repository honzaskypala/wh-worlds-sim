"""Numba version of whsim/sim.py : the same rules, compiled, runs on threads.

The runs are split into CHUNKS fixed chunks, each with its own seed, so one seed gives the same numbers on any machine
and with any number of threads. The random stream differs from sim.py, so the numbers agree with it only within the
Monte Carlo error. Players are indices: 0..n-1 are the simulated players, n.. are "ghosts" (dropped players that only
appear in results or pairings: their TP stays 0, so they count as the 33 % minimum in Opponent Win %).
"""
import numpy as np
from numba import get_num_threads, njit, prange, set_num_threads

from .sim import SEED_ORDER

CHUNKS = 64
TIERS = {"A": 0, "B": 1, "C": 2, "D": 3}         # anything else: 4 (no tier)


# ---- small helpers -------------------------------------------------------------------------------------------------
@njit(cache=True)
def _wcp(place, wcp_last, wcp_pts):
    """events.wcp() on arrays: last place of each band (-1 = everybody after), points (-1 = 10 − place)."""
    for k in range(len(wcp_last)):
        if wcp_last[k] < 0 or place <= wcp_last[k]:
            return 10 - place if wcp_pts[k] < 0 else wcp_pts[k]
    return 0


@njit(cache=True)
def _outcome(p, draws, draw_base):
    d = draw_base * 4 * p * (1 - p) if draws else 0.0
    u = np.random.random()
    if u < p - d / 2:
        return 3, 0
    if u < p + d / 2:
        return 1, 1
    return 0, 3


@njit(cache=True)
def _record(a, b, sa, sb, n, tp, played, opp, bye):
    if a < n:
        tp[a] += sa
        played[a] += 1
    if b < 0:
        bye[a] = True
        return
    if b < n:
        tp[b] += sb
        played[b] += 1
    opp[a, b] = True
    opp[b, a] = True


@njit(cache=True)
def _greater(i, j, tp, ow, r):
    """(tp, ow, r) of i > that of j."""
    if tp[i] != tp[j]:
        return tp[i] > tp[j]
    if ow[i] != ow[j]:
        return ow[i] > ow[j]
    return r[i] > r[j]


@njit(cache=True)
def _sort_desc(x, tp, ow, r):
    """Stable insertion sort of the players x by (tp, ow, r), highest first."""
    for k in range(1, len(x)):
        v = x[k]
        j = k - 1
        while j >= 0 and _greater(v, x[j], tp, ow, r):
            x[j + 1] = x[j]
            j -= 1
        x[j + 1] = v


@njit(cache=True)
def _by_record(x, tp):
    """x sorted by TP, highest first, random among equal TP."""
    keys = np.empty(len(x))
    for k in range(len(x)):
        keys[k] = -tp[x[k]] + np.random.random()    # TP are integers, the random part never crosses them
    return x[np.argsort(keys)]


@njit(cache=True)
def _path_greater(i, j, plen, pbits):
    """Bracket path of i > that of j, compared as strings of W/L (W > L, a prefix is smaller)."""
    for k in range(min(plen[i], plen[j])):
        ci = (pbits[i] >> k) & 1
        cj = (pbits[j] >> k) & 1
        if ci != cj:
            return ci > cj
    return plen[i] > plen[j]


# ---- group stage ---------------------------------------------------------------------------------------------------
@njit(cache=True)
def _pair_by_path(ids, plen, pbits, pa, pb, psa, npairs):
    """Pairs within the same win path (highest first, randomly), a leftover moves down; appended at npairs."""
    srt = ids.copy()
    ns = len(srt)
    for k in range(1, ns):                          # stable sort by path, highest first
        v = srt[k]
        j = k - 1
        while j >= 0 and _path_greater(v, srt[j], plen, pbits):
            srt[j + 1] = srt[j]
            j -= 1
        srt[j + 1] = v
    left = -1
    s = 0
    while s < ns:
        e = s + 1
        while e < ns and plen[srt[e]] == plen[srt[s]] and pbits[srt[e]] == pbits[srt[s]]:
            e += 1
        grp = np.empty(e - s + (1 if left >= 0 else 0), np.int64)
        grp[:e - s] = srt[s:e]
        if left >= 0:
            grp[e - s] = left
        np.random.shuffle(grp)
        L = len(grp)
        while L >= 2:
            pa[npairs], pb[npairs], psa[npairs] = grp[L - 1], grp[L - 2], -1
            npairs += 1
            L -= 2
        left = grp[0] if L == 1 else -1
        s = e
    return npairs


@njit(cache=True)
def _play_group(members, r, tier, P, n, tp, played, opp, bye, draw_base):
    """Pairs one group for round r (tiers in round 1, then by TP avoiding rematches) and plays it."""
    m = members.copy()
    b = -1
    if len(m) % 2:
        anyfree = False
        for i in m:
            if not bye[i]:
                anyfree = True
                break
        best, cnt = 1 << 30, 0
        for i in m:
            if anyfree and bye[i]:
                continue
            if tp[i] < best:
                best, cnt = tp[i], 1
            elif tp[i] == best:
                cnt += 1
        pick = np.random.randint(cnt)
        for i in m:
            if anyfree and bye[i]:
                continue
            if tp[i] == best:
                if pick == 0:
                    b = i
                    break
                pick -= 1
        m = m[m != b]
    if r == 1:
        t = tier[m]
        a_, b_, c_, d_, x_ = m[t == 0], m[t == 1], m[t == 2], m[t == 3], m[t == 4]
        for arr in (a_, b_, c_, d_, x_):
            np.random.shuffle(arr)
        ka, kb = min(len(a_), len(d_)), min(len(b_), len(c_))
        order = np.empty(len(m), np.int64)
        k = 0
        for i in range(ka):
            order[k], order[k + 1] = a_[i], d_[i]
            k += 2
        for i in range(kb):
            order[k], order[k + 1] = b_[i], c_[i]
            k += 2
        left = np.concatenate((a_[ka:], b_[kb:], c_[kb:], d_[ka:], x_))
        np.random.shuffle(left)
        order[k:] = left
    else:
        order = _by_record(m, tp)
    if b >= 0:
        _record(b, -1, 3, 0, n, tp, played, opp, bye)
    used = np.zeros(len(order), np.bool_)
    for s in range(len(order)):
        if used[s]:
            continue
        used[s] = True
        x = order[s]
        first, pick = -1, -1
        for t in range(s + 1, len(order)):
            if used[t]:
                continue
            if first < 0:
                first = t
            if not opp[x, order[t]]:
                pick = t
                break
        if pick < 0:
            pick = first
        if pick < 0:
            break
        used[pick] = True
        y = order[pick]
        sa, sb = _outcome(P[x, y], True, draw_base)
        _record(x, y, sa, sb, n, tp, played, opp, bye)


# ---- one run -------------------------------------------------------------------------------------------------------
@njit(cache=True)
def _run(acc, n, M, P, group, ngroups, gm_off, gm_idx, tier, G, B, cut, rmode, res_off, res_a, res_b, res_sa, res_sb,
         pen_off, pen_a, pen_b, kn_off, kn_a, kn_b, kn_sa, kn_sb, use_champ, champ_mask, seed_order, draw_base,
         third_match, wcp_last, wcp_pts, gshadow, bshadow, use_shadow, shadow_mask):
    tp = np.zeros(M, np.int64)
    played = np.zeros(M, np.int64)
    opp = np.zeros((M, M), np.bool_)
    bye = np.zeros(M, np.bool_)

    # group stage
    for r in range(1, G + 1):
        for k in range(res_off[r], res_off[r + 1]):
            _record(res_a[k], res_b[k], res_sa[k], res_sb[k], n, tp, played, opp, bye)
        if rmode[r] == 0:
            continue
        if rmode[r] == 1:
            for k in range(pen_off[r], pen_off[r + 1]):
                a, b = pen_a[k], pen_b[k]
                sa, sb = _outcome(P[a, b], True, draw_base)
                _record(a, b, sa, sb, n, tp, played, opp, bye)
            continue
        for g in range(ngroups):
            _play_group(gm_idx[gm_off[g]:gm_off[g + 1]], r, tier, P, n, tp, played, opp, bye, draw_base)

    # the cut and the seeds
    ow = np.zeros(n)
    for i in range(n):
        tot, c = 0.0, 0
        for o in range(M):
            if opp[i, o]:
                tot += min(1.0, max(0.33, tp[o] / 3 / max(1, played[o])))
                c += 1
        ow[i] = np.round(tot / c, 9) if c else 0.0    # as sim.py: equal OW % tie exactly
    kr = np.random.random(n)
    gplace = np.zeros(n, np.int64)
    champ = np.zeros(n, np.bool_)
    cutw = np.zeros(ngroups)
    for g in range(ngroups):
        mem = gm_idx[gm_off[g]:gm_off[g + 1]].copy()
        _sort_desc(mem, tp, ow, kr)
        for k in range(len(mem)):
            gplace[mem[k]] = k + 1
        c = min(gshadow if gshadow > 0 else cut, len(mem))
        cutw[g] = tp[mem[c - 1]] / 3
        if gshadow > 0:                              # 1 v N, 2 v N-1 …: the winners go through
            for k in range(c // 2):
                a, b = mem[k], mem[c - 1 - k]
                sa, _ = _outcome(P[a, b], False, draw_base)
                champ[a if sa == 3 else b] = True
        else:
            for k in range(c):
                champ[mem[k]] = True
    group_tp = tp[:n].copy()
    if use_champ:
        champ = champ_mask.copy()
    seeds = np.nonzero(champ)[0]
    _sort_desc(seeds, tp, ow, kr)
    ns = len(seeds)

    # championship bracket
    is_seed = np.zeros(M, np.bool_)
    for i in seeds:
        is_seed[i] = True
    plen = np.zeros(n, np.int64)
    pbits = np.zeros(n, np.int64)
    losses = np.zeros(n, np.int64)
    lost_w = np.full(n, -1, np.int64)
    lost_br = np.zeros(n, np.int64)
    lorder = np.empty(n, np.int64)
    nl = 0
    pa = np.empty(M, np.int64)
    pb = np.empty(M, np.int64)
    psa = np.empty(M, np.int64)
    cont = np.zeros(n, np.bool_)                     # after the bracket Shadow Round: who can still win the title
    sout = np.zeros(n, np.bool_)                     # lost the bracket Shadow Round
    split = False
    for br in range(1, B + 1):
        if bshadow > 0 and br == bshadow + 1:
            split = True
            alive = seeds[losses[seeds] == 0].copy()
            if use_shadow:                           # the real winners (BCP pod 1 of the next round)
                for i in alive:
                    cont[i] = shadow_mask[i]
            else:
                np.random.shuffle(alive)
                for k in range(0, len(alive) - 1, 2):
                    a, b = alive[k], alive[k + 1]
                    sa, _ = _outcome(P[a, b], False, draw_base)
                    cont[a if sa == 3 else b] = True
            for i in alive:
                sout[i] = not cont[i]
        npairs = 0
        for k in range(kn_off[br], kn_off[br + 1]):
            a, b = kn_a[k], kn_b[k]
            if b >= 0 and is_seed[a] and is_seed[b]:
                pa[npairs], pb[npairs], psa[npairs] = a, b, kn_sa[k]
                npairs += 1
        if npairs == 0:
            if br == 1:
                order = np.empty(ns, np.int64)
                L = 0
                for s in seed_order:
                    if s <= ns:
                        order[L] = seeds[s - 1]
                        L += 1
                for k in range(0, L - 1, 2):
                    pa[npairs], pb[npairs], psa[npairs] = order[k], order[k + 1], -1
                    npairs += 1
            elif split:
                inc = cont[seeds]
                npairs = _pair_by_path(seeds[inc], plen, pbits, pa, pb, psa, npairs)
                npairs = _pair_by_path(seeds[~inc], plen, pbits, pa, pb, psa, npairs)
            else:
                npairs = _pair_by_path(seeds, plen, pbits, pa, pb, psa, npairs)
        for k in range(npairs):
            a, b, sa = pa[k], pb[k], psa[k]
            if sa < 0:
                sa, _ = _outcome(P[a, b], False, draw_base)
            w, l = (a, b) if sa >= 3 else (b, a)
            pbits[w] |= 1 << plen[w]
            plen[w] += 1
            plen[l] += 1
            tp[w] += 3
            if losses[l] == 0 and not sout[l]:
                lost_w[l], lost_br[l] = w, br
                lorder[nl] = l
                nl += 1
            losses[l] += 1

    # final places of the championship bracket
    place = np.zeros(n, np.int64)
    cnt = 0
    champion = -1
    for i in seeds:
        if losses[i] == 0 and not sout[i]:
            champion = i
            break
    if champion >= 0 and plen[champion] == B:
        place[champion] = 1
        cnt = 1
        for t in range(nl):
            l = lorder[t]
            if lost_w[l] == champion and lost_br[l] == B:
                place[l] = 2
                cnt += 1
                break
        k = 0
        # 3rd: the semi-final loser who won the last round (third_match) or who lost to the champion
        for want in (True, False):
            for t in range(nl):
                l = lorder[t]
                first = (losses[l] == 1) if third_match else (lost_w[l] == champion)
                if lost_br[l] == B - 1 and first == want and k < 2:
                    place[l] = 3 + k
                    k += 1
                    cnt += 1
    rest = seeds[place[seeds] == 0].copy()
    rr = np.random.random(n)
    _sort_desc(rest, tp, ow, rr)
    for i in rest:
        cnt += 1
        place[i] = cnt

    # World Bracket
    inw = np.zeros(M, np.bool_)
    for i in range(n):
        inw[i] = not is_seed[i]
    world = np.nonzero(inw[:n])[0]
    for br in range(1, B + 1):
        found = False
        for k in range(kn_off[br], kn_off[br + 1]):
            a, b = kn_a[k], kn_b[k]
            if inw[a] and (b < 0 or inw[b]):
                found = True
                if b < 0:
                    tp[a] += 3
                    continue
                sa, sb = kn_sa[k], kn_sb[k]
                if sa < 0:
                    sa, sb = _outcome(P[a, b], True, draw_base)
                tp[a] += sa
                tp[b] += sb
        if found:
            continue
        order = _by_record(world, tp)
        L = len(order)
        if L % 2:
            tp[order[L - 1]] += 3
            L -= 1
        for k in range(0, L, 2):
            a, b = order[k], order[k + 1]
            sa, sb = _outcome(P[a, b], True, draw_base)
            tp[a] += sa
            tp[b] += sb
    w2 = world.copy()
    rr = np.random.random(n)
    _sort_desc(w2, tp, ow, rr)
    for i in w2:
        cnt += 1
        place[i] = cnt

    # counters
    for i in range(n):
        pl = place[i]
        acc[i, 0] += group_tp[i] / 3
        acc[i, 1] += cutw[group[i]]
        acc[i, 2] += champ[i]
        acc[i, 3] += pl
        acc[i, 4] += pl <= 10
        acc[i, 5] += pl <= 4
        acc[i, 6] += pl <= 2
        acc[i, 7] += pl == 1
        acc[i, 8] += _wcp(pl, wcp_last, wcp_pts)
        acc[i, 9] += gplace[i]


@njit(parallel=True, cache=True)
def _simulate(nruns, seed, chunks, n, M, P, group, ngroups, gm_off, gm_idx, tier, G, B, cut, rmode, res_off, res_a,
              res_b, res_sa, res_sb, pen_off, pen_a, pen_b, kn_off, kn_a, kn_b, kn_sa, kn_sb, use_champ, champ_mask,
              seed_order, draw_base, third_match, wcp_last, wcp_pts, gshadow, bshadow, use_shadow, shadow_mask):
    acc = np.zeros((chunks, n, 10))
    for c in prange(chunks):
        np.random.seed(seed * 1000 + c)
        for _ in range(nruns // chunks + (1 if c < nruns % chunks else 0)):
            _run(acc[c], n, M, P, group, ngroups, gm_off, gm_idx, tier, G, B, cut, rmode, res_off, res_a, res_b,
                 res_sa, res_sb, pen_off, pen_a, pen_b, kn_off, kn_a, kn_b, kn_sa, kn_sb, use_champ, champ_mask,
                 seed_order, draw_base, third_match, wcp_last, wcp_pts, gshadow, bshadow, use_shadow, shadow_mask)
    return acc.sum(axis=0)


# ---- entry point ---------------------------------------------------------------------------------------------------
def simulate(s, results, pending, n=5000, seed=1, champ_ids=None, threads=None, shadow_ids=None):
    """Same inputs and output as sim.Sim.simulate; s is a sim.Sim. threads: default all cores."""
    ids = s.ids
    idx = {pid: k for k, pid in enumerate(ids)}
    nreal = len(ids)

    def ix(pid):
        if pid is None:
            return -1
        if pid not in idx:
            idx[pid] = len(idx)                      # ghost
        return idx[pid]

    I64 = np.int64
    P = np.full((nreal, nreal), 0.5)
    for (a, b), p in s._p.items():
        P[idx[a], idx[b]] = p
    groups = list({s.group[i] for i in ids})
    gnum = {g: k for k, g in enumerate(groups)}
    group = np.array([gnum[s.group[i]] for i in ids], I64)
    gm_off, gm_idx = [0], []
    for g in groups:
        gm_idx += [k for k, i in enumerate(ids) if s.group[i] == g]
        gm_off.append(len(gm_idx))
    tier = np.array([TIERS.get(s.tier.get(i) or "X", 4) for i in ids], I64)

    rmode = [0] * (s.G + 1)
    res_off, res, pen_off, pen = [0, 0], [], [0, 0], []
    for r in range(1, s.G + 1):
        if r in results and not pending.get(r):
            rmode[r] = 0
        elif r in pending or r in results:
            rmode[r] = 1
            done = {(a, b) for a, b, _, _ in results.get(r, [])}
            pen += [(ix(a), ix(b)) for a, b in pending.get(r, []) if (a, b) not in done and a in s.group and b in s.group]
        else:
            rmode[r] = 2
        res += [(ix(a), ix(b), sa, sb) for a, b, sa, sb in results.get(r, [])]
        res_off.append(len(res))
        pen_off.append(len(pen))
    kn_off, kn = [0, 0], []
    for br in range(1, s.B + 1):
        r = s.G + br
        kn += [(ix(a), ix(b), sa, sb) for a, b, sa, sb in results.get(r, [])]
        kn += [(ix(a), ix(b), -1, -1) for a, b in pending.get(r, [])]
        kn_off.append(len(kn))
    M = len(idx)

    def cols(rows, k):
        a = np.array(rows, I64).reshape(-1, k)
        return [np.ascontiguousarray(a[:, j]) for j in range(k)]

    res_c, pen_c, kn_c = cols(res, 4), cols(pen, 2), cols(kn, 4)
    champ_ids = set(champ_ids or ())
    champ_mask = np.array([i in champ_ids for i in ids], np.bool_)
    shadow_ids = set(shadow_ids or ())
    shadow_mask = np.array([i in shadow_ids for i in ids], np.bool_)

    old = get_num_threads()
    if threads:
        set_num_threads(min(threads, old))
    try:
        acc = _simulate(n, seed, min(CHUNKS, n), nreal, M, P, group, len(groups), np.array(gm_off, I64),
                        np.array(gm_idx, I64), tier, s.G, s.B, s.cut, np.array(rmode, I64), np.array(res_off, I64),
                        *res_c, np.array(pen_off, I64), *pen_c, np.array(kn_off, I64), *kn_c, bool(champ_ids),
                        champ_mask, np.array(SEED_ORDER, I64), float(s.draw_base), s.third_place == "match",
                        np.array([-1 if last is None else last for last, _ in s.wcp_table], I64),
                        np.array([-1 if pts is None else pts for _, pts in s.wcp_table], I64),
                        s.group_shadow, s.bracket_shadow, bool(shadow_ids), shadow_mask)
    finally:
        set_num_threads(old)
    out = {}
    for k, i in enumerate(ids):
        a = acc[k] / n
        out[i] = {"p_bracket": a[2], "exp_group_wins": a[0], "p_title": a[7], "p_final": a[6], "p_top4": a[5],
                  "p_top10": a[4], "exp_place": a[3], "exp_group_place": a[9], "exp_wcp": a[8], "cut_wins": a[1]}
    return out
