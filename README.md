# Ladder vs. Tournaments in Pokémon Champions Doubles

BUS 32120 (Data Analysis with Python and SQL) final project. It extends my midterm, `pokemon_champions_midterm.ipynb`.

## Question

**Does ladder success show what wins tournaments? And do unpredictable Pokémon (more varied movesets) do better on ladder than their tournament results suggest?**

- **Audience:** competitive Pokémon Champions Doubles players who practice on the online ladder to prepare for tournaments.
- **Why it matters:** ladder rank is the most visible signal of what's good. But on ladder you can't see the opponent's moves or items, while official tournaments use open team sheets. If the two kinds of success diverge, players need to know which ladder signals to trust.
- **Scope:** regulation M-C (September 9 to December 2, 2026): ladder seasons M6 to M8, 12 official events and 467 online events.

## Main Findings

- **Ladder standing is a filter, not a ranking.** Pokémon outside the ladder's top fifth mostly lose in tournaments (pooled win rates 43% to 46%). Within the top fifth, ladder order doesn't sort tournament results.
- **Five ladder traps:** Indeedee-F, Golisopod, Tyranitar, Gardevoir and Metagross are top 30 on ladder but win clearly below the 49.2% field rate.
- **Nine tournament-proven picks the ladder underrates,** ranked 33rd to 48th: Annihilape, Basculegion-F, Delphox, Kommo-o, Dragonite, Glimmora, Arcanine-Hisui, Froslass and Primarina.
- **Unpredictability:** among viable Pokémon, varied movesets go with doing better on ladder than in tournaments. The link is modest, though: it doesn't predict individual Pokémon (test ROC AUC 0.56), and an official-vs-online comparison didn't confirm the open-team-sheet mechanism.

## Data Sources

| Source | Used for | Access |
|---|---|---|
| [Pokémon Champions Battle Data API](https://championsbattledata.com/api_guide) | Ladder rankings, top-10 builds and teammates, stats and types (main dataset) | Public JSON API |
| [pokedata.ovh](https://pokedata.ovh/standings2/) | Standings and open team sheets of official events | Public JSON files; robots.txt allows all |
| [Limitless API](https://play.limitlesstcg.com/api) | Standings and team lists of online events | Public API, no key; rate limit respected |
| [Limitless VGC](https://limitlessvgc.com) | Regulation of each official event | Public pages; robots.txt allows all |
| [PokéAPI](https://pokeapi.co) | Type matchups | Public API |

Requests are spaced out with `time.sleep`, and every result is cached to CSV. The raw tournament downloads contain real player names, so they stay out of the repo (`Data/raw/` is in `.gitignore`). The published CSVs use anonymous player IDs.

## How to Run

1. Install Python 3.12 or newer, then the packages:

   ```
   pip install -r requirements.txt
   ```

2. Open the project folder and run **`final_project.ipynb`** top to bottom. All data loads from the cached CSVs in `Data/`, so no API calls are made and the run takes about a minute.
3. Run **`sql_queries.ipynb`** top to bottom. It reads the CSVs that `final_project.ipynb` saves.

**Re-pulling data is a deliberate choice:** delete the CSV for a source and the notebook pulls it again (the online tournament standings take about 50 minutes because of the API's rate limit). Each pull cell checks for its CSV with `os.path.exists` before calling an API.

## Files

| File | What it is |
|---|---|
| `final_project.ipynb` | The full analysis: introduction, data pull, name matching, data quality, feature engineering, SQL, EDA, models and conclusion. |
| `sql_queries.ipynb` | The 13 SQL queries only, each with what it does, how, why, and what it returned. |
| `sql_queries.py` | The query text and table list, imported by both notebooks so they always run the same SQL. |
| `requirements.txt` | Python packages. |
| `pokemon_champions_midterm.ipynb` | The midterm this project builds on. |
| `Data/` | Cached data (see below). |

### Main CSVs in `Data/`

| File | Contents |
|---|---|
| `ladder_rankings_mc.csv` | Ladder position of each Pokémon in M6, M7 and M8. |
| `ladder_battle_rows_M6.csv`, `_M7.csv`, `_M8.csv` | Top-10 moves, items, abilities, natures, spreads and teammates per Pokémon and season. |
| `metadata.csv`, `type_matchups.csv` | Stats, types and forms; type effectiveness. |
| `regulations.csv` | Ladder season to regulation mapping. |
| `official_events.csv`, `official_event_regulations.csv` | Official event list and each event's regulation. |
| `official_players.csv`, `official_teams.csv` | Anonymized official records and team sheets. |
| `online_events_listed.csv`, `online_players.csv`, `online_teams.csv` | Online event list, anonymized records and team lists. |
| `tourney_events_mc.csv`, `tourney_players_mc.csv` | Combined M-C events and player records. |
| `tourney_pokemon_events_mc.csv` | One row per Pokémon per event: count, wins, losses, ties. |
| `tourney_by_reg_mc.csv` | One row per Pokémon per regulation: usage share, games, win rate (overall, official, online). |
| `build_variety_mc.csv`, `pokemon_profile_mc.csv`, `ladder_pokemon_mc.csv` | Build-variety features, typing profile and gap outcome, and name keys used by the SQL queries. |
| `pokemon_features_mc.csv` | The full feature table, one row per ladder Pokémon. |
