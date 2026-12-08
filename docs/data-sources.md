# Data sources

## BCP API

- Base `https://newprod-api.bestcoastpairings.com`, header `client-id: web-app`. Spec:
  `honzaskypala/bcp-api` (`bcp-api.yaml`).
- **Send a User-Agent of our own** (`wh-worlds-sim/1.0`): Python's default `Python-urllib` gets
  `403 {"error":"forbidden request"}`. Never spoof a browser.
- At most one request per 2 s (all of BCP, Shadeglass, ChampionsHub together).
- Endpoints used:
  - `GET /v2/events/{id}` – name, dates, `status` {started, ended, currentRound, numberOfRounds, podRound},
    `flags` (2026: `hideLists`, `hidePlacings`, `hidePlayerCount` = true).
  - `GET /v1/events/{id}/players[?placings=true]` – `active[]`: `id` (event player id = `player1Id`/`player2Id`
    in pairings), `userId`, `user` {firstName, lastName}, `groupID` (= group 1–4), `groupName`
    ("Region : Tier X" in 2025; 2026 final: plain region plus numeric `tier` 1–4 = A–D, `extendedGroupName` "Group 02: Northern Europe"), `team`, `dropped`, `checkedIn`; with placings also `placing`, `metrics`, `games`,
    `pod_games`, `podNum`. The `deleted[]` list holds only ids and timestamps.
  - `GET /v1/pairings?eventId=…&pairingType=Pairing&limit=500&expand[]=player1&expand[]=player2` →
    `{data, nextKey}`: `round`, `table`, `player1Id`, `player2Id`, `podNum`, `isDone`, `published`, `metaData`
    (`p1-gameResult`, `p1-gamePoints` = glory, `in-p1-numberOfWins` = games won in the Bo3,
    `p1-gameN-Points`, …).
  - `GET /v1/events/{id}/timer?round=N` → `{timerLength, startTime, endTime, timerPaused, pausedTimeRemaining}`
    or `{}` (no timer). Used by the user's BCP-clock project too.
  - `GET /v1/eventplacings?userId=…` – a player's event history.
- 2026 hides factions on BCP; warbands come from the user's image (`input/warbands.csv`, tracked in git; to be made).
- 2025 event (`IaDn1zzGAq5b`): 65 players, rounds 1–6 Swiss for all (33 pairings incl. bye), rounds 7–10
  with `podNum` 1 = top 16 (8 pairings) and `podNum` 2 = the rest; `groupName` was the country.

## Tourney-stats database

- `data/tourney.sqlite` of the Tourney-stats project (path in `CLAUDE.local.md`), ~2.8 GB, read only.
- `extract_db.py --game wu|kt` copies the game's events of the current edition (source ids in `whsim/events.py`) to
  `data/games/<game>/tourney.sqlite` (Underworlds ~60 MB, Kill Team 4 880 events, 136 MB); `build_history.py --game`
  reads only that copy. Run both again to refresh.
- Tables `games`, `events`, `event_details`, `event_extra` (raw JSON per source), `cards`.
- Underworlds game ids: BCP `Z8rcM0GCLw`, ChampionsHub `wh_uw`, Shadeglass `wh_uw`, New Recruit
  `warhammer-underworlds`, T³ `167`.
- 2nd edition = events since **2024-11-16** (Tourney-stats `wu_nemesis.SECOND_EDITION`). Counts on
  2026-12-01: BCP 731, ChampionsHub 91, Shadeglass 114, T³ 33, New Recruit 2.
- Kill Team game ids: BCP `kQGCslQaL7`, ChampionsHub `kt` (Shadeglass has none; T³ `177` and New Recruit not used).
  Current edition since **2024-10-05**.
- Age of Sigmar: BCP `OY8FCPBf6O`, ChampionsHub `aos`, 4th edition since **2024-07-13** (Tourney-stats `EDITIONS`).
  40K: BCP `WGMSzfKFYA`, ChampionsHub `wh40k`, since the start of **10th edition, 2023-06-24** (the user: 11th
  edition, 2026-06-20, is too short and changed little). Both development only. Counts on 2026-12-08: AoS BCP 7 554
  events (3 440 with pairings, 89 862 games), ChampionsHub 470; 40K BCP 42 407 (16 113 with pairings, 501 145 games),
  ChampionsHub 660. T³ (AoS `142`, 40K `3`, 2 587 40K events) and New Recruit are not used yet (`build_history.py`
  reads only BCP, Shadeglass, ChampionsHub).
- Per-game data: BCP `event_extra` kind `pairings` (compact: `round, p1, p2, r1, r2` with event player ids;
  names and factions in `event_details`), Shadeglass `Rounds[].pairs[]` (Winner1–3). ChampionsHub details have
  only each player's final W/D/L (`submission.people[].finalResult`).
- Tourney-stats' `sources/*.load()` gives normalised events (see its `sources/__init__.py`); `opp` there has
  only the opponent's faction, not the opponent.
