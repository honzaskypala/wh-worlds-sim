# Web design – agreed with the user

Design canvas (private): https://claude.ai/artifact/FVKojLiFPTqr6SFXScfNfX – approved. A copy of its sources is in
`design/` (`wh.css` = the shared styles, `*.dc.html` = artboards with sample data; not the production page).

## Tabs

1. **Aktuálně / Now** (first tab) – only: the round clock, the **tables** of the current round, then the **four
   groups side by side**. Nothing more, so the user is not overwhelmed.
   - Tables are shown only once BCP has published the first pairing; from then on until the end of the event.
     Before that the tab has the clock (countdown to the start) and the groups.
   - **Sat–Sun** the same tab changes: the round clock, then the **bracket** panel (Championship Bracket, left to
     right: round of 32 → 16 → QF → SF → final), its matches drawn as the same table cards (with seeds), joined by
     connector lines (each pair of matches → the match of the next round).
     BCP pairs the bracket randomly within the win path (not a fixed tree): once a round is paired, reorder the
     previous column so that the two matches feeding each new match are adjacent – the lines never cross. Rounds
     not paired yet: empty slots without lines. When it does
     not fit: horizontal scrolling (scrollbar on desktop, swipe on touch screens); the default view shows the
     current round, centred when parts are hidden on both sides (phone, iPad mini).
   - The third-place match (between the semi-final losers, a table of the final round that is not in the tree) stands
     in the column of the final, level with the lowest quarter-final, under the label "Zápas o 3. místo", without
     connector lines; the "out of the bracket" panel does not list it (user, 2026-12-06).
   - The final has a gold frame and a trophy in its column heading, the third-place match a bronze frame and a medal.
     Hovering a player (mouse only) lights all his matches in the bracket – the whole path, before and after the
     match hovered – including the third-place match; from the second bracket round on, not during the first, where it
     means nothing (user, 2026-12-06).
     The two frames are polished metal with a glint sliding over them every few seconds, only while the match is being played, i.e. in the last round (no animation with reduced
     motion).
   - After the final the frame splits into a gold half (the winner's side) and a silver one (the loser's); after the
     third-place match only the winner's half keeps a bronze frame, the loser has the plain frame of any table; no glint
     after the end (user, 2026-12-06).
   - AoS and 40K (development only): the bracket Shadow Round (Saturday evening, 8 → 4, not on BCP) is a column of its
     own between round 2 and the semi-finals, headed "Shadow Round" – the tree stays 32 → 16 → 8 → 4 → 2. Only its
     winners are known (the semi-final pairings): each card shows the winner, "postup" / "through" on the board and
     "?" as the opponent; the round-2 column is ordered so that each winner's match feeds his Shadow Round card. Before
     the semi-finals are paired: empty slots.
   - Below it two panels: first the players **eliminated from the bracket** (they keep playing for 5th–32nd), then
     the players who **did not reach the bracket** (World Bracket, sub-headed by group-stage wins 4–5 / 3 / 0–2;
     AoS and 40K with 4 group rounds: 3–4 / 2 / 1 / 0).
   - The "Aktuálně" tab is **approved for all days** (2026-12-01).
2. **Statistiky / Statistics** (**approved** 2026-12-01): tiles (round, title favourite, prediction accuracy, best warband,
   best country, group of death); title odds over time + predicted top 10 (title / top 4 / bracket chance);
   warbands at Worlds + countries (WCP); prediction accuracy + performance vs expectation. Panels with a detail tab
   carry the LED arrow (as on whstats.com).
3. **Warbandy** (**approved**): table of all warbands (players, W–D–L, win % bar in the warband colour,
   expected, difference, expected bracket players, best player; click → its players), scatter expected vs actual
   (dot size = players, diagonal), matchup matrix of the 6 most played warbands (cells < 3 games grey).
4. **Země** (**approved**): table of all countries (as warbands + WCP; click → players), WCP stacked bars of the top 5
   players, regions from BCP. Country of a player = from his tournament history (BCP gives only the region).
   - Warbandy and Země: the "best player" column shows "–" until the warband / country has played at least one game
     (even with a single player) – user, 2026-12-01. Best player and the players of an opened warband / country are
     ranked by results at Worlds (TP, then OW %), never by the rating.
- Round clock source (user, 2026-12-02): the BCP timer wins whenever BCP has one – of the current round, of the next
  round (counting down to its start once the current one is over) and of round 1 before the start; the rulespack
  schedule is only the fallback. `whsim/bcp.py` fetches the timers of the current and the next round (BCP answers `{}`
  for a round without a timer; the BCP-clock project reads only the current round), `data.json` has `timers`.
- Round clock colours (user, 2026-12-02, after the BCP-clock display): default cyan; **green** = countdown to a start
  from a BCP timer (rulespack only: cyan); **yellow** = last 10 minutes of a round (BCP or rulespack); **red** =
  "přesčas" / "overtime" counting up (+mm:ss) after the end for at least 15 minutes, longer while some table of the
  round is unfinished (user, 2026-12-03), only then the countdown to the next round; until the end the clock counts
  down to the end even if all tables are finished. Once the next round is paired, the clock moves to it at once, even
  within those 15 minutes (user, 2026-12-03); **blinking magenta** = paused by the TO (BCP).
