#!/usr/bin/env python3
"""The data report for the user's review (step 5): pre-event prediction, model, tests, replay of Worlds 2025
→ data/report/analysis.html (one static page in the whstats.com look, Czech).

    python3 report.py
"""
import html
import os
import time
from collections import Counter, defaultdict

from wuw import bcp, common, geo

OUT = os.path.join(common.DATA, "report", "analysis.html")
COUNTRY_CS = {"PL": "Polsko", "ES": "Španělsko", "CZ": "Česko", "US": "USA", "GB": "Velká Británie", "IT": "Itálie",
              "CA": "Kanada", "AU": "Austrálie", "NZ": "Nový Zéland", "FR": "Francie", "DE": "Německo",
              "NL": "Nizozemsko", "BE": "Belgie", "AT": "Rakousko", "DK": "Dánsko", "SE": "Švédsko", "FI": "Finsko",
              "MX": "Mexiko", "AR": "Argentina", "CL": "Chile", "SM": "San Marino"}
KISLYI = {   # Michael Kislyi, staggerers.com, 27 Nov 2026 – wording paraphrased
    "wurmspat": "nejsilnější spolu se Soulraid, „šílené“ staty",
    "elathain's soulraid": "velmi silná, nejlepší neinspirované staty",
    "shadeborn": "nejsilnější z pětic, nejvíc technická",
    "jaws of itzl": "podle PTG č. 1 ve hře",
    "emberwatch": "flexibilní, ve všem průměrná",
    "thorns of the briar queen": "silný balíček plot karet",
    "mollog's mob": "pořád nahoře i po nerfech",
    "ironsoul's condemnors": "překvapivý propad",
    "kurnoth's heralds": "velmi křehcí",
    "spiteclaw's swarm": "skvělé staty",
    "gnarlspirit pack": "jedno z nejlepších 1. kol",
    "skittershank's clawpack": "z dvojic největší hrozba",
    "grandfather's gardeners": "oslabili proti loňsku",
    "zarbag's gitz": "oslabili proti loňsku",
    "grymwatch": "oslabili proti loňsku",
    "exiled dead": "oslabili proti loňsku",
    "starblood stalkers": "„beyond OP“",
}
WB_COLOR = {"elathain's soulraid": "var(--c2)", "wurmspat": "var(--c1)", "thorns of the briar queen": "var(--c4)",
            "jaws of itzl": "var(--c3)", "shadeborn": "#8e7cc3", "mollog's mob": "var(--gold)", "emberwatch": "var(--c5)",
            "ironsoul's condemnors": "#3ec1c9", "kurnoth's heralds": "#7bb661", "spiteclaw's swarm": "#b5651d",
            "zarbag's gitz": "#9bbf2a", "skittershank's clawpack": "#c48b9f"}
TIER = {"A": "var(--gold)", "B": "var(--c2)", "C": "var(--c1)", "D": "var(--c4)"}


def e(s):
    return html.escape(str(s if s is not None else ""))


def pct(x, d=0):
    return f"{100 * x:.{d}f} %".replace(".", ",")


def num(x, d=1):
    return f"{x:.{d}f}".replace(".", ",")


def wb_cell(name):
    k = common.warband_key(name)
    return f'<i class="sw" style="background:{WB_COLOR.get(k, "#6b6b72")}"></i>{e(name)}'


def load():
    pred = common.read_json(os.path.join(common.DATA, "out", bcp.EVENT_2026, "prediction.json"))
    idn = common.read_json(os.path.join(common.DATA, "identity.json"), {})
    h = os.path.join(common.DATA, "history")
    games = common.read_json(os.path.join(h, "games.json"), [])
    aggs = common.read_json(os.path.join(h, "aggregates.json"), [])
    events = common.read_json(os.path.join(h, "events.json"), {})
    people = common.read_json(os.path.join(h, "people.json"), {})
    replay = common.read_json(os.path.join(common.DATA, "sim", "2025", "summary.json"), [])
    return pred, idn, games, aggs, events, people, replay


