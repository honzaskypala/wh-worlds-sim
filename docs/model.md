# Model and simulation

## Pipeline (scripts in the project root)

| Script | Does | Output |
|---|---|---|
Games and events (BCP ids, sources, edition start, model parameters, schedule, WCP table, remote folder, live window)
are configured in `whsim/events.py`. `EV` below is `data/events/<slug>[-test]/`, `G` is `data/games/<game>/`.

| Script | Does | Output |
|---|---|---|
| `fetch_live.py --event SLUG [--test]` | BCP event, roster (groups), pairings, round timer | `EV/raw.json`, `state.json` |
| `extract_db.py --game wu\|kt` | the game's part of the Tourney-stats DB (current edition) | `G/tourney.sqlite` |
| `build_history.py --game wu\|kt` | history from `G/tourney.sqlite` | `G/history/games.json`, `aggregates.json`, `people.json`, `events.json` |
| `match_players.py --event SLUG` | links the event's players to their accounts, guesses the country, prints a review report | `EV/identity.json` |
| `predict.py --event SLUG [--state PATH] [--today D]` | fits the model, simulates the rest of the event | `EV/prediction.json`, frozen `match_predictions.json` |
| `update.py [--event SLUG]… [--test]` | the live cycle of each event (parallel), `docs/operations.md` | `EV/site/`, upload |
| `replay.py --event SLUG` | replays a finished event round by round: honest pre-match predictions and title-odds history | `EV/` |
| `bench_sim.py [--runs N] [--workers 1,4]` | times `sim.py` against `sim_fast.py` (start / after the groups), compares them | stdout |
| `backtest.py [--event SLUG] [--rolling] [--grid]` | backtest on an event (default Worlds 2025) / monthly rolling test of 2026 | stdout, `logs/` |
| `simulate_states.py` | replays Worlds 2025 stage by stage through `predict.build` | `data/sim/2025/summary.json` |
| `report.py` | the data report for the user (step 5) | `data/report/analysis.html` |

## History of Underworlds (2026-12-01)

- BCP: 390 events with pairings → 8 233 rounds with opponents; 206 older events (BCP no longer serves their
  pairings – Nov 2024 to Jun 2025) → each player's W/D/L only. Shadeglass: 111 events, 1 610 rounds.
  ChampionsHub: 83 events, 576 player results (W/D/L only). T³ has no player names → not used.
- Identity: BCP account id; Shadeglass/ChampionsHub by name and aliases (`input/wu-worlds-2026/players.csv`),
  corrections in `input/wu-worlds-2026/identity_overrides.csv`. All 89 Worlds players have history.

## Strength model (`whsim/model.py`)

`logit P(A beats B) = calib × [(κ_country + θ_player + δ_player,warband + ω_warband)_A − (…)_B + μ_wA,wB]`
– priors (shrinkage) give few results little weight; recency half-life 150 days for warband terms, 365 for player
terms; W/D/L-only results count against the average of the other players of that event (weight 0.6).
The country (scene) term κ is learnt only from games between players of different countries: without it a player
winning 85 % at home in a weaker scene outranked one winning 56 % in a very strong one.

Identity across sources for everybody (`identity.global_key_map`): a Shadeglass/ChampionsHub account joins the BCP
account with the same full name (one candidate, no country conflict). Countries stated by an event roster (Worlds
2025 `countryCode`) count 10 votes – without them Worlds 2025's Polish top players (who did not come back) had no
country and their results did not lift the Polish scene. Event size weighting: weight × (players/16)^0.3 (0.4…2).
Manual corrections: `input/<event>/rating_adjustments.csv` (rating points + reason, only when agreed with the user).

Underworlds tests (`GAMES["wu"]["params"]` in `whsim/events.py`: calib 0.8, size_exp 0.3, the rest `model.DEFAULTS`):
- Monthly rolling test 2026-05…11 (1 940 rounds of players with ≥ 3 earlier results): 65.6 % winners right,
  Brier 0.207 (coin 0.250). Best grid point (half-life 90 / 730 days, s_theta 0.8) 0.2035, but over-confident at
  Worlds 2025 (0.254) – not used.