- Round clock: the countdown exactly in the middle (label left, round segments right); stacked on phones.
5. **Hráči** (**approved**; the whole design approved 2026-12-01): left a table of all players (search, group filter, sortable: overall place, player + country,
   warband, group + tier, W–D–L, OW %, chance to advance / title, ± vs expectation); right the selected player's
   detail: pre-event profile (rating, 2nd-ed events and win %, with the Worlds warband, aliases, sources), Worlds
   matches with the pre-match chance and hit/miss, head-to-head with other Worlds players. Opened also from table cards. No separate "Pavouk" tab: the bracket is on "Aktuálně".

## On every tab

- The six tiles (round, title favourite, prediction accuracy, best warband, best country, group of death) on every
  tab, at the top, in the same place on every tab (on "Aktuálně" above the round clock – user, 2026-12-01); long tile names wrap to two lines (user, 2026-12-01).
  "Not overwhelming" was meant for the main panels only.
- Once the bracket is shown (Sat–Sun) the "group of death" tile is gone (meaningless then); five tiles in a row
  on wide screens – user, 2026-12-01.
- Tournament names in the player detail (head-to-head, "Naposledy") are shortened by `whsim/eventname.py` (copy of
  `short_name` of the user's Tourney-to-GCal project): the game's name, format words, qualifier phrases, dates and
  league notes are dropped, ALL CAPS calmed – user, 2026-12-01.
- Tile colours all clearly different, no similar hues stacked in a column of the 3-column (iPad) grid: round blue,
  favourite gold, accuracy green, warband purple, country cyan (`--accent`), group of death red – user, 2026-12-01
  (gold above orange looked like the same colour; same rule as Tourney-stats).

- iPad portrait / windows 641–1100 px: the title on its own line, the subtitle on the next one together with the update
  indicator and the button (user, 2026-12-01).
- Phones (≤ 640 px, as Tourney-stats): the subtitle under the title, below it the update indicator and the button; the
  header is not sticky (scrolls away); the tabs wrap and look like buttons (user, 2026-12-01).
- Four groups side by side: a group panel too narrow for "Skupina 1" + "24 hráčů" (measured, the font decides; iPad
  landscape) shows "Sk. 1" (user, 2026-12-01).
- Header: title (with the update indicator and the button on its right), the subtitle "Barcelona · dates · players ·
  groups · BCP" on its own line **below the title** (one line was too long), update indicator (spinner while loading), and a "Statistiky WU ↗" / "WU statistics ↗"
  button to the game's statistics on whstats.com (Underworlds: https://whstats.com/underworlds/, Kill Team:
  "Statistiky KT ↗" → https://whstats.com/kill-team/, AoS → /age-of-sigmar/, 40K → /warhammer-40000/; where whstats.com
  has its Excel button). AoS and 40K call the armies "Frakce" / "Factions" as Tourney-stats does (Kill Team "Týmy").
- The header is tinted with the game's colour as in Tourney-stats (`html[data-game]`: Underworlds crimson #a3123f,
  Kill Team orange #f07a10, AoS scarlet #e0261a, 40K slate blue #3f6a8c; user, 2026-12-08).
- Footer: not affiliated with Games Workshop, data sources, link to whstats.com/underworlds, and: predictions are a
  statistical estimate for fun, not a certainty; the site is not for betting on games or tournaments and does not
  encourage betting.

The bracket panel's heading shows the players and the finished matches of the current bracket column ("32 hráčů · 0 / 4
dohráno"); phones show only the finished count, with the short title "Pavouk" (user, 2026-12-05).

Title odds over time (user, 2026-12-05): always six lines – the players still in the race by their chance, then those
knocked out last; the line of a knocked out player stops at the last point before the round he lost in, with no drop
to zero. Side by side with the longer "top 10"
panel the plot grows to the same height. Dropped players are last in the predicted top 10.

## Groups (Thu–Fri)

- Four group panels side by side (2 × 2 on iPad / narrower windows, stacked on phones), like the Discord image.
- Row: rank, player (name + warband with a colour swatch below), tier badge (shown as BCP numbers: 1 = A gold, 2 = B blue, 3 = C green, 4 = D purple),
  W–D–L, chance to advance (green background stronger with the chance). Dashed line after 8th ("top 8 → pavouk");
  40K after 4th ("top 4 → Shadow Round": the group Shadow Round decides the 2 who go on, so nobody is shown as
  certain to advance before BCP pairs the bracket).
- Under the LED title of each group: average strength, wins needed to advance (wins of the group's last qualifier averaged over the
  simulations, `cutWins`), "group of death".

## Tables of the round

- A card per table: the board in the middle (dark LED grid, table number, below it the result or a blinking
  "hraje se"), the players on both sides (surname, warband, chance: left blue, right orange), the winner's name
  green, the loser dimmed, a thin split bar of the chances at the bottom, a hit/miss mark in the top-right corner.
  A table still playing has a glowing border.
