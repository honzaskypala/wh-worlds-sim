# Event format – WCW 2026 Warhammer Underworlds (Kill Team, Age of Sigmar and 40K at the end)

Sources: the rulespack (player pack PDF, link in `INITIAL-INSTRUCTIONS.md`) and the BCP event
`FMoT8NY2o9qR`, read 2026-12-01. **BCP wins over the rulespack** where they differ.

## Basics

- Barcelona, Fira de Barcelona Montjuïc. Times below are local (CET = UTC+1).
- Nemesis format, every round is Best of Three; the deck may not change between games.
- 11 rounds: 6 in the Group Stage (Thu–Fri), 5 in Bracket Play (Sat–Sun). BCP: `numberOfRounds` 11,
  `pairingStyle` swiss, `defaultRoundLength` 10800 s.
- Match result on BCP: `gameResult` 2 = win, 1 = draw, 0 = loss; Tournament Points 3 / 1 / 0.
- Game clocks: game 1 40 min, game 2 30 min, game 3 15 min per player.

## Schedule (local time)

| Day | Round | Time |
|---|---|---|
| Thu 3 Dec | Group R1 / R2 / R3 | 10:00–13:00 / 14:00–17:00 / 17:30–20:30 |
| Fri 4 Dec | Group R4 / R5 / R6 | 09:00–12:00 / 13:00–16:00 / 16:30–19:30 |
| Fri 4 Dec | Results review, finalisation | 19:00–19:45, 19:45–20:00 |
| Sat 5 Dec | Bracket R1 / R2 / R3 | 09:00–12:00 / 13:00–16:00 / 16:30–19:30 |
| Sun 6 Dec | Bracket R4 / R5 | 10:00–13:00 / 14:30–17:30 |
| Sun 6 Dec | Awards | 19:30–20:30 |

(The Sunday table in the PDF is misaligned; the times above are the consistent reading.)
The live round timer is on BCP: `GET /v1/events/{id}/timer?round=N` (see `data-sources.md`).

## Group Stage

- Rulespack: 8 groups, top 4 of each → Championship Bracket of 32.
- **BCP has 4 groups** (`groupID` 1–4: 24 / 21 / 22 / 22 players on 2026-12-01). Assumption until
  confirmed by the bracket: top **8** of each group (32 / number of groups).
- Players can be **moved to another group**, even just before the start – always take the group from BCP.
- R1 is tier-seeded inside the group: A vs D, B vs C (tiers from Warhammer Global Rankings; BCP
  `groupName` = "Region : Tier X"; since the final 2026 setup a plain region + numeric `tier` 1–4 = A–D, `groupID` = group, checked 2026-12-03). Later rounds: same record, then random within the win path.
  BCP avoids same-country pairings and rematches where possible.
- Ties at the cutoff: Opponent Win %, then Victory Points (glory), then head-to-head, then random.
- BCP event settings (checked 2026-12-03): TP → Oppt. Game Win % (each opponent at least 33 %) → Glory Points → random.
  The page orders groups the same way (plus games played during a round; the prediction instead of random).
- Draws are possible in the Group Stage.

## Championship Bracket (32)

- Seeded by Group Stage record, then OW%, then VP, then random. Bracket R1 is seed-paired
  (presumably 1 v 32 …), then the "win path" pairing continues.
