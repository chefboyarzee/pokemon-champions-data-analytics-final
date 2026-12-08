"""SQL queries for the Pokémon Champions ladder vs. tournaments project.

Both final_project.ipynb and sql_queries.ipynb import this file, so the two notebooks
always run the same query text. Each query is a plain SQLite string.

:min_games is a named parameter: pass params = {"min_games": MIN_GAMES} to pd.read_sql_query.
"""

# Minimum tournament games for a win rate (justified in final_project.ipynb, Feature Engineering)
MIN_GAMES = 200

# Tables loaded into the in-memory database: table name -> CSV file(s) in the Data folder
table_files = {
    "regulations": ["regulations.csv"],
    "ladder_rankings": ["ladder_rankings_mc.csv"],
    "ladder_pokemon": ["ladder_pokemon_mc.csv"],
    "metadata": ["metadata.csv"],
    "battle_rows": ["ladder_battle_rows_M6.csv", "ladder_battle_rows_M7.csv", "ladder_battle_rows_M8.csv"],
    "tourney_events": ["tourney_events_mc.csv"],
    "tourney_players": ["tourney_players_mc.csv"],
    "pokemon_events": ["tourney_pokemon_events_mc.csv"],
    "tourney_by_reg": ["tourney_by_reg_mc.csv"],
    "build_variety": ["build_variety_mc.csv"],
    "pokemon_profile": ["pokemon_profile_mc.csv"],
}

queries = {}

# 1. GROUP BY: is the tournament pull complete and sensible?
queries["q01_pull_check"] = """
SELECT e.regulation,
       e.source,
       COUNT(DISTINCT e.event_id)   AS events,
       COUNT(p.player_id)           AS players,
       SUM(p.has_team)              AS team_sheets,
       SUM(p.wins)                  AS wins,
       SUM(p.losses)                AS losses,
       MIN(e.players)               AS smallest_event,
       MAX(e.players)               AS largest_event,
       MIN(e.date)                  AS first_event,
       MAX(e.date)                  AS last_event
FROM tourney_events AS e
JOIN tourney_players AS p
  ON p.event_id = e.event_id
GROUP BY e.regulation, e.source
ORDER BY e.source
"""

# 2. JOIN: stats and types for each ranked Pokémon
queries["q02_ladder_stats"] = """
SELECT r.season,
       r.position,
       lp.name,
       m.types,
       m.hp, m.atk, m.def, m.spa, m.spd, m.spe,
       m.total
FROM ladder_rankings AS r
JOIN ladder_pokemon AS lp
  ON lp.showdownId = r.showdownId
JOIN metadata AS m
  ON m.saved_name = lp.metadata_name
WHERE r.season = 'M8'
ORDER BY r.position
"""

# 3. LEFT JOIN: ladder Pokémon with no tournament data
queries["q03_missing_from_tournaments"] = """
SELECT lp.name,
       g.regulation,
       MIN(r.position)            AS best_position,
       ROUND(AVG(r.position), 1)  AS mean_position
FROM ladder_rankings AS r
JOIN regulations AS g
  ON g.season = r.season
JOIN ladder_pokemon AS lp
  ON lp.showdownId = r.showdownId
LEFT JOIN tourney_by_reg AS t
  ON t.showdownId = r.showdownId
 AND t.regulation = g.regulation
WHERE t.showdownId IS NULL
GROUP BY lp.name, g.regulation
ORDER BY best_position
"""

# 4. JOIN (plus a window function): the modeling table, one row per Pokémon per regulation
queries["q04_model_table"] = """
WITH ladder_season AS (
    SELECT r.showdownId,
           r.season,
           g.regulation,
           r.position,
           1 - (r.position - 1) * 1.0 / (COUNT(*) OVER (PARTITION BY r.season) - 1) AS season_percentile
    FROM ladder_rankings AS r
    JOIN regulations AS g
      ON g.season = r.season
),
ladder_summary AS (
    SELECT showdownId,
           regulation,
           AVG(season_percentile) AS ladder_percentile,
           MIN(position)          AS best_position,
           AVG(position)          AS mean_position
    FROM ladder_season
    GROUP BY showdownId, regulation
)
SELECT l.showdownId,
       p.name,
       l.regulation,
       l.ladder_percentile,
       l.best_position,
       l.mean_position,
       COALESCE(t.tourney_usage_share, 0) AS tourney_usage_share,
       COALESCE(t.tourney_games, 0)       AS tourney_games,
       t.tourney_wins,
       t.tourney_losses,
       CASE WHEN t.tourney_games >= :min_games THEN t.tourney_win_rate END AS tourney_win_rate,
       t.official_games,
       t.official_win_rate,
       t.online_games,
       t.online_win_rate,
       p.tourney_usage_percentile,
       p.ladder_vs_tourney_gap,
       p.ladder_favored,
       b.top4_move_share,
       b.move_entropy,
       b.flex_slot_share,
       b.moves_above_10,
       b.unlisted_move_share,
       b.top_item_share,
       b.items_above_5,
       b.top_item,
       b.mega_flag,
       b.protect_share,
       p.types,
       p.type_1,
       p.total,
       p.spe,
       p.speed_tier,
       p.weak_count,
       p.resist_count
FROM ladder_summary AS l
LEFT JOIN tourney_by_reg AS t
  ON t.showdownId = l.showdownId
 AND t.regulation = l.regulation
JOIN build_variety AS b
  ON b.showdownId = l.showdownId
JOIN pokemon_profile AS p
  ON p.showdownId = l.showdownId
ORDER BY l.ladder_percentile DESC
"""