- Worlds 2025 (320 rounds, history before the event): 57 % winners right, Brier 0.242 (coin 0.250).
- Replay of Worlds 2025 (`simulate_states.py`): before the start the top-16 forecast had no skill over the base rate
  (Brier 0.194 vs 0.186), after round 3 half played 0.091; final top-10 overlap 8/10. Each run 4–6 s.
- Sensitivity: the 2026 pre-event favourites changed a lot with the scene and size terms (Spanish players → Polish
  and Spanish players mixed): treat pre-event odds as uncertain; they firm up after the first rounds.

## Kill Team (2026-12-08)

- History: BCP + ChampionsHub since 2024-10-05 (3rd edition): 66 226 games, 19 322 W/D/L rows, 16 180 people; draws
  6.0 % of rounds. A fit takes ~35 s on the Mac (pure Python, 60 sweeps).
- Parameters (`GAMES["kt"]["params"]`): calib 1.0, size_exp 0.3, **no country term** (`s_kappa` 0).
- Why no κ: fitted on the history before Worlds 2026 it came out Spain +0.81 … USA −0.52 (a few hundred games between
  countries each) and made the Worlds 2026 predictions worse: 1 604 rounds, 59.0 % winners right, Brier 0.239 at
  calib 0.8 (best 0.225 at calib 0.3) against 65.3 %, Brier 0.207 without κ at calib 1.0; even a weak prior
  (s_kappa 0.15) cost 5 points of hit rate. Likely reason: games between countries are played by travellers, who are
  not typical of their scene (Worlds 2025 in Atlanta: foreign qualifiers against the home field).
- calib: without κ the best value is ~1.0 everywhere – Worlds 2026 (0.207 at 1.0 and 1.15), Worlds 2025 (610 rounds,
  64 % right, Brier 0.222 at 1.0 vs 0.223 at 0.8), monthly rolling test 2026-05…11 (18 510 rounds, Brier 0.191 at
  1.0, 0.194 at 0.8). Unlike Underworlds, Kill Team needs no damping at Worlds.

## Warm start of the fit (2026-12-08)

`predict.py` saves the fitted terms (`EV/fit_state.pickle`) and starts the next fit from them with 10 sweeps instead of
60 from scratch, when the parameters and the history are the same and every earlier pairing of the event is still
there (else a cold fit, e.g. after BCP re-paired a round). It is not an incremental update: every fit runs on all
current data, the last fit is only the starting point, so corrected results count like new ones. Kill Team, max |Δp|
over player pairs against a cold 60-sweep fit: half a round of new results 0.0005 (cold 60 vs 120 sweeps: 0.0007);
1 / 10 / 148 corrected results 0.0002 / 0.0005 / 0.0016. Time on the Mac 6.6 s instead of 35 s; NAS cold ~50 s.
`replay.py` removes the saved fit before it starts.

## Simulation (`whsim/sim.py`)

Group stage by the rulespack (tiers in round 1, then by record, no rematches, bye = win, cut by TP → OW% → random),
Championship Bracket seeded, then paired within the win path **randomly** (as at Worlds 2025 – the bracket is not a
fixed tree), no draws; places 1/2/3–4 by the rulespack, the rest by total TP. Real results and published pairings
are never simulated. Draw probability `draw_base` × 4p(1−p) in the group stage (per game: Underworlds 5 %, Kill
Team 7 %). Group count and the cut per group come from BCP (`qualifiersPerPool`, else bracket size / groups). Opponent Win % is rounded to 9 places: equal
OW % differed in the last float bit (set order), so ties between groups were decided by float noise, not by lot.

### Numba engine (`whsim/sim_fast.py`, 2026-12-08)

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

The first call compiles (M1 9 s, NAS 18 s) and caches the machine code in `whsim/__pycache__` (`cache=True`); later
processes load it in ~0.1 s. Data never trigger a recompile (only the argument types count); a change of
`sim_fast.py`, Numba, Python or the CPU does. The cache must therefore sit on a persistent, writable disk (the mounted
checkout on the NAS). On the Mac Numba lives in the gitignored `.venv` (`python3 -m venv .venv && .venv/bin/pip install
numba`); plain `python3` uses the fallback.
