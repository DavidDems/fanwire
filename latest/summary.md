# Performance report

Where the time went when the scenarios below ran on one computer against a local copy of the app. A scenario is a scripted visit, and each repetition of it is an iteration. The times are not those of the live site; compare them only with another run on the same computer.

## What was run

|  | Value |
| --- | --- |
| Commit | 5bf49ede80ecc844f9de75d8bd15ae79236a81fa |
| Working tree | clean |
| Started | 2026-12-26T20:28:08Z |
| Operating system | Linux 7.0.0-1021-aws x64 |
| CPUs | 4 |
| Memory | 15.3 GiB |
| PostgreSQL | 18.7 |
| Backend worker processes | 2 |
| Rows in the test database | event_mentions: 1600, follows: 6000, games: 7260, picks: 10461, player_game_stats: 175609, player_ratings: 845, player_season_ratings: 2100, player_season_totals: 3219, players: 845, points_ledger: 4736, post_likes: 30000, posts: 20500, prediction_models: 1, scheduled_games: 40, team_game_totals: 14460, team_season_ratings: 150, teams: 60, users: 300 |
| Container images | backend-perf: sha256:7ed4127e3bf9c0126cf25cb7012ab4ec830bce59a392637322525a2a6e97f4fe, postgres-perf: sha256:8b91ad9fee480dd9c050dd82285299bd6922db2a7cf19afb00fdb936ec561ce5 |
| Instrumentation version | 1 |

| Scenario | Version | Driven by | Visitor | Cache | Network limit | Iterations completed | Weight | File hash |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `api-feed-guest` | 1 | api | guest | warm | none | 30 of 30 | 1 | `4e288b9f85aa` |
| `api-feed-user` | 1 | api | user | warm | none | 30 of 30 | 1 | `34af6c44fa54` |
| `api-leaderboard` | 1 | api | user | warm | none | 30 of 30 | 1 | `30b2e0ffd41a` |
| `api-search-posts` | 1 | api | guest | warm | none | 30 of 30 | 1 | `3ce61182b8ad` |
| `feed-more` | 1 | browser | user | warm | none | 5 of 5 | 3 | `8124670f81f1` |
| `game-open` | 1 | browser | guest | warm | none | 5 of 5 | 3 | `8d2f34e88468` |
| `home-guest-cold` | 1 | browser | guest | cold | none | 5 of 5 | 10 | `ae1f40605aaa` |
| `home-guest-mobile` | 1 | browser | guest | cold | slow-mobile | 3 of 3 | 10 | `7fcc85575e7f` |
| `home-user` | 1 | browser | user | warm | none | 5 of 5 | 10 | `2fe8f6c5f906` |
| `pick-make` | 1 | browser | user | warm | none | 3 of 3 | 10 | `73fa02ccf820` |
| `player-open` | 1 | browser | guest | warm | none | 5 of 5 | 3 | `3e17ec3bb5a7` |
| `player-ratings-open` | 1 | browser | user | cold | none | 5 of 5 | 5 | `a8b65c881410` |
| `post-create` | 1 | browser | user | warm | none | 5 of 5 | 1 | `cc4d8db46221` |
| `post-like` | 1 | browser | user | warm | none | 5 of 5 | 1 | `a8e9a75ee265` |
| `rankings-open` | 1 | browser | user | warm | none | 5 of 5 | 5 | `f9a903a6af18` |
| `records-top` | 1 | browser | guest | cold | none | 5 of 5 | 3 | `0dd024628dd9` |
| `schedule-open` | 1 | browser | user | warm | none | 5 of 5 | 10 | `729b9282b6b9` |
| `search-open` | 1 | browser | guest | warm | none | 5 of 5 | 1 | `ab12df3558f8` |
| `season-open` | 1 | browser | guest | warm | none | 5 of 5 | 5 | `8927e33a7736` |
| `thread-open` | 1 | browser | guest | warm | none | 5 of 5 | 1 | `20684bf63cc9` |

Only completed iterations are used below. The weight says how much a scenario counts in the ranking.

## Bottlenecks, largest first

Use this list to choose what to look at first. It is not a prediction of what a fix would gain.

The time comes from one real iteration per scenario, the one with the median duration. Each moment of it is given to the one step that the iteration was waiting for, so a scenario's times never add up to more than the iteration. The score is that time multiplied by the scenario's weight. The kind applies to both.