- More than 8 groups (Kill Team 16): the group buttons get a row of their own below the search and wrap as
  separate pills, nothing hidden (user, 2026-12-08).
- The result: best of three → games won (2:1) with the glory below; best of one (Kill Team) → only the points
  score (20:2), no games won (user, 2026-12-08).
- "hraje se" stays on one line: where the board is too narrow (bracket cards) its font gets smaller until it fits
  (user, 2026-12-05).
- Light theme (user, 2026-12-03): the board is not black but a pale cyan display with dark digits, pale green once
  finished. Since 2026-12-04 all LED displays (panel headings, round clock
  with its segments, compact header clock) are pale too; darker clock colours keep green / yellow / red readable.
- Warband names starting with "The " drop it where the whole name does not fit (everywhere the name is truncated:
  cards, group tables, other tables, tiles); where it fits, the name stays whole (user, 2026-12-04).
- Cards in a grid side by side (auto-fill, min 290 px), headed per group with table range, played, hits, bye.
- Browsing the rounds (user, 2026-12-01): the Tables panel has `<` `>` (right of the group switch) to look at earlier
  rounds of the group stage – at most up to the round being played (`>` is off there; the round being played is
  followed again as it advances). In the bracket phase the Bracket panel has a button "Stoly ze skupin" that shows the
  tables of the last group round (with the four groups below, as on Thu–Fri); `<` goes further back, `>` of the last
  group round returns to the bracket. State is in memory only (a reload shows the current round).
- Thu–Fri: a switch "Zobrazit skupiny: Sk. 1 … Sk. 4" above the legend turns single groups off in the Tables panel only
  (not the four group tables below); all on by default, remembered per browser (localStorage); one line on phones
  (label hidden under 480 px) – user, 2026-12-01.
- Search fields (user, 2026-12-02; design approved): a field "Search player, country, warband…" in the Tables panel
  (first in the row, the group switch and `<` `>` to its right; stacked on phones), in the Bracket panel (row with the
  "Stoly ze skupin" button; legend below, its scroll hint hidden on phones) and in both lower panels of the bracket
  days. A word that is a country (its code or the beginning of its name, 3+ letters) is an alternative to the other
  countries typed ("Polsko Španělsko" = tables with Polish or Spanish players, user 2026-12-02); the other words
  (name, alias = known nicknames, warband) must all match the same player; when no player has all of them they are
  alternatives ("Okólski Ignasiak" = either of the two; user 2026-12-02). Diacritics and case are ignored. Tables and lower panels hide the other tables ("found 3 tables of 22" below the field,
  "nothing found" note); the Bracket only highlights hits (`qhit`) and dims the rest (`qdim`) so the tree stays
  intact. Every field is independent and kept in memory only; the focus survives the minute refresh.
- Lower panels of the bracket days have `<` `>` as well (own state each): "Out of the bracket" exists from the 2nd
  bracket round (round 8; not shown in the 1st), `<` goes back to it, "World Bracket" from the 1st bracket round;
  `>` stops at the round being played. The round number is in the panel title.
- Visitor's picks (user, 2026-12-04): a star on each side of the split bar of a table card; a click picks that player
  as the winner (yellow), a click on the other star moves the pick, a second click removes it. A finished match takes no
  picks: only the picked star stays. Our result badge stays top right, the visitor's one is bottom right (no badge for
  a draw, as with ours). Hover or tap on a badge shows whose pick it was ("Náš tip: … (67 %) – vyšel",
  "Váš tip: … – nevyšel"; own bubble, a title does not show on touch). Picks are kept per pairing in the browser
  (localStorage `<page folder>.tips`, e.g. `wu-worlds-2026.tips`), across rounds. A pick is possible until BCP has the result.
- Inspired by the old Deckers site (gone since ~2022), drawn in our LED style.
- Marking tables (user, 2026-12-03): a click / tap anywhere on a table card except a player name marks it (gold frame
  and tint), a second one unmarks it; any number of tables, bracket cards included. The mark belongs to the pairing
  (not to the table number or the players, so a new round starts unmarked) and is remembered per browser
  (localStorage).

## Analytics

Google Analytics 4 (the same measurement ID as Tourney-stats, `GA_ID` in `build_site.py`) is added to `index.html` only
in the uploaded build (default output folder), not in test builds with `--out` (user, 2026-12-02). No custom events.

## Compact clock in the header

When the big round clock scrolls under the sticky header (Now tab only), a small box beside the tabs shows the round number, the same
time (same colours) and finished / all tables of the round. It never makes the
header taller and is left out when it does not fit (phones, narrow windows such as iPad mini portrait).

## Chance to qualify from the group

100 % / 0 % are shown only when the place is mathematically certain (`clinch` in data.json: group TP only, a tie is
never counted as certain; after the bracket is drawn, the real field). Once the last group round is paired, its
unfinished matches are taken pair by pair (two rivals playing each other cannot both lose), so the check is then exact
on points; before that each rival is judged alone. Otherwise 99–100 % is shown as 99 % and below 0.5 % as "<1 %".