def groups_html(pred):
    P = pred["players"]
    cut = pred["cut_per_group"]
    out = []
    for g in sorted({p["group"] for p in P.values()}):
        rows = sorted((p for p in P.values() if p["group"] == g), key=lambda p: -p["p_bracket"])
        avg = sum(p["rating"] for p in rows) / len(rows)
        body = []
        for i, p in enumerate(rows):
            cls = "tr g4r" + (" alt" if i % 2 else "") + (" cut" if i == cut else "")
            bg = f"color-mix(in srgb, var(--c1) {round(p['p_bracket'] * 60)}%, transparent)"
            body.append(
                f'<div class="{cls}"{" data-cut=\"top " + str(cut) + " → pavouk\"" if i == cut else ""}>'
                f'<span class="dim">{i + 1}</span>'
                f'<span class="pl"><b>{e(p["name"])}</b><small>{wb_cell(p["warband"])}</small></span>'
                f'<span class="tier" style="--tc:{TIER.get(p["tier"], "var(--muted)")}">{e(p["tier"])}</span>'
                f'<span class="num dim">{p["rating"]}</span>'
                f'<span class="pct" style="background:{bg}">{pct(p["p_bracket"])}</span></div>')
        out.append(f'<div class="panel"><div class="led"><span>Skupina {g}</span><b>{len(rows)} hráčů</b></div>'
                   f'<div class="ginfo">Ø rating {round(avg)} · očekávané výhry favorita {num(rows[0]["exp_group_wins"])}</div>'
                   f'<div class="tr head g4r"><span>#</span><span>Hráč · warbanda</span><span>T</span>'
                   f'<span class="num">Rating</span><span class="num">Postup</span></div>{"".join(body)}</div>')
    return "".join(out)


def title_html(pred, idn):
    P = pred["players"]
    rows = sorted(P.items(), key=lambda kv: -kv[1]["p_title"])[:15]
    body = []
    for i, (pid, p) in enumerate(rows):
        c = (idn.get(pid) or {}).get("country") or p.get("country")
        body.append(f'<tr class="{"alt" if i % 2 else ""}"><td class="dim">{i + 1}</td><td>{e(p["name"])}<span class="cc">{e(c)}</span></td>'
                    f'<td class="num">{p["group"]}</td><td>{wb_cell(p["warband"])}</td><td class="num">{p["rating"]}</td>'
                    f'<td class="num"><b>{pct(p["p_title"], 1)}</b></td><td class="num">{pct(p["p_final"])}</td>'
                    f'<td class="num">{pct(p["p_top4"])}</td><td class="num">{pct(p["p_top10"])}</td>'
                    f'<td class="num dim">{num(p["exp_place"])}</td><td class="num dim">{round(p["n_results"])}</td></tr>')
    return ('<div class="tscroll"><table><thead><tr><th>#</th><th>Hráč</th><th class="num">Sk.</th><th>Warbanda</th>'
            '<th class="num">Rating</th><th class="num">Titul</th><th class="num">Finále</th><th class="num">Top 4</th>'
            '<th class="num">Top 10</th><th class="num">Ø místo</th><th class="num">Výsledků</th></tr></thead><tbody>'
            + "".join(body) + "</tbody></table></div>")


def warbands_html(pred):
    P = pred["players"]
    count = Counter(common.warband_key(p["warband"]) for p in P.values())
    names = {common.warband_key(p["warband"]): p["warband"] for p in P.values()}
    rows = sorted(count, key=lambda k: -pred["warbands"].get(k, 0))
    body = []
    for i, k in enumerate(rows):
        body.append(f'<tr class="{"alt" if i % 2 else ""}"><td>{wb_cell(names[k])}</td><td class="num">{count[k]}</td>'
                    f'<td class="num">{pred["warbands"].get(k, 0):+d}</td><td class="dim">{e(KISLYI.get(k, ""))}</td></tr>')
    return ('<div class="tscroll"><table><thead><tr><th>Warbanda</th><th class="num">Hráčů</th><th class="num">Síla</th>'
            '<th>Michael Kislyi (27. 11.)</th></tr></thead><tbody>' + "".join(body) + "</tbody></table></div>")


