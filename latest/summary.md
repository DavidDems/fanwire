# Performance report

Where the time went when the scenarios below ran on one computer against a local copy of the app. A scenario is a scripted visit, and each repetition of it is an iteration. The times are not those of the live site; compare them only with another run on the same computer.

## What was run

|  | Value |
| --- | --- |
| Commit | 34c4ead44c79c2d429546e577a192f7f4ad27bdc |
| Working tree | clean |
| Started | 2026-12-29T16:51:17Z |
| Operating system | Linux 7.0.0-1024-azure x64 |
| CPUs | 4 |
| Memory | 15.6 GiB |
| PostgreSQL | 18.7 |
| Backend worker processes | 2 |
| Rows in the test database | event_mentions: 1600, follows: 6000, games: 7260, picks: 10461, player_game_stats: 175609, player_ratings: 845, player_season_ratings: 2100, player_season_totals: 3219, players: 845, points_ledger: 4736, post_likes: 30000, posts: 20500, prediction_models: 1, scheduled_games: 40, team_game_totals: 14460, team_season_ratings: 150, teams: 60, users: 300 |
| Container images | backend-perf: sha256:cc2471cef925c546c747fa2627dd6f75c278ba2d9a761adfac29035e12f196ec, postgres-perf: sha256:8b91ad9fee480dd9c050dd82285299bd6922db2a7cf19afb00fdb936ec561ce5 |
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
| `home-guest-mobile` | 2 | browser | guest | cold | slow-mobile | 3 of 3 | 10 | `806d6a2036e4` |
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
| 1 | 10128.93 | 1012.89 | derived | `home-guest-mobile` | network | `static:script` |  | `home-guest-mobile.network.3f6c6fbc65` |
| 2 | 3038.02 | 303.8 | derived | `home-guest-mobile` | network | `static:image` |  | `home-guest-mobile.network.f1f5af045f` |
| 3 | 1676.19 | 167.62 | derived | `home-guest-mobile` | network | `static:document` |  | `home-guest-mobile.network.28344b719b` |
| 4 | 1506.85 | 150.69 | estimated | `home-guest-mobile` | network | `/events/games/recent` |  | `home-guest-mobile.network.5a0753e9b4` |
| 5 | 670.95 | 67.09 | derived | `home-user` | browser |  |  | `home-user.browser.388d41a515` |
| 6 | 661.58 | 66.16 | estimated | `home-user` | statement | `/feed` | `ee92da9c0e2ae736` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `home-user.statement.ab61997c79` |
| 7 | 563.13 | 56.31 | derived | `schedule-open` | browser |  |  | `schedule-open.browser.a9e4188e49` |
| 8 | 552.3 | 55.23 | derived | `home-guest-mobile` | browser |  |  | `home-guest-mobile.browser.418228b992` |
| 9 | 525.54 | 52.55 | derived | `schedule-open` | network | `static:script` |  | `schedule-open.network.427cc946de` |
| 10 | 513.1 | 51.31 | estimated | `home-guest-cold` | statement | `/feed` | `cef5d7711aeed9b2` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `home-guest-cold.statement.8cda9dc778` |
| 11 | 455.45 | 91.09 | derived | `player-ratings-open` | network | `static:script` |  | `player-ratings-open.network.967fc7c55d` |
| 12 | 404.79 | 40.48 | derived | `home-guest-cold` | network | `static:script` |  | `home-guest-cold.network.3a7690a702` |
| 13 | 401.49 | 40.15 | derived | `home-user` | network | `static:script` |  | `home-user.network.3f941ba8a4` |
| 14 | 380.86 | 76.17 | derived | `season-open` | network | `static:script` |  | `season-open.network.42a2109ff0` |
| 15 | 377.88 | 37.79 | derived | `pick-make` | browser |  |  | `pick-make.browser.54ae6d412d` |
| 16 | 357.13 | 35.71 | estimated | `home-guest-cold` | network | `/feed` |  | `home-guest-cold.network.66cc6458cd` |
| 17 | 356.27 | 71.25 | derived | `player-ratings-open` | browser |  |  | `player-ratings-open.browser.1d7a174d24` |
| 18 | 339.33 | 113.11 | derived | `records-top` | network | `static:script` |  | `records-top.network.e0b0d24c0b` |
| 19 | 338.31 | 67.66 | derived | `season-open` | browser |  |  | `season-open.browser.53955dd8b7` |
| 20 | 268.77 | 53.75 | derived | `rankings-open` | network | `static:script` |  | `rankings-open.network.e42f2e47c9` |
| 21 | 243.97 | 24.4 | derived | `schedule-open` | network | `static:document` |  | `schedule-open.network.347bb0d801` |
| 22 | 239.93 | 47.99 | derived | `rankings-open` | browser |  |  | `rankings-open.browser.f5fe093070` |
| 23 | 224.27 | 22.43 | derived | `home-guest-cold` | network | `static:document` |  | `home-guest-cold.network.5f133e0936` |
| 24 | 223.62 | 22.36 | estimated | `home-guest-cold` | network | `/predictions/model` |  | `home-guest-cold.network.4305e7414a` |
| 25 | 207.91 | 20.79 | derived | `home-guest-cold` | network | `static:other` |  | `home-guest-cold.network.e87fe56370` |
| 26 | 200.11 | 66.7 | derived | `game-open` | network | `static:script` |  | `game-open.network.73e1a817bb` |
| 27 | 196.13 | 19.61 | derived | `home-user` | network | `static:document` |  | `home-user.network.e01f97d044` |
| 28 | 183.56 | 61.19 | derived | `player-open` | network | `static:script` |  | `player-open.network.8f30a21dc9` |
| 29 | 182.74 | 60.91 | derived | `records-top` | browser |  |  | `records-top.browser.1b3b26f684` |
| 30 | 165.62 | 16.56 | estimated | `schedule-open` | network | `/predictions/model` |  | `schedule-open.network.7fd8090495` |
| 31 | 150.34 | 30.07 | estimated | `player-ratings-open` | network | `/notifications` |  | `player-ratings-open.network.17cd340305` |
| 32 | 149.01 | 49.67 | derived | `player-open` | browser |  |  | `player-open.browser.e2ef979760` |
| 33 | 147.1 | 49.03 | estimated | `feed-more` | statement | `/feed` | `fea454f35b84f483` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `feed-more.statement.dee89a6b71` |
| 34 | 146.14 | 48.71 | derived | `game-open` | browser |  |  | `game-open.browser.25e1059652` |
| 35 | 136.62 | 45.54 | derived | `feed-more` | browser |  |  | `feed-more.browser.268ac08c6f` |
| 36 | 113.64 | 22.73 | derived | `rankings-open` | network | `static:document` |  | `rankings-open.network.cb910eefa4` |
| 37 | 108.27 | 21.65 | derived | `season-open` | network | `static:document` |  | `season-open.network.6614b37696` |
| 38 | 93.07 | 18.61 | derived | `player-ratings-open` | network | `static:document` |  | `player-ratings-open.network.687570c005` |
| 39 | 77.71 | 7.77 | estimated | `schedule-open` | network | `/notifications` |  | `schedule-open.network.e3afdea1c8` |
| 40 | 73.29 | 73.29 | derived | `search-open` | browser |  |  | `search-open.browser.cb731dfdd2` |
| 41 | 68.52 | 6.85 | estimated | `schedule-open` | framework | `/notifications` |  | `schedule-open.framework.9f5609d812` |
| 42 | 61.69 | 6.17 | estimated | `home-user` | handler | `/feed` |  | `home-user.handler.023fdd4047` |
| 43 | 61.49 | 6.15 | estimated | `home-guest-cold` | handler | `/feed` |  | `home-guest-cold.handler.f74fa0642c` |
| 44 | 60.95 | 60.95 | derived | `search-open` | network | `static:script` |  | `search-open.network.7a957d7f11` |
| 45 | 60.85 | 60.85 | derived | `thread-open` | network | `static:script` |  | `thread-open.network.9f1106007d` |
| 46 | 60.3 | 20.1 | derived | `records-top` | network | `static:document` |  | `records-top.network.c5c8ca9db9` |
| 47 | 58.16 | 5.82 | derived | `home-guest-cold` | browser |  |  | `home-guest-cold.browser.3a1ff31041` |
| 48 | 54.63 | 10.93 | estimated | `season-open` | network | `/predictions/model` |  | `season-open.network.2084183695` |
| 49 | 54.06 | 5.41 | estimated | `home-user` | network | `/feed` |  | `home-user.network.200c0f86fe` |
| 50 | 53.92 | 53.92 | estimated | `thread-open` | statement | `/feed` | `cef5d7711aeed9b2` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `thread-open.statement.d69bc0031d` |
| 51 | 53.14 | 17.71 | derived | `player-open` | network | `static:document` |  | `player-open.network.97af5c2e49` |
| 52 | 51.55 | 5.16 | estimated | `home-guest-cold` | framework | `/feed` |  | `home-guest-cold.framework.3c02b2dde2` |
| 53 | 50.67 | 5.07 | estimated | `pick-make` | handler | `/predictions/picks/{nba_game_id}` |  | `pick-make.handler.73c3745312` |
| 54 | 50.28 | 5.03 | estimated | `schedule-open` | network | `/users/me` |  | `schedule-open.network.10a6e8597a` |
| 55 | 49.47 | 49.47 | derived | `post-create` | browser |  |  | `post-create.browser.2f1652975a` |
| 56 | 48.23 | 16.08 | derived | `game-open` | network | `static:document` |  | `game-open.network.ac2d179136` |
| 57 | 47.88 | 4.79 | estimated | `pick-make` | network | `/predictions/picks/{nba_game_id}` |  | `pick-make.network.83ab13c0a8` |
| 58 | 47.69 | 4.77 | estimated | `home-user` | framework | `/feed` |  | `home-user.framework.c7c33f30a6` |
| 59 | 46.95 | 4.69 | estimated | `home-guest-mobile` | handler | `/events/games/recent` |  | `home-guest-mobile.handler.a37db6cf0a` |
| 60 | 44.79 | 44.79 | derived | `thread-open` | browser |  |  | `thread-open.browser.8df9111189` |
| 61 | 43.25 | 43.25 | estimated | `post-like` | statement | `/feed` | `fea454f35b84f483` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `post-like.statement.872032505f` |
| 62 | 42.2 | 4.22 | estimated | `pick-make` | framework | `/predictions/picks/{nba_game_id}` |  | `pick-make.framework.841008f547` |
| 63 | 40.37 | 40.37 | estimated | `api-feed-user` | statement | `/feed` | `ee92da9c0e2ae736` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `api-feed-user.statement.a323d09e26` |
| 64 | 40.24 | 8.05 | estimated | `player-ratings-open` | network | `/predictions/model` |  | `player-ratings-open.network.db706c2ec0` |
| 65 | 36.19 | 3.62 | estimated | `schedule-open` | framework | `/users/me` |  | `schedule-open.framework.48258209d1` |
| 66 | 35.96 | 7.19 | estimated | `rankings-open` | network | `/notifications` |  | `rankings-open.network.4d48a71fe6` |
| 67 | 35.73 | 3.57 | estimated | `schedule-open` | network | `/predictions/games` |  | `schedule-open.network.7bf9519d5a` |
| 68 | 35.57 | 7.11 | estimated | `player-ratings-open` | network | `/ratings/players` |  | `player-ratings-open.network.cfe7d8b749` |
| 69 | 35.11 | 11.7 | estimated | `player-open` | network | `/predictions/model` |  | `player-open.network.07f17ef0a4` |
| 70 | 35.1 | 35.1 | estimated | `api-feed-guest` | statement | `/feed` | `cef5d7711aeed9b2` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `api-feed-guest.statement.0ce5d2cbae` |
| 71 | 32.39 | 3.24 | derived | `home-guest-mobile` | network | `static:stylesheet` |  | `home-guest-mobile.network.7e161d5fcb` |
| 72 | 30.46 | 6.09 | estimated | `season-open` | network | `/events/seasons/{season}/standings` |  | `season-open.network.31acde1cc3` |
| 73 | 30.22 | 3.02 | estimated | `home-guest-cold` | handler | `/predictions/model` |  | `home-guest-cold.handler.33e1018476` |
| 74 | 29.7 | 9.9 | estimated | `game-open` | network | `/predictions/model` |  | `game-open.network.01fc0e0fcf` |
| 75 | 28.73 | 5.75 | estimated | `player-ratings-open` | network | `/users/me` |  | `player-ratings-open.network.41eb91d7b8` |
| 76 | 27.55 | 5.51 | estimated | `season-open` | network | `/events/seasons` |  | `season-open.network.40dfc68aa0` |
| 77 | 27.25 | 5.45 | estimated | `player-ratings-open` | framework | `/notifications` |  | `player-ratings-open.framework.73148b6800` |
| 78 | 27.17 | 5.43 | estimated | `rankings-open` | network | `/predictions/model` |  | `rankings-open.network.ae08ce91c0` |
| 79 | 27.09 | 9.03 | estimated | `records-top` | statement | `/events/records/holders` | `145405e417ef35f0` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.c3f333bb43` |
| 80 | 26.87 | 8.96 | estimated | `records-top` | network | `/predictions/model` |  | `records-top.network.ff9724c332` |
| 81 | 26.66 | 8.89 | estimated | `records-top` | network | `/events/records/holders` |  | `records-top.network.4217e04c8a` |
| 82 | 25.83 | 5.17 | derived | `player-ratings-open` | network | `static:other` |  | `player-ratings-open.network.251ac0d873` |
| 83 | 25.59 | 5.12 | derived | `season-open` | network | `static:other` |  | `season-open.network.c7b51d4462` |
| 84 | 24.77 | 8.26 | estimated | `records-top` | handler | `/events/records/holders` |  | `records-top.handler.b6e9f75038` |
| 85 | 24.6 | 8.2 | estimated | `records-top` | network | `/events/records` |  | `records-top.network.4b7af72a85` |
| 86 | 23.51 | 7.84 | derived | `records-top` | network | `static:other` |  | `records-top.network.9bfcd519c1` |
| 87 | 23.32 | 2.33 | estimated | `schedule-open` | handler | `/predictions/model` |  | `schedule-open.handler.4ee6ca841b` |
| 88 | 23.21 | 4.64 | estimated | `season-open` | handler | `/events/seasons/{season}/standings` |  | `season-open.handler.ccb777ca63` |
| 89 | 22.82 | 2.28 | estimated | `schedule-open` | framework | `/predictions/model` |  | `schedule-open.framework.0351499ee0` |
| 90 | 22.79 | 2.28 | estimated | `schedule-open` | framework | `/predictions/games` |  | `schedule-open.framework.d7e5534fdc` |
| 91 | 22.54 | 4.51 | estimated | `player-ratings-open` | statement | `/ratings/players` | `fb1821c7e3193280` `SELECT DISTINCT player_season_ratings.season FROM player_season_ratings` | `player-ratings-open.statement.0378e8d22a` |
| 92 | 22.44 | 7.48 | derived | `game-open` | network | `static:other` |  | `game-open.network.1c95459ae4` |
| 93 | 22.24 | 7.41 | estimated | `records-top` | statement | `/events/records/holders` | `d646d68a6970e682` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.e6683d39ac` |
| 94 | 21.64 | 7.21 | estimated | `records-top` | statement | `/events/records/holders` | `97b6e43ce9df1052` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.c04478d769` |
| 95 | 21 | 4.2 | estimated | `player-ratings-open` | handler | `/ratings/players` |  | `player-ratings-open.handler.d3cedb7034` |
| 96 | 20.92 | 2.09 | estimated | `home-guest-cold` | framework | `/predictions/model` |  | `home-guest-cold.framework.f09ae67700` |
| 97 | 20.65 | 6.88 | estimated | `game-open` | handler | `/events/games/{game_id}` |  | `game-open.handler.a090c2636a` |
| 98 | 20.44 | 20.44 | derived | `thread-open` | network | `static:document` |  | `thread-open.network.ef96813572` |
| 99 | 20.34 | 2.03 | estimated | `home-guest-cold` | statement | `/feed` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `home-guest-cold.statement.053f1fffac` |
| 100 | 19.98 | 2 | estimated | `home-user` | statement | `/feed` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `home-user.statement.ec134587b8` |
| 101 | 19.82 | 1.98 | estimated | `home-guest-mobile` | framework | `/events/games/recent` |  | `home-guest-mobile.framework.fc611c3888` |
| 102 | 18.62 | 6.21 | estimated | `feed-more` | handler | `/feed` |  | `feed-more.handler.6f7d5d0ea3` |
| 103 | 18.62 | 3.72 | estimated | `rankings-open` | framework | `/predictions/leaderboards` |  | `rankings-open.framework.60c6bac88b` |
| 104 | 18.13 | 6.04 | estimated | `records-top` | statement | `/events/records/holders` | `16857c33e95fffe1` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.348c3a43a0` |
| 105 | 17.95 | 1.79 | estimated | `home-guest-cold` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `home-guest-cold.statement.0e80418ab3` |
| 106 | 17.51 | 17.51 | derived | `search-open` | network | `static:document` |  | `search-open.network.fb27a709f5` |
| 107 | 17.28 | 3.46 | estimated | `season-open` | framework | `/events/seasons/{season}/standings` |  | `season-open.framework.83e0fc6081` |
| 108 | 16.7 | 1.67 | estimated | `schedule-open` | statement | `/notifications` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `schedule-open.statement.67ccde41d1` |
| 109 | 16.65 | 5.55 | derived | `player-open` | network | `static:other` |  | `player-open.network.c2d0342c9a` |
| 110 | 16.46 | 3.29 | estimated | `rankings-open` | statement | `/notifications` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `rankings-open.statement.11c42d4c8e` |
| 111 | 15.75 | 1.57 | estimated | `schedule-open` | connection | `/notifications` |  | `schedule-open.connection.b05110b341` |
| 112 | 14.76 | 2.95 | estimated | `rankings-open` | framework | `/users/me` |  | `rankings-open.framework.f7f3f0c20d` |
| 113 | 14.54 | 4.85 | estimated | `feed-more` | network | `/feed` |  | `feed-more.network.cacca4353a` |
| 114 | 14.51 | 2.9 | estimated | `player-ratings-open` | framework | `/ratings/players` |  | `player-ratings-open.framework.eeed0f97a0` |
| 115 | 14 | 4.67 | estimated | `player-open` | network | `/events/players/{player_id}` |  | `player-open.network.9f79b516c7` |
| 116 | 13.85 | 2.77 | estimated | `rankings-open` | statement | `/notifications` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `rankings-open.statement.987d78b2c2` |
| 117 | 13.74 | 2.75 | estimated | `player-ratings-open` | handler | `/predictions/model` |  | `player-ratings-open.handler.5072e8454c` |
| 118 | 13.71 | 2.74 | estimated | `rankings-open` | handler | `/predictions/model` |  | `rankings-open.handler.2480384e73` |
| 119 | 13.37 | 4.46 | estimated | `player-open` | handler | `/events/players/{player_id}` |  | `player-open.handler.5e92fdf626` |
| 120 | 13.09 | 1.31 | estimated | `schedule-open` | statement | `/predictions/games` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `schedule-open.statement.ac1fbc1836` |
| 121 | 12.91 | 4.3 | estimated | `feed-more` | framework | `/feed` |  | `feed-more.framework.c20bd3ea0d` |
| 122 | 12.62 | 1.26 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `a0bc57044f11f57a` `INSERT INTO picks (user_id, nba_game_id, season, game_date, picked_side, picked_team_id, model_prediction_id, model_p...` | `pick-make.statement.1dd936589c` |
| 123 | 11.71 | 3.9 | estimated | `records-top` | statement | `/events/records/holders` | `1a59846943b9f29a` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.8239678e0d` |
| 124 | 11.52 | 2.3 | estimated | `rankings-open` | network | `/predictions/leaderboards` |  | `rankings-open.network.33f8a0dba2` |
| 125 | 11.47 | 2.29 | estimated | `player-ratings-open` | statement | `/ratings/players` | `9833ce55386104a6` `SELECT player_ratings.player_id, rank() OVER (ORDER BY player_ratings.rating DESC) AS rank, count(*) OVER () AS total...` | `player-ratings-open.statement.060f494ecf` |
| 126 | 10.86 | 1.09 | estimated | `home-guest-mobile` | statement | `/events/games/recent` | `0b240a80fb773534` `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` | `home-guest-mobile.statement.3232a05661` |
| 127 | 10.72 | 1.07 | estimated | `home-user` | statement | `/feed` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `home-user.statement.d76ed356e8` |
| 128 | 10.68 | 10.68 | estimated | `search-open` | network | `/search/posts` |  | `search-open.network.7da3fa8078` |
| 129 | 10.65 | 2.13 | estimated | `rankings-open` | framework | `/notifications` |  | `rankings-open.framework.b1e8bc6114` |
| 130 | 10.49 | 2.1 | estimated | `season-open` | handler | `/predictions/model` |  | `season-open.handler.83048ed89c` |
| 131 | 10.44 | 2.09 | estimated | `player-ratings-open` | framework | `/predictions/model` |  | `player-ratings-open.framework.b98d36e457` |
| 132 | 10.25 | 2.05 | estimated | `rankings-open` | network | `/users/me` |  | `rankings-open.network.901e649939` |
| 133 | 10.17 | 2.03 | estimated | `season-open` | framework | `/predictions/model` |  | `season-open.framework.bfd6c58fd3` |
| 134 | 9.87 | 3.29 | estimated | `records-top` | statement | `/events/records/holders` | `38781b215bd0ba48` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.415e4ab0e7` |
| 135 | 9.82 | 3.27 | estimated | `records-top` | statement | `/events/records/holders` | `04d29e082a77ed2d` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.4a2555caa7` |
| 136 | 9.81 | 3.27 | estimated | `game-open` | network | `/events/games/{game_id}` |  | `game-open.network.bb13235fda` |
| 137 | 9.79 | 1.96 | derived | `rankings-open` | network | `static:other` |  | `rankings-open.network.a0552a392e` |
| 138 | 9.73 | 0.97 | estimated | `schedule-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `schedule-open.statement.ccb96f3e74` |
| 139 | 9.72 | 1.94 | estimated | `season-open` | statement | `/events/seasons` | `49ad7eb0efb69d4a` `SELECT DISTINCT games.season FROM games ORDER BY games.season DESC` | `season-open.statement.9243561c2c` |
| 140 | 9.59 | 3.2 | estimated | `records-top` | statement | `/events/records/holders` | `f08a32fc30008d61` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.b8db3d40ba` |
| 141 | 9.54 | 1.91 | estimated | `rankings-open` | framework | `/predictions/model` |  | `rankings-open.framework.6349ee01d6` |
| 142 | 9.2 | 0.92 | estimated | `home-guest-cold` | statement | `/feed` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `home-guest-cold.statement.d5b3a8c57d` |
| 143 | 8.93 | 0.89 | estimated | `schedule-open` | statement | `/users/me` | `3a4b47fec37a2fc7` `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` | `schedule-open.statement.12cdefd0be` |
| 144 | 8.8 | 1.76 | estimated | `season-open` | framework | `/events/seasons` |  | `season-open.framework.d86ea474a2` |
| 145 | 8.75 | 2.92 | estimated | `records-top` | statement | `/events/records/holders` | `bbddb12ccfc080b9` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.a66ed49f69` |
| 146 | 8.72 | 0.87 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `pick-make.statement.c9d76724d0` |
| 147 | 8.67 | 2.89 | estimated | `records-top` | statement | `/events/records/holders` | `3184bb910bb46152` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.2bb79c4122` |
| 148 | 8.62 | 2.87 | estimated | `records-top` | statement | `/events/records/holders` | `27d9853112daad0c` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.cafe972594` |
| 149 | 8.36 | 0.84 | estimated | `home-guest-mobile` | statement | `/events/games/recent` | `3891ad9204a8fc67` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `home-guest-mobile.statement.2fef11be18` |
| 150 | 8.33 | 2.78 | estimated | `records-top` | statement | `/events/records/holders` | `fa709feead1d9612` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.45c6557ead` |
| 151 | 8.24 | 2.75 | estimated | `records-top` | handler | `/predictions/model` |  | `records-top.handler.26cb1d2f4c` |
| 152 | 8.17 | 2.72 | estimated | `records-top` | framework | `/predictions/model` |  | `records-top.framework.5940ced9f3` |
| 153 | 8.14 | 2.71 | estimated | `records-top` | framework | `/events/records/holders` |  | `records-top.framework.3595ad9e77` |
| 154 | 8.12 | 2.71 | estimated | `records-top` | statement | `/events/records/holders` | `2ebcc751821c2b19` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.4625e5a2fa` |
| 155 | 8.06 | 0.81 | estimated | `home-user` | statement | `/feed` | `669ef55f2d330f96` `SELECT games.id FROM games WHERE games.home_team_id = %(home_team_id_1)s::BIGINT OR games.away_team_id = %(away_team_...` | `home-user.statement.ac9e018867` |
| 156 | 8 | 2.67 | estimated | `records-top` | framework | `/events/records` |  | `records-top.framework.47cfd8505f` |
| 157 | 7.92 | 2.64 | estimated | `game-open` | handler | `/predictions/model` |  | `game-open.handler.072ae88e28` |
| 158 | 7.84 | 2.61 | estimated | `game-open` | statement | `/events/games/{game_id}` | `6fe61af4ac54292a` `SELECT player_game_stats.id, player_game_stats.game_id, player_game_stats.player_id, player_game_stats.team_id, playe...` | `game-open.statement.0c65159cbf` |
| 159 | 7.83 | 0.78 | estimated | `home-guest-cold` | statement | `/feed` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `home-guest-cold.statement.bfd01d6910` |
| 160 | 7.76 | 2.59 | estimated | `records-top` | statement | `/events/records/holders` | `0dc1e9109d04e164` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.3bfe123857` |
| 161 | 7.58 | 0.76 | estimated | `schedule-open` | handler | `/users/me` |  | `schedule-open.handler.eb224909d0` |
| 162 | 7.58 | 2.53 | estimated | `game-open` | framework | `/events/games/{game_id}` |  | `game-open.framework.428243ee26` |
| 163 | 7.52 | 2.51 | estimated | `player-open` | statement | `/events/players/{player_id}` | `b8edb9d1b985b5f2` `SELECT games.game_type, count(*) AS games_played, count(*) FILTER (WHERE player_game_stats.starter) AS games_started,...` | `player-open.statement.484ec4504b` |
| 164 | 7.41 | 7.41 | estimated | `search-open` | handler | `/search/posts` |  | `search-open.handler.50f44944cc` |
| 165 | 7.28 | 0.73 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `pick-make.statement.2d25071461` |
| 166 | 7.13 | 2.38 | estimated | `player-open` | statement | `/events/players/{player_id}` | `eb02e358a9ea613b` `SELECT games.season, games.game_type, count(*) AS games_played, count(*) FILTER (WHERE player_game_stats.starter) AS ...` | `player-open.statement.6aa5d17f64` |
| 167 | 7.11 | 0.71 | estimated | `schedule-open` | statement | `/users/me` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `schedule-open.statement.e5ff5bf0a3` |
| 168 | 7.11 | 0.71 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `060ffb3ecbf439d6` `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` | `pick-make.statement.bb37b2d144` |
| 169 | 7.03 | 2.34 | estimated | `records-top` | statement | `/events/records/holders` | `1efa8784f23c8fa6` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.c53f2f4e48` |
| 170 | 7.02 | 0.7 | estimated | `home-user` | statement | `/feed` | `14fee08409f2402f` `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` | `home-user.statement.ef3461b493` |
| 171 | 7.01 | 2.34 | estimated | `player-open` | statement | `/events/players/{player_id}` | `6a11f450c9348ada` `SELECT games.season, games.game_type, coalesce(team_eras.abbreviation, teams.abbreviation) AS coalesce_1 FROM player_...` | `player-open.statement.0cf06e207f` |
| 172 | 6.99 | 6.99 | estimated | `post-like` | framework | `/posts/{post_id}/like` |  | `post-like.framework.942a543db5` |
| 173 | 6.92 | 1.38 | estimated | `season-open` | statement | `/events/seasons/{season}/standings` | `3891ad9204a8fc67` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `season-open.statement.cee5e6c5c6` |
| 174 | 6.91 | 1.38 | estimated | `rankings-open` | statement | `/predictions/leaderboards` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `rankings-open.statement.197f0eb79d` |
| 175 | 6.83 | 1.37 | estimated | `rankings-open` | handler | `/predictions/leaderboards` |  | `rankings-open.handler.ceb92436ea` |
| 176 | 6.73 | 6.73 | derived | `search-open` | network | `static:image` |  | `search-open.network.e5b10c3f32` |
| 177 | 6.58 | 6.58 | estimated | `post-like` | network | `/feed` |  | `post-like.network.f66b36a737` |
| 178 | 6.57 | 2.19 | estimated | `player-open` | handler | `/predictions/model` |  | `player-open.handler.1fcf686391` |
| 179 | 6.56 | 0.66 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `4804884ecd6b7bae` `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` | `pick-make.statement.8c961ea734` |
| 180 | 6.48 | 2.16 | estimated | `records-top` | statement | `/events/records/holders` | `f036a7065b650b1c` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.13a35bbb98` |
| 181 | 6.46 | 6.46 | estimated | `post-like` | network | `/posts/{post_id}/like` |  | `post-like.network.5f9e750b28` |
| 182 | 6.46 | 2.15 | estimated | `player-open` | framework | `/predictions/model` |  | `player-open.framework.c5ce0f92bb` |
| 183 | 6.38 | 0.64 | estimated | `schedule-open` | statement | `/notifications` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `schedule-open.statement.2142b942a6` |
| 184 | 6.26 | 6.26 | estimated | `search-open` | statement | `/search/posts` | `e5d53d3f1e3d0138` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `search-open.statement.358502dbd7` |
| 185 | 6.04 | 2.01 | estimated | `game-open` | network | `/predictions/games/{nba_game_id}` |  | `game-open.network.f9f71d216f` |
| 186 | 5.98 | 0.6 | estimated | `schedule-open` | connection | `/predictions/games` |  | `schedule-open.connection.6edc05fb49` |
| 187 | 5.88 | 1.18 | estimated | `player-ratings-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `player-ratings-open.statement.a3df756f86` |
| 188 | 5.68 | 0.57 | estimated | `home-user` | statement | `/feed` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `home-user.statement.2ae0768d69` |
| 189 | 5.65 | 0.56 | estimated | `home-user` | statement | `/feed` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `home-user.statement.5dded6b72d` |
| 190 | 5.62 | 5.62 | estimated | `api-feed-user` | handler | `/feed` |  | `api-feed-user.handler.48453598b6` |
| 191 | 5.41 | 1.08 | estimated | `player-ratings-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `player-ratings-open.statement.ade4dd4178` |
| 192 | 5.39 | 1.08 | estimated | `player-ratings-open` | connection | `/notifications` |  | `player-ratings-open.connection.8fc22b9be4` |
| 193 | 5.33 | 0.53 | estimated | `home-guest-cold` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `home-guest-cold.statement.247c8866b2` |
| 194 | 5.3 | 1.77 | estimated | `game-open` | framework | `/predictions/model` |  | `game-open.framework.b62db722b4` |
| 195 | 5.17 | 0.52 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `becce2e7014b7977` `SELECT count(*) FROM picks WHERE user_id = %(user_id)s AND updated_at > now() - interval ?` | `pick-make.statement.b8b275b721` |
| 196 | 5.14 | 5.14 | estimated | `post-create` | framework | `/posts` |  | `post-create.framework.1d04427808` |
| 197 | 5.13 | 1.71 | estimated | `player-open` | framework | `/events/players/{player_id}` |  | `player-open.framework.c762b0f8dc` |
| 198 | 5.09 | 0.51 | estimated | `schedule-open` | handler | `/notifications` |  | `schedule-open.handler.4daf25f76b` |
| 199 | 4.91 | 0.98 | estimated | `season-open` | handler | `/events/seasons` |  | `season-open.handler.08fd00e945` |
| 200 | 4.88 | 0.49 | estimated | `schedule-open` | statement | `/users/me` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `schedule-open.statement.73c4918043` |
| 201 | 4.86 | 0.97 | estimated | `rankings-open` | statement | `/users/me` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `rankings-open.statement.bcba32b1e7` |
| 202 | 4.82 | 4.82 | estimated | `post-like` | handler | `/posts/{post_id}/like` |  | `post-like.handler.bb32f9ab59` |
| 203 | 4.79 | 0.96 | estimated | `player-ratings-open` | statement | `/notifications` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `player-ratings-open.statement.4549049104` |
| 204 | 4.71 | 0.47 | estimated | `home-guest-cold` | statement | `/feed` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `home-guest-cold.statement.bb20a755e4` |
| 205 | 4.65 | 0.93 | estimated | `rankings-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `rankings-open.statement.0e1a52e0cf` |
| 206 | 4.65 | 4.65 | estimated | `post-create` | network | `/posts` |  | `post-create.network.a22fd3ee53` |
| 207 | 4.59 | 0.46 | estimated | `schedule-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `schedule-open.statement.2ab7c58c9c` |
| 208 | 4.58 | 4.58 | estimated | `search-open` | framework | `/search/posts` |  | `search-open.framework.6daca5d74a` |
| 209 | 4.5 | 0.45 | estimated | `schedule-open` | statement | `/notifications` | `603486c8fd217c25` `SELECT notifications.id, notifications.recipient_user_id, notifications.type, notifications.actor_user_id, notificati...` | `schedule-open.statement.4bdf895cf7` |
| 210 | 4.5 | 0.45 | estimated | `home-user` | statement | `/feed` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `home-user.statement.44387741b9` |
| 211 | 4.49 | 0.45 | estimated | `home-guest-cold` | connection | `/predictions/model` |  | `home-guest-cold.connection.665ab567a3` |
| 212 | 4.46 | 0.45 | estimated | `home-guest-mobile` | statement | `/events/games/recent` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `home-guest-mobile.statement.8740f6a4eb` |
| 213 | 4.45 | 0.45 | estimated | `home-user` | statement | `/feed` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `home-user.statement.82cad963a5` |
| 214 | 4.45 | 1.48 | estimated | `feed-more` | statement | `/feed` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `feed-more.statement.9d6564a32f` |
| 215 | 4.38 | 0.88 | estimated | `season-open` | connection | `/events/seasons/{season}/standings` |  | `season-open.connection.2b0ec6c647` |
| 216 | 4.32 | 4.32 | estimated | `thread-open` | framework | `/feed` |  | `thread-open.framework.bf0bd324a2` |
| 217 | 4.28 | 0.43 | estimated | `home-guest-mobile` | statement | `/events/games/recent` | `f410dd8a150240c1` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url ...` | `home-guest-mobile.statement.d837bedfa7` |
| 218 | 4.26 | 0.43 | estimated | `home-guest-cold` | connection | `/feed` |  | `home-guest-cold.connection.605730b51b` |
| 219 | 4.23 | 0.42 | estimated | `schedule-open` | connection | `/predictions/model` |  | `schedule-open.connection.0755e273d5` |
| 220 | 4.21 | 0.84 | estimated | `season-open` | statement | `/events/seasons/{season}/standings` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `season-open.statement.058a9fd25b` |
| 221 | 4.19 | 1.4 | derived | `player-open` | network | `/ratings/players/{player_id}` |  | `player-open.network.da843c7cc7` |
| 222 | 4.14 | 0.41 | estimated | `home-guest-cold` | statement | `/feed` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `home-guest-cold.statement.b79872e049` |
| 223 | 4.13 | 0.83 | estimated | `season-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `season-open.statement.08e3970dd9` |
| 224 | 4.02 | 1.34 | estimated | `game-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `game-open.statement.e97c5c75d5` |
| 225 | 4.02 | 0.4 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `d4a8ab549f980851` `SELECT model_predictions.id, model_predictions.home_win_prob FROM model_predictions JOIN prediction_models ON predict...` | `pick-make.statement.b2ccd0fcd3` |
| 226 | 3.97 | 0.4 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `8dbbbdbadd5eae29` `SELECT pg_advisory_xact_lock(hashtextextended(%(key)s, ?))` | `pick-make.statement.d55f989745` |
| 227 | 3.87 | 0.39 | estimated | `schedule-open` | network | `/events/seasons/{season}/schedule` |  | `schedule-open.network.a36d91e8ae` |
| 228 | 3.86 | 0.39 | estimated | `schedule-open` | statement | `/notifications` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `schedule-open.statement.482249f2ea` |
| 229 | 3.85 | 1.28 | estimated | `game-open` | framework | `/predictions/games/{nba_game_id}` |  | `game-open.framework.cdc8b51996` |
| 230 | 3.84 | 3.84 | estimated | `post-create` | handler | `/posts` |  | `post-create.handler.e2dbce8e18` |
| 231 | 3.83 | 0.38 | estimated | `home-user` | connection | `/feed` |  | `home-user.connection.7bd138f2ba` |
| 232 | 3.82 | 0.76 | estimated | `player-ratings-open` | framework | `/users/me` |  | `player-ratings-open.framework.551c2654dc` |
| 233 | 3.74 | 0.37 | estimated | `home-guest-cold` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `home-guest-cold.statement.96b1dbb4d7` |
| 234 | 3.71 | 0.37 | estimated | `schedule-open` | statement | `/users/me` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `schedule-open.statement.1c78458fcf` |
| 235 | 3.58 | 3.58 | estimated | `thread-open` | network | `/feed` |  | `thread-open.network.e4dcc77d92` |
| 236 | 3.58 | 3.58 | estimated | `api-feed-guest` | handler | `/feed` |  | `api-feed-guest.handler.7f3f9d8b25` |
| 237 | 3.57 | 3.57 | estimated | `api-search-posts` | handler | `/search/posts` |  | `api-search-posts.handler.96a5802521` |
| 238 | 3.46 | 0.35 | estimated | `home-guest-mobile` | connection | `/events/games/recent` |  | `home-guest-mobile.connection.15bf966476` |
| 239 | 3.42 | 0.68 | estimated | `player-ratings-open` | statement | `/ratings/players` | `bfd5b31f209d9c72` `SELECT players.id, players.first_name, players.last_name FROM players WHERE players.id IN (...)` | `player-ratings-open.statement.6cb7341977` |
| 240 | 3.29 | 0.33 | estimated | `home-guest-cold` | statement | `/feed` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `home-guest-cold.statement.7e69440b91` |
| 241 | 3.28 | 3.28 | estimated | `api-feed-user` | framework | `/feed` |  | `api-feed-user.framework.eb23785e00` |
| 242 | 3.27 | 0.65 | estimated | `season-open` | network | `/events/seasons/{season}/champion` |  | `season-open.network.3e06c27f9e` |
| 243 | 3.23 | 3.23 | estimated | `api-leaderboard` | handler | `/predictions/leaderboards` |  | `api-leaderboard.handler.110def1f6c` |
| 244 | 3.2 | 0.32 | estimated | `home-user` | statement | `/feed` | `fce1a5cdc0a70bb9` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `home-user.statement.8f3d30f14f` |
| 245 | 3.15 | 1.05 | estimated | `game-open` | handler | `/predictions/games/{nba_game_id}` |  | `game-open.handler.fd69847f24` |
| 246 | 3.05 | 0.31 | estimated | `schedule-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `schedule-open.statement.eca5b29f73` |
| 247 | 3.05 | 0.3 | estimated | `schedule-open` | connection | `/users/me` |  | `schedule-open.connection.1a5876ac15` |
| 248 | 3.04 | 1.01 | estimated | `player-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `player-open.statement.e0303c5d93` |
| 249 | 3.02 | 0.3 | estimated | `home-user` | statement | `/feed` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `home-user.statement.d03fccc046` |
| 250 | 3.02 | 1.01 | estimated | `records-top` | handler | `/events/records` |  | `records-top.handler.616ff27f21` |
| 251 | 2.96 | 2.96 | estimated | `post-like` | framework | `/feed` |  | `post-like.framework.f0254fa548` |
| 252 | 2.86 | 0.57 | estimated | `player-ratings-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `player-ratings-open.statement.8cbedbf4ef` |
| 253 | 2.84 | 0.95 | estimated | `game-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `game-open.statement.7458410aee` |
| 254 | 2.84 | 0.95 | estimated | `game-open` | statement | `/events/games/{game_id}` | `1fb0b2c89c24a00b` `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` | `game-open.statement.9b8ccc86a9` |
| 255 | 2.84 | 0.95 | estimated | `records-top` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `records-top.statement.ca087099b4` |
| 256 | 2.83 | 2.83 | estimated | `api-leaderboard` | framework | `/predictions/leaderboards` |  | `api-leaderboard.framework.868e15c3c9` |
| 257 | 2.77 | 0.55 | estimated | `player-ratings-open` | handler | `/notifications` |  | `player-ratings-open.handler.7875aea7f6` |
| 258 | 2.76 | 0.28 | estimated | `pick-make` | connection | `/predictions/picks/{nba_game_id}` |  | `pick-make.connection.008e3208c0` |
| 259 | 2.75 | 0.55 | estimated | `season-open` | statement | `/events/seasons/{season}/standings` | `f0bbfd47dcb03c96` `SELECT EXISTS (SELECT * FROM games WHERE games.season = %(season_1)s::VARCHAR) AS anon_1` | `season-open.statement.1aa9186cf5` |
| 260 | 2.69 | 0.27 | estimated | `home-user` | statement | `/feed` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `home-user.statement.91ea08c40c` |
| 261 | 2.66 | 2.66 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `fa02c80d4116816b` `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = %(status_1)s::VARCHAR) AS won, co...` | `api-leaderboard.statement.c5d0647bde` |
| 262 | 2.49 | 0.5 | estimated | `season-open` | connection | `/events/seasons` |  | `season-open.connection.b21d801715` |
| 263 | 2.42 | 0.24 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `pick-make.statement.2802759f99` |
| 264 | 2.42 | 0.48 | estimated | `player-ratings-open` | statement | `/ratings/players` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `player-ratings-open.statement.4a93237804` |
| 265 | 2.4 | 0.48 | estimated | `player-ratings-open` | statement | `/notifications` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `player-ratings-open.statement.f6eb3083b4` |
| 266 | 2.37 | 0.79 | estimated | `records-top` | statement | `/events/records` | `3959cad6984cba5e` `SELECT min(games.season) AS min_1, max(games.season) AS max_1 FROM games` | `records-top.statement.4be1dfb357` |
| 267 | 2.37 | 2.37 | estimated | `post-like` | statement | `/posts/{post_id}/like` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `post-like.statement.d124b975a4` |
| 268 | 2.36 | 0.79 | estimated | `feed-more` | statement | `/feed` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `feed-more.statement.294cb0199d` |
| 269 | 2.35 | 2.35 | derived | `post-like` | browser |  |  | `post-like.browser.d68b9792eb` |
| 270 | 2.33 | 0.78 | estimated | `feed-more` | statement | `/feed` | `669ef55f2d330f96` `SELECT games.id FROM games WHERE games.home_team_id = %(home_team_id_1)s::BIGINT OR games.away_team_id = %(away_team_...` | `feed-more.statement.f8a3105a24` |
| 271 | 2.3 | 0.46 | estimated | `player-ratings-open` | statement | `/notifications` | `603486c8fd217c25` `SELECT notifications.id, notifications.recipient_user_id, notifications.type, notifications.actor_user_id, notificati...` | `player-ratings-open.statement.371c601a66` |
| 272 | 2.29 | 0.46 | estimated | `season-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `season-open.statement.c0ea220afc` |
| 273 | 2.27 | 0.45 | estimated | `rankings-open` | statement | `/predictions/leaderboards` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `rankings-open.statement.a965e26f5b` |
| 274 | 2.27 | 0.23 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `pick-make.statement.10bca5c0ac` |
| 275 | 2.25 | 0.45 | estimated | `rankings-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `rankings-open.statement.3abb8ef67d` |
| 276 | 2.24 | 2.24 | estimated | `api-search-posts` | statement | `/search/posts` | `e5d53d3f1e3d0138` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `api-search-posts.statement.089c0f8151` |
| 277 | 2.23 | 0.45 | estimated | `rankings-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `rankings-open.statement.b52bed3d58` |
| 278 | 2.21 | 0.44 | estimated | `player-ratings-open` | statement | `/notifications` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `player-ratings-open.statement.a42fe1b27c` |
| 279 | 2.2 | 0.22 | estimated | `home-user` | statement | `/feed` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `home-user.statement.58eed4d411` |
| 280 | 2.17 | 0.43 | estimated | `rankings-open` | statement | `/users/me` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `rankings-open.statement.1fb7126eea` |
| 281 | 2.14 | 0.71 | estimated | `records-top` | connection | `/predictions/model` |  | `records-top.connection.620a21a670` |
| 282 | 2.14 | 2.14 | estimated | `search-open` | statement | `/search/posts` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `search-open.statement.4adb026731` |
| 283 | 2.11 | 0.21 | estimated | `home-user` | statement | `/feed` | `ef717d1053f74217` `SELECT post_likes.post_id FROM post_likes WHERE post_likes.user_id = %(user_id_1)s::BIGINT AND post_likes.post_id IN ...` | `home-user.statement.c97f0cf92a` |
| 284 | 2.11 | 0.42 | estimated | `rankings-open` | statement | `/users/me` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `rankings-open.statement.200f78b768` |
| 285 | 2.1 | 0.42 | estimated | `player-ratings-open` | connection | `/predictions/model` |  | `player-ratings-open.connection.6d4ff64b05` |
| 286 | 2.09 | 2.09 | estimated | `post-like` | statement | `/posts/{post_id}/like` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `post-like.statement.4105666255` |
| 287 | 1.99 | 1.99 | estimated | `post-create` | statement | `/posts` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `post-create.statement.b7ee79556f` |
| 288 | 1.99 | 1.99 | estimated | `post-like` | handler | `/feed` |  | `post-like.handler.ea581a041d` |
| 289 | 1.94 | 0.39 | estimated | `rankings-open` | statement | `/predictions/leaderboards` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `rankings-open.statement.59503d5aed` |
| 290 | 1.9 | 0.38 | estimated | `season-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `season-open.statement.78699788ca` |
| 291 | 1.85 | 0.37 | estimated | `rankings-open` | connection | `/notifications` |  | `rankings-open.connection.090bf54e12` |
| 292 | 1.82 | 0.61 | estimated | `feed-more` | statement | `/feed` | `14fee08409f2402f` `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` | `feed-more.statement.1962780bf2` |
| 293 | 1.71 | 1.71 | estimated | `api-feed-guest` | framework | `/feed` |  | `api-feed-guest.framework.39341ec18a` |
| 294 | 1.67 | 0.33 | estimated | `player-ratings-open` | connection | `/ratings/players` |  | `player-ratings-open.connection.8fdc8afb8c` |
| 295 | 1.65 | 0.33 | estimated | `season-open` | connection | `/predictions/model` |  | `season-open.connection.69f0f3db7a` |
| 296 | 1.65 | 0.55 | estimated | `player-open` | statement | `/events/players/{player_id}` | `78af02737dc92579` `SELECT players.id, players.nba_person_id, players.first_name, players.last_name, players.birth_date, players.height_i...` | `player-open.statement.8371d9b4e6` |
| 297 | 1.64 | 0.33 | estimated | `rankings-open` | connection | `/predictions/model` |  | `rankings-open.connection.cddaa9c966` |
| 298 | 1.63 | 0.54 | estimated | `feed-more` | statement | `/feed` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `feed-more.statement.43b86bab4e` |
| 299 | 1.62 | 0.54 | estimated | `feed-more` | statement | `/feed` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `feed-more.statement.9ec3544f1c` |
| 300 | 1.51 | 1.51 | estimated | `search-open` | statement | `/search/posts` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `search-open.statement.c3c731e9a1` |
| 301 | 1.51 | 0.3 | estimated | `rankings-open` | statement | `/predictions/leaderboards` | `4ed1f1c6e4e171aa` `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` | `rankings-open.statement.5c33a8acfb` |
| 302 | 1.47 | 1.47 | estimated | `api-feed-user` | network | `/feed` |  | `api-feed-user.network.29e75b16b2` |
| 303 | 1.45 | 1.45 | estimated | `api-feed-guest` | network | `/feed` |  | `api-feed-guest.network.42c60f7cc3` |
| 304 | 1.36 | 0.45 | estimated | `game-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `game-open.statement.05d0058638` |
| 305 | 1.34 | 0.45 | estimated | `records-top` | connection | `/events/records` |  | `records-top.connection.50452ae54d` |
| 306 | 1.32 | 1.32 | estimated | `api-feed-user` | statement | `/feed` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-feed-user.statement.fb86892734` |
| 307 | 1.32 | 0.44 | estimated | `player-open` | connection | `/predictions/model` |  | `player-open.connection.12b4bd2cdc` |
| 308 | 1.32 | 0.13 | estimated | `schedule-open` | statement | `/predictions/games` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `schedule-open.statement.d882b11880` |
| 309 | 1.29 | 0.26 | estimated | `rankings-open` | connection | `/users/me` |  | `rankings-open.connection.af3f3edfab` |
| 310 | 1.27 | 0.42 | estimated | `records-top` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `records-top.statement.5ab5351a04` |
| 311 | 1.23 | 1.23 | estimated | `api-search-posts` | network | `/search/posts` |  | `api-search-posts.network.e16ad11b31` |
| 312 | 1.2 | 1.2 | estimated | `api-feed-guest` | statement | `/feed` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-feed-guest.statement.bd512dbde0` |
| 313 | 1.19 | 1.19 | estimated | `search-open` | statement | `/search/posts` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `search-open.statement.298f334b21` |
| 314 | 1.18 | 0.39 | estimated | `game-open` | statement | `/events/games/{game_id}` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `game-open.statement.77b1504557` |
| 315 | 1.17 | 0.39 | estimated | `player-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `player-open.statement.ecbeb79727` |
| 316 | 1.13 | 0.38 | estimated | `records-top` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `records-top.statement.76b918a092` |
| 317 | 1.11 | 0.37 | estimated | `feed-more` | statement | `/feed` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `feed-more.statement.f8699d093a` |
| 318 | 1.1 | 1.1 | estimated | `api-search-posts` | framework | `/search/posts` |  | `api-search-posts.framework.b77cd74999` |
| 319 | 1.1 | 0.37 | estimated | `feed-more` | statement | `/feed` | `fce1a5cdc0a70bb9` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `feed-more.statement.778ae21ccb` |
| 320 | 1.1 | 0.37 | estimated | `game-open` | connection | `/predictions/model` |  | `game-open.connection.f03f92fca6` |
| 321 | 1.05 | 1.05 | estimated | `post-like` | statement | `/posts/{post_id}/like` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `post-like.statement.0a5488f2a9` |
| 322 | 1.04 | 0.35 | estimated | `player-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `player-open.statement.a76b71b2f9` |
| 323 | 1.04 | 1.04 | estimated | `post-like` | statement | `/posts/{post_id}/like` | `5dacbfdc4e3f164f` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `post-like.statement.a61d723ee7` |
| 324 | 1.04 | 1.04 | estimated | `search-open` | statement | `/search/posts` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `search-open.statement.2cd5a3096f` |
| 325 | 1.02 | 0.34 | estimated | `feed-more` | statement | `/feed` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `feed-more.statement.b70791e71d` |
| 326 | 1.02 | 0.34 | estimated | `feed-more` | connection | `/feed` |  | `feed-more.connection.01514507cc` |
| 327 | 1.01 | 0.2 | estimated | `rankings-open` | connection | `/predictions/leaderboards` |  | `rankings-open.connection.588b9fbef5` |
| 328 | 0.98 | 0.33 | estimated | `records-top` | connection | `/events/records/holders` |  | `records-top.connection.085992517c` |
| 329 | 0.89 | 0.3 | estimated | `feed-more` | statement | `/feed` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `feed-more.statement.2cee0d5f4e` |
| 330 | 0.88 | 0.88 | estimated | `post-create` | connection | `/posts` |  | `post-create.connection.cb74c19ed2` |
| 331 | 0.87 | 0.87 | estimated | `post-like` | statement | `/posts/{post_id}/like` | `ad9048c01e1e744f` `INSERT INTO post_likes (user_id, post_id) VALUES (%(user_id)s::BIGINT, %(post_id)s::BIGINT) RETURNING post_likes.crea...` | `post-like.statement.790386cf77` |
| 332 | 0.85 | 0.28 | estimated | `feed-more` | statement | `/feed` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `feed-more.statement.b6f7b476a5` |
| 333 | 0.78 | 0.78 | estimated | `api-leaderboard` | network | `/predictions/leaderboards` |  | `api-leaderboard.network.0b7f87ac58` |
| 334 | 0.78 | 0.78 | estimated | `post-like` | statement | `/posts/{post_id}/like` | `ab1661d0753ba43d` `SELECT post_likes.user_id, post_likes.post_id, post_likes.created_at FROM post_likes WHERE post_likes.user_id = %(use...` | `post-like.statement.eb76468eb3` |
| 335 | 0.77 | 0.77 | estimated | `post-like` | statement | `/posts/{post_id}/like` | `3b121db43112366e` `SELECT count(*) AS count_1 FROM post_likes WHERE post_likes.post_id = %(post_id_1)s::BIGINT AND (post_likes.created_a...` | `post-like.statement.9abb0d4197` |
| 336 | 0.77 | 0.77 | estimated | `post-like` | statement | `/feed` | `669ef55f2d330f96` `SELECT games.id FROM games WHERE games.home_team_id = %(home_team_id_1)s::BIGINT OR games.away_team_id = %(away_team_...` | `post-like.statement.122961dbf5` |
| 337 | 0.76 | 0.25 | estimated | `player-open` | connection | `/events/players/{player_id}` |  | `player-open.connection.7c22003a34` |
| 338 | 0.76 | 0.76 | estimated | `post-create` | statement | `/posts` | `8a76ac3d7494247c` `INSERT INTO posts (author_id, text, is_reply, parent_post_id, is_repost, original_post_id, reported, deleted_at, link...` | `post-create.statement.05fb1ce03e` |
| 339 | 0.75 | 0.75 | estimated | `post-like` | statement | `/feed` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `post-like.statement.6bd4de034d` |
| 340 | 0.7 | 0.7 | estimated | `post-create` | statement | `/posts` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `post-create.statement.7bd5eb5383` |
| 341 | 0.7 | 0.7 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-leaderboard.statement.35d28171a1` |
| 342 | 0.69 | 0.23 | estimated | `feed-more` | statement | `/feed` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `feed-more.statement.f351a64729` |
| 343 | 0.68 | 0.68 | estimated | `thread-open` | connection | `/feed` |  | `thread-open.connection.5f21c35f9d` |
| 344 | 0.68 | 0.23 | estimated | `feed-more` | statement | `/feed` | `ef717d1053f74217` `SELECT post_likes.post_id FROM post_likes WHERE post_likes.user_id = %(user_id_1)s::BIGINT AND post_likes.post_id IN ...` | `feed-more.statement.ee50ec910a` |
| 345 | 0.64 | 0.64 | estimated | `api-feed-user` | statement | `/feed` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `api-feed-user.statement.8205ce3616` |
| 346 | 0.61 | 0.2 | estimated | `game-open` | connection | `/events/games/{game_id}` |  | `game-open.connection.eb9340fa5f` |
| 347 | 0.57 | 0.57 | estimated | `post-like` | statement | `/feed` | `14fee08409f2402f` `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` | `post-like.statement.b82e6b0671` |
| 348 | 0.56 | 0.56 | estimated | `search-open` | statement | `/search/posts` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `search-open.statement.9c3c42eeec` |
| 349 | 0.56 | 0.56 | estimated | `post-like` | statement | `/posts/{post_id}/like` | `a823b1462d20a2c2` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `post-like.statement.68c7e2a78e` |
| 350 | 0.56 | 0.56 | estimated | `api-feed-user` | statement | `/feed` | `669ef55f2d330f96` `SELECT games.id FROM games WHERE games.home_team_id = %(home_team_id_1)s::BIGINT OR games.away_team_id = %(away_team_...` | `api-feed-user.statement.878457b427` |
| 351 | 0.55 | 0.55 | estimated | `api-search-posts` | statement | `/search/posts` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `api-search-posts.statement.07637b926d` |
| 352 | 0.54 | 0.54 | estimated | `api-feed-user` | statement | `/feed` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `api-feed-user.statement.9afd0ec380` |
| 353 | 0.54 | 0.54 | estimated | `post-like` | statement | `/posts/{post_id}/like` | `ec145ef4ade2e8ac` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `post-like.statement.3ae9e0e316` |
| 354 | 0.54 | 0.54 | estimated | `api-feed-guest` | statement | `/feed` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `api-feed-guest.statement.43d7650bc3` |
| 355 | 0.53 | 0.53 | estimated | `post-like` | connection | `/posts/{post_id}/like` |  | `post-like.connection.1b417e312f` |
| 356 | 0.52 | 0.52 | estimated | `api-search-posts` | statement | `/search/posts` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `api-search-posts.statement.96e71df5c9` |
| 357 | 0.52 | 0.52 | estimated | `api-search-posts` | statement | `/search/posts` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-search-posts.statement.2d7385a562` |
| 358 | 0.5 | 0.5 | estimated | `api-feed-guest` | statement | `/feed` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `api-feed-guest.statement.f4d5feaf0b` |
| 359 | 0.49 | 0.49 | estimated | `api-feed-user` | statement | `/feed` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `api-feed-user.statement.da324c8782` |
| 360 | 0.47 | 0.47 | estimated | `thread-open` | handler | `/feed` |  | `thread-open.handler.0733778582` |
| 361 | 0.47 | 0.47 | estimated | `post-create` | statement | `/posts` | `751bc5a1ecb2a49b` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `post-create.statement.d315d3256e` |
| 362 | 0.47 | 0.47 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `api-leaderboard.statement.6015e0b376` |
| 363 | 0.45 | 0.45 | estimated | `search-open` | statement | `/search/posts` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `search-open.statement.5d46cd2494` |
| 364 | 0.44 | 0.09 | derived | `season-open` | network | `static:stylesheet` |  | `season-open.network.11db90ba4a` |
| 365 | 0.43 | 0.43 | estimated | `api-feed-user` | statement | `/feed` | `14fee08409f2402f` `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` | `api-feed-user.statement.3483fdbeb6` |
| 366 | 0.42 | 0.42 | estimated | `api-feed-user` | statement | `/feed` | `fce1a5cdc0a70bb9` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `api-feed-user.statement.2046f6637f` |
| 367 | 0.42 | 0.42 | estimated | `post-like` | statement | `/feed` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `post-like.statement.eccf060a05` |
| 368 | 0.38 | 0.38 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `37539108e76eff86` `SELECT prediction_models.key, prediction_models.name, model_predictions.home_win_prob, model_predictions.home_won, co...` | `api-leaderboard.statement.23dbe61fc1` |
| 369 | 0.38 | 0.38 | estimated | `post-create` | statement | `/posts` | `8f9b12610907b079` `SELECT count(*) FILTER (WHERE created_at > now() - interval ?), count(*) FROM posts WHERE author_id = %(author_id)s A...` | `post-create.statement.f3b2dbcc00` |
| 370 | 0.37 | 0.37 | estimated | `api-feed-user` | statement | `/feed` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `api-feed-user.statement.0f59f83981` |
| 371 | 0.36 | 0.36 | estimated | `post-create` | statement | `/posts` | `5dacbfdc4e3f164f` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `post-create.statement.7bb9940216` |
| 372 | 0.35 | 0.35 | estimated | `api-feed-user` | statement | `/feed` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `api-feed-user.statement.e7b91a798d` |
| 373 | 0.35 | 0.35 | estimated | `post-create` | statement | `/posts` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `post-create.statement.aafb814483` |
| 374 | 0.35 | 0.35 | estimated | `search-open` | connection | `/search/posts` |  | `search-open.connection.b322129984` |
| 375 | 0.35 | 0.35 | estimated | `post-like` | statement | `/feed` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `post-like.statement.ca481e33dc` |
| 376 | 0.35 | 0.35 | estimated | `post-create` | statement | `/posts` | `ec145ef4ade2e8ac` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `post-create.statement.ee2d67c8f0` |
| 377 | 0.33 | 0.33 | estimated | `api-search-posts` | statement | `/search/posts` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `api-search-posts.statement.01f0cfc454` |
| 378 | 0.32 | 0.32 | estimated | `api-feed-user` | statement | `/feed` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `api-feed-user.statement.52a22213c2` |
| 379 | 0.32 | 0.32 | estimated | `api-search-posts` | statement | `/search/posts` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `api-search-posts.statement.3198f41ed4` |
| 380 | 0.31 | 0.31 | estimated | `api-feed-guest` | statement | `/feed` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `api-feed-guest.statement.281e2fe28e` |
| 381 | 0.29 | 0.29 | estimated | `api-feed-guest` | statement | `/feed` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `api-feed-guest.statement.73e90e48bb` |
| 382 | 0.29 | 0.29 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-leaderboard.statement.6762d7648e` |
| 383 | 0.29 | 0.29 | estimated | `api-feed-user` | statement | `/feed` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `api-feed-user.statement.dc567c43d0` |
| 384 | 0.28 | 0.28 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `api-leaderboard.statement.d70bfc542d` |
| 385 | 0.27 | 0.27 | estimated | `post-like` | connection | `/feed` |  | `post-like.connection.61fb7cc19d` |
| 386 | 0.26 | 0.26 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `4ed1f1c6e4e171aa` `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` | `api-leaderboard.statement.e788b9cff5` |
| 387 | 0.25 | 0.25 | estimated | `api-feed-user` | statement | `/feed` | `ef717d1053f74217` `SELECT post_likes.post_id FROM post_likes WHERE post_likes.user_id = %(user_id_1)s::BIGINT AND post_likes.post_id IN ...` | `api-feed-user.statement.2d1e05d31e` |
| 388 | 0.25 | 0.25 | estimated | `api-feed-user` | statement | `/feed` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-feed-user.statement.c557b8bd12` |
| 389 | 0.25 | 0.25 | estimated | `api-search-posts` | statement | `/search/posts` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `api-search-posts.statement.a589e71ec3` |
| 390 | 0.22 | 0.22 | estimated | `api-feed-guest` | statement | `/feed` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `api-feed-guest.statement.1a264f3e7e` |
| 391 | 0.22 | 0.22 | estimated | `search-open` | network | `/search/accounts` |  | `search-open.network.de1a1af6d0` |
| 392 | 0.19 | 0.19 | estimated | `api-feed-user` | connection | `/feed` |  | `api-feed-user.connection.e0291b7791` |
| 393 | 0.19 | 0.19 | estimated | `api-feed-guest` | connection | `/feed` |  | `api-feed-guest.connection.24a8c84c79` |
| 394 | 0.17 | 0.17 | estimated | `api-search-posts` | connection | `/search/posts` |  | `api-search-posts.connection.031e68ec9b` |
| 395 | 0.15 | 0.15 | estimated | `api-leaderboard` | connection | `/predictions/leaderboards` |  | `api-leaderboard.connection.57de0cc77e` |
| 396 | 0.03 | 0.03 | derived | `api-feed-user` | runner |  |  | `api-feed-user.runner.6b7ce36962` |
| 397 | 0.03 | 0.03 | derived | `api-feed-guest` | runner |  |  | `api-feed-guest.runner.0eb4375285` |
| 398 | 0.03 | 0.03 | derived | `api-leaderboard` | runner |  |  | `api-leaderboard.runner.c74691b557` |
| 399 | 0.02 | 0.02 | derived | `api-search-posts` | runner |  |  | `api-search-posts.runner.2094c08aa9` |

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
| `api-feed-guest` | 30 | 42.5 | 45.11 | 50.27 | 71.34 | measured | [waterfall-api-feed-guest.txt](waterfall-api-feed-guest.txt) |
| `api-feed-user` | 30 | 53.95 | 57.2 | 61.08 | 66.34 | measured | [waterfall-api-feed-user.txt](waterfall-api-feed-user.txt) |
| `api-leaderboard` | 30 | 11.49 | 12.05 | 15.93 | 16.4 | measured | [waterfall-api-leaderboard.txt](waterfall-api-leaderboard.txt) |
| `api-search-posts` | 30 | 10.35 | 10.82 | 12.16 | 14.07 | measured | [waterfall-api-search-posts.txt](waterfall-api-search-posts.txt) |
| `feed-more` | 5 | 107.59 | 117.12 | none (5 samples; p95 needs at least 20) | 125.54 | measured | [waterfall-feed-more.txt](waterfall-feed-more.txt) |
| `game-open` | 5 | 155.93 | 177.58 | none (5 samples; p95 needs at least 20) | 192.13 | measured | [waterfall-game-open.txt](waterfall-game-open.txt) |
| `home-guest-cold` | 5 | 199.77 | 223.84 | none (5 samples; p95 needs at least 20) | 230.1 | measured | [waterfall-home-guest-cold.txt](waterfall-home-guest-cold.txt) |
| `home-guest-mobile` | 3 | 1697.3 | 1703.29 | none (3 samples; p95 needs at least 20) | 1708.07 | measured | [waterfall-home-guest-mobile.txt](waterfall-home-guest-mobile.txt) |
| `home-user` | 5 | 213.6 | 217.67 | none (5 samples; p95 needs at least 20) | 251.66 | measured | [waterfall-home-user.txt](waterfall-home-user.txt) |
| `pick-make` | 3 | 55.72 | 58.15 | none (3 samples; p95 needs at least 20) | 79.13 | measured | [waterfall-pick-make.txt](waterfall-pick-make.txt) |
| `player-open` | 5 | 165.58 | 172.61 | none (5 samples; p95 needs at least 20) | 221.35 | measured | [waterfall-player-open.txt](waterfall-player-open.txt) |
| `player-ratings-open` | 5 | 247.19 | 270.78 | none (5 samples; p95 needs at least 20) | 275.32 | measured | [waterfall-player-ratings-open.txt](waterfall-player-ratings-open.txt) |
| `post-create` | 5 | 65.29 | 69.33 | none (5 samples; p95 needs at least 20) | 72.09 | measured | [waterfall-post-create.txt](waterfall-post-create.txt) |
| `post-like` | 5 | 80.25 | 89.12 | none (5 samples; p95 needs at least 20) | 89.83 | measured | [waterfall-post-like.txt](waterfall-post-like.txt) |
| `rankings-open` | 5 | 165.41 | 171.63 | none (5 samples; p95 needs at least 20) | 191.59 | measured | [waterfall-rankings-open.txt](waterfall-rankings-open.txt) |
| `records-top` | 5 | 303.32 | 316.77 | none (5 samples; p95 needs at least 20) | 431.78 | measured | [waterfall-records-top.txt](waterfall-records-top.txt) |
| `schedule-open` | 5 | 191.56 | 196.9 | none (5 samples; p95 needs at least 20) | 240.06 | measured | [waterfall-schedule-open.txt](waterfall-schedule-open.txt) |
| `search-open` | 5 | 186.88 | 194.86 | none (5 samples; p95 needs at least 20) | 238.63 | measured | [waterfall-search-open.txt](waterfall-search-open.txt) |
| `season-open` | 5 | 203.43 | 216.94 | none (5 samples; p95 needs at least 20) | 240.91 | measured | [waterfall-season-open.txt](waterfall-season-open.txt) |
| `thread-open` | 5 | 177.76 | 189.06 | none (5 samples; p95 needs at least 20) | 207.09 | measured | [waterfall-thread-open.txt](waterfall-thread-open.txt) |

## How the page loaded

Medians over the iterations, as the browser reported them. Layout shift has no unit: 0 means that nothing moved.

| Scenario | First byte ms | First content ms | Largest content ms | Layout shift | Long tasks ms | JavaScript bytes | All bytes | Kind |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `feed-more` | not reported | not reported | not reported | 0 | 0 | 0 | 3027 | measured |
| `game-open` | 4.8 | 140 | 188 | 0.0012 | 0 | 3420 | 7741 | measured |
| `home-guest-cold` | 6 | 192 | 232 | 0.0012 | 0 | 182096 | 211145 | measured |
| `home-guest-mobile` | 154.5 | 1228 | 1256 | 0.0102 | 0 | 182096 | 216640 | measured |
| `home-user` | 6.9 | 144 | 232 | 0.0015 | 0 | 3240 | 11184 | measured |
| `pick-make` | not reported | not reported | not reported | 0 | 0 | 0 | 487 | measured |
| `player-open` | 5.9 | 132 | 180 | 0.0012 | 0 | 3240 | 44505 | measured |
| `player-ratings-open` | 4.3 | 156 | 232 | 0.0015 | 0 | 193342 | 234300 | measured |
| `post-create` | not reported | not reported | not reported | 0 | 0 | 0 | 435 | measured |
| `post-like` | not reported | not reported | not reported | 0 | 0 | 0 | 6215 | measured |
| `rankings-open` | 5.5 | 132 | 164 | 0.0015 | 0 | 3420 | 17667 | measured |
| `records-top` | 6.7 | 152 | 244 | 0.0012 | 0 | 203368 | 290758 | measured |
| `schedule-open` | 4.5 | 136 | 212 | 0.0015 | 0 | 3240 | 47504 | measured |
| `search-open` | 5.7 | 128 | 168 | 0.0402 | 0 | 2520 | 17857 | measured |
| `season-open` | 6 | 132 | 196 | 0.0012 | 0 | 4140 | 22090 | measured |
| `thread-open` | 5.3 | 152 | 236 | 0.0455 | 0 | 2160 | 11303 | measured |

## Requests and their database statements

Statements and bytes are the largest seen in any single request, because a page can load different content each time.

| Scenario | Route | Requests | Statements (derived) | Response bytes (measured) | Median ms (measured) |
| --- | --- | --- | --- | --- | --- |
| `api-feed-guest` | `/feed` | 30 | 9 | 3972 | 45.09 |
| `api-feed-user` | `/feed` | 30 | 17 | 3471 | 57.17 |
| `api-leaderboard` | `/predictions/leaderboards` | 30 | 7 | 11296 | 12.03 |
| `api-search-posts` | `/search/posts` | 30 | 7 | 12680 | 10.8 |
| `feed-more` | `/feed` | 5 | 16 | 3438 | 75.33 |
| `game-open` | `/events/games/{game_id}` | 5 | 3 | 1253 | 15.44 |
| `game-open` | `/predictions/games/{nba_game_id}` | 5 | 7 | 241 | 14.98 |
| `game-open` | `/predictions/model` | 5 | 3 | 888 | 25.88 |
| `game-open` | `static:document` | 5 | not known (uninstrumented) | 2783 | 18.56 |
| `game-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 13.97 |
| `game-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 7.9 |
| `game-open` | `static:script` | 95 | not known (uninstrumented) | 427742 | 27.8 |
| `game-open` | `static:stylesheet` | 30 | not known (uninstrumented) | 36482 | 18.24 |
| `home-guest-cold` | `/events/games/recent` | 2 | 4 | 1788 | 24.29 |
| `home-guest-cold` | `/feed` | 5 | 9 | 3399 | 138.35 |
| `home-guest-cold` | `/predictions/model` | 5 | 3 | 888 | 45.16 |
| `home-guest-cold` | `static:document` | 5 | not known (uninstrumented) | 2783 | 26.45 |
| `home-guest-cold` | `static:image` | 5 | not known (uninstrumented) | 11385 | 18.61 |
| `home-guest-cold` | `static:other` | 5 | not known (uninstrumented) | 2893 | 20.79 |
| `home-guest-cold` | `static:script` | 60 | not known (uninstrumented) | 427742 | 37.02 |
| `home-guest-cold` | `static:stylesheet` | 20 | not known (uninstrumented) | 36482 | 20.09 |
| `home-guest-mobile` | `/events/games/recent` | 3 | 4 | 1788 | 167.46 |
| `home-guest-mobile` | `/feed` | 6 | 9 | 3414 | 358.46 |
| `home-guest-mobile` | `/predictions/model` | 3 | 3 | 888 | 315.59 |
| `home-guest-mobile` | `static:document` | 3 | not known (uninstrumented) | 2783 | 175.77 |
| `home-guest-mobile` | `static:image` | 3 | not known (uninstrumented) | 11385 | 406.5 |
| `home-guest-mobile` | `static:other` | 3 | not known (uninstrumented) | 2893 | 342.05 |
| `home-guest-mobile` | `static:script` | 36 | not known (uninstrumented) | 427742 | 201.14 |
| `home-guest-mobile` | `static:stylesheet` | 12 | not known (uninstrumented) | 36482 | 190.17 |
| `home-user` | `/events/games/recent` | 5 | 4 | 1788 | 22.64 |
| `home-user` | `/feed` | 5 | 14 | 2885 | 90.19 |
| `home-user` | `/notifications` | 5 | 4 | 2 | 18.54 |
| `home-user` | `/predictions/model` | 5 | 3 | 888 | 25.41 |
| `home-user` | `/users/me` | 5 | 5 | 324 | 17.92 |
| `home-user` | `static:document` | 5 | not known (uninstrumented) | 2783 | 20.36 |
| `home-user` | `static:image` | 5 | not known (uninstrumented) | 11385 | 15.58 |
| `home-user` | `static:other` | 5 | not known (uninstrumented) | 2893 | 8.34 |
| `home-user` | `static:script` | 90 | not known (uninstrumented) | 427742 | 26.47 |
| `home-user` | `static:stylesheet` | 25 | not known (uninstrumented) | 36482 | 18.23 |
| `pick-make` | `/predictions/picks/{nba_game_id}` | 3 | 10 | 276 | 20.36 |
| `player-open` | `/events/players/{player_id}` | 5 | 4 | 2395 | 18.86 |
| `player-open` | `/events/players/{player_id}/games` | 5 | 3 | 36581 | 18.6 |
| `player-open` | `/predictions/model` | 5 | 3 | 888 | 22.41 |
| `player-open` | `/ratings/players/{player_id}` | 5 | not known (uninstrumented) | 283 | 1.99 |
| `player-open` | `static:document` | 5 | not known (uninstrumented) | 2783 | 20.41 |
| `player-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 10.48 |
| `player-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 5.97 |
| `player-open` | `static:script` | 90 | not known (uninstrumented) | 427742 | 27.05 |
| `player-open` | `static:stylesheet` | 15 | not known (uninstrumented) | 36482 | 21.16 |
| `player-ratings-open` | `/notifications` | 5 | 4 | 2 | 25.52 |
| `player-ratings-open` | `/predictions/model` | 5 | 3 | 888 | 22.9 |
| `player-ratings-open` | `/ratings/players` | 5 | 4 | 8202 | 20.57 |
| `player-ratings-open` | `/users/me` | 5 | 5 | 324 | 28.18 |
| `player-ratings-open` | `static:document` | 5 | not known (uninstrumented) | 2783 | 25.47 |
| `player-ratings-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 11.32 |
| `player-ratings-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 22.29 |
| `player-ratings-open` | `static:script` | 110 | not known (uninstrumented) | 427742 | 35.39 |
| `player-ratings-open` | `static:stylesheet` | 40 | not known (uninstrumented) | 36482 | 27.59 |
| `post-create` | `/feed` | 1 | 16 | 3436 | 88.17 |
| `post-create` | `/posts` | 5 | 11 | 218 | 26.37 |
| `post-like` | `/feed` | 8 | 16 | 3430 | 80.11 |
| `post-like` | `/posts/{post_id}/like` | 5 | 12 | 0 | 30.64 |
| `rankings-open` | `/notifications` | 5 | 4 | 2 | 18.61 |
| `rankings-open` | `/predictions/leaderboards` | 5 | 7 | 11296 | 25.85 |
| `rankings-open` | `/predictions/model` | 5 | 3 | 888 | 14.92 |
| `rankings-open` | `/users/me` | 5 | 5 | 324 | 19.41 |
| `rankings-open` | `static:document` | 5 | not known (uninstrumented) | 2783 | 23.42 |
| `rankings-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 8.14 |
| `rankings-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 10.08 |
| `rankings-open` | `static:script` | 95 | not known (uninstrumented) | 427742 | 22 |
| `rankings-open` | `static:stylesheet` | 20 | not known (uninstrumented) | 36482 | 19.32 |
| `records-top` | `/events/records` | 5 | 1 | 39239 | 13.8 |
| `records-top` | `/events/records/holders` | 5 | 16 | 16808 | 84.81 |
| `records-top` | `/predictions/model` | 5 | 3 | 888 | 20.26 |
| `records-top` | `static:document` | 5 | not known (uninstrumented) | 2783 | 25.24 |
| `records-top` | `static:image` | 5 | not known (uninstrumented) | 11385 | 13.34 |
| `records-top` | `static:other` | 5 | not known (uninstrumented) | 2893 | 7.84 |
| `records-top` | `static:script` | 120 | not known (uninstrumented) | 427742 | 27.6 |
| `records-top` | `static:stylesheet` | 35 | not known (uninstrumented) | 36482 | 21.04 |
| `schedule-open` | `/events/seasons/{season}/schedule` | 5 | 5 | 37187 | 21.32 |
| `schedule-open` | `/notifications` | 5 | 4 | 2 | 19.85 |
| `schedule-open` | `/predictions/games` | 5 | 13 | 3786 | 31.53 |
| `schedule-open` | `/predictions/model` | 5 | 3 | 888 | 24.85 |
| `schedule-open` | `/users/me` | 5 | 5 | 324 | 16.75 |
| `schedule-open` | `static:document` | 5 | not known (uninstrumented) | 2783 | 21.83 |
| `schedule-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 12.34 |
| `schedule-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 6.95 |
| `schedule-open` | `static:script` | 90 | not known (uninstrumented) | 427742 | 29.84 |
| `schedule-open` | `static:stylesheet` | 25 | not known (uninstrumented) | 36482 | 18.93 |
| `search-open` | `/events/players` | 5 | 1 | 2 | 16.02 |
| `search-open` | `/predictions/model` | 5 | 3 | 888 | 21.61 |
| `search-open` | `/search/accounts` | 5 | 1 | 31 | 20.06 |
| `search-open` | `/search/posts` | 5 | 7 | 12680 | 34.94 |
| `search-open` | `static:document` | 5 | not known (uninstrumented) | 2783 | 22.71 |
| `search-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 7.68 |
| `search-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 13.14 |
| `search-open` | `static:script` | 70 | not known (uninstrumented) | 427742 | 19.47 |
| `search-open` | `static:stylesheet` | 20 | not known (uninstrumented) | 36482 | 18.71 |
| `season-open` | `/events/seasons` | 5 | 1 | 81 | 10.57 |
| `season-open` | `/events/seasons/{season}/champion` | 5 | 2 | 67 | 14.04 |
| `season-open` | `/events/seasons/{season}/standings` | 5 | 3 | 5695 | 16.86 |
| `season-open` | `/events/teams` | 5 | 1 | 8579 | 9.18 |
| `season-open` | `/predictions/model` | 5 | 3 | 888 | 21.47 |
| `season-open` | `/ratings/teams` | 5 | 1 | 27 | 12.96 |
| `season-open` | `static:document` | 5 | not known (uninstrumented) | 2783 | 24.61 |
| `season-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 8.96 |
| `season-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 6.87 |
| `season-open` | `static:script` | 115 | not known (uninstrumented) | 427742 | 16.18 |
| `season-open` | `static:stylesheet` | 35 | not known (uninstrumented) | 36482 | 12.09 |
| `thread-open` | `/events/games/recent` | 5 | 4 | 1788 | 19.38 |
| `thread-open` | `/feed` | 5 | 9 | 3421 | 83.66 |
| `thread-open` | `/feed/thread/{post_id}` | 5 | 11 | 1899 | 42.24 |
| `thread-open` | `/predictions/model` | 5 | 3 | 888 | 34.31 |
| `thread-open` | `static:document` | 5 | not known (uninstrumented) | 2783 | 21.59 |
| `thread-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 21.88 |
| `thread-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 9.58 |
| `thread-open` | `static:script` | 60 | not known (uninstrumented) | 427742 | 30.28 |
| `thread-open` | `static:stylesheet` | 20 | not known (uninstrumented) | 36482 | 20.02 |

### Statements that ran more than once in one request

Often a query inside a loop, which one query for all the rows could replace.

| Scenario | Route | Times in one request (derived) | Statement |
| --- | --- | --- | --- |
| `api-feed-user` | `/feed` | 2 | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` |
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
| 969.64 | 32.32 | 30 | 120 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 2.42 | 0.08 | 30 | 8 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 1 | 0.03 | 30 | 120 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 1 | 0.03 | 30 | 128 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.99 | 0.03 | 30 | 24 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 0.83 | 0.03 | 30 | 21 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.17 | 0.01 | 23 | 0 | measured | `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` |
| 0.13 | 0.03 | 5 | 5 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 0.12 | 0.06 | 2 | 4 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 0.06 | 0.01 | 5 | 0 | measured | `SELECT posts.id FROM posts WHERE posts.id IN ($1::BIGINT) AND posts.deleted_at IS NOT NULL` |

### `api-feed-user`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 1113.57 | 37.12 | 30 | 240 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 8.55 | 0.29 | 30 | 1290 | measured | `SELECT games.id FROM games WHERE games.home_team_id = $1::BIGINT OR games.away_team_id = $2::BIGINT` |
| 2.26 | 0.08 | 30 | 15 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 1.7 | 0.06 | 30 | 600 | measured | `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` |
| 1.12 | 0.04 | 30 | 32 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 1.06 | 0.04 | 30 | 127 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.92 | 0.03 | 30 | 21 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.83 | 0.03 | 30 | 120 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.74 | 0.02 | 30 | 30 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.65 | 0.02 | 30 | 30 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |

### `api-leaderboard`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 67.99 | 2.27 | 30 | 9000 | measured | `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = $1::VARCHAR) AS won, count(*) FIL...` |
| 3.36 | 0.11 | 30 | 1620 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.74 | 0.02 | 30 | 0 | measured | `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` |
| 0.63 | 0.02 | 30 | 30 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.6 | 0.02 | 30 | 30 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.46 | 0.02 | 30 | 30 | measured | `SELECT prediction_models.key, prediction_models.name, model_predictions.home_win_prob, model_predictions.home_won, co...` |
| 0.06 | 0 | 30 | 0 | measured | `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` |

### `api-search-posts`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 49.14 | 1.64 | 30 | 600 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 2.42 | 0.08 | 30 | 120 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 1.98 | 0.07 | 30 | 90 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 1.48 | 0.05 | 30 | 600 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 1.23 | 0.04 | 30 | 600 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.9 | 0.03 | 30 | 30 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.21 | 0.01 | 30 | 0 | measured | `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` |

### `feed-more`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 390.78 | 43.42 | 9 | 72 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 364.3 | 72.86 | 5 | 40 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 19.18 | 3.84 | 5 | 1500 | measured | `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = $1::VARCHAR) AS won, count(*) FIL...` |
| 5.53 | 0.39 | 14 | 602 | measured | `SELECT games.id FROM games WHERE games.home_team_id = $1::BIGINT OR games.away_team_id = $2::BIGINT` |
| 1.65 | 0.33 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.39 | 0.1 | 14 | 280 | measured | `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` |
| 1.38 | 0.28 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 1.37 | 0.07 | 19 | 330 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 1.33 | 0.09 | 14 | 7 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 1.3 | 0.04 | 34 | 34 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |

### `game-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 1.31 | 0.26 | 5 | 0 | measured | `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` |
| 0.53 | 0.05 | 10 | 600 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.34 | 0.07 | 5 | 5 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |
| 0.32 | 0.06 | 5 | 5 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |
| 0.28 | 0.06 | 5 | 5 | measured | `SELECT picks.nba_game_id, count(*) FILTER (WHERE picks.picked_side = $1::VARCHAR) AS anon_1, count(*) AS count_1 FROM...` |
| 0.25 | 0.05 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.18 | 0.04 | 5 | 0 | measured | `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` |
| 0.13 | 0.03 | 5 | 0 | measured | `SELECT player_game_stats.id, player_game_stats.game_id, player_game_stats.player_id, player_game_stats.team_id, playe...` |
| 0.02 | 0 | 5 | 5 | measured | `SELECT now()` |
| 0.02 | 0 | 5 | 0 | measured | `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` |

### `home-guest-cold`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 260.07 | 52.01 | 5 | 20 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 239.27 | 47.85 | 5 | 20 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 0.99 | 0.1 | 10 | 3 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 0.93 | 0.23 | 4 | 120 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.52 | 0.05 | 10 | 12 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 0.51 | 0.05 | 10 | 43 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.48 | 0.05 | 10 | 40 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.35 | 0.04 | 10 | 7 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.31 | 0.08 | 4 | 60 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |
| 0.3 | 0.08 | 4 | 240 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |

### `home-guest-mobile`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 107 | 35.67 | 3 | 12 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 105 | 35 | 3 | 12 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 0.57 | 0.19 | 3 | 90 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.51 | 0.09 | 6 | 5 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 0.23 | 0.04 | 6 | 6 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 0.22 | 0.07 | 3 | 45 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |
| 0.22 | 0.04 | 6 | 26 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.2 | 0.03 | 6 | 24 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.2 | 0.07 | 3 | 180 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.16 | 0.03 | 6 | 3 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |

### `home-user`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 309.41 | 61.88 | 5 | 40 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 199.67 | 39.93 | 5 | 40 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 3.57 | 0.36 | 10 | 430 | measured | `SELECT games.id FROM games WHERE games.home_team_id = $1::BIGINT OR games.away_team_id = $2::BIGINT` |
| 1.53 | 0.31 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.13 | 0.23 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.86 | 0.09 | 10 | 200 | measured | `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` |
| 0.85 | 0.09 | 10 | 14 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 0.76 | 0.04 | 20 | 20 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.43 | 0.04 | 10 | 10 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.41 | 0.04 | 10 | 10 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |

### `pick-make`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 1.37 | 0.46 | 3 | 3 | measured | `INSERT INTO picks (user_id, nba_game_id, season, game_date, picked_side, picked_team_id, model_prediction_id, model_p...` |
| 1.24 | 0.21 | 6 | 36 | measured | `SELECT picks.nba_game_id, count(*) FILTER (WHERE picks.picked_side = $1::VARCHAR) AS anon_1, count(*) AS count_1 FROM...` |
| 0.82 | 0.27 | 3 | 3 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 0.76 | 0.06 | 12 | 720 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.52 | 0.03 | 15 | 15 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.5 | 0.08 | 6 | 48 | measured | `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` |
| 0.45 | 0.08 | 6 | 18 | measured | `SELECT picks.id, picks.user_id, picks.nba_game_id, picks.season, picks.game_date, picks.picked_side, picks.picked_tea...` |
| 0.38 | 0.13 | 3 | 180 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |
| 0.36 | 0.04 | 9 | 9 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.36 | 0.04 | 9 | 540 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url ...` |

### `player-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 7.3 | 1.46 | 5 | 250 | measured | `SELECT player_game_stats.id, player_game_stats.game_id, player_game_stats.player_id, player_game_stats.team_id, playe...` |
| 5.74 | 1.15 | 5 | 5 | measured | `SELECT games.game_type, count(*) AS games_played, count(*) FILTER (WHERE player_game_stats.starter) AS games_started,...` |
| 5.68 | 1.14 | 5 | 5 | measured | `SELECT games.season, games.game_type, coalesce(team_eras.abbreviation, teams.abbreviation) AS coalesce_1 FROM player_...` |
| 4.93 | 0.99 | 5 | 5 | measured | `SELECT games.season, games.game_type, count(*) AS games_played, count(*) FILTER (WHERE player_game_stats.starter) AS ...` |
| 0.47 | 0.05 | 10 | 10 | measured | `SELECT players.id, players.nba_person_id, players.first_name, players.last_name, players.birth_date, players.height_i...` |
| 0.34 | 0.07 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.33 | 0.07 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.14 | 0.03 | 5 | 0 | measured | `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` |
| 0.02 | 0 | 5 | 0 | measured | `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` |

### `player-ratings-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 4.32 | 0.86 | 5 | 250 | measured | `SELECT player_ratings.player_id, rank() OVER (ORDER BY player_ratings.rating DESC) AS rank, count(*) OVER () AS total...` |
| 1.71 | 0.34 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.26 | 0.25 | 5 | 25 | measured | `SELECT DISTINCT player_season_ratings.season FROM player_season_ratings` |
| 0.56 | 0.06 | 10 | 10 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.43 | 0.09 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower_user...` |
| 0.4 | 0.04 | 10 | 10 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.4 | 0.08 | 5 | 250 | measured | `SELECT players.id, players.first_name, players.last_name FROM players WHERE players.id IN ($1 )` |
| 0.33 | 0.07 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.32 | 0.06 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.13 | 0.03 | 5 | 0 | measured | `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` |

### `post-create`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 320.08 | 64.02 | 5 | 40 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 254.76 | 50.95 | 5 | 40 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 17.74 | 3.55 | 5 | 1500 | measured | `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = $1::VARCHAR) AS won, count(*) FIL...` |
| 3.97 | 0.79 | 5 | 5 | measured | `INSERT INTO posts (author_id, text, is_reply, parent_post_id, is_repost, original_post_id, reported, deleted_at, link...` |
| 3.9 | 0.39 | 10 | 430 | measured | `SELECT games.id FROM games WHERE games.home_team_id = $1::BIGINT OR games.away_team_id = $2::BIGINT` |
| 1.59 | 0.04 | 45 | 45 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 1.45 | 0.29 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.21 | 0.08 | 15 | 310 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 1.2 | 0.24 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.95 | 0.05 | 20 | 20 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |

### `post-like`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 439.97 | 44 | 10 | 80 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 311.01 | 62.2 | 5 | 40 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 17.25 | 3.45 | 5 | 1500 | measured | `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = $1::VARCHAR) AS won, count(*) FIL...` |
| 5.72 | 0.38 | 15 | 645 | measured | `SELECT games.id FROM games WHERE games.home_team_id = $1::BIGINT OR games.away_team_id = $2::BIGINT` |
| 1.67 | 0.03 | 50 | 50 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 1.65 | 0.33 | 5 | 5 | measured | `INSERT INTO post_likes (user_id, post_id) VALUES ($1::BIGINT, $2::BIGINT) RETURNING post_likes.created_at` |
| 1.55 | 0.31 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.53 | 0.31 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 1.45 | 0.07 | 20 | 329 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 1.45 | 0.1 | 15 | 7 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |

### `rankings-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 20.12 | 4.02 | 5 | 1500 | measured | `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = $1::VARCHAR) AS won, count(*) FIL...` |
| 1.52 | 0.3 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 0.99 | 0.2 | 5 | 270 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.5 | 0.03 | 15 | 15 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.47 | 0.05 | 10 | 10 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.39 | 0.08 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower_user...` |
| 0.27 | 0.05 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.26 | 0.05 | 5 | 5 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.21 | 0.04 | 5 | 0 | measured | `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` |
| 0.14 | 0.03 | 5 | 0 | measured | `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` |

### `records-top`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 27.56 | 5.51 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 24.52 | 4.9 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 20.6 | 4.12 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 18.31 | 3.66 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 6.56 | 1.31 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 5.69 | 1.14 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 5.11 | 1.02 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 4.65 | 0.93 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 4.07 | 0.81 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 2.91 | 0.58 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |

### `schedule-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 1.58 | 0.32 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.28 | 0.26 | 5 | 30 | measured | `SELECT picks.nba_game_id, count(*) FILTER (WHERE picks.picked_side = $1::VARCHAR) AS anon_1, count(*) AS count_1 FROM...` |
| 0.69 | 0.14 | 5 | 200 | measured | `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` |
| 0.67 | 0.07 | 10 | 600 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.59 | 0.12 | 5 | 300 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |
| 0.51 | 0.03 | 15 | 15 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.46 | 0.09 | 5 | 40 | measured | `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` |
| 0.46 | 0.05 | 10 | 10 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.46 | 0.09 | 5 | 15 | measured | `SELECT picks.id, picks.user_id, picks.nba_game_id, picks.season, picks.game_date, picks.picked_side, picks.picked_tea...` |
| 0.45 | 0.03 | 15 | 0 | measured | `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` |

### `search-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 15.18 | 3.04 | 5 | 100 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 6.24 | 1.25 | 5 | 0 | measured | `SELECT players.id, players.nba_person_id, players.first_name, players.last_name, players.birth_date, players.height_i...` |
| 0.59 | 0.12 | 5 | 20 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 0.57 | 0.11 | 5 | 15 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 0.44 | 0.09 | 5 | 0 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.42 | 0.08 | 5 | 100 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.4 | 0.08 | 5 | 100 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.26 | 0.05 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.24 | 0.05 | 5 | 5 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.1 | 0.02 | 5 | 0 | measured | `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` |

### `season-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 2.19 | 0.44 | 5 | 40 | measured | `SELECT DISTINCT games.season FROM games ORDER BY games.season DESC` |
| 1.22 | 0.24 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.45 | 0.09 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.32 | 0.03 | 10 | 10 | measured | `SELECT EXISTS (SELECT * FROM games WHERE games.season = $1::VARCHAR) AS anon_1` |
| 0.3 | 0.06 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.23 | 0.05 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url ...` |
| 0.22 | 0.04 | 5 | 25 | measured | `SELECT DISTINCT team_season_ratings.season FROM team_season_ratings` |
| 0.16 | 0.03 | 5 | 0 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.15 | 0.03 | 5 | 0 | measured | `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` |
| 0.02 | 0 | 5 | 0 | measured | `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` |

### `thread-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 284.3 | 56.86 | 5 | 20 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 182.86 | 36.57 | 5 | 20 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 1.5 | 0.1 | 15 | 2 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 1.21 | 0.24 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.68 | 0.05 | 15 | 14 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 0.64 | 0.04 | 15 | 52 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.54 | 0.04 | 15 | 44 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.5 | 0.03 | 15 | 6 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.36 | 0.07 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.36 | 0.07 | 5 | 75 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |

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
