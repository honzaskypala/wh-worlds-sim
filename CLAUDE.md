# CLAUDE.md

Guidance for Claude Code in this repository. Keep this file lean (at most 200 lines); details go to `docs/`.

## What this is

**Warhammer Worlds Simulation** (`wh-worlds-sim`): data analysis and live prediction of tournaments at the **World
Championships of Warhammer**, updated while an event runs and presented on a self-updating web page per event in the
style of the user's Tourney-stats dashboards (whstats.com). Started for **Warhammer Underworlds** 2026 (Barcelona,
Thu 3 – Sun 6 Dec 2026, page `wu-worlds-2026`); since 2026-12-08 several events at once and **Kill Team**
(games and events in `whsim/events.py`). The brief is
`INITIAL-INSTRUCTIONS.md` (English; the Czech original `INITIAL-INSTRUCTIONS-cz.md` stays local, never in git).

## Workflow and status

1. CLAUDE.md – done
2. Analysis of the brief, open points clarified with the user – done (decisions below)
3. Design artifact – done, approved 2026-12-01 (`docs/web-design.md`, sources of the canvas in `design/`)
4. Data acquisition, Python scripts – done (`docs/model.md`)
5. Data artifact (analysis, prediction, simulated tournament states) – **wait for the user's approval** – published
   2026-12-01 (`report.py` → https://claude.ai/artifact/3tqzZKS3fh32PsVQerZr1V), waiting
   – approved 2026-12-01 (open points answered: countries, Kacperzu; no manual rating changes)
6. Web presentation (+ optional banner in Tourney-stats) – built (`web/`, `build_site.py`, `update.py`,
   `docs/operations.md`); first upload and launchd only with the user's go-ahead
   – banner: Tourney-stats `dashboards.json` "banner" on Underworlds until 2026-12-07 00:00 CET and
     "sitemap_extra" with this page (permanent), on the Mac and the NAS (tourney-stats e395622, 2026-12-01)
7. Event finished (2026-12-06, Okólski champion): the launchd jobs (update, awake) were removed
   (`ops/uninstall_launchd.sh`), the page stays online in its final state; git tag `wu-worlds-2026` pending
8. NAS operation for 2027 (the user plays then): two containers on the NAS, `docs/nas.md` – set up and tested
   2026-12-07 (update cycle, firewall + proxy, push, watchdog → headless Claude); Remote Control works (tried 2026-12-07)
9. Rename to wh-worlds-sim, several events in parallel, Kill Team (user, 2026-12-08) – code done (`whsim/`,
   `docs/operations.md`), KT 2026 replayed (66 % right, Brier 0.218), parallel test with upload to `*-test` folders
   passed (removed after), warm-started fit, NAS load test WU + KT (within a minute); GitHub, NAS and Mac renamed – done
10. Age of Sigmar and 40K 2026 for development (user, 2026-12-08) – done: Shadow Rounds in both simulations and as
   a bracket column on the page, histories (AoS 4th edition, 40K since 10th), replays AoS 64 % / 40K 66 % right

Update this list when a step is finished.

## Decisions of the user (2026-12-01)

- Page: **https://whstats.com/wu-worlds-2026/** (wustats.com does not exist), FTP of whstats.com.
- Updates: a **macOS launchd** job runs the Python update every minute (no tokens); a Claude cron job every
  ~10 min reads its log and fixes problems itself (the user is away Fri noon – Sun evening). The Mac stays awake.
- Extra analyses: title odds over time, performance vs expectation (+ prediction hit rate, Brier score),
  country score by the rulespack (WCP of the top 5, generalship only), group strength ("group of death",
  expected wins needed to advance).
- GitHub: **private** repository https://github.com/honzaskypala/wh-worlds-sim (created 2026-12-01 as wu-worlds-2026,
  renamed 2026-12-08).

## Decisions of the user (2026-12-07): the NAS from 2027

- The live update (`wh-worlds-sim-update`) and Claude Code (`wh-worlds-sim-claude`, watchdog + Remote Control while travelling) run in
  Docker on the NAS – the Claude container only during an event and for work on the NAS, else stopped; a production checkout that only pulls, and a development copy for changes (`docs/nas.md`).