| Rank | Score | Time in ms | Kind | Scenario | Component | Route | Statement | Id |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 10895.8 | 1089.58 | derived | `home-guest-mobile` | network | `static:script` |  | `home-guest-mobile.network.3f6c6fbc65` |
| 2 | 2827.13 | 282.71 | derived | `home-guest-mobile` | network | `static:other` |  | `home-guest-mobile.network.e2ca9525e4` |
| 3 | 1716.79 | 171.68 | derived | `home-guest-mobile` | network | `static:document` |  | `home-guest-mobile.network.28344b719b` |
| 4 | 1596.02 | 319.2 | derived | `season-open` | browser |  |  | `season-open.browser.53955dd8b7` |
| 5 | 1428.33 | 285.67 | derived | `player-ratings-open` | browser |  |  | `player-ratings-open.browser.1d7a174d24` |
| 6 | 922.51 | 307.5 | derived | `records-top` | browser |  |  | `records-top.browser.1b3b26f684` |
| 7 | 806.13 | 80.61 | estimated | `home-guest-cold` | statement | `/feed` | `7bb13be19379cd9a` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `home-guest-cold.statement.30d0d41e7d` |
| 8 | 708.69 | 70.87 | derived | `home-guest-cold` | browser |  |  | `home-guest-cold.browser.3a1ff31041` |
| 9 | 601.63 | 60.16 | derived | `schedule-open` | network | `static:script` |  | `schedule-open.network.427cc946de` |
| 10 | 597.76 | 59.78 | estimated | `home-user` | statement | `/feed` | `5aacb5a269584c5c` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `home-user.statement.1b48ae54d6` |
| 11 | 580.58 | 58.06 | derived | `home-user` | browser |  |  | `home-user.browser.388d41a515` |
| 12 | 530.58 | 53.06 | derived | `home-guest-cold` | network | `static:script` |  | `home-guest-cold.network.3a7690a702` |
| 13 | 498.29 | 49.83 | derived | `schedule-open` | browser |  |  | `schedule-open.browser.a9e4188e49` |
| 14 | 493.81 | 49.38 | derived | `home-guest-mobile` | browser |  |  | `home-guest-mobile.browser.418228b992` |
| 15 | 488.11 | 97.62 | derived | `player-ratings-open` | network | `static:script` |  | `player-ratings-open.network.967fc7c55d` |
| 16 | 408.27 | 40.83 | derived | `home-user` | network | `static:script` |  | `home-user.network.3f941ba8a4` |
| 17 | 377.99 | 37.8 | derived | `pick-make` | browser |  |  | `pick-make.browser.54ae6d412d` |
| 18 | 309.1 | 30.91 | estimated | `home-user` | statement | `/feed` | `9b88b02225bc6a34` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `home-user.statement.1d336b458c` |
| 19 | 302.08 | 30.21 | estimated | `home-guest-mobile` | network | `/events/games/recent` |  | `home-guest-mobile.network.5a0753e9b4` |
| 20 | 298.07 | 59.61 | derived | `season-open` | network | `static:script` |  | `season-open.network.42a2109ff0` |
| 21 | 280.21 | 93.4 | derived | `records-top` | network | `static:script` |  | `records-top.network.e0b0d24c0b` |
| 22 | 267.79 | 26.78 | estimated | `schedule-open` | network | `/notifications` |  | `schedule-open.network.e3afdea1c8` |
| 23 | 239.68 | 47.94 | derived | `rankings-open` | network | `static:script` |  | `rankings-open.network.e42f2e47c9` |
| 24 | 231.55 | 46.31 | derived | `rankings-open` | browser |  |  | `rankings-open.browser.f5fe093070` |
| 25 | 209.67 | 69.89 | estimated | `feed-more` | statement | `/feed` | `7a25a87093d27944` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `feed-more.statement.76855deb81` |
| 26 | 193.9 | 19.39 | derived | `home-user` | network | `static:document` |  | `home-user.network.e01f97d044` |
| 27 | 177.51 | 59.17 | derived | `player-open` | browser |  |  | `player-open.browser.e2ef979760` |
| 28 | 167.16 | 55.72 | derived | `game-open` | browser |  |  | `game-open.browser.25e1059652` |
| 29 | 165.34 | 16.53 | estimated | `home-guest-cold` | network | `/feed` |  | `home-guest-cold.network.66cc6458cd` |
| 30 | 164.5 | 16.45 | derived | `home-guest-cold` | network | `static:document` |  | `home-guest-cold.network.5f133e0936` |
| 31 | 164.23 | 54.74 | derived | `player-open` | network | `static:script` |  | `player-open.network.8f30a21dc9` |
| 32 | 159.6 | 15.96 | estimated | `home-user` | handler | `/feed` |  | `home-user.handler.023fdd4047` |
| 33 | 157.65 | 52.55 | derived | `game-open` | network | `static:script` |  | `game-open.network.73e1a817bb` |
| 34 | 141.4 | 14.14 | estimated | `home-guest-mobile` | network | `/predictions/model` |  | `home-guest-mobile.network.3f387c030c` |
| 35 | 138.46 | 13.85 | derived | `schedule-open` | network | `static:document` |  | `schedule-open.network.347bb0d801` |
| 36 | 118.2 | 11.82 | estimated | `schedule-open` | framework | `/notifications` |  | `schedule-open.framework.9f5609d812` |
| 37 | 117.49 | 39.16 | derived | `feed-more` | browser |  |  | `feed-more.browser.268ac08c6f` |
| 38 | 107.98 | 10.8 | estimated | `home-guest-cold` | handler | `/feed` |  | `home-guest-cold.handler.f74fa0642c` |
| 39 | 95.73 | 19.15 | derived | `player-ratings-open` | network | `static:document` |  | `player-ratings-open.network.687570c005` |
| 40 | 86.52 | 17.3 | derived | `rankings-open` | network | `static:document` |  | `rankings-open.network.cb910eefa4` |
| 41 | 83.41 | 83.41 | derived | `search-open` | browser |  |  | `search-open.browser.cb731dfdd2` |
| 42 | 74.41 | 24.8 | estimated | `feed-more` | statement | `/feed` | `b9b82f08258dad6f` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `feed-more.statement.45566a9f47` |
| 43 | 69.53 | 13.91 | derived | `season-open` | network | `static:document` |  | `season-open.network.6614b37696` |
| 44 | 56.42 | 56.42 | derived | `thread-open` | browser |  |  | `thread-open.browser.8df9111189` |
| 45 | 56.13 | 5.61 | estimated | `schedule-open` | network | `/predictions/games` |  | `schedule-open.network.7bf9519d5a` |
| 46 | 55.9 | 55.9 | estimated | `api-feed-user` | statement | `/feed` | `5aacb5a269584c5c` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `api-feed-user.statement.ad2e2204e0` |
| 47 | 51.82 | 51.82 | estimated | `api-feed-guest` | statement | `/feed` | `7bb13be19379cd9a` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `api-feed-guest.statement.8ff8600093` |
| 48 | 50.63 | 16.88 | derived | `player-open` | network | `static:document` |  | `player-open.network.97af5c2e49` |
| 49 | 49.77 | 9.95 | estimated | `player-ratings-open` | network | `/notifications` |  | `player-ratings-open.network.17cd340305` |
| 50 | 48.85 | 16.28 | estimated | `feed-more` | handler | `/feed` |  | `feed-more.handler.6f7d5d0ea3` |
| 51 | 48.07 | 4.81 | estimated | `home-guest-cold` | framework | `/feed` |  | `home-guest-cold.framework.3c02b2dde2` |
| 52 | 45.27 | 15.09 | derived | `game-open` | network | `static:document` |  | `game-open.network.ac2d179136` |
| 53 | 44.39 | 4.44 | estimated | `home-user` | network | `/feed` |  | `home-user.network.200c0f86fe` |
| 54 | 43.4 | 8.68 | estimated | `season-open` | network | `/events/seasons/{season}/champion` |  | `season-open.network.3e06c27f9e` |
| 55 | 42.01 | 14 | derived | `records-top` | network | `static:document` |  | `records-top.network.c5c8ca9db9` |
| 56 | 41.29 | 4.13 | estimated | `pick-make` | handler | `/predictions/picks/{nba_game_id}` |  | `pick-make.handler.73c3745312` |
| 57 | 41.28 | 8.26 | estimated | `season-open` | network | `/events/teams` |  | `season-open.network.48827b6303` |
| 58 | 40.25 | 4.03 | estimated | `home-user` | framework | `/feed` |  | `home-user.framework.c7c33f30a6` |
| 59 | 39.65 | 7.93 | estimated | `player-ratings-open` | network | `/predictions/model` |  | `player-ratings-open.network.db706c2ec0` |
| 60 | 38.71 | 38.71 | derived | `thread-open` | network | `static:script` |  | `thread-open.network.9f1106007d` |
| 61 | 38.57 | 38.57 | estimated | `thread-open` | statement | `/feed` | `7bb13be19379cd9a` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `thread-open.statement.e6b203e319` |
| 62 | 36.62 | 36.62 | derived | `search-open` | network | `static:script` |  | `search-open.network.7a957d7f11` |
| 63 | 35.71 | 3.57 | estimated | `pick-make` | network | `/predictions/picks/{nba_game_id}` |  | `pick-make.network.83ab13c0a8` |
| 64 | 33.44 | 33.44 | derived | `post-create` | browser |  |  | `post-create.browser.2f1652975a` |
| 65 | 33.25 | 3.33 | estimated | `pick-make` | framework | `/predictions/picks/{nba_game_id}` |  | `pick-make.framework.841008f547` |
| 66 | 31.7 | 3.17 | estimated | `schedule-open` | framework | `/users/me` |  | `schedule-open.framework.48258209d1` |
| 67 | 28.87 | 2.89 | estimated | `schedule-open` | network | `/predictions/model` |  | `schedule-open.network.7fd8090495` |
| 68 | 28.29 | 2.83 | derived | `home-guest-mobile` | network | `static:stylesheet` |  | `home-guest-mobile.network.7e161d5fcb` |
| 69 | 27.72 | 5.54 | estimated | `player-ratings-open` | network | `/ratings/players` |  | `player-ratings-open.network.cfe7d8b749` |
| 70 | 26.97 | 2.7 | estimated | `schedule-open` | statement | `/notifications` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `schedule-open.statement.482249f2ea` |
| 71 | 26.64 | 2.66 | estimated | `schedule-open` | network | `/users/me` |  | `schedule-open.network.10a6e8597a` |
| 72 | 26.05 | 26.05 | estimated | `post-like` | statement | `/feed` | `7a25a87093d27944` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `post-like.statement.6a8dbf673b` |
| 73 | 24.84 | 4.97 | estimated | `season-open` | network | `/predictions/model` |  | `season-open.network.2084183695` |
| 74 | 22.64 | 4.53 | estimated | `season-open` | framework | `/events/seasons/{season}/champion` |  | `season-open.framework.3ad0d3f274` |
| 75 | 21.92 | 21.92 | estimated | `post-like` | statement | `/feed` | `b9b82f08258dad6f` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `post-like.statement.45a19bb03c` |
| 76 | 21.69 | 4.34 | estimated | `player-ratings-open` | network | `/users/me` |  | `player-ratings-open.network.41eb91d7b8` |
| 77 | 21.41 | 4.28 | estimated | `rankings-open` | network | `/predictions/model` |  | `rankings-open.network.ae08ce91c0` |
| 78 | 21.25 | 4.25 | estimated | `player-ratings-open` | framework | `/notifications` |  | `player-ratings-open.framework.73148b6800` |
| 79 | 21.04 | 2.1 | estimated | `schedule-open` | handler | `/predictions/model` |  | `schedule-open.handler.4ee6ca841b` |
| 80 | 19.9 | 6.63 | estimated | `records-top` | network | `/predictions/model` |  | `records-top.network.ff9724c332` |
| 81 | 19.81 | 19.81 | estimated | `api-feed-user` | statement | `/feed` | `9b88b02225bc6a34` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `api-feed-user.statement.2ab148a23d` |
| 82 | 18.92 | 1.89 | estimated | `schedule-open` | statement | `/notifications` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `schedule-open.statement.67ccde41d1` |
| 83 | 18.56 | 6.19 | estimated | `records-top` | handler | `/events/records/holders` |  | `records-top.handler.b6e9f75038` |
| 84 | 18.18 | 3.64 | estimated | `rankings-open` | framework | `/notifications` |  | `rankings-open.framework.b1e8bc6114` |
| 85 | 17.31 | 17.31 | derived | `thread-open` | network | `static:document` |  | `thread-open.network.ef96813572` |
| 86 | 17.28 | 5.76 | estimated | `records-top` | statement | `/events/records/holders` | `145405e417ef35f0` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.c3f333bb43` |
| 87 | 16.9 | 5.63 | estimated | `records-top` | statement | `/events/records/holders` | `97b6e43ce9df1052` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.c04478d769` |
| 88 | 16.41 | 3.28 | estimated | `rankings-open` | framework | `/users/me` |  | `rankings-open.framework.f7f3f0c20d` |
| 89 | 16.31 | 5.44 | estimated | `records-top` | statement | `/events/records/holders` | `d646d68a6970e682` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.e6683d39ac` |
| 90 | 16.29 | 1.63 | estimated | `schedule-open` | framework | `/predictions/model` |  | `schedule-open.framework.0351499ee0` |
| 91 | 16.13 | 5.38 | estimated | `game-open` | network | `/predictions/model` |  | `game-open.network.01fc0e0fcf` |
| 92 | 15.71 | 3.14 | estimated | `player-ratings-open` | handler | `/predictions/model` |  | `player-ratings-open.handler.5072e8454c` |
| 93 | 15.71 | 3.14 | estimated | `player-ratings-open` | handler | `/ratings/players` |  | `player-ratings-open.handler.d3cedb7034` |
| 94 | 15.39 | 3.08 | estimated | `season-open` | handler | `/events/seasons/{season}/champion` |  | `season-open.handler.3201cfaf9a` |
| 95 | 14.67 | 1.47 | estimated | `home-guest-cold` | statement | `/feed` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `home-guest-cold.statement.053f1fffac` |
| 96 | 14.65 | 14.65 | estimated | `post-create` | statement | `/feed` | `b9b82f08258dad6f` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `post-create.statement.11da958fe3` |
| 97 | 14.52 | 4.84 | estimated | `player-open` | network | `/predictions/model` |  | `player-open.network.07f17ef0a4` |
| 98 | 14.2 | 2.84 | estimated | `rankings-open` | framework | `/predictions/leaderboards` |  | `rankings-open.framework.60c6bac88b` |
| 99 | 14.17 | 14.17 | derived | `search-open` | network | `static:document` |  | `search-open.network.fb27a709f5` |
| 100 | 14.17 | 1.42 | estimated | `schedule-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `schedule-open.statement.2ab7c58c9c` |
| 101 | 14.11 | 4.7 | estimated | `game-open` | handler | `/predictions/games/{nba_game_id}` |  | `game-open.handler.fd69847f24` |
| 102 | 14.03 | 2.81 | estimated | `rankings-open` | network | `/notifications` |  | `rankings-open.network.4d48a71fe6` |
| 103 | 13.67 | 4.56 | estimated | `records-top` | statement | `/events/records/holders` | `16857c33e95fffe1` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.348c3a43a0` |
| 104 | 13.36 | 4.45 | estimated | `records-top` | network | `/events/records` |  | `records-top.network.4b7af72a85` |
| 105 | 13.15 | 13.15 | estimated | `post-like` | handler | `/feed` |  | `post-like.handler.ea581a041d` |
| 106 | 12.33 | 1.23 | derived | `home-guest-mobile` | network | `static:image` |  | `home-guest-mobile.network.f1f5af045f` |
| 107 | 12.32 | 4.11 | estimated | `records-top` | network | `/events/records/holders` |  | `records-top.network.4217e04c8a` |
| 108 | 12.32 | 12.32 | estimated | `api-feed-user` | handler | `/feed` |  | `api-feed-user.handler.48453598b6` |
| 109 | 12.06 | 1.21 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `becce2e7014b7977` `SELECT count(*) FROM picks WHERE user_id = %(user_id)s AND updated_at > now() - interval ?` | `pick-make.statement.b8b275b721` |
| 110 | 12.01 | 2.4 | estimated | `rankings-open` | handler | `/predictions/model` |  | `rankings-open.handler.2480384e73` |
| 111 | 11.55 | 1.16 | estimated | `schedule-open` | handler | `/users/me` |  | `schedule-open.handler.eb224909d0` |
| 112 | 11.52 | 3.84 | estimated | `player-open` | handler | `/events/players/{player_id}` |  | `player-open.handler.5e92fdf626` |
| 113 | 11.29 | 1.13 | estimated | `home-user` | statement | `/feed` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `home-user.statement.ec134587b8` |
| 114 | 11.03 | 3.68 | estimated | `feed-more` | network | `/feed` |  | `feed-more.network.cacca4353a` |
| 115 | 11.02 | 3.67 | estimated | `feed-more` | framework | `/feed` |  | `feed-more.framework.c20bd3ea0d` |
| 116 | 11.01 | 11.01 | estimated | `search-open` | network | `/search/posts` |  | `search-open.network.7da3fa8078` |
| 117 | 10.95 | 3.65 | estimated | `game-open` | framework | `/predictions/model` |  | `game-open.framework.b62db722b4` |
| 118 | 10.87 | 1.09 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `d4a8ab549f980851` `SELECT model_predictions.id, model_predictions.home_win_prob FROM model_predictions JOIN prediction_models ON predict...` | `pick-make.statement.b2ccd0fcd3` |
| 119 | 10.79 | 2.16 | estimated | `season-open` | handler | `/predictions/model` |  | `season-open.handler.83048ed89c` |
| 120 | 10.73 | 1.07 | estimated | `schedule-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `schedule-open.statement.ccb96f3e74` |
| 121 | 10.68 | 3.56 | estimated | `player-open` | network | `/events/players/{player_id}` |  | `player-open.network.9f79b516c7` |
| 122 | 10.54 | 2.11 | estimated | `rankings-open` | network | `/users/me` |  | `rankings-open.network.901e649939` |
| 123 | 10.46 | 1.05 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `a0bc57044f11f57a` `INSERT INTO picks (user_id, nba_game_id, season, game_date, picked_side, picked_team_id, model_prediction_id, model_p...` | `pick-make.statement.1dd936589c` |
| 124 | 9.92 | 0.99 | estimated | `home-guest-cold` | connection | `/feed` |  | `home-guest-cold.connection.605730b51b` |
| 125 | 9.86 | 3.29 | estimated | `player-open` | statement | `/events/players/{player_id}` | `6a11f450c9348ada` `SELECT games.season, games.game_type, coalesce(team_eras.abbreviation, teams.abbreviation) AS coalesce_1 FROM player_...` | `player-open.statement.0cf06e207f` |
| 126 | 9.14 | 1.83 | estimated | `player-ratings-open` | statement | `/ratings/players` | `9833ce55386104a6` `SELECT player_ratings.player_id, rank() OVER (ORDER BY player_ratings.rating DESC) AS rank, count(*) OVER () AS total...` | `player-ratings-open.statement.060f494ecf` |
| 127 | 9.05 | 0.91 | estimated | `schedule-open` | statement | `/users/me` | `3a4b47fec37a2fc7` `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` | `schedule-open.statement.12cdefd0be` |
| 128 | 9.05 | 1.81 | estimated | `rankings-open` | framework | `/predictions/model` |  | `rankings-open.framework.6349ee01d6` |
| 129 | 8.99 | 1.8 | estimated | `player-ratings-open` | framework | `/predictions/model` |  | `player-ratings-open.framework.b98d36e457` |
| 130 | 8.93 | 2.98 | estimated | `records-top` | statement | `/events/records/holders` | `04d29e082a77ed2d` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.4a2555caa7` |
| 131 | 8.42 | 1.68 | estimated | `rankings-open` | handler | `/predictions/leaderboards` |  | `rankings-open.handler.ceb92436ea` |
| 132 | 8.39 | 1.68 | estimated | `season-open` | framework | `/events/teams` |  | `season-open.framework.b535ef2de9` |
| 133 | 8.24 | 2.75 | estimated | `game-open` | network | `/predictions/games/{nba_game_id}` |  | `game-open.network.f9f71d216f` |
| 134 | 8.2 | 2.73 | estimated | `game-open` | network | `/events/games/{game_id}` |  | `game-open.network.bb13235fda` |
| 135 | 8.15 | 1.63 | estimated | `player-ratings-open` | framework | `/ratings/players` |  | `player-ratings-open.framework.eeed0f97a0` |
| 136 | 8.01 | 2.67 | estimated | `records-top` | statement | `/events/records/holders` | `3184bb910bb46152` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.2bb79c4122` |
| 137 | 7.99 | 1.6 | estimated | `rankings-open` | network | `/predictions/leaderboards` |  | `rankings-open.network.33f8a0dba2` |
| 138 | 7.98 | 7.98 | estimated | `post-create` | handler | `/feed` |  | `post-create.handler.20198e10f9` |
| 139 | 7.92 | 2.64 | estimated | `game-open` | handler | `/events/games/{game_id}` |  | `game-open.handler.a090c2636a` |
| 140 | 7.9 | 2.63 | estimated | `records-top` | statement | `/events/records/holders` | `f08a32fc30008d61` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.b8db3d40ba` |
| 141 | 7.79 | 1.56 | estimated | `rankings-open` | statement | `/notifications` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `rankings-open.statement.987d78b2c2` |
| 142 | 7.71 | 7.71 | derived | `search-open` | network | `static:image` |  | `search-open.network.e5b10c3f32` |
| 143 | 7.55 | 0.75 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `060ffb3ecbf439d6` `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` | `pick-make.statement.bb37b2d144` |
| 144 | 7.49 | 2.5 | estimated | `records-top` | statement | `/events/records/holders` | `1a59846943b9f29a` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.8239678e0d` |
| 145 | 7.31 | 2.44 | estimated | `game-open` | handler | `/predictions/model` |  | `game-open.handler.072ae88e28` |
| 146 | 7.27 | 1.45 | estimated | `season-open` | framework | `/predictions/model` |  | `season-open.framework.bfd6c58fd3` |
| 147 | 7.18 | 2.39 | estimated | `records-top` | statement | `/events/records/holders` | `27d9853112daad0c` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.cafe972594` |
| 148 | 7.12 | 0.71 | estimated | `home-user` | statement | `/feed` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `home-user.statement.d76ed356e8` |
| 149 | 7.01 | 1.4 | estimated | `season-open` | statement | `/events/seasons/{season}/champion` | `1977ef5cb13ae97d` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `season-open.statement.d1be3acd3d` |
| 150 | 6.82 | 0.68 | estimated | `schedule-open` | handler | `/notifications` |  | `schedule-open.handler.4daf25f76b` |
| 151 | 6.68 | 2.23 | estimated | `records-top` | statement | `/events/records/holders` | `fa709feead1d9612` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.45c6557ead` |
| 152 | 6.62 | 1.32 | estimated | `rankings-open` | statement | `/notifications` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `rankings-open.statement.a7e278bd86` |
| 153 | 6.57 | 2.19 | estimated | `player-open` | handler | `/predictions/model` |  | `player-open.handler.1fcf686391` |
| 154 | 6.55 | 0.66 | estimated | `schedule-open` | connection | `/notifications` |  | `schedule-open.connection.b05110b341` |
| 155 | 6.48 | 2.16 | estimated | `records-top` | statement | `/events/records/holders` | `38781b215bd0ba48` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.415e4ab0e7` |
| 156 | 6.44 | 0.64 | estimated | `home-guest-cold` | statement | `/feed` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `home-guest-cold.statement.d5b3a8c57d` |
| 157 | 6.42 | 0.64 | estimated | `home-user` | statement | `/feed` | `669ef55f2d330f96` `SELECT games.id FROM games WHERE games.home_team_id = %(home_team_id_1)s::BIGINT OR games.away_team_id = %(away_team_...` | `home-user.statement.ac9e018867` |
| 158 | 6.36 | 2.12 | estimated | `records-top` | handler | `/predictions/model` |  | `records-top.handler.26cb1d2f4c` |
| 159 | 6.3 | 2.1 | estimated | `player-open` | statement | `/events/players/{player_id}` | `eb02e358a9ea613b` `SELECT games.season, games.game_type, count(*) AS games_played, count(*) FILTER (WHERE player_game_stats.starter) AS ...` | `player-open.statement.6aa5d17f64` |
| 160 | 6.22 | 0.62 | estimated | `home-user` | statement | `/feed` | `14fee08409f2402f` `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` | `home-user.statement.ef3461b493` |
| 161 | 6.18 | 0.62 | estimated | `schedule-open` | statement | `/users/me` | `7990830da09eac0c` `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower_user...` | `schedule-open.statement.5a4fa73f51` |
| 162 | 6.12 | 0.61 | estimated | `schedule-open` | statement | `/notifications` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `schedule-open.statement.2142b942a6` |
| 163 | 5.96 | 5.96 | estimated | `api-feed-guest` | handler | `/feed` |  | `api-feed-guest.handler.7f3f9d8b25` |
| 164 | 5.95 | 1.98 | estimated | `player-open` | framework | `/events/players/{player_id}` |  | `player-open.framework.c762b0f8dc` |
| 165 | 5.88 | 0.59 | estimated | `home-guest-cold` | statement | `/feed` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `home-guest-cold.statement.bfd01d6910` |
| 166 | 5.84 | 0.58 | estimated | `schedule-open` | statement | `/users/me` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `schedule-open.statement.e5ff5bf0a3` |
| 167 | 5.83 | 1.17 | estimated | `rankings-open` | statement | `/predictions/leaderboards` | `23bea799fcaf1567` `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = %(status_1)s::VARCHAR) AS won, co...` | `rankings-open.statement.7e095a2724` |
| 168 | 5.79 | 5.79 | estimated | `thread-open` | handler | `/feed` |  | `thread-open.handler.0733778582` |
| 169 | 5.75 | 1.92 | estimated | `records-top` | statement | `/events/records/holders` | `0dc1e9109d04e164` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.3bfe123857` |
| 170 | 5.64 | 0.56 | estimated | `schedule-open` | connection | `/users/me` |  | `schedule-open.connection.1a5876ac15` |
| 171 | 5.56 | 0.56 | estimated | `schedule-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `schedule-open.statement.eca5b29f73` |
| 172 | 5.54 | 1.11 | estimated | `rankings-open` | connection | `/users/me` |  | `rankings-open.connection.af3f3edfab` |
| 173 | 5.52 | 1.84 | estimated | `records-top` | framework | `/events/records` |  | `records-top.framework.47cfd8505f` |
| 174 | 5.51 | 0.55 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `pick-make.statement.2d25071461` |
| 175 | 5.48 | 5.48 | estimated | `search-open` | handler | `/search/posts` |  | `search-open.handler.50f44944cc` |
| 176 | 5.33 | 1.78 | estimated | `records-top` | statement | `/events/records/holders` | `f036a7065b650b1c` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.13a35bbb98` |
| 177 | 5.32 | 5.32 | derived | `post-like` | browser |  |  | `post-like.browser.d68b9792eb` |
| 178 | 5.23 | 1.74 | estimated | `player-open` | framework | `/predictions/model` |  | `player-open.framework.c5ce0f92bb` |
| 179 | 5.14 | 1.71 | estimated | `records-top` | statement | `/events/records/holders` | `2ebcc751821c2b19` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.4625e5a2fa` |
| 180 | 5.14 | 0.51 | estimated | `home-guest-cold` | statement | `/feed` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `home-guest-cold.statement.b79872e049` |
| 181 | 5.14 | 1.71 | estimated | `records-top` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `records-top.statement.ca087099b4` |
| 182 | 5.13 | 1.71 | estimated | `player-open` | statement | `/events/players/{player_id}` | `b8edb9d1b985b5f2` `SELECT games.game_type, count(*) AS games_played, count(*) FILTER (WHERE player_game_stats.starter) AS games_started,...` | `player-open.statement.484ec4504b` |
| 183 | 5.1 | 1.7 | estimated | `records-top` | framework | `/events/records/holders` |  | `records-top.framework.3595ad9e77` |
| 184 | 4.92 | 1.64 | estimated | `player-open` | statement | `/events/players/{player_id}` | `78af02737dc92579` `SELECT players.id, players.nba_person_id, players.first_name, players.last_name, players.birth_date, players.height_i...` | `player-open.statement.8371d9b4e6` |
| 185 | 4.9 | 1.63 | estimated | `records-top` | statement | `/events/records/holders` | `bbddb12ccfc080b9` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.a66ed49f69` |
| 186 | 4.87 | 0.97 | estimated | `season-open` | handler | `/events/teams` |  | `season-open.handler.a32ae961bc` |
| 187 | 4.86 | 0.49 | estimated | `home-user` | statement | `/feed` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `home-user.statement.91ea08c40c` |
| 188 | 4.76 | 1.59 | estimated | `records-top` | framework | `/predictions/model` |  | `records-top.framework.5940ced9f3` |
| 189 | 4.65 | 0.93 | estimated | `player-ratings-open` | statement | `/ratings/players` | `fb1821c7e3193280` `SELECT DISTINCT player_season_ratings.season FROM player_season_ratings` | `player-ratings-open.statement.0378e8d22a` |
| 190 | 4.58 | 0.46 | estimated | `home-user` | statement | `/feed` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `home-user.statement.5dded6b72d` |
| 191 | 4.43 | 0.89 | estimated | `player-ratings-open` | statement | `/notifications` | `603486c8fd217c25` `SELECT notifications.id, notifications.recipient_user_id, notifications.type, notifications.actor_user_id, notificati...` | `player-ratings-open.statement.371c601a66` |
| 192 | 4.28 | 0.43 | estimated | `home-user` | statement | `/feed` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `home-user.statement.2ae0768d69` |
| 193 | 4.22 | 0.42 | estimated | `schedule-open` | statement | `/notifications` | `603486c8fd217c25` `SELECT notifications.id, notifications.recipient_user_id, notifications.type, notifications.actor_user_id, notificati...` | `schedule-open.statement.4bdf895cf7` |
| 194 | 4.21 | 0.84 | estimated | `player-ratings-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `player-ratings-open.statement.ade4dd4178` |
| 195 | 4.16 | 1.39 | estimated | `records-top` | statement | `/events/records/holders` | `1efa8784f23c8fa6` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.c53f2f4e48` |
| 196 | 4.14 | 0.41 | estimated | `home-guest-mobile` | network | `/feed` |  | `home-guest-mobile.network.b27f2dfad7` |
| 197 | 4.13 | 0.83 | estimated | `season-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `season-open.statement.08e3970dd9` |
| 198 | 4.07 | 4.07 | estimated | `search-open` | statement | `/search/posts` | `e5d53d3f1e3d0138` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `search-open.statement.358502dbd7` |
| 199 | 4.07 | 0.81 | estimated | `rankings-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `rankings-open.statement.0e1a52e0cf` |
| 200 | 4.06 | 0.41 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `4804884ecd6b7bae` `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` | `pick-make.statement.8c961ea734` |
| 201 | 3.95 | 0.39 | estimated | `home-user` | connection | `/feed` |  | `home-user.connection.7bd138f2ba` |
| 202 | 3.84 | 0.38 | estimated | `home-guest-cold` | statement | `/feed` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `home-guest-cold.statement.7e69440b91` |
| 203 | 3.83 | 0.38 | estimated | `home-guest-cold` | statement | `/feed` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `home-guest-cold.statement.bb20a755e4` |
| 204 | 3.69 | 0.37 | estimated | `home-user` | statement | `/feed` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `home-user.statement.44387741b9` |
| 205 | 3.67 | 1.23 | estimated | `game-open` | framework | `/events/games/{game_id}` |  | `game-open.framework.428243ee26` |
| 206 | 3.67 | 0.37 | estimated | `schedule-open` | statement | `/users/me` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `schedule-open.statement.1c78458fcf` |
| 207 | 3.66 | 0.37 | estimated | `schedule-open` | statement | `/users/me` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `schedule-open.statement.73c4918043` |
| 208 | 3.63 | 3.63 | estimated | `api-search-posts` | handler | `/search/posts` |  | `api-search-posts.handler.96a5802521` |
| 209 | 3.54 | 1.18 | estimated | `game-open` | framework | `/predictions/games/{nba_game_id}` |  | `game-open.framework.cdc8b51996` |
| 210 | 3.42 | 1.14 | derived | `player-open` | network | `/ratings/players/{player_id}` |  | `player-open.network.da843c7cc7` |
| 211 | 3.33 | 0.33 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `pick-make.statement.c9d76724d0` |
| 212 | 3.25 | 0.33 | estimated | `schedule-open` | connection | `/predictions/model` |  | `schedule-open.connection.0755e273d5` |
| 213 | 3.22 | 1.07 | estimated | `feed-more` | statement | `/feed` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `feed-more.statement.9d6564a32f` |
| 214 | 3.2 | 0.32 | estimated | `home-user` | statement | `/feed` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `home-user.statement.82cad963a5` |
| 215 | 3.2 | 0.64 | estimated | `rankings-open` | statement | `/notifications` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `rankings-open.statement.11c42d4c8e` |
| 216 | 3.2 | 1.07 | estimated | `feed-more` | statement | `/feed` | `669ef55f2d330f96` `SELECT games.id FROM games WHERE games.home_team_id = %(home_team_id_1)s::BIGINT OR games.away_team_id = %(away_team_...` | `feed-more.statement.f8a3105a24` |
| 217 | 3.16 | 3.16 | estimated | `search-open` | framework | `/search/posts` |  | `search-open.framework.6daca5d74a` |
| 218 | 3.12 | 0.62 | estimated | `rankings-open` | statement | `/users/me` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `rankings-open.statement.bcba32b1e7` |
| 219 | 3.08 | 3.08 | estimated | `api-leaderboard` | handler | `/predictions/leaderboards` |  | `api-leaderboard.handler.110def1f6c` |
| 220 | 2.91 | 2.91 | estimated | `post-like` | framework | `/feed` |  | `post-like.framework.f0254fa548` |
| 221 | 2.9 | 2.9 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `fa02c80d4116816b` `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = %(status_1)s::VARCHAR) AS won, co...` | `api-leaderboard.statement.c5d0647bde` |
| 222 | 2.84 | 0.28 | estimated | `home-user` | statement | `/feed` | `fce1a5cdc0a70bb9` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `home-user.statement.8f3d30f14f` |
| 223 | 2.79 | 0.56 | estimated | `player-ratings-open` | handler | `/notifications` |  | `player-ratings-open.handler.7875aea7f6` |
| 224 | 2.77 | 2.77 | estimated | `post-create` | framework | `/feed` |  | `post-create.framework.4cd3759240` |
| 225 | 2.77 | 2.77 | estimated | `thread-open` | network | `/feed` |  | `thread-open.network.e4dcc77d92` |
| 226 | 2.75 | 2.75 | estimated | `api-feed-user` | framework | `/feed` |  | `api-feed-user.framework.eb23785e00` |
| 227 | 2.73 | 0.55 | estimated | `rankings-open` | statement | `/predictions/leaderboards` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `rankings-open.statement.197f0eb79d` |
| 228 | 2.54 | 2.54 | estimated | `api-leaderboard` | framework | `/predictions/leaderboards` |  | `api-leaderboard.framework.868e15c3c9` |
| 229 | 2.53 | 2.53 | estimated | `post-like` | network | `/feed` |  | `post-like.network.f66b36a737` |
| 230 | 2.53 | 0.25 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `8dbbbdbadd5eae29` `SELECT pg_advisory_xact_lock(hashtextextended(%(key)s, ?))` | `pick-make.statement.d55f989745` |
| 231 | 2.52 | 0.5 | estimated | `player-ratings-open` | statement | `/notifications` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `player-ratings-open.statement.f6eb3083b4` |
| 232 | 2.49 | 0.5 | estimated | `player-ratings-open` | statement | `/notifications` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `player-ratings-open.statement.4549049104` |
| 233 | 2.37 | 0.24 | estimated | `home-user` | statement | `/feed` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `home-user.statement.d03fccc046` |
| 234 | 2.35 | 0.47 | estimated | `season-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `season-open.statement.c0ea220afc` |
| 235 | 2.34 | 0.47 | estimated | `season-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `season-open.statement.78699788ca` |
| 236 | 2.28 | 0.76 | estimated | `game-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `game-open.statement.7458410aee` |
| 237 | 2.28 | 0.76 | estimated | `records-top` | connection | `/predictions/model` |  | `records-top.connection.620a21a670` |
| 238 | 2.25 | 0.75 | estimated | `game-open` | statement | `/events/games/{game_id}` | `6fe61af4ac54292a` `SELECT player_game_stats.id, player_game_stats.game_id, player_game_stats.player_id, player_game_stats.team_id, playe...` | `game-open.statement.0c65159cbf` |
| 239 | 2.2 | 0.44 | estimated | `rankings-open` | statement | `/users/me` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `rankings-open.statement.1fb7126eea` |
| 240 | 2.2 | 0.44 | estimated | `season-open` | statement | `/events/seasons/{season}/champion` | `f0bbfd47dcb03c96` `SELECT EXISTS (SELECT * FROM games WHERE games.season = %(season_1)s::VARCHAR) AS anon_1` | `season-open.statement.f2d75bcc33` |
| 241 | 2.19 | 0.22 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `pick-make.statement.10bca5c0ac` |
| 242 | 2.18 | 0.44 | estimated | `season-open` | statement | `/events/teams` | `f410dd8a150240c1` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url ...` | `season-open.statement.1af00d7d2e` |
| 243 | 2.15 | 0.72 | estimated | `game-open` | statement | `/events/games/{game_id}` | `1fb0b2c89c24a00b` `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` | `game-open.statement.9b8ccc86a9` |
| 244 | 2.14 | 0.43 | estimated | `rankings-open` | statement | `/notifications` | `603486c8fd217c25` `SELECT notifications.id, notifications.recipient_user_id, notifications.type, notifications.actor_user_id, notificati...` | `rankings-open.statement.4efe17f6ee` |
| 245 | 2.13 | 0.71 | estimated | `records-top` | handler | `/events/records` |  | `records-top.handler.616ff27f21` |
| 246 | 2.12 | 2.12 | estimated | `api-search-posts` | statement | `/search/posts` | `e5d53d3f1e3d0138` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `api-search-posts.statement.089c0f8151` |
| 247 | 2.11 | 0.42 | estimated | `player-ratings-open` | statement | `/ratings/players` | `bfd5b31f209d9c72` `SELECT players.id, players.first_name, players.last_name FROM players WHERE players.id IN (...)` | `player-ratings-open.statement.6cb7341977` |
| 248 | 2.1 | 0.7 | estimated | `player-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `player-open.statement.e0303c5d93` |
| 249 | 2.06 | 0.41 | estimated | `rankings-open` | statement | `/predictions/leaderboards` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `rankings-open.statement.59503d5aed` |
| 250 | 2.04 | 0.68 | estimated | `game-open` | statement | `/predictions/games/{nba_game_id}` | `060ffb3ecbf439d6` `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` | `game-open.statement.58fdf9a2e6` |
| 251 | 2.01 | 0.67 | estimated | `feed-more` | statement | `/feed` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `feed-more.statement.43b86bab4e` |
| 252 | 2 | 0.2 | estimated | `home-user` | statement | `/feed` | `ef717d1053f74217` `SELECT post_likes.post_id FROM post_likes WHERE post_likes.user_id = %(user_id_1)s::BIGINT AND post_likes.post_id IN ...` | `home-user.statement.c97f0cf92a` |
| 253 | 2 | 0.4 | estimated | `rankings-open` | connection | `/predictions/model` |  | `rankings-open.connection.cddaa9c966` |
| 254 | 2 | 0.4 | estimated | `rankings-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `rankings-open.statement.b52bed3d58` |
| 255 | 1.98 | 0.2 | estimated | `pick-make` | connection | `/predictions/picks/{nba_game_id}` |  | `pick-make.connection.008e3208c0` |
| 256 | 1.97 | 0.39 | estimated | `rankings-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `rankings-open.statement.3abb8ef67d` |
| 257 | 1.94 | 0.39 | estimated | `player-ratings-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `player-ratings-open.statement.8cbedbf4ef` |
| 258 | 1.89 | 0.19 | estimated | `home-user` | statement | `/feed` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `home-user.statement.58eed4d411` |
| 259 | 1.88 | 0.38 | estimated | `player-ratings-open` | connection | `/predictions/model` |  | `player-ratings-open.connection.6d4ff64b05` |
| 260 | 1.87 | 1.87 | estimated | `post-create` | network | `/feed` |  | `post-create.network.dc217b8e3e` |
| 261 | 1.86 | 0.19 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `pick-make.statement.2802759f99` |
| 262 | 1.84 | 0.37 | estimated | `player-ratings-open` | framework | `/users/me` |  | `player-ratings-open.framework.551c2654dc` |
| 263 | 1.84 | 0.37 | estimated | `player-ratings-open` | statement | `/notifications` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `player-ratings-open.statement.a42fe1b27c` |
| 264 | 1.81 | 0.6 | estimated | `feed-more` | statement | `/feed` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `feed-more.statement.9ec3544f1c` |
| 265 | 1.75 | 0.35 | estimated | `rankings-open` | handler | `/notifications` |  | `rankings-open.handler.f0fe506b9c` |
| 266 | 1.74 | 0.58 | estimated | `player-open` | connection | `/events/players/{player_id}` |  | `player-open.connection.7c22003a34` |
| 267 | 1.7 | 0.57 | estimated | `records-top` | statement | `/events/records` | `3959cad6984cba5e` `SELECT min(games.season) AS min_1, max(games.season) AS max_1 FROM games` | `records-top.statement.4be1dfb357` |
| 268 | 1.69 | 0.34 | estimated | `rankings-open` | statement | `/predictions/leaderboards` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `rankings-open.statement.a965e26f5b` |
| 269 | 1.59 | 0.32 | estimated | `rankings-open` | statement | `/users/me` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `rankings-open.statement.200f78b768` |
| 270 | 1.59 | 0.32 | estimated | `season-open` | connection | `/predictions/model` |  | `season-open.connection.69f0f3db7a` |
| 271 | 1.57 | 0.52 | estimated | `feed-more` | statement | `/feed` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `feed-more.statement.294cb0199d` |
| 272 | 1.55 | 0.31 | estimated | `player-ratings-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `player-ratings-open.statement.a3df756f86` |
| 273 | 1.53 | 0.31 | estimated | `season-open` | network | `/events/seasons` |  | `season-open.network.40dfc68aa0` |
| 274 | 1.46 | 0.49 | estimated | `game-open` | statement | `/events/games/{game_id}` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `game-open.statement.77b1504557` |
| 275 | 1.42 | 1.42 | estimated | `thread-open` | framework | `/feed` |  | `thread-open.framework.bf0bd324a2` |
| 276 | 1.4 | 0.47 | estimated | `player-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `player-open.statement.a76b71b2f9` |
| 277 | 1.39 | 0.46 | estimated | `feed-more` | statement | `/feed` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `feed-more.statement.2cee0d5f4e` |
| 278 | 1.35 | 0.27 | estimated | `player-ratings-open` | connection | `/notifications` |  | `player-ratings-open.connection.8fc22b9be4` |
| 279 | 1.34 | 0.27 | estimated | `player-ratings-open` | statement | `/ratings/players` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `player-ratings-open.statement.4a93237804` |
| 280 | 1.31 | 0.44 | estimated | `feed-more` | statement | `/feed` | `14fee08409f2402f` `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` | `feed-more.statement.1962780bf2` |
| 281 | 1.29 | 1.29 | estimated | `api-feed-guest` | framework | `/feed` |  | `api-feed-guest.framework.39341ec18a` |
| 282 | 1.26 | 0.25 | estimated | `season-open` | connection | `/events/teams` |  | `season-open.connection.5d68b04b40` |
| 283 | 1.25 | 0.42 | estimated | `game-open` | statement | `/predictions/games/{nba_game_id}` | `d7bd6b6aa33102a5` `SELECT picks.nba_game_id, count(*) FILTER (WHERE picks.picked_side = %(picked_side_1)s::VARCHAR) AS anon_1, count(*) ...` | `game-open.statement.451ab2d03d` |
| 284 | 1.25 | 0.25 | estimated | `player-ratings-open` | connection | `/ratings/players` |  | `player-ratings-open.connection.8fdc8afb8c` |
| 285 | 1.24 | 0.25 | estimated | `rankings-open` | statement | `/predictions/leaderboards` | `4ed1f1c6e4e171aa` `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` | `rankings-open.statement.5c33a8acfb` |
| 286 | 1.23 | 0.41 | estimated | `game-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `game-open.statement.05d0058638` |
| 287 | 1.18 | 1.18 | estimated | `api-feed-user` | statement | `/feed` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-feed-user.statement.fb86892734` |
| 288 | 1.15 | 0.38 | estimated | `records-top` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `records-top.statement.5ab5351a04` |
| 289 | 1.14 | 0.23 | estimated | `season-open` | connection | `/events/seasons/{season}/champion` |  | `season-open.connection.90e01fd7be` |
| 290 | 1.06 | 1.06 | estimated | `api-feed-guest` | statement | `/feed` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-feed-guest.statement.bd512dbde0` |
| 291 | 1.05 | 0.35 | estimated | `feed-more` | statement | `/feed` | `fce1a5cdc0a70bb9` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `feed-more.statement.778ae21ccb` |
| 292 | 1.01 | 0.34 | estimated | `game-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `game-open.statement.e97c5c75d5` |
| 293 | 1 | 1 | estimated | `search-open` | connection | `/search/posts` |  | `search-open.connection.b322129984` |
| 294 | 1 | 1 | estimated | `search-open` | statement | `/search/posts` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `search-open.statement.2cd5a3096f` |
| 295 | 0.98 | 0.2 | estimated | `rankings-open` | connection | `/predictions/leaderboards` |  | `rankings-open.connection.588b9fbef5` |
| 296 | 0.97 | 0.97 | estimated | `api-search-posts` | framework | `/search/posts` |  | `api-search-posts.framework.b77cd74999` |
| 297 | 0.97 | 0.32 | estimated | `records-top` | connection | `/events/records` |  | `records-top.connection.50452ae54d` |
| 298 | 0.96 | 0.32 | estimated | `feed-more` | statement | `/feed` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `feed-more.statement.b70791e71d` |
| 299 | 0.96 | 0.32 | estimated | `game-open` | statement | `/predictions/games/{nba_game_id}` | `a2ebfda64b15affe` `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` | `game-open.statement.211468fda0` |
| 300 | 0.95 | 0.32 | estimated | `feed-more` | statement | `/feed` | `ef717d1053f74217` `SELECT post_likes.post_id FROM post_likes WHERE post_likes.user_id = %(user_id_1)s::BIGINT AND post_likes.post_id IN ...` | `feed-more.statement.ee50ec910a` |
| 301 | 0.94 | 0.94 | estimated | `api-feed-user` | network | `/feed` |  | `api-feed-user.network.29e75b16b2` |
| 302 | 0.92 | 0.18 | estimated | `rankings-open` | connection | `/notifications` |  | `rankings-open.connection.090bf54e12` |
| 303 | 0.9 | 0.3 | estimated | `game-open` | statement | `/predictions/games/{nba_game_id}` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `game-open.statement.ef788f6a63` |
| 304 | 0.9 | 0.9 | estimated | `api-feed-guest` | network | `/feed` |  | `api-feed-guest.network.42c60f7cc3` |
| 305 | 0.88 | 0.29 | estimated | `feed-more` | statement | `/feed` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `feed-more.statement.f8699d093a` |
| 306 | 0.86 | 0.29 | estimated | `player-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `player-open.statement.ecbeb79727` |
| 307 | 0.85 | 0.28 | estimated | `game-open` | connection | `/predictions/model` |  | `game-open.connection.f03f92fca6` |
| 308 | 0.85 | 0.28 | estimated | `feed-more` | statement | `/feed` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `feed-more.statement.f351a64729` |
| 309 | 0.85 | 0.85 | estimated | `search-open` | statement | `/search/posts` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `search-open.statement.4adb026731` |
| 310 | 0.84 | 0.28 | estimated | `game-open` | statement | `/predictions/games/{nba_game_id}` | `e04203d04d636374` `SELECT model_predictions.nba_game_id, prediction_models.key, model_predictions.home_win_prob, model_predictions.expec...` | `game-open.statement.d94c14d1d3` |
| 311 | 0.8 | 0.27 | estimated | `feed-more` | connection | `/feed` |  | `feed-more.connection.01514507cc` |
| 312 | 0.77 | 0.26 | estimated | `feed-more` | statement | `/feed` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `feed-more.statement.b6f7b476a5` |
| 313 | 0.77 | 0.77 | estimated | `post-create` | statement | `/feed` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `post-create.statement.56cdddf8f8` |
| 314 | 0.76 | 0.25 | estimated | `player-open` | connection | `/predictions/model` |  | `player-open.connection.12b4bd2cdc` |
| 315 | 0.75 | 0.75 | estimated | `search-open` | statement | `/search/posts` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `search-open.statement.298f334b21` |
| 316 | 0.72 | 0.24 | estimated | `records-top` | connection | `/events/records/holders` |  | `records-top.connection.085992517c` |
| 317 | 0.71 | 0.71 | estimated | `api-leaderboard` | network | `/predictions/leaderboards` |  | `api-leaderboard.network.0b7f87ac58` |
| 318 | 0.71 | 0.24 | estimated | `game-open` | statement | `/predictions/games/{nba_game_id}` | `4ed1f1c6e4e171aa` `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` | `game-open.statement.1e9938c3db` |
| 319 | 0.7 | 0.7 | estimated | `post-like` | statement | `/feed` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `post-like.statement.6bd4de034d` |
| 320 | 0.67 | 0.67 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-leaderboard.statement.35d28171a1` |
| 321 | 0.66 | 0.66 | estimated | `api-search-posts` | network | `/search/posts` |  | `api-search-posts.network.e16ad11b31` |
| 322 | 0.63 | 0.63 | estimated | `search-open` | network | `/search/accounts` |  | `search-open.network.de1a1af6d0` |
| 323 | 0.62 | 0.62 | estimated | `post-like` | statement | `/feed` | `669ef55f2d330f96` `SELECT games.id FROM games WHERE games.home_team_id = %(home_team_id_1)s::BIGINT OR games.away_team_id = %(away_team_...` | `post-like.statement.122961dbf5` |
| 324 | 0.61 | 0.61 | estimated | `search-open` | statement | `/search/posts` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `search-open.statement.c3c731e9a1` |
| 325 | 0.6 | 0.2 | estimated | `records-top` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `records-top.statement.76b918a092` |
| 326 | 0.59 | 0.2 | estimated | `game-open` | connection | `/predictions/games/{nba_game_id}` |  | `game-open.connection.3f79cdcb3c` |
| 327 | 0.59 | 0.2 | estimated | `game-open` | connection | `/events/games/{game_id}` |  | `game-open.connection.eb9340fa5f` |
| 328 | 0.59 | 0.59 | estimated | `api-feed-user` | statement | `/feed` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `api-feed-user.statement.da324c8782` |
| 329 | 0.57 | 0.57 | estimated | `api-search-posts` | statement | `/search/posts` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `api-search-posts.statement.07637b926d` |
| 330 | 0.51 | 0.51 | estimated | `post-create` | statement | `/feed` | `669ef55f2d330f96` `SELECT games.id FROM games WHERE games.home_team_id = %(home_team_id_1)s::BIGINT OR games.away_team_id = %(away_team_...` | `post-create.statement.dc47914edb` |
| 331 | 0.48 | 0.48 | estimated | `api-search-posts` | statement | `/search/posts` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-search-posts.statement.2d7385a562` |
| 332 | 0.46 | 0.46 | estimated | `post-create` | statement | `/feed` | `14fee08409f2402f` `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` | `post-create.statement.9942700d77` |
| 333 | 0.45 | 0.45 | estimated | `api-search-posts` | statement | `/search/posts` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `api-search-posts.statement.96e71df5c9` |
| 334 | 0.43 | 0.43 | estimated | `post-like` | statement | `/feed` | `14fee08409f2402f` `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` | `post-like.statement.b82e6b0671` |
| 335 | 0.43 | 0.43 | estimated | `api-feed-guest` | statement | `/feed` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `api-feed-guest.statement.43d7650bc3` |
| 336 | 0.42 | 0.42 | estimated | `search-open` | statement | `/search/posts` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `search-open.statement.9c3c42eeec` |
| 337 | 0.42 | 0.42 | estimated | `api-feed-user` | statement | `/feed` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `api-feed-user.statement.9afd0ec380` |
| 338 | 0.42 | 0.42 | estimated | `api-feed-user` | statement | `/feed` | `669ef55f2d330f96` `SELECT games.id FROM games WHERE games.home_team_id = %(home_team_id_1)s::BIGINT OR games.away_team_id = %(away_team_...` | `api-feed-user.statement.878457b427` |
| 339 | 0.41 | 0.41 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `api-leaderboard.statement.6015e0b376` |
| 340 | 0.39 | 0.39 | estimated | `api-feed-user` | statement | `/feed` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `api-feed-user.statement.8205ce3616` |
| 341 | 0.39 | 0.39 | estimated | `api-feed-user` | statement | `/feed` | `14fee08409f2402f` `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` | `api-feed-user.statement.3483fdbeb6` |
| 342 | 0.38 | 0.38 | estimated | `api-feed-guest` | statement | `/feed` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `api-feed-guest.statement.f4d5feaf0b` |
| 343 | 0.37 | 0.37 | estimated | `api-search-posts` | statement | `/search/posts` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `api-search-posts.statement.3198f41ed4` |
| 344 | 0.33 | 0.33 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `37539108e76eff86` `SELECT prediction_models.key, prediction_models.name, model_predictions.home_win_prob, model_predictions.home_won, co...` | `api-leaderboard.statement.23dbe61fc1` |
| 345 | 0.32 | 0.32 | estimated | `thread-open` | connection | `/feed` |  | `thread-open.connection.5f21c35f9d` |
| 346 | 0.31 | 0.31 | estimated | `post-like` | statement | `/feed` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `post-like.statement.eccf060a05` |
| 347 | 0.3 | 0.3 | estimated | `post-create` | statement | `/feed` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `post-create.statement.0edb8ab063` |
| 348 | 0.3 | 0.1 | estimated | `game-open` | statement | `/predictions/games/{nba_game_id}` | `2685d46490744f3f` `SELECT now()` | `game-open.statement.d8ae949726` |
| 349 | 0.29 | 0.29 | estimated | `api-search-posts` | statement | `/search/posts` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `api-search-posts.statement.01f0cfc454` |
| 350 | 0.29 | 0.29 | estimated | `search-open` | statement | `/search/posts` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `search-open.statement.5d46cd2494` |
| 351 | 0.28 | 0.28 | estimated | `post-create` | statement | `/feed` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `post-create.statement.43712003e5` |
| 352 | 0.26 | 0.26 | estimated | `api-feed-user` | statement | `/feed` | `fce1a5cdc0a70bb9` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `api-feed-user.statement.2046f6637f` |
| 353 | 0.25 | 0.25 | estimated | `api-feed-user` | statement | `/feed` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `api-feed-user.statement.dc567c43d0` |
| 354 | 0.24 | 0.24 | estimated | `api-feed-guest` | statement | `/feed` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `api-feed-guest.statement.73e90e48bb` |
| 355 | 0.24 | 0.24 | estimated | `post-like` | statement | `/feed` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `post-like.statement.ca481e33dc` |
| 356 | 0.23 | 0.23 | estimated | `post-like` | connection | `/feed` |  | `post-like.connection.61fb7cc19d` |
| 357 | 0.22 | 0.22 | estimated | `api-feed-guest` | statement | `/feed` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `api-feed-guest.statement.281e2fe28e` |
| 358 | 0.22 | 0.22 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-leaderboard.statement.6762d7648e` |
| 359 | 0.2 | 0.2 | estimated | `api-search-posts` | statement | `/search/posts` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `api-search-posts.statement.a589e71ec3` |
| 360 | 0.19 | 0.19 | estimated | `api-feed-user` | statement | `/feed` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `api-feed-user.statement.e7b91a798d` |
| 361 | 0.19 | 0.19 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `4ed1f1c6e4e171aa` `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` | `api-leaderboard.statement.e788b9cff5` |
| 362 | 0.18 | 0.18 | estimated | `api-feed-user` | statement | `/feed` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `api-feed-user.statement.52a22213c2` |
| 363 | 0.18 | 0.18 | estimated | `post-create` | connection | `/feed` |  | `post-create.connection.06ccaf9e15` |
| 364 | 0.18 | 0.18 | estimated | `api-feed-guest` | connection | `/feed` |  | `api-feed-guest.connection.24a8c84c79` |
| 365 | 0.18 | 0.18 | estimated | `api-feed-user` | statement | `/feed` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `api-feed-user.statement.0f59f83981` |
| 366 | 0.17 | 0.17 | estimated | `api-feed-guest` | statement | `/feed` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `api-feed-guest.statement.1a264f3e7e` |
| 367 | 0.17 | 0.17 | estimated | `api-feed-user` | statement | `/feed` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-feed-user.statement.c557b8bd12` |
| 368 | 0.17 | 0.17 | estimated | `api-feed-user` | connection | `/feed` |  | `api-feed-user.connection.e0291b7791` |
| 369 | 0.17 | 0.17 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `api-leaderboard.statement.d70bfc542d` |
| 370 | 0.16 | 0.16 | estimated | `api-feed-user` | statement | `/feed` | `ef717d1053f74217` `SELECT post_likes.post_id FROM post_likes WHERE post_likes.user_id = %(user_id_1)s::BIGINT AND post_likes.post_id IN ...` | `api-feed-user.statement.2d1e05d31e` |
| 371 | 0.15 | 0.15 | estimated | `api-leaderboard` | connection | `/predictions/leaderboards` |  | `api-leaderboard.connection.57de0cc77e` |
| 372 | 0.13 | 0.13 | estimated | `api-search-posts` | connection | `/search/posts` |  | `api-search-posts.connection.031e68ec9b` |
| 373 | 0.02 | 0.02 | derived | `api-feed-guest` | runner |  |  | `api-feed-guest.runner.0eb4375285` |
| 374 | 0.02 | 0.02 | derived | `api-feed-user` | runner |  |  | `api-feed-user.runner.6b7ce36962` |
| 375 | 0.02 | 0.02 | derived | `api-search-posts` | runner |  |  | `api-search-posts.runner.2094c08aa9` |
| 376 | 0.01 | 0.01 | derived | `api-leaderboard` | runner |  |  | `api-leaderboard.runner.c74691b557` |

The components:

- **browser**: the page's own work and waiting while no request was running
- **runner**: the test program's own time between requests
- **network**: the part of a request outside the backend: sending, waiting and receiving
- **framework**: FastAPI's work around the endpoint: dependencies, validation and serialization
- **handler**: the endpoint's own Python code, without its database statements
- **connection**: waiting for a database connection
- **statement**: running one database statement; all its runs for the route are added up

## How long an iteration took

In milliseconds. p95 is the time that 95% of the iterations stayed within. The waterfall draws the iteration with the median duration, step by step.

| Scenario | Samples | Fastest | Median | p95 | Slowest | Kind | Waterfall |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `api-feed-guest` | 30 | 59.93 | 62.68 | 66.47 | 71.43 | measured | [waterfall-api-feed-guest.txt](waterfall-api-feed-guest.txt) |
| `api-feed-user` | 30 | 92.15 | 96.69 | 101.91 | 105.75 | measured | [waterfall-api-feed-user.txt](waterfall-api-feed-user.txt) |
| `api-leaderboard` | 30 | 10.76 | 11.37 | 12.7 | 12.71 | measured | [waterfall-api-leaderboard.txt](waterfall-api-leaderboard.txt) |
| `api-search-posts` | 30 | 9.63 | 9.9 | 11.34 | 14.4 | measured | [waterfall-api-search-posts.txt](waterfall-api-search-posts.txt) |
| `feed-more` | 5 | 155.59 | 164.4 | none (5 samples; p95 needs at least 20) | 179.17 | measured | [waterfall-feed-more.txt](waterfall-feed-more.txt) |
| `game-open` | 5 | 143.78 | 156.52 | none (5 samples; p95 needs at least 20) | 178.4 | measured | [waterfall-game-open.txt](waterfall-game-open.txt) |
| `home-guest-cold` | 5 | 230.29 | 258.1 | none (5 samples; p95 needs at least 20) | 261.15 | measured | [waterfall-home-guest-cold.txt](waterfall-home-guest-cold.txt) |
| `home-guest-mobile` | 3 | 1634.6 | 1642.18 | none (3 samples; p95 needs at least 20) | 1652.8 | measured | [waterfall-home-guest-mobile.txt](waterfall-home-guest-mobile.txt) |
| `home-user` | 5 | 233 | 239.86 | none (5 samples; p95 needs at least 20) | 263 | measured | [waterfall-home-user.txt](waterfall-home-user.txt) |
| `pick-make` | 3 | 52.31 | 55.06 | none (3 samples; p95 needs at least 20) | 56.72 | measured | [waterfall-pick-make.txt](waterfall-pick-make.txt) |
| `player-open` | 5 | 149.02 | 161.12 | none (5 samples; p95 needs at least 20) | 181.71 | measured | [waterfall-player-open.txt](waterfall-player-open.txt) |
| `player-ratings-open` | 5 | 444.92 | 453.22 | none (5 samples; p95 needs at least 20) | 459.08 | measured | [waterfall-player-ratings-open.txt](waterfall-player-ratings-open.txt) |
| `post-create` | 5 | 54.09 | 63.21 | none (5 samples; p95 needs at least 20) | 72.44 | measured | [waterfall-post-create.txt](waterfall-post-create.txt) |
| `post-like` | 5 | 67.19 | 74.44 | none (5 samples; p95 needs at least 20) | 76.64 | measured | [waterfall-post-like.txt](waterfall-post-like.txt) |
| `rankings-open` | 5 | 141.26 | 149.88 | none (5 samples; p95 needs at least 20) | 181.56 | measured | [waterfall-rankings-open.txt](waterfall-rankings-open.txt) |
| `records-top` | 5 | 481.06 | 495.8 | none (5 samples; p95 needs at least 20) | 601 | measured | [waterfall-records-top.txt](waterfall-records-top.txt) |
| `schedule-open` | 5 | 184.93 | 195.39 | none (5 samples; p95 needs at least 20) | 222.67 | measured | [waterfall-schedule-open.txt](waterfall-schedule-open.txt) |
| `search-open` | 5 | 163.66 | 171.19 | none (5 samples; p95 needs at least 20) | 189.39 | measured | [waterfall-search-open.txt](waterfall-search-open.txt) |
| `season-open` | 5 | 428.75 | 433.64 | none (5 samples; p95 needs at least 20) | 442.72 | measured | [waterfall-season-open.txt](waterfall-season-open.txt) |
| `thread-open` | 5 | 155.36 | 161.32 | none (5 samples; p95 needs at least 20) | 183.37 | measured | [waterfall-thread-open.txt](waterfall-thread-open.txt) |

## How the page loaded

Medians over the iterations, as the browser reported them. Layout shift has no unit: 0 means that nothing moved.

| Scenario | First byte ms | First content ms | Largest content ms | Layout shift | Long tasks ms | JavaScript bytes | All bytes | Kind |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `feed-more` | not reported | not reported | not reported | 0 | 0 | 0 | 3020 | measured |
| `game-open` | 4.9 | 124 | 172 | 0.0012 | 0 | 3420 | 7741 | measured |
| `home-guest-cold` | 3.9 | 160 | 272 | 0.0012 | 0 | 181885 | 212554 | measured |
| `home-guest-mobile` | 155.1 | 1336 | 1652 | 0.0012 | 0 | 181885 | 212562 | measured |
| `home-user` | 5.1 | 132 | 248 | 0.0015 | 0 | 3240 | 11177 | measured |
| `pick-make` | not reported | not reported | not reported | 0 | 0 | 0 | 487 | measured |
| `player-open` | 4.5 | 116 | 164 | 0.0012 | 0 | 3240 | 44505 | measured |
| `player-ratings-open` | 5.8 | 136 | 436 | 0.0015 | 0 | 193130 | 233760 | measured |
| `post-create` | not reported | not reported | not reported | 0 | 0 | 0 | 3463 | measured |
| `post-like` | not reported | not reported | not reported | 0 | 0 | 0 | 3210 | measured |
| `rankings-open` | 4.2 | 112 | 156 | 0.0015 | 0 | 3420 | 17667 | measured |
| `records-top` | 4.9 | 128 | 436 | 0.0012 | 0 | 203152 | 290214 | measured |
| `schedule-open` | 5.2 | 116 | 212 | 0.0345 | 0 | 3240 | 48185 | measured |
| `search-open` | 4.4 | 116 | 148 | 0.0419 | 0 | 2520 | 17857 | measured |
| `season-open` | 6 | 112 | 412 | 0.0012 | 0 | 4140 | 22090 | measured |
| `thread-open` | 5 | 148 | 220 | 0.0425 | 0 | 2160 | 11305 | measured |

## Requests and their database statements

Statements and bytes are the largest seen in any single request, because a page can load different content each time.

| Scenario | Route | Requests | Statements (derived) | Response bytes (measured) | Median ms (measured) |
| --- | --- | --- | --- | --- | --- |
| `api-feed-guest` | `/feed` | 30 | 7 | 2851 | 62.66 |
| `api-feed-user` | `/feed` | 30 | 17 | 3451 | 96.68 |
| `api-leaderboard` | `/predictions/leaderboards` | 30 | 7 | 11296 | 11.36 |
| `api-search-posts` | `/search/posts` | 30 | 7 | 12680 | 9.88 |
| `feed-more` | `/feed` | 5 | 15 | 2866 | 121.77 |
| `game-open` | `/events/games/{game_id}` | 5 | 3 | 1253 | 9.87 |
| `game-open` | `/predictions/games/{nba_game_id}` | 5 | 7 | 241 | 12.34 |
| `game-open` | `/predictions/model` | 5 | 3 | 888 | 14.11 |
| `game-open` | `static:document` | 5 | not known (uninstrumented) | 2282 | 18.21 |
| `game-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 12.82 |
| `game-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 6.77 |
| `game-open` | `static:script` | 95 | not known (uninstrumented) | 427926 | 24.08 |
| `game-open` | `static:stylesheet` | 30 | not known (uninstrumented) | 36482 | 14.86 |
| `home-guest-cold` | `/events/games/recent` | 3 | 4 | 1788 | 19.52 |
| `home-guest-cold` | `/feed` | 5 | 7 | 2845 | 106.47 |
| `home-guest-cold` | `/predictions/model` | 5 | 3 | 888 | 32.12 |
| `home-guest-cold` | `static:document` | 5 | not known (uninstrumented) | 2282 | 17.82 |
| `home-guest-cold` | `static:image` | 5 | not known (uninstrumented) | 11385 | 20.25 |
| `home-guest-cold` | `static:other` | 5 | not known (uninstrumented) | 2893 | 10.5 |
| `home-guest-cold` | `static:script` | 60 | not known (uninstrumented) | 427926 | 36.99 |
| `home-guest-cold` | `static:stylesheet` | 20 | not known (uninstrumented) | 36482 | 22.85 |
| `home-guest-mobile` | `/events/games/recent` | 3 | 4 | 1788 | 162 |
| `home-guest-mobile` | `/feed` | 3 | 7 | 2839 | 316.3 |
| `home-guest-mobile` | `/predictions/model` | 3 | 3 | 888 | 329.17 |
| `home-guest-mobile` | `static:document` | 3 | not known (uninstrumented) | 2282 | 171.3 |
| `home-guest-mobile` | `static:image` | 3 | not known (uninstrumented) | 11385 | 239.57 |
| `home-guest-mobile` | `static:other` | 3 | not known (uninstrumented) | 2893 | 325.45 |
| `home-guest-mobile` | `static:script` | 36 | not known (uninstrumented) | 427926 | 230.32 |
| `home-guest-mobile` | `static:stylesheet` | 12 | not known (uninstrumented) | 36482 | 177.38 |
| `home-user` | `/events/games/recent` | 5 | 4 | 1788 | 26.2 |
| `home-user` | `/feed` | 5 | 15 | 2873 | 124.23 |
| `home-user` | `/notifications` | 5 | 4 | 2 | 18.52 |
| `home-user` | `/predictions/model` | 5 | 3 | 888 | 21.37 |
| `home-user` | `/users/me` | 5 | 5 | 324 | 17.66 |
| `home-user` | `static:document` | 5 | not known (uninstrumented) | 2282 | 19.54 |
| `home-user` | `static:image` | 5 | not known (uninstrumented) | 11385 | 13.25 |
| `home-user` | `static:other` | 5 | not known (uninstrumented) | 2893 | 11.3 |
| `home-user` | `static:script` | 90 | not known (uninstrumented) | 427926 | 20.35 |
| `home-user` | `static:stylesheet` | 25 | not known (uninstrumented) | 36482 | 14.91 |
| `pick-make` | `/predictions/picks/{nba_game_id}` | 3 | 10 | 276 | 17.26 |
| `player-open` | `/events/players/{player_id}` | 5 | 4 | 2395 | 18.7 |
| `player-open` | `/events/players/{player_id}/games` | 5 | 3 | 36581 | 17.68 |
| `player-open` | `/predictions/model` | 5 | 3 | 888 | 12.23 |
| `player-open` | `/ratings/players/{player_id}` | 5 | not known (uninstrumented) | 283 | 2.05 |
| `player-open` | `static:document` | 5 | not known (uninstrumented) | 2282 | 16.71 |
| `player-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 7.04 |
| `player-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 5.77 |
| `player-open` | `static:script` | 90 | not known (uninstrumented) | 427926 | 21.27 |
| `player-open` | `static:stylesheet` | 15 | not known (uninstrumented) | 36482 | 20.06 |
| `player-ratings-open` | `/notifications` | 5 | 4 | 2 | 16.96 |
| `player-ratings-open` | `/predictions/model` | 5 | 3 | 888 | 21.79 |
| `player-ratings-open` | `/ratings/players` | 5 | 4 | 8202 | 14.01 |
| `player-ratings-open` | `/users/me` | 5 | 5 | 324 | 25.99 |
| `player-ratings-open` | `static:document` | 5 | not known (uninstrumented) | 2282 | 21.29 |
| `player-ratings-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 7.17 |
| `player-ratings-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 11.83 |
| `player-ratings-open` | `static:script` | 110 | not known (uninstrumented) | 427926 | 29.75 |
| `player-ratings-open` | `static:stylesheet` | 40 | not known (uninstrumented) | 36482 | 21.49 |
| `post-create` | `/feed` | 5 | 17 | 3428 | 139.45 |
| `post-create` | `/posts` | 5 | 11 | 218 | 23.62 |
| `post-like` | `/feed` | 5 | 15 | 2877 | 132.1 |
| `post-like` | `/posts/{post_id}/like` | 5 | 12 | 0 | 19.3 |
| `rankings-open` | `/notifications` | 5 | 4 | 2 | 13.3 |
| `rankings-open` | `/predictions/leaderboards` | 5 | 7 | 11296 | 20.25 |
| `rankings-open` | `/predictions/model` | 5 | 3 | 888 | 14.16 |
| `rankings-open` | `/users/me` | 5 | 5 | 324 | 16.66 |
| `rankings-open` | `static:document` | 5 | not known (uninstrumented) | 2282 | 19.18 |
| `rankings-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 9.93 |
| `rankings-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 7.33 |
| `rankings-open` | `static:script` | 95 | not known (uninstrumented) | 427926 | 22.19 |
| `rankings-open` | `static:stylesheet` | 20 | not known (uninstrumented) | 36482 | 16.42 |
| `records-top` | `/events/records` | 5 | 1 | 39239 | 7.89 |
| `records-top` | `/events/records/holders` | 5 | 16 | 16808 | 59.6 |
| `records-top` | `/predictions/model` | 5 | 3 | 888 | 19.82 |
| `records-top` | `static:document` | 5 | not known (uninstrumented) | 2282 | 17.22 |
| `records-top` | `static:image` | 5 | not known (uninstrumented) | 11385 | 8.19 |
| `records-top` | `static:other` | 5 | not known (uninstrumented) | 2893 | 17.05 |
| `records-top` | `static:script` | 120 | not known (uninstrumented) | 427926 | 20.4 |
| `records-top` | `static:stylesheet` | 35 | not known (uninstrumented) | 36482 | 16.24 |
| `schedule-open` | `/events/seasons/{season}/schedule` | 5 | 5 | 37187 | 30.32 |
| `schedule-open` | `/notifications` | 5 | 4 | 2 | 43.88 |
| `schedule-open` | `/predictions/games` | 25 | 13 | 2058 | 44.99 |
| `schedule-open` | `/predictions/model` | 5 | 3 | 888 | 13.69 |
| `schedule-open` | `/users/me` | 5 | 5 | 324 | 14.53 |
| `schedule-open` | `static:document` | 5 | not known (uninstrumented) | 2282 | 19.91 |
| `schedule-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 8.3 |
| `schedule-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 8.2 |
| `schedule-open` | `static:script` | 90 | not known (uninstrumented) | 427926 | 22.89 |
| `schedule-open` | `static:stylesheet` | 25 | not known (uninstrumented) | 36482 | 13.5 |
| `search-open` | `/events/players` | 5 | 1 | 2 | 16.88 |
| `search-open` | `/predictions/model` | 5 | 3 | 888 | 20.3 |
| `search-open` | `/search/accounts` | 5 | 1 | 31 | 15.33 |
| `search-open` | `/search/posts` | 5 | 7 | 12680 | 28.84 |
| `search-open` | `static:document` | 5 | not known (uninstrumented) | 2282 | 20.43 |
| `search-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 7.71 |
| `search-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 9.1 |
| `search-open` | `static:script` | 70 | not known (uninstrumented) | 427926 | 19.96 |
| `search-open` | `static:stylesheet` | 20 | not known (uninstrumented) | 36482 | 14.63 |
| `season-open` | `/events/seasons` | 5 | 1 | 81 | 8.79 |
| `season-open` | `/events/seasons/{season}/champion` | 5 | 2 | 67 | 11.17 |
| `season-open` | `/events/seasons/{season}/standings` | 5 | 3 | 5695 | 13.51 |
| `season-open` | `/events/teams` | 5 | 1 | 8579 | 8.6 |
| `season-open` | `/predictions/model` | 5 | 3 | 888 | 14.48 |
| `season-open` | `/ratings/teams` | 5 | 1 | 27 | 14.01 |
| `season-open` | `static:document` | 5 | not known (uninstrumented) | 2282 | 18.6 |
| `season-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 7.8 |
| `season-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 5.61 |
| `season-open` | `static:script` | 115 | not known (uninstrumented) | 427926 | 14.61 |
| `season-open` | `static:stylesheet` | 35 | not known (uninstrumented) | 36482 | 11.04 |
| `thread-open` | `/events/games/recent` | 5 | 4 | 1788 | 18.04 |
| `thread-open` | `/feed` | 5 | 7 | 2845 | 94.69 |
| `thread-open` | `/feed/thread/{post_id}` | 5 | 11 | 1899 | 36.09 |
| `thread-open` | `/predictions/model` | 5 | 3 | 888 | 28.43 |
| `thread-open` | `static:document` | 5 | not known (uninstrumented) | 2282 | 19.34 |
| `thread-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 13.03 |
| `thread-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 10.39 |
| `thread-open` | `static:script` | 60 | not known (uninstrumented) | 427926 | 25.78 |
| `thread-open` | `static:stylesheet` | 20 | not known (uninstrumented) | 36482 | 18.75 |

### Statements that ran more than once in one request

Often a query inside a loop, which one query for all the rows could replace.

| Scenario | Route | Times in one request (derived) | Statement |
| --- | --- | --- | --- |
| `post-create` | `/feed` | 2 | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` |
| `post-create` | `/posts` | 3 | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| `post-create` | `/posts` | 2 | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` |
| `post-like` | `/posts/{post_id}/like` | 3 | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| `post-like` | `/posts/{post_id}/like` | 2 | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` |
| `thread-open` | `/feed/thread/{post_id}` | 2 | `378e51a3f03797fb` `SELECT posts.id FROM posts WHERE posts.id IN (...) AND posts.deleted_at IS NOT NULL` |

## Slowest database statements

The 10 with the most time in total, as PostgreSQL counted them over all iterations after the warm-up. They include the steps before a measurement starts, so they do not match the single iterations above.

### `api-feed-guest`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 1445.04 | 48.17 | 30 | 120 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 2.33 | 0.08 | 30 | 12 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 1.09 | 0.04 | 30 | 68 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 0.84 | 0.03 | 30 | 120 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.81 | 0.03 | 30 | 120 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.62 | 0.02 | 30 | 24 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.2 | 0.01 | 30 | 0 | measured | `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` |

### `api-feed-user`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 1508.48 | 50.28 | 30 | 120 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 460.17 | 15.34 | 30 | 120 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 8.57 | 0.29 | 30 | 1290 | measured | `SELECT games.id FROM games WHERE games.home_team_id = $1::BIGINT OR games.away_team_id = $2::BIGINT` |
| 1.96 | 0.07 | 30 | 34 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 1.45 | 0.05 | 30 | 600 | measured | `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` |
| 1 | 0.03 | 30 | 47 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 0.84 | 0.03 | 30 | 120 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.68 | 0.02 | 30 | 120 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.66 | 0.02 | 30 | 23 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.64 | 0.02 | 30 | 30 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |

### `api-leaderboard`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 68.26 | 2.28 | 30 | 9000 | measured | `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = $1::VARCHAR) AS won, count(*) FIL...` |
| 2.98 | 0.1 | 30 | 1620 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.59 | 0.02 | 30 | 0 | measured | `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` |
| 0.52 | 0.02 | 30 | 30 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.5 | 0.02 | 30 | 30 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.4 | 0.01 | 30 | 30 | measured | `SELECT prediction_models.key, prediction_models.name, model_predictions.home_win_prob, model_predictions.home_won, co...` |
| 0.05 | 0 | 30 | 0 | measured | `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` |

### `api-search-posts`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 46.48 | 1.55 | 30 | 600 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 2.35 | 0.08 | 30 | 120 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 1.83 | 0.06 | 30 | 90 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 1.44 | 0.05 | 30 | 600 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 1.12 | 0.04 | 30 | 600 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.84 | 0.03 | 30 | 30 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.17 | 0.01 | 30 | 0 | measured | `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` |

### `feed-more`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 586.28 | 65.14 | 9 | 36 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 261.85 | 52.37 | 5 | 20 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 156.14 | 17.35 | 9 | 36 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 140.8 | 28.16 | 5 | 20 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 14.02 | 2.8 | 5 | 1500 | measured | `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = $1::VARCHAR) AS won, count(*) FIL...` |
| 4.87 | 0.35 | 14 | 602 | measured | `SELECT games.id FROM games WHERE games.home_team_id = $1::BIGINT OR games.away_team_id = $2::BIGINT` |
| 1.46 | 0.29 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.04 | 0.05 | 19 | 325 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 1 | 0.2 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.99 | 0.07 | 14 | 280 | measured | `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` |

### `game-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 0.51 | 0.05 | 10 | 600 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.28 | 0.06 | 5 | 5 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |
| 0.26 | 0.05 | 5 | 5 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |
| 0.25 | 0.05 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.24 | 0.05 | 5 | 5 | measured | `SELECT picks.nba_game_id, count(*) FILTER (WHERE picks.picked_side = $1::VARCHAR) AS anon_1, count(*) AS count_1 FROM...` |
| 0.16 | 0.03 | 5 | 0 | measured | `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` |
| 0.12 | 0.02 | 5 | 0 | measured | `SELECT player_game_stats.id, player_game_stats.game_id, player_game_stats.player_id, player_game_stats.team_id, playe...` |
| 0.12 | 0.02 | 5 | 0 | measured | `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` |
| 0.03 | 0.01 | 5 | 0 | measured | `SELECT model_predictions.nba_game_id, prediction_models.key, model_predictions.home_win_prob, model_predictions.expec...` |
| 0.03 | 0.01 | 5 | 0 | measured | `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` |

### `home-guest-cold`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 357.13 | 71.43 | 5 | 20 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 329.49 | 65.9 | 5 | 20 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 0.95 | 0.19 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.89 | 0.09 | 10 | 5 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 0.41 | 0.04 | 10 | 15 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 0.35 | 0.04 | 10 | 40 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.3 | 0.03 | 10 | 40 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.28 | 0.06 | 5 | 75 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |
| 0.25 | 0.05 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.25 | 0.05 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |

### `home-guest-mobile`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 189.38 | 63.13 | 3 | 12 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 166.18 | 55.39 | 3 | 12 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 0.49 | 0.08 | 6 | 1 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 0.45 | 0.15 | 3 | 90 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.24 | 0.04 | 6 | 12 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 0.21 | 0.04 | 6 | 24 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.17 | 0.03 | 6 | 24 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.17 | 0.03 | 6 | 8 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.16 | 0.05 | 3 | 45 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |
| 0.15 | 0.05 | 3 | 180 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |

### `home-user`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 325.93 | 65.19 | 5 | 20 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 275.37 | 55.07 | 5 | 20 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 122.39 | 24.48 | 5 | 20 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 84.64 | 16.93 | 5 | 20 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 3.28 | 0.33 | 10 | 430 | measured | `SELECT games.id FROM games WHERE games.home_team_id = $1::BIGINT OR games.away_team_id = $2::BIGINT` |
| 1.59 | 0.32 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.1 | 0.22 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.7 | 0.07 | 10 | 200 | measured | `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` |
| 0.66 | 0.07 | 10 | 7 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 0.58 | 0.03 | 20 | 20 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |

### `pick-make`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 2.16 | 0.06 | 36 | 2160 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 1.71 | 0.06 | 30 | 48 | measured | `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` |
| 1.54 | 0.13 | 12 | 36 | measured | `SELECT picks.nba_game_id, count(*) FILTER (WHERE picks.picked_side = $1::VARCHAR) AS anon_1, count(*) AS count_1 FROM...` |
| 1.21 | 0.04 | 33 | 1980 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url ...` |
| 1.17 | 0.04 | 30 | 30 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 1.1 | 0.03 | 39 | 39 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 1.07 | 0.36 | 3 | 3 | measured | `INSERT INTO picks (user_id, nba_game_id, season, game_date, picked_side, picked_team_id, model_prediction_id, model_p...` |
| 1.05 | 0.35 | 3 | 3 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 0.9 | 0.03 | 30 | 36 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |
| 0.67 | 0.02 | 33 | 33 | measured | `SELECT (EXISTS (SELECT * FROM games WHERE games.season = $1::VARCHAR)) OR (EXISTS (SELECT * FROM scheduled_games WHER...` |

### `player-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 5.71 | 1.14 | 5 | 250 | measured | `SELECT player_game_stats.id, player_game_stats.game_id, player_game_stats.player_id, player_game_stats.team_id, playe...` |
| 5.39 | 1.08 | 5 | 5 | measured | `SELECT games.game_type, count(*) AS games_played, count(*) FILTER (WHERE player_game_stats.starter) AS games_started,...` |
| 5.14 | 1.03 | 5 | 5 | measured | `SELECT games.season, games.game_type, count(*) AS games_played, count(*) FILTER (WHERE player_game_stats.starter) AS ...` |
| 4.92 | 0.98 | 5 | 5 | measured | `SELECT games.season, games.game_type, coalesce(team_eras.abbreviation, teams.abbreviation) AS coalesce_1 FROM player_...` |
| 0.28 | 0.06 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.27 | 0.03 | 10 | 10 | measured | `SELECT players.id, players.nba_person_id, players.first_name, players.last_name, players.birth_date, players.height_i...` |
| 0.24 | 0.05 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.09 | 0.02 | 5 | 0 | measured | `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` |
| 0.01 | 0 | 5 | 0 | measured | `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` |

### `player-ratings-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 3.42 | 0.68 | 5 | 250 | measured | `SELECT player_ratings.player_id, rank() OVER (ORDER BY player_ratings.rating DESC) AS rank, count(*) OVER () AS total...` |
| 1.46 | 0.29 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 0.97 | 0.19 | 5 | 25 | measured | `SELECT DISTINCT player_season_ratings.season FROM player_season_ratings` |
| 0.41 | 0.04 | 10 | 10 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.37 | 0.07 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower_user...` |
| 0.34 | 0.07 | 5 | 250 | measured | `SELECT players.id, players.first_name, players.last_name FROM players WHERE players.id IN ($1 )` |
| 0.32 | 0.03 | 10 | 10 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.27 | 0.05 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.24 | 0.05 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.1 | 0.02 | 5 | 0 | measured | `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` |

### `post-create`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 354.03 | 70.81 | 5 | 20 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 333.95 | 66.79 | 5 | 20 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 142.69 | 28.54 | 5 | 20 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 113.54 | 22.71 | 5 | 20 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 17.5 | 3.5 | 5 | 1500 | measured | `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = $1::VARCHAR) AS won, count(*) FIL...` |
| 3.79 | 0.76 | 5 | 5 | measured | `INSERT INTO posts (author_id, text, is_reply, parent_post_id, is_repost, original_post_id, reported, deleted_at, link...` |
| 3.62 | 0.36 | 10 | 430 | measured | `SELECT games.id FROM games WHERE games.home_team_id = $1::BIGINT OR games.away_team_id = $2::BIGINT` |
| 1.42 | 0.28 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.14 | 0.03 | 45 | 45 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.99 | 0.2 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |

### `post-like`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 722.68 | 72.27 | 10 | 40 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 276.5 | 55.3 | 5 | 20 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 168.98 | 16.9 | 10 | 40 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 134.54 | 26.91 | 5 | 20 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 18.06 | 3.61 | 5 | 1500 | measured | `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = $1::VARCHAR) AS won, count(*) FIL...` |
| 5.06 | 0.34 | 15 | 645 | measured | `SELECT games.id FROM games WHERE games.home_team_id = $1::BIGINT OR games.away_team_id = $2::BIGINT` |
| 1.43 | 0.29 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.34 | 0.27 | 5 | 5 | measured | `INSERT INTO post_likes (user_id, post_id) VALUES ($1::BIGINT, $2::BIGINT) RETURNING post_likes.created_at` |
| 1.3 | 0.03 | 50 | 50 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 1.23 | 0.06 | 20 | 330 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |

### `rankings-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 16.62 | 3.32 | 5 | 1500 | measured | `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = $1::VARCHAR) AS won, count(*) FIL...` |
| 1.33 | 0.27 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 0.94 | 0.19 | 5 | 270 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.46 | 0.03 | 15 | 15 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.38 | 0.04 | 10 | 10 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.33 | 0.07 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower_user...` |
| 0.25 | 0.05 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.18 | 0.04 | 5 | 5 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.15 | 0.03 | 5 | 0 | measured | `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` |
| 0.14 | 0.03 | 5 | 0 | measured | `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` |

### `records-top`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 20.52 | 4.1 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 16.46 | 3.29 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 15.96 | 3.19 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 14.15 | 2.83 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 4.68 | 0.94 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 4.5 | 0.9 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 4.39 | 0.88 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 3.55 | 0.71 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 3.08 | 0.62 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 2.67 | 0.53 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |

### `schedule-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 1.98 | 0.07 | 30 | 1800 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 1.8 | 0.36 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.7 | 0.06 | 30 | 1800 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url ...` |
| 1.29 | 0.13 | 10 | 30 | measured | `SELECT picks.nba_game_id, count(*) FILTER (WHERE picks.picked_side = $1::VARCHAR) AS anon_1, count(*) AS count_1 FROM...` |
| 0.98 | 0.03 | 35 | 35 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.9 | 0.04 | 25 | 25 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.89 | 0.04 | 25 | 30 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |
| 0.74 | 0.03 | 25 | 40 | measured | `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` |
| 0.67 | 0.02 | 30 | 30 | measured | `SELECT (EXISTS (SELECT * FROM games WHERE games.season = $1::VARCHAR)) OR (EXISTS (SELECT * FROM scheduled_games WHER...` |
| 0.58 | 0.12 | 5 | 200 | measured | `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` |

### `search-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 15.93 | 3.19 | 5 | 100 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 5.82 | 1.16 | 5 | 0 | measured | `SELECT players.id, players.nba_person_id, players.first_name, players.last_name, players.birth_date, players.height_i...` |
| 0.53 | 0.11 | 5 | 20 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 0.48 | 0.1 | 5 | 15 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 0.43 | 0.09 | 5 | 0 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.4 | 0.08 | 5 | 100 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.4 | 0.08 | 5 | 100 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.23 | 0.05 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.21 | 0.04 | 5 | 5 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.09 | 0.02 | 5 | 0 | measured | `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` |

### `season-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 2.19 | 0.44 | 5 | 40 | measured | `SELECT DISTINCT games.season FROM games ORDER BY games.season DESC` |
| 1.19 | 0.24 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.41 | 0.08 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.28 | 0.03 | 10 | 10 | measured | `SELECT EXISTS (SELECT * FROM games WHERE games.season = $1::VARCHAR) AS anon_1` |
| 0.24 | 0.05 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.19 | 0.04 | 5 | 0 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.19 | 0.04 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url ...` |
| 0.17 | 0.03 | 5 | 25 | measured | `SELECT DISTINCT team_season_ratings.season FROM team_season_ratings` |
| 0.12 | 0.02 | 5 | 0 | measured | `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` |
| 0.02 | 0 | 5 | 0 | measured | `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` |

### `thread-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 341.78 | 68.36 | 5 | 20 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 315.3 | 63.06 | 5 | 20 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 1.32 | 0.09 | 15 | 5 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 1.08 | 0.22 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.56 | 0.04 | 15 | 18 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 0.52 | 0.03 | 15 | 50 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.49 | 0.03 | 15 | 44 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.36 | 0.02 | 15 | 7 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.33 | 0.07 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.29 | 0.06 | 5 | 75 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |

## What was not measured

A local run cannot see these parts of the live site, so their time is unknown, not zero:

| Part | Kind |
| --- | --- |
| CloudFront | uninstrumented |
| API Gateway | uninstrumented |
| Lambda | uninstrumented |
| RDS | uninstrumented |
| React components | uninstrumented |

## What the kinds mean

- **measured**: read from a clock or a counter during the run
- **derived**: calculated from measured values
- **estimated**: calculated with an assumption: the browser and the backend have different clocks, so a backend step is placed in the middle of its request
- **uninstrumented**: nothing recorded it, so there is no value
- **uncorrelated**: recorded, but it fits nowhere in its iteration, so no total includes it

## Notes (opinion, not evidence)

Written by people or agents about a bottleneck. They change no score and no order.

- `records-top.browser.1b3b26f684`: 2026-12-26: probably the same gap as season-open.browser.53955dd8b7. A hypothesis, not tested.
- `season-open.browser.53955dd8b7`: 2026-12-26: nothing ran for about 250 ms between the end of the page's script requests and its first API request. This fits React holding a page back for up to 300 ms after a loading placeholder was shown (FALLBACK_THROTTLE_MS in react-dom). A hypothesis, not tested.
