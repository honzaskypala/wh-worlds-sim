# Model and simulation

## Pipeline (scripts in the project root)

| Script | Does | Output |
|---|---|---|
| `fetch_live.py [--event ID]` | BCP event, roster (groups), pairings, round timer | `data/live/<event>/raw.json`, `state.json` |
| `extract_db.py` | Underworlds part of the Tourney-stats DB → `data/tourney-wu.sqlite` | `data/tourney-wu.sqlite` |
| `build_history.py` | 2nd-edition history from `data/tourney-wu.sqlite` | `data/history/games.json`, `aggregates.json`, `people.json`, `events.json` |
| `match_players.py` | links Worlds players to their accounts, guesses the country, prints a review report | `data/identity.json` |
| `predict.py [--state PATH] [--today D]` | fits the model, simulates the rest of the event | `data/out/<event>/prediction.json`, frozen `match_predictions.json` |
| `bench_sim.py [--runs N] [--workers 1,4]` | times `sim.py` against `sim_fast.py` (start / after the groups), compares them | stdout |
| `backtest.py [--rolling] [--grid]` | Worlds 2025 backtest / monthly rolling test of 2026 | stdout, `logs/` |
| `simulate_states.py` | replays Worlds 2025 stage by stage through `predict.build` | `data/sim/2025/summary.json` |
| `report.py` | the data report for the user (step 5) | `data/report/analysis.html` |

## History (2026-12-01)

- BCP: 390 events with pairings → 8 233 rounds with opponents; 206 older events (BCP no longer serves their
  pairings – Nov 2024 to Jun 2025) → each player's W/D/L only. Shadeglass: 111 events, 1 610 rounds.
  ChampionsHub: 83 events, 576 player results (W/D/L only). T³ has no player names → not used.
- Identity: BCP account id; Shadeglass/ChampionsHub by name and aliases (`input/players.csv`), corrections in
  `input/identity_overrides.csv`. All 89 Worlds players have history.

## Strength model (`wuw/model.py`)

`logit P(A beats B) = calib × [(κ_country + θ_player + δ_player,warband + ω_warband)_A − (…)_B + μ_wA,wB]`
– priors (shrinkage) give few results little weight; recency half-life 150 days for warband terms, 365 for player
terms; W/D/L-only results count against the average of the other players of that event (weight 0.6).
The country (scene) term κ is learnt only from games between players of different countries: without it a player
winning 85 % at home in a weaker scene outranked one winning 56 % in a very strong one.

Identity across sources for everybody (`identity.global_key_map`): a Shadeglass/ChampionsHub account joins the BCP
account with the same full name (one candidate, no country conflict). Countries stated by an event roster (Worlds
2025 `countryCode`) count 10 votes – without them Worlds 2025's Polish top players (who did not come back) had no
country and their results did not lift the Polish scene. Event size weighting: weight × (players/16)^0.3 (0.4…2).
Manual corrections: `input/rating_adjustments.csv` (rating points + reason, only when agreed with the user).

Tests (`PARAMS` in `predict.py`: calib 0.8, size_exp 0.3, the rest `model.DEFAULTS`):
- Monthly rolling test 2026-05…11 (1 940 rounds of players with ≥ 3 earlier results): 65.6 % winners right,
  Brier 0.207 (coin 0.250). Best grid point (half-life 90 / 730 days, s_theta 0.8) 0.2035, but over-confident at
  Worlds 2025 (0.254) – not used.
- Worlds 2025 (320 rounds, history before the event): 57 % winners right, Brier 0.242 (coin 0.250).
- Replay of Worlds 2025 (`simulate_states.py`): before the start the top-16 forecast had no skill over the base rate
  (Brier 0.194 vs 0.186), after round 3 half played 0.091; final top-10 overlap 8/10. Each run 4–6 s.
- Sensitivity: the 2026 pre-event favourites changed a lot with the scene and size terms (Spanish players → Polish
  and Spanish players mixed): treat pre-event odds as uncertain; they firm up after the first rounds.

## Simulation (`wuw/sim.py`)

Group stage by the rulespack (tiers in round 1, then by record, no rematches, bye = win, cut by TP → OW% → random),
Championship Bracket seeded, then paired within the win path **randomly** (as at Worlds 2025 – the bracket is not a
fixed tree), no draws; places 1/2/3–4 by the rulespack, the rest by total TP. Real results and published pairings
are never simulated. Draw probability 5 % × 4p(1−p) in the group stage. Opponent Win % is rounded to 9 places: equal
OW % differed in the last float bit (set order), so ties between groups were decided by float noise, not by lot.

### Numba engine (`wuw/sim_fast.py`, 2026-12-08)

The same rules compiled with Numba; `predict.py` uses it with **50 000 runs on all cores but one** (`SIM_THREADS`, at least 1: M1 7, NAS 3).
Without Numba it falls back to `sim.py` on processes with at most 20 000 runs. The runs are split into 64 seeded chunks,
so a seed gives the same numbers on any machine and thread count; the random stream differs from `sim.py`, the two
agree within the Monte Carlo error (`bench_sim.py`: max |z| ≈ 3 over 90 players, as between two seeds of `sim.py`).
A pure-NumPy version was not tried: Swiss pairing with rematch avoidance does not vectorize across runs.

| 20 000 runs | `sim.py` 1 core | `sim.py` all cores | Numba 1 thread | Numba all threads |
|---|---|---|---|---|
| M1, from the start | 23.5 s | 6.3 s (8) | 1.65 s | 0.53 s |
| M1, after the groups | 13.5 s | 3.5 s | 0.73 s | 0.19 s |
| NAS N100, from the start | 39.8 s | 18.2 s (4) | 2.33 s | 0.84 s |
| NAS N100, after the groups | 24.2 s | 11.2 s | 1.35 s | 0.43 s |

The first call compiles (M1 9 s, NAS 18 s) and caches the machine code in `wuw/__pycache__` (`cache=True`); later
processes load it in ~0.1 s. Data never trigger a recompile (only the argument types count); a change of
`sim_fast.py`, Numba, Python or the CPU does. The cache must therefore sit on a persistent, writable disk (the mounted
checkout on the NAS). On the Mac Numba lives in the gitignored `.venv` (`python3 -m venv .venv && .venv/bin/pip install
numba`); plain `python3` uses the fallback.