# 5. Window: tournament win-rate rank next to ladder rank
queries["q05_rank_disagreement"] = """
SELECT name,
       ROUND(tourney_win_rate, 3) AS tourney_win_rate,
       tourney_games,
       win_rank,
       ladder_rank,
       ladder_rank - win_rank AS rank_disagreement
FROM (
    SELECT name,
           tourney_win_rate,
           tourney_games,
           RANK() OVER (PARTITION BY regulation ORDER BY tourney_win_rate DESC)  AS win_rank,
           RANK() OVER (PARTITION BY regulation ORDER BY ladder_percentile DESC) AS ladder_rank
    FROM model_table
    WHERE tourney_win_rate IS NOT NULL
)
ORDER BY win_rank
"""

# 6. Window: ladder movement from one season to the next within the regulation
queries["q06_ladder_movement"] = """
WITH movement AS (
    SELECT lp.name,
           g.regulation,
           r.season,
           r.position,
           LAG(r.position) OVER (PARTITION BY g.regulation, r.showdownId ORDER BY g.season_order) AS previous_position
    FROM ladder_rankings AS r
    JOIN regulations AS g
      ON g.season = r.season
    JOIN ladder_pokemon AS lp
      ON lp.showdownId = r.showdownId
)
SELECT name,
       season,
       previous_position,
       position,
       previous_position - position AS places_climbed
FROM movement
WHERE previous_position IS NOT NULL
  AND position <= 50
ORDER BY ABS(previous_position - position) DESC
LIMIT 15
"""

# 7. GROUP BY with HAVING: win rate and ladder standing by primary type
queries["q07_by_primary_type"] = """
SELECT type_1 AS primary_type,
       COUNT(*) AS pokemon,
       SUM(CASE WHEN tourney_win_rate IS NOT NULL THEN 1 ELSE 0 END) AS with_win_rate,
       ROUND(AVG(ladder_percentile), 3) AS avg_ladder_percentile,
       ROUND(SUM(CASE WHEN tourney_win_rate IS NOT NULL THEN tourney_wins END) * 1.0
             / SUM(CASE WHEN tourney_win_rate IS NOT NULL THEN tourney_games END), 3) AS pooled_win_rate,
       ROUND(AVG(ladder_vs_tourney_gap), 3) AS avg_gap
FROM model_table
GROUP BY type_1
HAVING SUM(CASE WHEN tourney_win_rate IS NOT NULL THEN 1 ELSE 0 END) >= 5
ORDER BY pooled_win_rate DESC
"""

# 8. Correlated subquery: Pokémon beating their regulation's field win rate
queries["q08_above_field"] = """
SELECT m.name,
       m.best_position,
       m.tourney_games,
       ROUND(m.tourney_win_rate, 3) AS tourney_win_rate,
       ROUND(m.tourney_win_rate - (SELECT SUM(m2.tourney_wins) * 1.0 / SUM(m2.tourney_games)
                                   FROM model_table AS m2
                                   WHERE m2.regulation = m.regulation), 3) AS above_field
FROM model_table AS m
WHERE m.tourney_win_rate > (SELECT SUM(m2.tourney_wins) * 1.0 / SUM(m2.tourney_games)
                            FROM model_table AS m2
                            WHERE m2.regulation = m.regulation)
ORDER BY m.tourney_win_rate DESC
"""