def scenes_html(pred, games, events, people):
    pc = geo.person_countries(games, [], events, people)
    rec = defaultdict(lambda: [0, 0.0])
    for g in games:
        ca, cb = pc.get(g["a"]), pc.get(g["b"])
        if ca and cb and ca != cb:
            rec[ca][0] += 1
            rec[ca][1] += g["s"]
            rec[cb][0] += 1
            rec[cb][1] += 1 - g["s"]
    at_worlds = Counter(p.get("country") for p in pred["players"].values())
    rows = sorted(pred["scenes"].items(), key=lambda kv: -kv[1])
    body = []
    for i, (c, v) in enumerate(rows):
        n, s = rec.get(c, [0, 0.0])
        body.append(f'<tr class="{"alt" if i % 2 else ""}"><td>{e(COUNTRY_CS.get(c, c))}<span class="cc">{e(c)}</span></td>'
                    f'<td class="num"><b>{v:+d}</b></td><td class="num">{n}</td><td class="num">{pct(s / n) if n else "–"}</td>'
                    f'<td class="num dim">{at_worlds.get(c, 0) or "–"}</td></tr>')
    return ('<div class="tscroll"><table><thead><tr><th>Země</th><th class="num">Síla scény</th><th class="num">Zápasů s cizinci</th>'
            '<th class="num">Úspěšnost</th><th class="num">Na Worlds</th></tr></thead><tbody>' + "".join(body) + "</tbody></table></div>")


def replay_html(replay):
    label = {"before the start": "před startem", "round 1 paired": "spárované 1. kolo",
             "round 3 half played": "3. kolo napůl odehrané", "group stage over, bracket round 1 paired": "konec skupin, spárované 1. kolo pavouka",
             "bracket round 3 half played": "3. kolo pavouka napůl", "the end": "konec turnaje"}
    body = []
    for i, r in enumerate(replay):
        body.append(f'<tr class="{"alt" if i % 2 else ""}"><td>{e(label.get(r["stage"], r["stage"]))}</td>'
                    f'<td class="num">{num(r["seconds"])} s</td><td class="num">{pct(r["p_bracket_real16_mean"])}</td>'
                    f'<td class="num">{str(r["brier_bracket"]).replace(".", ",")}</td><td class="num">{pct(r["champion_p_title"], 1)}</td>'
                    f'<td>{e(r["favourite"])} ({pct(r["favourite_p_title"], 1)})</td><td class="num">{r["top10_overlap"]} z 10</td></tr>')
    return ('<div class="tscroll"><table><thead><tr><th>Stav turnaje</th><th class="num">Výpočet</th>'
            '<th class="num">Ø šance skut. top 16</th><th class="num">Brier postupu</th><th class="num">Šance vítěze</th>'
            '<th>Favorit modelu</th><th class="num">Shoda top 10</th></tr></thead><tbody>' + "".join(body) + "</tbody></table></div>")


def sanity_html(pred):
    P = pred["players"]
    out = []
    for who in ("Tomasz Okólski", "Florian Cadwe", "Jarosław Kwaśniewski"):
        p = next((x for x in P.values() if x["name"] == who), None)
        if not p:
            continue
        grp = sorted((x for x in P.values() if x["group"] == p["group"]), key=lambda x: -x["p_bracket"])
        rank = grp.index(p) + 1
        out.append(f'<li><b>{e(who)}</b> ({e(p["warband"])}, tier {e(p["tier"])}): ve skupině {p["group"]} na '
                   f'{rank}. místě z {len(grp)}, postup {pct(p["p_bracket"])}, titul {pct(p["p_title"], 1)}.</li>')
    return "".join(out)


