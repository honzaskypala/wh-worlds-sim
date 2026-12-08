# Event format – WCW 2026 Warhammer Underworlds (Kill Team at the end)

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