- No draws: a tied Bo3 continues with extra games (only glory from games 1–3 counts).
- In effect **single elimination for the title**, but everybody keeps playing all 5 rounds: only one player
  can finish 5-0 (World Champion). Final loser = 2nd. 3rd/4th = the semi-final losers (to the champion's
  and to the runner-up's semi). Other bracket places by the standard placing metrics.
- Last year (2025, 16 players, rounds 7–10) worked the same way: all 16 played all 4 rounds, the
  champion went 4-0 and the runner-up lost only the final. It was not double elimination.
- All bracket players rank above every World Bracket player.

## World Bracket (the rest)

- Everyone plays 5 more rounds, in sub-groups by Group Stage wins (4–5 / 3 / 0–2 wins).

## Country scoring (rulespack)

- World Championship Points (WCP) per placing in each category; Country Score = sum of the top 5.
- BCP 2026 players carry a region (`groupName`), no country code (2025 had `countryCode`).

## Kill Team (WCW 2026, BCP `OCYmsVJfUvMj`)

Sources: the [Kill Team player pack](https://warcomprod2024productionstorage.s3.eu-west-2.amazonaws.com/event-packs-2026/kt-digital-player-pack-1-world-championships-of-warhammer-hqskmwgc0y-cpj9xzk0uz.pdf)
(sections 2, 6.1, 6.5) and BCP, read 2026-12-08. Only the differences from Underworlds above:

- One game per round (no best of three), 11 rounds, same schedule as Underworlds. Draws possible in the Group Stage
  (6 % of all rounds in the history, `draw_base` 7 %), none in the Championship Bracket (a studio tiebreak).
- **16 groups** (BCP `groupID` 1–16, 18–20 players, 296 players), the **top 2** of each → Championship Bracket of 32
  (BCP `group_phase.config.qualifiersPerPool` = 2). Tiebreaks at the cut: Opponent Win %, Victory Points,
  head-to-head, random.
- **3rd/4th place**: the semi-final losers play each other in round 11 (pack 6.5.5 and BCP) – the event config
  `third_place: "match"`; Underworlds ranks the semi-final loser to the champion 3rd (`"champion"`).
- World Bracket: sub-groups by Group Stage wins (4–5 / 3 / 0–2), as in Underworlds.
- Generalship WCP: 1st 10, 2nd 9, 3rd 8, 4th 7, 5th–16th 6, 17th–32nd 5, 33rd–64th 4, 65th–100th 3, 101st–150th 2,
  the rest 1 (`WCP_KT_2026` in `whsim/events.py`).

## Age of Sigmar and 40K (WCW 2026, BCP `9E5emIC0LgQo` and `ej81ECrIXoRh`; development only)

Sources: the [AoS player pack](https://warcomprod2024productionstorage.s3.eu-west-2.amazonaws.com/event-packs-2026/aos-digital-player-pack-1-world-championships-of-warhammer-3bhlabg2xu-6nfawu0rab.pdf)
and the [40K player pack](https://warcomprod2024productionstorage.s3.eu-west-2.amazonaws.com/event-packs-2026/40k-digital-player-pack-1-world-championships-of-warhammer-twbqwxwwyt-4ixkub0rcb.pdf)
(sections 2, 6.1, 6.5) and BCP, read 2026-12-08. Only the differences from Kill Team above:

- **8 rounds**: 4 Group Stage rounds (Thu–Fri), 4 bracket rounds (Sat–Sun), 4 hours each
  (`WCW_2026_BATTLE_SCHEDULE`). One game per round; draws in the Group Stage only (history: AoS 3.2 %, 40K 3.7 %
  of all rounds, `draw_base` 4 %).
- 16 groups (AoS 325 players, 40K 1002), top 2 of each → Championship Bracket of 32 (BCP `qualifiersPerPool` 2).
  40K has tiers A–D, AoS almost none.
- **Shadow Rounds** – games outside the 8 rounds, **not on BCP**, not counted in any standings or awards, no draws.
  In effect one more bracket round the evening before:
  - **40K only, Friday evening** (group Shadow Round): the top 4 of each group play (assumed 1 v 4, 2 v 3 – the pack
    says only that the judges pair it); the 2 winners per group form the bracket of 32 (BCP pod 1 of round 5:
    exactly 2 per group), the losers go to the World Bracket's 3-win sub-group even with 4 wins. Event config
    `group_shadow: 4`.
  - **Both, Saturday evening** (bracket Shadow Round): the 8 still unbeaten after bracket round 2 play; the 4 winners
    play the semi-finals (BCP pod 1 of round 7: 2 pairings), the 4 losers play on in pod 2 with the rest of the
    bracket, still 2-0 on BCP. Event config `bracket_shadow: 2`.
- BCP pods in the bracket rounds: 1 = Championship Bracket (rounds 5–6: all 16 pairings; rounds 7–8: semi-finals,
  then final + 3rd-place match), 2 = the other bracket players (rounds 7–8), 3–6 = World Bracket sub-groups.
- 3rd/4th: the semi-final losers play each other in round 8 (`third_place: "match"`).
- World Bracket sub-groups by Group Stage wins: 3 / 2 / 1 / 0 (pack 6.5.7).
- Generalship WCP: the same table as Kill Team (`WCP_KT_2026`).
- Simulation (`whsim/sim.py`, `whsim/sim_fast.py`): the group Shadow Round is simulated until BCP pairs round 5
  (then pod 1 of the bracket rounds is the real bracket); the bracket Shadow Round is simulated until BCP pairs
  round 7, then its winners are pod 1 of round 7 (`shadow_ids`). A Shadow Round loser can no longer place 1st–4th.