def page(pred, idn, games, aggs, events, people, replay):
    P = pred["players"]
    unsure = [r for r in idn.values() if r.get("country_unsure")]
    agg_rounds = sum(a["W"] + a["D"] + a["L"] for a in aggs)
    src_games = Counter(g["src"] for g in games)
    top = max(P.values(), key=lambda p: p["p_title"])
    best_wb = max((k for k in pred["warbands"] if any(common.warband_key(p["warband"]) == k for p in P.values())),
                  key=lambda k: pred["warbands"][k])
    best_wb_name = next(p["warband"] for p in P.values() if common.warband_key(p["warband"]) == best_wb)
    tiles = [
        ("Hráčů s historií", f"{sum(1 for r in idn.values() if r['games'])} / {len(idn)}", "všichni mají výsledky ve 2. edici", "var(--c1)"),
        ("Zápasů v historii", f"{len(games) + agg_rounds:,}".replace(",", " "), f"{len(games):,} se soupeřem".replace(",", " "), "var(--c2)"),
        ("Klouzavý test", "65,6 %", "trefený vítěz · Brier 0,207", "var(--c3)"),
        ("Worlds 2025", "57 %", "trefený vítěz · Brier 0,242", "var(--c4)"),
        ("Favorit na titul", pct(top["p_title"], 1), top["name"], "var(--gold)"),
        ("Nejsilnější warbanda", f"+{pred['warbands'][best_wb]}", best_wb_name, "var(--c5)"),
    ]
    tiles_html = "".join(f'<div class="tile" style="--tc:{c}"><div class="row"><span class="name">{e(n)}</span>'
                         f'<span class="val">{e(v)}</span></div><div class="sub">{e(s)}</div></div>' for n, v, s, c in tiles)
    unsure_html = ", ".join(f'{e(r["name"])} ({e(r["country"] or "?")}?, {e(r["region"])})' for r in unsure)
    gen = pred.get("generated", "")[:16].replace("T", " ")
    return f"""<title>WU Worlds 2026 analýza</title>
<meta name="claude:viewport-fit-sides" content="cover">
<style>
/* whstats.com look: dark first, light mirror; LED titles stay dark in both themes */
:root {{
  --bg: #161618; --panel: #202022; --edge: #303034; --well: #070809; --ink: #ececee; --ink2: #a3a3aa; --muted: #85858d;
  --led: #3ee6f2; --led-dim: #0f2a2d; --c1: #2fa85a; --c2: #4a90e0; --c3: #d27a2c; --c4: #c95fd6; --c5: #e25c5c;
  --gold: #ad8c1c; --alt: rgba(255,255,255,.025); --accent: #3ee6f2; --page: color-mix(in srgb, #a3123f 11%, #161618);
  --mono: ui-monospace, "SF Mono", Menlo, Consolas, monospace; color-scheme: dark;
}}
@media (prefers-color-scheme: light) {{ :root:not([data-theme="dark"]) {{
  --bg: #f2f2f4; --panel: #ffffff; --edge: #dcdce1; --ink: #1c1c1f; --ink2: #55555c; --muted: #6a6a72; --c1: #1f8a47;
  --c2: #2f74c8; --c3: #c0661a; --c4: #a944b8; --c5: #cf3f3f; --gold: #9a7a10; --alt: rgba(0,0,0,.025); --accent: #0a9fb2;
  --page: color-mix(in srgb, #a3123f 10%, #f2f2f4); color-scheme: light; }} }}
:root[data-theme="light"] {{
  --bg: #f2f2f4; --panel: #ffffff; --edge: #dcdce1; --ink: #1c1c1f; --ink2: #55555c; --muted: #6a6a72; --c1: #1f8a47;
  --c2: #2f74c8; --c3: #c0661a; --c4: #a944b8; --c5: #cf3f3f; --gold: #9a7a10; --alt: rgba(0,0,0,.025); --accent: #0a9fb2;
  --page: color-mix(in srgb, #a3123f 10%, #f2f2f4); color-scheme: light; }}
* {{ box-sizing: border-box; }}
body {{ background: var(--bg); color: var(--ink); font: 14px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }}
header.top {{ background: var(--page); border-bottom: 1px solid var(--edge); padding-block: 18px 14px;
  padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px)); }}
header h1 {{ margin: 0; font-weight: 300; font-size: clamp(26px, 4vw, 38px); letter-spacing: .3px; text-wrap: balance; }}
header p {{ margin: 4px 0 0; color: var(--ink2); max-width: 75ch; }}
main {{ max-width: 1500px; margin: 0 auto; padding-block: 18px 8px;
  padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px)); display: grid; gap: 18px; }}
.panel {{ background: var(--panel); border: 1px solid var(--edge); border-radius: 14px; padding: 16px 18px; min-width: 0; }}
.led {{ display: flex; justify-content: space-between; align-items: center; gap: 12px; background: #070809; border: 1px solid #000;
  border-radius: 6px; padding: 5px 12px; margin-bottom: 12px; font: 700 17px/1.2 var(--mono); text-transform: uppercase;
  letter-spacing: 2.5px; color: #3ee6f2; text-shadow: 0 0 6px rgba(62,230,242,.55);
  background-image: repeating-linear-gradient(90deg, transparent 0 15px, #0f2a2d 15px 17px); }}
.led span {{ white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.led b {{ white-space: nowrap; }}
.tiles {{ display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 14px; }}
.tile {{ border-radius: 14px; padding: 12px 16px; border: 1px solid color-mix(in srgb, var(--tc) 45%, var(--edge));
  background: color-mix(in srgb, var(--tc) 9%, var(--panel)); min-width: 0; }}
.tile .row {{ display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }}
.tile .name {{ font-size: 15px; }}
.tile .val {{ font: 700 20px var(--mono); white-space: nowrap; }}
.tile .sub {{ color: var(--ink2); font-size: 12.5px; margin-top: 4px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.g4 {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; align-items: start; }}
.g4 .panel {{ padding: 12px; }}
.g2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 18px; align-items: start; }}
.tr {{ display: grid; align-items: center; gap: 6px; padding: 4px 2px; font-size: 13px; }}
.g4r {{ grid-template-columns: 18px minmax(0, 1fr) 22px 40px 48px; }}
.tr.head {{ color: var(--ink2); font-weight: 600; border-bottom: 1px solid var(--edge); }}
.tr.alt, tr.alt {{ background: var(--alt); }}
.tr.cut {{ border-top: 1px dashed var(--accent); margin-top: 16px; position: relative; }}
.tr.cut::before {{ content: attr(data-cut); position: absolute; right: 2px; top: -17px; font-size: 11.5px; color: var(--accent); }}
.pl {{ display: flex; flex-direction: column; min-width: 0; }}
.pl b {{ font-weight: 500; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.pl small {{ color: var(--ink2); font-size: 11.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.ginfo {{ color: var(--ink2); font-size: 12px; margin: -4px 0 8px; }}
.tier {{ font: 700 12px var(--mono); text-align: center; border-radius: 4px; padding: 2px 0; background: color-mix(in srgb, var(--tc) 22%, transparent); }}
.pct {{ text-align: right; font-variant-numeric: tabular-nums; border-radius: 4px; padding: 1px 4px; font-weight: 600; }}
.num {{ text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }}
.dim {{ color: var(--ink2); }}
.sw {{ display: inline-block; width: 9px; height: 9px; border-radius: 2px; margin-right: 6px; vertical-align: -1px; }}
.cc {{ font: 600 10.5px/1 var(--mono); color: var(--ink2); border: 1px solid var(--edge); border-radius: 4px; padding: 2px 4px; margin-left: 6px; }}
.tscroll {{ overflow-x: auto; }}
table {{ width: 100%; border-collapse: collapse; font-size: 13.5px; }}
th {{ text-align: left; color: var(--ink2); font-weight: 600; padding: 6px 8px; border-bottom: 1px solid var(--edge); white-space: nowrap; }}
td {{ padding: 6px 8px; white-space: nowrap; }}
.note {{ color: var(--ink2); font-size: 12.5px; margin: 10px 0 0; max-width: 95ch; }}
.prose {{ max-width: 90ch; }}
.prose p, .prose li {{ margin: 6px 0; }}
.prose ul, .prose ol {{ padding-left: 20px; margin: 6px 0; }}
.ask li {{ margin: 8px 0; }}
.good {{ color: var(--c1); }} .bad {{ color: var(--c5); }}
footer {{ color: var(--ink2); font-size: 12.5px; padding-block: 8px 28px; max-width: 1500px; margin: 0 auto;
  padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px)); }}
@media (max-width: 1200px) {{ .tiles {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }} .g4 {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} }}
@media (max-width: 900px) {{ .g2 {{ grid-template-columns: 1fr; }} }}
@media (max-width: 640px) {{ .tiles {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} .g4 {{ grid-template-columns: 1fr; }}
  .led {{ font-size: 14px; letter-spacing: 1.5px; }} .panel {{ padding: 12px; }} }}
</style>
<header class="top">
  <h1>Warhammer Underworlds – Worlds 2026: analýza a predikce</h1>
  <p>Stav před turnajem (skupiny z BCP, warbandy z obrázku z 29. 11.) · {pred["sims"]} simulací · vygenerováno {e(gen)}.
  Krok 5 zadání: ke schválení před stavbou webu.</p>
</header>
<main>
  <section class="tiles" aria-label="Souhrn">{tiles_html}</section>

  <section aria-label="Skupiny">
    <div class="g4">{groups_html(pred)}</div>
    <p class="note">Postup = podíl simulací, ve kterých hráč skončí v top {pred["cut_per_group"]} skupiny (32 / 4 skupiny). Rating = síla hráče
    s jeho warbandou na škále Elo (1500 = průměrný hráč s průměrnou warbandou; +100 ≈ 64 % šance proti průměru). T = tier nasazení.</p>
  </section>

  <section class="panel">
    <div class="led"><span>Šance na titul · top 15</span><b>{pred["sims"]} simulací</b></div>
    {title_html(pred, idn)}
    <p class="note">Simulace celého turnaje: 6 kol ve skupinách podle pravidel (1. kolo A–D a B–C, pak podle bilance), pavouk 32 hráčů
    nasazený podle výsledků skupin, další kola párovaná náhodně v rámci stejné bilance jako loni. Výsledků = efektivní počet
    výsledků hráče v historii (starší a menší turnaje váží méně).</p>
  </section>

  <div class="g2">
    <section class="panel">
      <div class="led"><span>Síla warband</span><b>na Worlds</b></div>
      {warbands_html(pred)}
      <p class="note">Síla = body ratingu, které warbanda přidá průměrnému hráči (výsledky 2. edice, poločas 150 dní, takže rozhoduje
      hlavně posledních pár měsíců). Kislyiho článek nemá čísla; jeho slovní hodnocení sedí s modelem v tom, že Soulraid,
      Wurmspat, Shadeborn a Mollog's Mob patří nahoru. Aktuální tier list jsem na internetu nenašel.</p>
    </section>
    <section class="panel">
      <div class="led"><span>Síla scén (zemí)</span><b>mezinárodní zápasy</b></div>
      {scenes_html(pred, games, events, people)}
      <p class="note">Hráči ze stejné země hrají hlavně proti sobě, takže jejich domácí úspěšnost neříká, jak silná je celá scéna.
      Síla scény se proto učí jen ze zápasů hráčů různých zemí (Grand Clashe, Worlds 2025, Maastricht…). Malé vzorky jsou nejisté
      (±80 bodů a víc).</p>
    </section>
  </div>

  <section class="panel prose">
    <div class="led"><span>Jak model funguje</span><b>wuw/model.py</b></div>
    <ul>
      <li><b>Data:</b> {len(games):,} zápasů se soupeřem (BCP {src_games["bcp"]:,}, Shadeglass {src_games["shadeglass"]:,}) a {agg_rounds:,} zápasů jen s bilancí hráče
      (ChampionsHub a starší BCP turnaje, u kterých BCP už párování nevydává; soupeř = průměr ostatních účastníků). Jen 2. edice (od 16. 11. 2024),
      bez Worlds 2026. T³ nemá jména hráčů.</li>
      <li><b>Rating hráče</b> = síla scény + dovednost hráče + jeho dovednost s danou warbandou + síla warbandy; navíc vzájemné matchupy warband.
      Každá složka má „brzdu“ (prior): hráč s málo výsledky zůstává blízko průměru své scény, warbanda s málo zápasy blízko průměru.</li>
      <li><b>Váhy:</b> novější turnaje víc (poločas 365 dní pro hráče, 150 dní pro warbandy), větší turnaje víc (lokální mini turnaj váží asi 0,8,
      Grand Clash 1,3, Worlds 1,5), výsledky jen s bilancí 0,6.</li>
      <li><b>Spojení účtů:</b> BCP účet + Shadeglass + ChampionsHub podle jména a přezdívek; u všech hráčů historie, ne jen u účastníků Worlds.</li>
      <li><b>Kalibrace:</b> na Worlds hrají jen silní hráči a zápasy jsou vyrovnanější, proto jsou předpovědi zmírněné (× 0,8).</li>
    </ul>
    <div class="tscroll"><table><thead><tr><th>Test</th><th class="num">Zápasů</th><th class="num">Trefený vítěz</th><th class="num">Brier</th></tr></thead><tbody>
      <tr><td>Klouzavý test: každý měsíc 5–11/2026 předpovězený z dat před ním</td><td class="num">1 940</td><td class="num">65,6 %</td><td class="num">0,207</td></tr>
      <tr class="alt"><td>Worlds 2025 předpovězené z dat před turnajem</td><td class="num">320</td><td class="num">57 %</td><td class="num">0,242</td></tr>
      <tr><td>Hod mincí</td><td class="num">–</td><td class="num">50 %</td><td class="num">0,250</td></tr>
    </tbody></table></div>
    <p class="note">Brier = průměrná čtvercová chyba pravděpodobnosti (menší je lepší). Worlds je těžší než běžné turnaje: samí silní hráči
    a v roce 2025 bylo před turnajem v datech málo zápasů.</p>
  </section>

  <section class="panel">
    <div class="led"><span>Simulace průběhu turnaje</span><b>replay Worlds 2025</b></div>
    {replay_html(replay)}
    <p class="note">Loňský event rozřezaný na stavy, které nastanou i letos, a prohnaný celým výpočtem (BCP data → model → simulace).
    Každá aktualizace trvá 4–6 s, takže se vejde do minutového cyklu. Před startem loňská predikce postupu nebyla lepší než
    stejná šance pro všechny (Brier 0,194 proti 0,186); jakmile jsou odehraná 2–3 kola, je výrazně přesnější (0,091).</p>
  </section>

  <div class="g2">
    <section class="panel prose">
      <div class="led"><span>Kontrola rozumnosti</span><b>zadání</b></div>
      <ul>{sanity_html(pred)}</ul>
      <p class="note">Predikce před startem je citlivá na nastavení: verze bez síly scén a bez váhy velikosti turnaje dávala nahoru
      pět Španělů a Kwaśniewskiho na 33 % postupu. Současná verze lépe odpovídá testům i zkušenosti komunity, ale berte ji jako
      odhad, který zpřesní první kola.</p>
    </section>
    <section class="panel prose ask">
      <div class="led"><span>K potvrzení</span><b>{len(unsure) + 4} body</b></div>
      <ol>
        <li><b>Kacper Perzyński</b> je podle mě „Kacperzu“ na ChampionsHub i Shadeglass (v zadání „Kacperu“) a „Kacper P“ na Shadeglass. Sedí to?</li>
        <li><b>Nejistá země</b> (pro žebříček zemí): {unsure_html}. Znáte správné země?</li>
        <li><b>Přezdívky:</b> silvestrepl, KRATOSHARK SH, PincelFalso, Papalikas, Captmosby, Hackman, Gator Dave, Isaac C zůstávají přezdívkami; skutečná jména jsem nenašel.</li>
        <li><b>Ruční úpravy ratingu</b> (<code>input/rating_adjustments.csv</code>): chcete některého hráče posunout podle znalosti komunity
        (např. obhájce titulu Kwaśniewski)? Bez vašeho pokynu je soubor prázdný.</li>
        <li><b>Pavouk:</b> BCP páruje další kola náhodně v rámci stejné bilance (ne pevný strom). Čáry v pavouku proto nakreslím až po
        spárování dalšího kola, sloupec předchozího kola se přeřadí tak, aby se čáry nekřížily.</li>
      </ol>
    </section>
  </div>
</main>
<footer>Zdroje: BCP (event FMoT8NY2o9qR, loňský IaDn1zzGAq5b), databáze Tourney-stats (BCP, Shadeglass, ChampionsHub), rulespack WCW 2026,
Michael Kislyi: Worlds 2026 pre-event warband analysis (staggerers.com, 27. 11. 2026). Předpovědi jsou statistický odhad, ne jistota.</footer>
"""


def main():
    pred, idn, games, aggs, events, people, replay = load()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(page(pred, idn, games, aggs, events, people, replay))
    print(OUT, os.path.getsize(OUT), "bytes,", time.strftime("%H:%M:%S"))


if __name__ == "__main__":
    main()