- Watchdog: a script without tokens; a headless Claude only when the status is unhealthy.
- **During the event only**, Claude may commit and push fixes without asking – **every change as its own commit**, so
  it is easy to find what to revert later. Outside the event: ask before every commit or push.
- An egress firewall in the Claude container (recommended by Claude, the user agreed).

## Decisions of the user (2026-12-08): several events and games

- Renamed to **Warhammer Worlds Simulation** (`wh-worlds-sim`): repository, folders on the Mac and the NAS,
  containers, package `whsim/`. Event pages keep their own names (`wu-worlds-2026`).
- Several events at once, each in its own process; **never in parallel**: BCP downloads (2 s limit), the simulation
  (load), the FTP upload (safety). Page building, fitting etc. may run in parallel.
- Production from 2027: Kill Team and Underworlds. Age of Sigmar and 40K only for development and testing.
- History: Kill Team and AoS from the real start of their current edition; 40K from the start of 10th edition (the
  current edition is too short, the rules changed little).
- Best-of-one games: a table card shows only the points score, not the games won.
- Test uploads only to `<remote>-test` folders (`--test`), never linked anywhere (sitemap, Tourney-stats); remove
  them after the test.

## Hard rules

- Code, comments, identifiers, logs and commit messages in English.
- Ask before every commit or push (exception: fixes during the event, above). Never commit `INITIAL-INSTRUCTIONS-cz.md`, `CLAUDE.local.md`, secrets or data
  downloaded under a login.
- Solve problems yourself where possible; ask only when you cannot.
- Repeated work goes into Python scripts (run scripts, save tokens).
- **At most one request per 2 s** to BCP, Shadeglass and ChampionsHub together. Send our own User-Agent, no
  browser spoofing. Never print or log tokens or passwords.
- The Tourney-stats project and its database are **read only** from here (except the optional banner, step 6).
- **BCP is the source of truth** for players, groups, pairings, results and the round timer. Re-read the
  players on every update: a player can be moved to another group, even just before a round starts.
  The rulespack is only the fallback (schedule, format).

## Analysis rules (agreed in the brief)

- Only results of the current edition (`edition` per game: Underworlds 2nd edition since 2024-11-16, Kill Team
  since 2024-10-05). Newer events weigh more (the meta shifts).
- Player strength: weight games with the warband the player brings to Worlds higher; account for the sample
  size (shrink few results towards average); unknown player = average, only the warband counts – until the
  first Worlds results arrive.
- Combine a player's results across BCP, ChampionsHub, Shadeglass (and T³ / New Recruit). Polish players are
  mostly on ChampionsHub / Shadeglass, Danes on Shadeglass.