# 9. CTE: ladder traps, top 30 on ladder but below the field win rate in tournaments
queries["q09_ladder_traps"] = """
WITH field AS (
    SELECT regulation,
           SUM(tourney_wins) * 1.0 / SUM(tourney_games) AS field_win_rate
    FROM model_table
    GROUP BY regulation
),
ranked AS (
    SELECT *,
           RANK() OVER (PARTITION BY regulation ORDER BY ladder_percentile DESC) AS ladder_rank
    FROM model_table
)
SELECT r.ladder_rank,
       r.name,
       ROUND(r.tourney_usage_share, 3)                AS tourney_usage_share,
       r.tourney_games,
       ROUND(r.tourney_win_rate, 3)                   AS tourney_win_rate,
       ROUND(f.field_win_rate, 3)                     AS field_win_rate,
       ROUND(r.tourney_win_rate - f.field_win_rate, 3) AS vs_field,
       ROUND(r.top4_move_share, 3)                    AS top4_move_share
FROM ranked AS r
JOIN field AS f
  ON f.regulation = r.regulation
WHERE r.ladder_rank <= 30
  AND r.tourney_win_rate < f.field_win_rate
ORDER BY vs_field
"""

# 10. GROUP BY with CASE: move predictability buckets vs. the ladder-tournament gap
queries["q10_predictability_buckets"] = """
SELECT CASE WHEN top4_move_share < 0.55 THEN '1 low (varied sets)'
            WHEN top4_move_share < 0.65 THEN '2 medium'
            ELSE '3 high (settled sets)' END AS move_predictability,
       COUNT(*)                            AS pokemon,
       ROUND(AVG(top4_move_share), 3)      AS avg_top4_move_share,
       ROUND(AVG(ladder_percentile), 3)    AS avg_ladder_percentile,
       ROUND(AVG(ladder_vs_tourney_gap), 3) AS avg_gap,
       ROUND(AVG(ladder_favored), 3)       AS share_ladder_favored
FROM model_table
GROUP BY move_predictability
ORDER BY move_predictability
"""

# 11. GROUP BY with CASE: the same buckets, holding ladder standing roughly fixed
queries["q11_buckets_by_ladder_half"] = """
SELECT CASE WHEN ladder_percentile >= 0.5 THEN 'top half' ELSE 'bottom half' END AS ladder_half,
       CASE WHEN top4_move_share < 0.55 THEN '1 low (varied sets)'
            WHEN top4_move_share < 0.65 THEN '2 medium'
            ELSE '3 high (settled sets)' END AS move_predictability,
       COUNT(*)                             AS pokemon,
       ROUND(AVG(ladder_percentile), 3)     AS avg_ladder_percentile,
       ROUND(AVG(ladder_vs_tourney_gap), 3) AS avg_gap,
       ROUND(AVG(ladder_favored), 3)        AS share_ladder_favored
FROM model_table
GROUP BY ladder_half, move_predictability
ORDER BY ladder_half DESC, move_predictability
"""

# 12. Self-join: mutual ladder teammates (M8) where both Pokémon beat the field in tournaments
queries["q12_proven_teammate_pairs"] = """
WITH teammates AS (
    SELECT pokemon, name AS teammate, rank AS teammate_rank
    FROM battle_rows
    WHERE category = 'teammate'
      AND season = 'M8'
),
field AS (
    SELECT SUM(tourney_wins) * 1.0 / SUM(tourney_games) AS field_win_rate
    FROM model_table
)
SELECT a.pokemon                        AS pokemon_a,
       a.teammate                       AS pokemon_b,
       a.teammate_rank                  AS b_rank_on_a_list,
       b.teammate_rank                  AS a_rank_on_b_list,
       ROUND(ma.tourney_win_rate, 3)    AS win_rate_a,
       ROUND(mb.tourney_win_rate, 3)    AS win_rate_b
FROM teammates AS a
JOIN teammates AS b
  ON b.pokemon = a.teammate
 AND b.teammate = a.pokemon
JOIN model_table AS ma
  ON ma.name = a.pokemon
JOIN model_table AS mb
  ON mb.name = a.teammate
WHERE a.pokemon < a.teammate
  AND ma.tourney_win_rate > (SELECT field_win_rate FROM field)
  AND mb.tourney_win_rate > (SELECT field_win_rate FROM field)
ORDER BY a.teammate_rank + b.teammate_rank
"""

# 13. Subquery: tournament-proven Pokémon that the ladder underrates
queries["q13_underrated_picks"] = """
SELECT ladder_rank,
       name,
       ROUND(tourney_win_rate, 3)      AS tourney_win_rate,
       tourney_games,
       ROUND(tourney_usage_share, 4)   AS tourney_usage_share,
       ROUND(ladder_vs_tourney_gap, 3) AS gap,
       ROUND(top4_move_share, 3)       AS top4_move_share
FROM (
    SELECT *,
           RANK() OVER (PARTITION BY regulation ORDER BY ladder_percentile DESC) AS ladder_rank
    FROM model_table
)
WHERE ladder_rank > 30
  AND tourney_win_rate > (SELECT SUM(tourney_wins) * 1.0 / SUM(tourney_games) FROM model_table)
ORDER BY tourney_win_rate DESC
"""
