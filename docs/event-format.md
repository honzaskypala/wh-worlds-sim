# Event format – WCW 2026 Warhammer Underworlds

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