- Real names, not nicknames (`docs/players.md`).
- Warbands: BCP hides them in 2026; use the user's image (29 Nov) unless BCP shows them later.
- Sanity check: Tomasz Okólski (Elathain's Soulraid) must not end up last; a Hrothgorn's Mantrappers player
  must not be a top favourite.

## Event format (details in `docs/event-format.md`)

- 11 rounds, all Bo3: 6 Group Stage rounds (Thu–Fri) in groups, 5 bracket rounds (Sat–Sun).
- 4 groups on BCP (rulespack says 8); top 32 → Championship Bracket (assumed top 8 per group).
- Championship Bracket: no draws, single elimination for the title, everybody plays all 5 rounds.
- The rest play the World Bracket (sub-groups by Group Stage wins).
- Kill Team 2026: one game per round, 16 groups, top 2 each → bracket of 32, the semi-final losers play for 3rd in
  round 11 (`third_place: "match"`), own WCP table. Group count and cut always from BCP (`qualifiersPerPool`).

## Web presentation (step 6)

- Same design as Tourney-stats (`template/style.css`, `app.js`, `i18n.js` there): light/dark follows the OS,
  Czech/English follows the browser, no switchers. Desktop, iPad (portrait and landscape) and phone (360 px).
- Self-updating without reload (poll our JSON once a minute, small loading indicator); countdown to the end of
  the round / start of the next one from the BCP timer, rulespack schedule as fallback.

## Lessons from Tourney-stats (apply here)

- "Today" and times are the reader's local time, not UTC.
- Safari: draw small arrows/icons as SVG, not glyphs (glyphs sat too high).
- Check iPad portrait and landscape headers and 360 px phones; long titles must wrap, not overflow.
- Chart tooltips must stay under a sticky header (own stacking context per chart).
- Numbers in the page's language (axes, labels, tooltips).
- Cache busting with `?v=<hash>` on JS/CSS; uploads only of changed files.

## Solved problems (keep adding – learn from them)

- BCP API returned 403 "forbidden request" to Python's default User-Agent → send our own (now `wh-worlds-sim/1.0`).
- CSS class collision: a table card with class `live` took the header indicator's `.live { margin-left: auto }` and
  shifted right → state classes of components are specific (`playing`), never generic words used elsewhere.
- 2026 hides placings: `/players?placings=true` returns NO players → read the roster without `placings`.
- BCP no longer serves pairings of events before ~mid-2025 (empty list, `/v1/events/{id}/pairings` → 409) → use the
  per-round results of the placings (W/D/L only).
- The bracket is paired randomly within the win path after round 1 (Worlds 2025), not as a fixed tree.
- Ratings of insular scenes (Spain on BCP, Poland on Shadeglass/ChampionsHub) are not comparable without the
  country term κ learnt from cross-country games.
- The organisers can change the roster on the event day: BCP changed the group/tier format (groupName "Region : Tier A" →
  plain region + numeric `tier` 1–4 = A–D) and added a **spare player** (no group, no tier, no warband) so that no group has
  an odd count and nobody gets a bye; the spare then shows up in the pairings of round 1. Always re-read the roster, never
  assume the format of `groupName`/`tier`, and a player without a group takes the group of his first opponent
  (`whsim/bcp.py`). Expect late check-ins/drops too (`ops/roster_watch.py` reports roster, check-in, group sizes, pairings).
- BCP can re-pair a published round and **keep the pairing ids** (bracket R1, 2026-12-05) → anything stored per pairing id
  (frozen prediction, visitor's pick) must check that the players are still the same.
- A player added during the bracket got `groupID` 16 on BCP, which made 5 groups and a cut of 32 // 5 → only groups played in
  round 1 count (`whsim/bcp.py`); the page skips players without a group.
- BCP appended "(R)" to a reserve player's name, so input/players.csv no longer matched (warband lost) → stripped in `whsim/bcp.py`.
- Title-odds history: a snapshot keyed by the last *complete* round was overwritten all through the next round (graph
  shifted by one) → keyed by the last round **with a result** (`build_site.py`); history recomputed 2026-12-05.
- Equal Opponent Win % differed in the last float bit (sum over a set), so cross-group ties in the simulation were decided
  by float noise → OW rounded to 9 places (`whsim/sim.py`, `whsim/sim_fast.py`); compare float tie-breaks only after rounding.
- Kill Team: the country term κ made the Worlds 2026 predictions worse (59 % vs 65 % right; the travellers who play
  between countries are not typical of their scene) → off for KT (`s_kappa` 0 in `whsim/events.py`, `docs/model.md`).
  Check every model term per game with a backtest on its Worlds before relying on it (AoS and 40K: κ worse too).
- AoS/40K Shadow Rounds are not on BCP: their winners are read from pod 1 of the next round (40K group Shadow Round →
  bracket round 1, bracket Shadow Round → semi-finals); until then the simulation plays them (`docs/event-format.md`).
- Nothing at run time reads outside this folder: `whsim/countries.py` is a copy of Tourney-stats' module,
  `extract_db.py --game` copies a game's part of its database to `data/games/<game>/tourney.sqlite`, `secrets/` is a copy.

## Documentation index

| File | Read when |
|---|---|
| `docs/event-format.md` | rounds, schedule, groups, bracket, tiebreaks |
| `docs/data-sources.md` | BCP API endpoints and fields, the Tourney-stats database |
| `docs/players.md` | real names, aliases, unknown nicknames |
| `docs/web-design.md` | agreed look and content of the web page (tabs, groups, table cards) |
| `docs/model.md` | scripts, history data, strength model, simulation, backtest results |
| `docs/nas.md` | the NAS: containers, folders, watchdog, Remote Control, first setup |
| `docs/operations.md` | the live update (launchd, watchdog), typical problems and fixes, checks after changes |
| `CLAUDE.local.md` | the user's machine: paths, secrets, hosting (not in git) |
