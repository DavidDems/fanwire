# Performance report

Where the time went when the scenarios below ran on one computer against a local copy of the app. A scenario is a scripted visit, and each repetition of it is an iteration. The times are not those of the live site; compare them only with another run on the same computer.

## What was run

|  | Value |
| --- | --- |
| Commit | 5df3bf6574388b935c4e6c0e5b1e7fd1205cbd84 |
| Working tree | clean |
| Started | 2026-12-27T20:12:53Z |
| Operating system | Linux 7.0.0-1024-azure x64 |
| CPUs | 4 |
| Memory | 15.6 GiB |
| PostgreSQL | 18.7 |
| Backend worker processes | 2 |
| Rows in the test database | event_mentions: 1600, follows: 6000, games: 7260, picks: 10461, player_game_stats: 175609, player_ratings: 845, player_season_ratings: 2100, player_season_totals: 3219, players: 845, points_ledger: 4736, post_likes: 30000, posts: 20500, prediction_models: 1, scheduled_games: 40, team_game_totals: 14460, team_season_ratings: 150, teams: 60, users: 300 |
| Container images | backend-perf: sha256:c6dc5f7d6bdf796d1c2fe70681c2cc4b768797106aaf80b165495814245f420b, postgres-perf: sha256:8b91ad9fee480dd9c050dd82285299bd6922db2a7cf19afb00fdb936ec561ce5 |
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
| 1 | 10090.44 | 1009.04 | derived | `home-guest-mobile` | network | `static:script` |  | `home-guest-mobile.network.3f6c6fbc65` |
| 2 | 2905.98 | 290.6 | derived | `home-guest-mobile` | network | `static:image` |  | `home-guest-mobile.network.f1f5af045f` |
| 3 | 1746.74 | 174.67 | derived | `home-guest-mobile` | network | `static:document` |  | `home-guest-mobile.network.28344b719b` |
| 4 | 1523.35 | 152.33 | estimated | `home-guest-mobile` | network | `/events/games/recent` |  | `home-guest-mobile.network.5a0753e9b4` |
| 5 | 1211.88 | 121.19 | derived | `home-user` | network | `static:script` |  | `home-user.network.3f941ba8a4` |
| 6 | 977.6 | 97.76 | estimated | `home-guest-cold` | statement | `/feed` | `cef5d7711aeed9b2` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `home-guest-cold.statement.8cda9dc778` |
| 7 | 934.19 | 93.42 | estimated | `home-user` | statement | `/feed` | `ee92da9c0e2ae736` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `home-user.statement.ab61997c79` |
| 8 | 800.43 | 80.04 | derived | `schedule-open` | network | `static:script` |  | `schedule-open.network.427cc946de` |
| 9 | 728.55 | 72.85 | derived | `schedule-open` | browser |  |  | `schedule-open.browser.a9e4188e49` |
| 10 | 638.57 | 63.86 | derived | `home-guest-mobile` | browser |  |  | `home-guest-mobile.browser.418228b992` |
| 11 | 561.41 | 112.28 | derived | `player-ratings-open` | network | `static:script` |  | `player-ratings-open.network.967fc7c55d` |
| 12 | 545.53 | 109.11 | derived | `season-open` | network | `static:script` |  | `season-open.network.42a2109ff0` |
| 13 | 488.9 | 97.78 | derived | `player-ratings-open` | browser |  |  | `player-ratings-open.browser.1d7a174d24` |
| 14 | 450.25 | 150.09 | derived | `records-top` | network | `static:script` |  | `records-top.network.e0b0d24c0b` |
| 15 | 445 | 44.5 | derived | `home-user` | browser |  |  | `home-user.browser.388d41a515` |
| 16 | 420.36 | 42.04 | estimated | `home-guest-cold` | network | `/feed` |  | `home-guest-cold.network.66cc6458cd` |
| 17 | 414.08 | 82.82 | derived | `season-open` | browser |  |  | `season-open.browser.53955dd8b7` |
| 18 | 385.14 | 38.51 | derived | `pick-make` | browser |  |  | `pick-make.browser.54ae6d412d` |
| 19 | 381.98 | 76.4 | derived | `rankings-open` | network | `static:script` |  | `rankings-open.network.e42f2e47c9` |
| 20 | 332.32 | 66.46 | derived | `rankings-open` | browser |  |  | `rankings-open.browser.f5fe093070` |
| 21 | 277.69 | 27.77 | derived | `home-guest-cold` | network | `static:other` |  | `home-guest-cold.network.e87fe56370` |
| 22 | 249.64 | 83.21 | derived | `records-top` | browser |  |  | `records-top.browser.1b3b26f684` |
| 23 | 248.46 | 24.85 | derived | `home-user` | network | `static:document` |  | `home-user.network.e01f97d044` |
| 24 | 247.1 | 24.71 | estimated | `home-guest-cold` | network | `/predictions/model` |  | `home-guest-cold.network.4305e7414a` |
| 25 | 238.55 | 79.52 | derived | `player-open` | network | `static:script` |  | `player-open.network.8f30a21dc9` |
| 26 | 234.76 | 78.25 | derived | `game-open` | network | `static:script` |  | `game-open.network.73e1a817bb` |
| 27 | 225.62 | 75.21 | estimated | `feed-more` | statement | `/feed` | `fea454f35b84f483` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `feed-more.statement.dee89a6b71` |
| 28 | 225.21 | 22.52 | derived | `schedule-open` | network | `static:document` |  | `schedule-open.network.347bb0d801` |
| 29 | 219.68 | 21.97 | derived | `home-guest-cold` | network | `static:script` |  | `home-guest-cold.network.3a7690a702` |
| 30 | 218.63 | 21.86 | derived | `home-guest-cold` | network | `static:document` |  | `home-guest-cold.network.5f133e0936` |
| 31 | 216.57 | 72.19 | derived | `player-open` | browser |  |  | `player-open.browser.e2ef979760` |
| 32 | 171.7 | 57.23 | derived | `game-open` | browser |  |  | `game-open.browser.25e1059652` |
| 33 | 160.14 | 16.01 | estimated | `schedule-open` | network | `/predictions/model` |  | `schedule-open.network.7fd8090495` |
| 34 | 128.34 | 25.67 | derived | `season-open` | network | `static:document` |  | `season-open.network.6614b37696` |
| 35 | 119.81 | 39.94 | derived | `game-open` | network | `static:document` |  | `game-open.network.ac2d179136` |
| 36 | 118.99 | 39.66 | derived | `feed-more` | browser |  |  | `feed-more.browser.268ac08c6f` |
| 37 | 118.58 | 23.72 | estimated | `player-ratings-open` | network | `/notifications` |  | `player-ratings-open.network.17cd340305` |
| 38 | 108.98 | 21.8 | derived | `player-ratings-open` | network | `static:document` |  | `player-ratings-open.network.687570c005` |
| 39 | 95.69 | 19.14 | derived | `rankings-open` | network | `static:document` |  | `rankings-open.network.cb910eefa4` |
| 40 | 94.09 | 9.41 | estimated | `schedule-open` | handler | `/predictions/games` |  | `schedule-open.handler.16aaf23e03` |
| 41 | 92.55 | 92.55 | derived | `thread-open` | network | `static:script` |  | `thread-open.network.9f1106007d` |
| 42 | 92.25 | 92.25 | derived | `search-open` | network | `static:script` |  | `search-open.network.7a957d7f11` |
| 43 | 90 | 18 | estimated | `player-ratings-open` | network | `/predictions/model` |  | `player-ratings-open.network.db706c2ec0` |
| 44 | 89.14 | 8.91 | estimated | `schedule-open` | network | `/predictions/games` |  | `schedule-open.network.7bf9519d5a` |
| 45 | 86.76 | 28.92 | derived | `records-top` | network | `static:document` |  | `records-top.network.c5c8ca9db9` |
| 46 | 85.64 | 8.56 | estimated | `home-user` | handler | `/feed` |  | `home-user.handler.023fdd4047` |
| 47 | 78.9 | 7.89 | estimated | `schedule-open` | framework | `/predictions/games` |  | `schedule-open.framework.d7e5534fdc` |
| 48 | 76.38 | 76.38 | estimated | `post-like` | statement | `/feed` | `fea454f35b84f483` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `post-like.statement.872032505f` |
| 49 | 71.79 | 14.36 | estimated | `season-open` | network | `/predictions/model` |  | `season-open.network.2084183695` |
| 50 | 68.87 | 22.96 | derived | `player-open` | network | `static:document` |  | `player-open.network.97af5c2e49` |
| 51 | 62.64 | 62.64 | estimated | `api-feed-user` | statement | `/feed` | `ee92da9c0e2ae736` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `api-feed-user.statement.a323d09e26` |
| 52 | 61.83 | 6.18 | estimated | `home-user` | network | `/feed` |  | `home-user.network.200c0f86fe` |
| 53 | 61.39 | 6.14 | estimated | `home-guest-cold` | handler | `/feed` |  | `home-guest-cold.handler.f74fa0642c` |
| 54 | 60.51 | 60.51 | estimated | `thread-open` | statement | `/feed` | `cef5d7711aeed9b2` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `thread-open.statement.d69bc0031d` |
| 55 | 59.1 | 5.91 | estimated | `pick-make` | handler | `/predictions/picks/{nba_game_id}` |  | `pick-make.handler.73c3745312` |
| 56 | 58.08 | 58.08 | estimated | `api-feed-guest` | statement | `/feed` | `cef5d7711aeed9b2` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `api-feed-guest.statement.0ce5d2cbae` |
| 57 | 57.35 | 5.74 | estimated | `home-user` | framework | `/feed` |  | `home-user.framework.c7c33f30a6` |
| 58 | 56.62 | 5.66 | derived | `home-guest-cold` | browser |  |  | `home-guest-cold.browser.3a1ff31041` |
| 59 | 56.44 | 5.64 | estimated | `schedule-open` | framework | `/users/me` |  | `schedule-open.framework.48258209d1` |
| 60 | 55.73 | 5.57 | estimated | `schedule-open` | network | `/users/me` |  | `schedule-open.network.10a6e8597a` |
| 61 | 55.17 | 55.17 | derived | `search-open` | browser |  |  | `search-open.browser.cb731dfdd2` |
| 62 | 50.39 | 5.04 | estimated | `pick-make` | network | `/predictions/picks/{nba_game_id}` |  | `pick-make.network.83ab13c0a8` |
| 63 | 48.58 | 48.58 | derived | `thread-open` | browser |  |  | `thread-open.browser.8df9111189` |
| 64 | 46.16 | 46.16 | derived | `post-create` | browser |  |  | `post-create.browser.2f1652975a` |
| 65 | 44.86 | 14.95 | estimated | `game-open` | network | `/predictions/model` |  | `game-open.network.01fc0e0fcf` |
| 66 | 44.11 | 4.41 | estimated | `home-guest-mobile` | handler | `/events/games/recent` |  | `home-guest-mobile.handler.a37db6cf0a` |
| 67 | 43.84 | 4.38 | estimated | `pick-make` | framework | `/predictions/picks/{nba_game_id}` |  | `pick-make.framework.841008f547` |
| 68 | 43.2 | 14.4 | derived | `records-top` | network | `static:other` |  | `records-top.network.9bfcd519c1` |
| 69 | 42.65 | 4.26 | derived | `schedule-open` | network | `static:other` |  | `schedule-open.network.4250e2ddbc` |
| 70 | 41.37 | 13.79 | estimated | `feed-more` | handler | `/feed` |  | `feed-more.handler.6f7d5d0ea3` |
| 71 | 40.86 | 40.86 | estimated | `search-open` | network | `/events/players` |  | `search-open.network.62d4f9d2f0` |
| 72 | 40.54 | 13.51 | estimated | `player-open` | network | `/predictions/model` |  | `player-open.network.07f17ef0a4` |
| 73 | 38.02 | 12.67 | estimated | `records-top` | statement | `/events/records/holders` | `97b6e43ce9df1052` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.c04478d769` |
| 74 | 37.73 | 12.58 | estimated | `records-top` | statement | `/events/records/holders` | `16857c33e95fffe1` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.348c3a43a0` |
| 75 | 36.68 | 7.34 | estimated | `player-ratings-open` | network | `/users/me` |  | `player-ratings-open.network.41eb91d7b8` |
| 76 | 35.02 | 11.67 | estimated | `records-top` | statement | `/events/records/holders` | `d646d68a6970e682` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.e6683d39ac` |
| 77 | 34.89 | 3.49 | estimated | `home-guest-cold` | framework | `/predictions/model` |  | `home-guest-cold.framework.f09ae67700` |
| 78 | 34.14 | 11.38 | derived | `game-open` | network | `static:other` |  | `game-open.network.1c95459ae4` |
| 79 | 33.65 | 6.73 | estimated | `season-open` | network | `/events/seasons/{season}/standings` |  | `season-open.network.31acde1cc3` |
| 80 | 33.13 | 6.63 | estimated | `season-open` | network | `/events/seasons` |  | `season-open.network.40dfc68aa0` |
| 81 | 32.64 | 10.88 | estimated | `records-top` | handler | `/events/records/holders` |  | `records-top.handler.b6e9f75038` |
| 82 | 32.29 | 6.46 | estimated | `player-ratings-open` | framework | `/notifications` |  | `player-ratings-open.framework.73148b6800` |
| 83 | 32.28 | 10.76 | estimated | `records-top` | statement | `/events/records/holders` | `145405e417ef35f0` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.c3f333bb43` |
| 84 | 32.01 | 6.4 | estimated | `player-ratings-open` | network | `/ratings/players` |  | `player-ratings-open.network.cfe7d8b749` |
| 85 | 31.79 | 3.18 | estimated | `home-guest-cold` | statement | `/feed` | `f4c9737056eb2111` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `home-guest-cold.statement.cd0348cb09` |
| 86 | 29.54 | 5.91 | derived | `season-open` | network | `static:other` |  | `season-open.network.c7b51d4462` |
| 87 | 29.37 | 5.87 | derived | `player-ratings-open` | network | `static:other` |  | `player-ratings-open.network.251ac0d873` |
| 88 | 29.37 | 5.87 | estimated | `rankings-open` | network | `/predictions/model` |  | `rankings-open.network.ae08ce91c0` |
| 89 | 28.76 | 28.76 | derived | `thread-open` | network | `static:document` |  | `thread-open.network.ef96813572` |
| 90 | 27 | 2.7 | estimated | `schedule-open` | statement | `/predictions/games` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `schedule-open.statement.ac1fbc1836` |
| 91 | 26.79 | 5.36 | estimated | `player-ratings-open` | statement | `/ratings/players` | `9833ce55386104a6` `SELECT player_ratings.player_id, rank() OVER (ORDER BY player_ratings.rating DESC) AS rank, count(*) OVER () AS total...` | `player-ratings-open.statement.060f494ecf` |
| 92 | 26.64 | 5.33 | estimated | `rankings-open` | framework | `/notifications` |  | `rankings-open.framework.b1e8bc6114` |
| 93 | 26.58 | 5.32 | estimated | `player-ratings-open` | framework | `/users/me` |  | `player-ratings-open.framework.551c2654dc` |
| 94 | 26.18 | 8.73 | estimated | `records-top` | network | `/events/records/holders` |  | `records-top.network.4217e04c8a` |
| 95 | 26.08 | 5.22 | estimated | `player-ratings-open` | handler | `/ratings/players` |  | `player-ratings-open.handler.d3cedb7034` |
| 96 | 25.57 | 5.11 | estimated | `rankings-open` | network | `/users/me` |  | `rankings-open.network.901e649939` |
| 97 | 25.13 | 5.03 | estimated | `rankings-open` | network | `/notifications` |  | `rankings-open.network.4d48a71fe6` |
| 98 | 24.58 | 24.58 | derived | `search-open` | network | `static:document` |  | `search-open.network.fb27a709f5` |
| 99 | 24.22 | 2.42 | derived | `home-guest-mobile` | network | `static:stylesheet` |  | `home-guest-mobile.network.7e161d5fcb` |
| 100 | 23.96 | 4.79 | estimated | `rankings-open` | statement | `/predictions/leaderboards` | `23bea799fcaf1567` `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = %(status_1)s::VARCHAR) AS won, co...` | `rankings-open.statement.7e095a2724` |
| 101 | 23.88 | 7.96 | estimated | `records-top` | network | `/events/records` |  | `records-top.network.4b7af72a85` |
| 102 | 23.76 | 2.38 | estimated | `home-guest-cold` | handler | `/predictions/model` |  | `home-guest-cold.handler.33e1018476` |
| 103 | 22.9 | 7.63 | estimated | `records-top` | network | `/predictions/model` |  | `records-top.network.ff9724c332` |
| 104 | 22.89 | 4.58 | estimated | `season-open` | handler | `/events/seasons/{season}/standings` |  | `season-open.handler.ccb777ca63` |
| 105 | 22.5 | 2.25 | estimated | `home-user` | statement | `/feed` | `f4c9737056eb2111` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `home-user.statement.60e850c9e9` |
| 106 | 22.15 | 4.43 | estimated | `rankings-open` | framework | `/predictions/leaderboards` |  | `rankings-open.framework.60c6bac88b` |
| 107 | 21.64 | 7.21 | derived | `player-open` | network | `static:other` |  | `player-open.network.c2d0342c9a` |
| 108 | 21.23 | 2.12 | estimated | `schedule-open` | handler | `/predictions/model` |  | `schedule-open.handler.4ee6ca841b` |
| 109 | 21.22 | 4.24 | estimated | `player-ratings-open` | framework | `/ratings/players` |  | `player-ratings-open.framework.eeed0f97a0` |
| 110 | 19.38 | 3.88 | estimated | `season-open` | connection | `/events/seasons/{season}/standings` |  | `season-open.connection.2b0ec6c647` |
| 111 | 19.28 | 3.86 | estimated | `rankings-open` | network | `/predictions/leaderboards` |  | `rankings-open.network.33f8a0dba2` |
| 112 | 19.24 | 1.92 | estimated | `schedule-open` | framework | `/predictions/model` |  | `schedule-open.framework.0351499ee0` |
| 113 | 19.2 | 3.84 | derived | `rankings-open` | network | `static:other` |  | `rankings-open.network.a0552a392e` |
| 114 | 19.19 | 1.92 | estimated | `home-guest-cold` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `home-guest-cold.statement.0e80418ab3` |
| 115 | 18 | 1.8 | estimated | `schedule-open` | statement | `/predictions/games` | `d7bd6b6aa33102a5` `SELECT picks.nba_game_id, count(*) FILTER (WHERE picks.picked_side = %(picked_side_1)s::VARCHAR) AS anon_1, count(*) ...` | `schedule-open.statement.c9bce4af4b` |
| 116 | 17.19 | 5.73 | estimated | `player-open` | handler | `/events/players/{player_id}` |  | `player-open.handler.5e92fdf626` |
| 117 | 17.12 | 5.71 | estimated | `player-open` | network | `/events/players/{player_id}` |  | `player-open.network.9f79b516c7` |
| 118 | 16.99 | 5.66 | estimated | `feed-more` | network | `/feed` |  | `feed-more.network.cacca4353a` |
| 119 | 16.77 | 5.59 | estimated | `records-top` | statement | `/events/records/holders` | `27d9853112daad0c` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.cafe972594` |
| 120 | 16.51 | 1.65 | estimated | `schedule-open` | statement | `/predictions/games` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `schedule-open.statement.d882b11880` |
| 121 | 15.91 | 1.59 | estimated | `home-guest-cold` | framework | `/feed` |  | `home-guest-cold.framework.3c02b2dde2` |
| 122 | 15.75 | 5.25 | estimated | `player-open` | statement | `/events/players/{player_id}` | `6a11f450c9348ada` `SELECT games.season, games.game_type, coalesce(team_eras.abbreviation, teams.abbreviation) AS coalesce_1 FROM player_...` | `player-open.statement.0cf06e207f` |
| 123 | 15.18 | 1.52 | estimated | `schedule-open` | statement | `/predictions/games` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `schedule-open.statement.a0c5751e1d` |
| 124 | 15.18 | 15.18 | estimated | `search-open` | connection | `/events/players` |  | `search-open.connection.d975187d38` |
| 125 | 14.98 | 4.99 | estimated | `records-top` | framework | `/events/records` |  | `records-top.framework.47cfd8505f` |
| 126 | 14.96 | 1.5 | estimated | `schedule-open` | statement | `/predictions/games` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `schedule-open.statement.d32ee10602` |
| 127 | 14.95 | 1.5 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `a0bc57044f11f57a` `INSERT INTO picks (user_id, nba_game_id, season, game_date, picked_side, picked_team_id, model_prediction_id, model_p...` | `pick-make.statement.1dd936589c` |
| 128 | 14.44 | 1.44 | estimated | `schedule-open` | handler | `/users/me` |  | `schedule-open.handler.eb224909d0` |
| 129 | 14.24 | 1.42 | estimated | `home-guest-mobile` | framework | `/events/games/recent` |  | `home-guest-mobile.framework.fc611c3888` |
| 130 | 14.22 | 4.74 | estimated | `records-top` | statement | `/events/records/holders` | `3184bb910bb46152` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.2bb79c4122` |
| 131 | 14.13 | 2.83 | estimated | `player-ratings-open` | framework | `/predictions/model` |  | `player-ratings-open.framework.b98d36e457` |
| 132 | 14.11 | 2.82 | estimated | `season-open` | framework | `/events/seasons` |  | `season-open.framework.d86ea474a2` |
| 133 | 14.05 | 2.81 | estimated | `season-open` | framework | `/events/seasons/{season}/standings` |  | `season-open.framework.83e0fc6081` |
| 134 | 14.02 | 4.67 | estimated | `game-open` | network | `/events/games/{game_id}` |  | `game-open.network.bb13235fda` |
| 135 | 13.96 | 4.65 | estimated | `records-top` | statement | `/events/records/holders` | `fa709feead1d9612` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.45c6557ead` |
| 136 | 13.79 | 1.38 | estimated | `home-user` | statement | `/feed` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `home-user.statement.d76ed356e8` |
| 137 | 13.41 | 4.47 | estimated | `records-top` | statement | `/events/records/holders` | `38781b215bd0ba48` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.415e4ab0e7` |
| 138 | 12.82 | 4.27 | estimated | `records-top` | statement | `/events/records/holders` | `f036a7065b650b1c` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.13a35bbb98` |
| 139 | 12.66 | 4.22 | estimated | `records-top` | statement | `/events/records/holders` | `04d29e082a77ed2d` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.4a2555caa7` |
| 140 | 12.46 | 1.25 | estimated | `home-guest-cold` | statement | `/feed` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `home-guest-cold.statement.d5b3a8c57d` |
| 141 | 12.31 | 1.23 | estimated | `schedule-open` | connection | `/predictions/games` |  | `schedule-open.connection.6edc05fb49` |
| 142 | 12.29 | 2.46 | estimated | `player-ratings-open` | handler | `/predictions/model` |  | `player-ratings-open.handler.5072e8454c` |
| 143 | 12.19 | 4.06 | estimated | `records-top` | statement | `/events/records/holders` | `1a59846943b9f29a` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.8239678e0d` |
| 144 | 12.13 | 4.04 | estimated | `records-top` | statement | `/events/records/holders` | `f08a32fc30008d61` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.b8db3d40ba` |
| 145 | 11.96 | 2.39 | estimated | `rankings-open` | handler | `/predictions/leaderboards` |  | `rankings-open.handler.ceb92436ea` |
| 146 | 11.9 | 3.97 | estimated | `game-open` | handler | `/events/games/{game_id}` |  | `game-open.handler.a090c2636a` |
| 147 | 11.69 | 1.17 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `060ffb3ecbf439d6` `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` | `pick-make.statement.bb37b2d144` |
| 148 | 11.69 | 2.34 | estimated | `rankings-open` | handler | `/predictions/model` |  | `rankings-open.handler.2480384e73` |
| 149 | 11.62 | 3.87 | estimated | `player-open` | statement | `/events/players/{player_id}` | `b8edb9d1b985b5f2` `SELECT games.game_type, count(*) AS games_played, count(*) FILTER (WHERE player_game_stats.starter) AS games_started,...` | `player-open.statement.484ec4504b` |
| 150 | 11.16 | 3.72 | estimated | `feed-more` | framework | `/feed` |  | `feed-more.framework.c20bd3ea0d` |
| 151 | 10.74 | 1.07 | estimated | `home-user` | statement | `/feed` | `669ef55f2d330f96` `SELECT games.id FROM games WHERE games.home_team_id = %(home_team_id_1)s::BIGINT OR games.away_team_id = %(away_team_...` | `home-user.statement.ac9e018867` |
| 152 | 10.69 | 3.56 | estimated | `records-top` | statement | `/events/records/holders` | `0dc1e9109d04e164` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.3bfe123857` |
| 153 | 10.6 | 2.12 | estimated | `season-open` | statement | `/events/seasons/{season}/standings` | `f0bbfd47dcb03c96` `SELECT EXISTS (SELECT * FROM games WHERE games.season = %(season_1)s::VARCHAR) AS anon_1` | `season-open.statement.1aa9186cf5` |
| 154 | 10.4 | 2.08 | estimated | `rankings-open` | framework | `/users/me` |  | `rankings-open.framework.f7f3f0c20d` |
| 155 | 10.39 | 1.04 | estimated | `home-guest-mobile` | statement | `/events/games/recent` | `3891ad9204a8fc67` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `home-guest-mobile.statement.2fef11be18` |
| 156 | 10.34 | 1.03 | estimated | `schedule-open` | statement | `/predictions/games` | `fb7b7ef90560867e` `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` | `schedule-open.statement.d0bfd5d20c` |
| 157 | 10.32 | 1.03 | estimated | `schedule-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `schedule-open.statement.ccb96f3e74` |
| 158 | 10.3 | 10.3 | estimated | `post-like` | network | `/feed` |  | `post-like.network.f66b36a737` |
| 159 | 10.28 | 1.03 | estimated | `schedule-open` | statement | `/users/me` | `3a4b47fec37a2fc7` `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` | `schedule-open.statement.12cdefd0be` |
| 160 | 10.19 | 2.04 | estimated | `season-open` | framework | `/predictions/model` |  | `season-open.framework.bfd6c58fd3` |
| 161 | 10.03 | 2.01 | estimated | `player-ratings-open` | statement | `/ratings/players` | `fb1821c7e3193280` `SELECT DISTINCT player_season_ratings.season FROM player_season_ratings` | `player-ratings-open.statement.0378e8d22a` |
| 162 | 10.03 | 2.01 | estimated | `season-open` | handler | `/predictions/model` |  | `season-open.handler.83048ed89c` |
| 163 | 9.94 | 3.31 | estimated | `records-top` | statement | `/events/records/holders` | `1efa8784f23c8fa6` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.c53f2f4e48` |
| 164 | 9.57 | 9.57 | estimated | `search-open` | framework | `/search/posts` |  | `search-open.framework.6daca5d74a` |
| 165 | 9.51 | 1.9 | estimated | `rankings-open` | statement | `/notifications` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `rankings-open.statement.11c42d4c8e` |
| 166 | 9.5 | 9.5 | estimated | `search-open` | statement | `/events/players` | `094ab75777806f17` `SELECT players.id, players.nba_person_id, players.first_name, players.last_name, players.birth_date, players.height_i...` | `search-open.statement.aaf96f5092` |
| 167 | 9.37 | 3.12 | estimated | `player-open` | statement | `/events/players/{player_id}` | `eb02e358a9ea613b` `SELECT games.season, games.game_type, count(*) AS games_played, count(*) FILTER (WHERE player_game_stats.starter) AS ...` | `player-open.statement.6aa5d17f64` |
| 168 | 9.34 | 3.11 | estimated | `records-top` | statement | `/events/records/holders` | `2ebcc751821c2b19` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.4625e5a2fa` |
| 169 | 9.31 | 1.86 | estimated | `rankings-open` | framework | `/predictions/model` |  | `rankings-open.framework.6349ee01d6` |
| 170 | 9.19 | 9.19 | derived | `post-like` | browser |  |  | `post-like.browser.d68b9792eb` |
| 171 | 9.01 | 0.9 | estimated | `schedule-open` | statement | `/users/me` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `schedule-open.statement.e5ff5bf0a3` |
| 172 | 8.75 | 0.88 | estimated | `home-user` | statement | `/feed` | `14fee08409f2402f` `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` | `home-user.statement.ef3461b493` |
| 173 | 8.72 | 0.87 | estimated | `home-guest-mobile` | statement | `/events/games/recent` | `0b240a80fb773534` `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` | `home-guest-mobile.statement.3232a05661` |
| 174 | 8.65 | 2.88 | estimated | `records-top` | statement | `/events/records/holders` | `bbddb12ccfc080b9` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.a66ed49f69` |
| 175 | 8.18 | 8.18 | estimated | `post-create` | framework | `/posts` |  | `post-create.framework.1d04427808` |
| 176 | 8.12 | 1.62 | estimated | `season-open` | statement | `/events/seasons` | `49ad7eb0efb69d4a` `SELECT DISTINCT games.season FROM games ORDER BY games.season DESC` | `season-open.statement.9243561c2c` |
| 177 | 8.12 | 0.81 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `pick-make.statement.2d25071461` |
| 178 | 7.96 | 0.8 | estimated | `schedule-open` | statement | `/users/me` | `7990830da09eac0c` `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower_user...` | `schedule-open.statement.5a4fa73f51` |
| 179 | 7.76 | 0.78 | estimated | `home-user` | statement | `/feed` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `home-user.statement.5dded6b72d` |
| 180 | 7.67 | 0.77 | estimated | `home-user` | statement | `/feed` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `home-user.statement.2ae0768d69` |
| 181 | 7.64 | 0.76 | estimated | `schedule-open` | statement | `/predictions/games` | `9aae0dc9bc2a25db` `SELECT picks.id, picks.user_id, picks.nba_game_id, picks.season, picks.game_date, picks.picked_side, picks.picked_tea...` | `schedule-open.statement.f47f8f1552` |
| 182 | 7.51 | 0.75 | estimated | `home-guest-cold` | statement | `/feed` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `home-guest-cold.statement.053f1fffac` |
| 183 | 7.49 | 0.75 | estimated | `schedule-open` | statement | `/predictions/games` | `775c69aaffc6ebef` `SELECT (EXISTS (SELECT * FROM games WHERE games.season = %(season_1)s::VARCHAR)) OR (EXISTS (SELECT * FROM scheduled_...` | `schedule-open.statement.7d788822c6` |
| 184 | 7.48 | 0.75 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `4804884ecd6b7bae` `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` | `pick-make.statement.8c961ea734` |
| 185 | 7.41 | 7.41 | estimated | `post-create` | handler | `/posts` |  | `post-create.handler.e2dbce8e18` |
| 186 | 7.33 | 2.44 | estimated | `game-open` | handler | `/predictions/model` |  | `game-open.handler.072ae88e28` |
| 187 | 7.32 | 2.44 | estimated | `feed-more` | statement | `/feed` | `f4c9737056eb2111` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `feed-more.statement.ebc7a20b98` |
| 188 | 7.3 | 2.43 | estimated | `player-open` | handler | `/predictions/model` |  | `player-open.handler.1fcf686391` |
| 189 | 7.25 | 0.72 | estimated | `schedule-open` | statement | `/predictions/games` | `2685d46490744f3f` `SELECT now()` | `schedule-open.statement.aad09907cd` |
| 190 | 7.24 | 1.45 | estimated | `player-ratings-open` | statement | `/notifications` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `player-ratings-open.statement.4549049104` |
| 191 | 7.24 | 1.45 | estimated | `rankings-open` | statement | `/predictions/leaderboards` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `rankings-open.statement.197f0eb79d` |
| 192 | 7.07 | 2.36 | estimated | `game-open` | network | `/predictions/games/{nba_game_id}` |  | `game-open.network.f9f71d216f` |
| 193 | 7.06 | 2.35 | estimated | `feed-more` | statement | `/feed` | `669ef55f2d330f96` `SELECT games.id FROM games WHERE games.home_team_id = %(home_team_id_1)s::BIGINT OR games.away_team_id = %(away_team_...` | `feed-more.statement.f8a3105a24` |
| 194 | 7.06 | 7.06 | estimated | `api-feed-user` | handler | `/feed` |  | `api-feed-user.handler.48453598b6` |
| 195 | 7.02 | 7.02 | estimated | `search-open` | network | `/search/posts` |  | `search-open.network.7da3fa8078` |
| 196 | 6.97 | 0.7 | estimated | `schedule-open` | statement | `/predictions/games` | `04d04023c90f7f3e` `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` | `schedule-open.statement.08f86c566d` |
| 197 | 6.96 | 2.32 | derived | `player-open` | network | `/ratings/players/{player_id}` |  | `player-open.network.da843c7cc7` |
| 198 | 6.91 | 2.3 | estimated | `game-open` | framework | `/predictions/model` |  | `game-open.framework.b62db722b4` |
| 199 | 6.8 | 2.27 | estimated | `records-top` | framework | `/events/records/holders` |  | `records-top.framework.3595ad9e77` |
| 200 | 6.45 | 1.29 | estimated | `season-open` | statement | `/events/seasons/{season}/standings` | `3891ad9204a8fc67` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `season-open.statement.cee5e6c5c6` |
| 201 | 6.17 | 0.62 | estimated | `home-guest-cold` | statement | `/feed` | `378e51a3f03797fb` `SELECT posts.id FROM posts WHERE posts.id IN (...) AND posts.deleted_at IS NOT NULL` | `home-guest-cold.statement.70cb4e42b5` |
| 202 | 6.12 | 2.04 | estimated | `records-top` | framework | `/predictions/model` |  | `records-top.framework.5940ced9f3` |
| 203 | 6.08 | 0.61 | estimated | `home-user` | connection | `/feed` |  | `home-user.connection.7bd138f2ba` |
| 204 | 6.05 | 1.21 | estimated | `player-ratings-open` | statement | `/users/me` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `player-ratings-open.statement.6cb39769c7` |
| 205 | 6 | 2 | estimated | `player-open` | framework | `/events/players/{player_id}` |  | `player-open.framework.c762b0f8dc` |
| 206 | 5.75 | 0.57 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `pick-make.statement.c9d76724d0` |
| 207 | 5.66 | 1.89 | estimated | `player-open` | framework | `/predictions/model` |  | `player-open.framework.c5ce0f92bb` |
| 208 | 5.62 | 1.87 | estimated | `game-open` | handler | `/predictions/games/{nba_game_id}` |  | `game-open.handler.fd69847f24` |
| 209 | 5.59 | 0.56 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `becce2e7014b7977` `SELECT count(*) FROM picks WHERE user_id = %(user_id)s AND updated_at > now() - interval ?` | `pick-make.statement.b8b275b721` |
| 210 | 5.53 | 0.55 | estimated | `home-user` | statement | `/feed` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `home-user.statement.ec134587b8` |
| 211 | 5.16 | 1.03 | estimated | `player-ratings-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `player-ratings-open.statement.ade4dd4178` |
| 212 | 5.12 | 5.12 | estimated | `post-create` | network | `/posts` |  | `post-create.network.a22fd3ee53` |
| 213 | 5.08 | 1.02 | estimated | `rankings-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `rankings-open.statement.0e1a52e0cf` |
| 214 | 5.04 | 1.01 | estimated | `player-ratings-open` | statement | `/users/me` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `player-ratings-open.statement.6e790eee8a` |
| 215 | 4.86 | 0.97 | estimated | `season-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `season-open.statement.08e3970dd9` |
| 216 | 4.85 | 0.48 | estimated | `home-guest-cold` | statement | `/feed` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `home-guest-cold.statement.bb20a755e4` |
| 217 | 4.78 | 1.59 | estimated | `game-open` | framework | `/predictions/games/{nba_game_id}` |  | `game-open.framework.cdc8b51996` |
| 218 | 4.75 | 0.95 | estimated | `player-ratings-open` | statement | `/ratings/players` | `bfd5b31f209d9c72` `SELECT players.id, players.first_name, players.last_name FROM players WHERE players.id IN (...)` | `player-ratings-open.statement.6cb7341977` |
| 219 | 4.72 | 4.72 | estimated | `api-search-posts` | handler | `/search/posts` |  | `api-search-posts.handler.96a5802521` |
| 220 | 4.71 | 0.47 | estimated | `home-user` | statement | `/feed` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `home-user.statement.44387741b9` |
| 221 | 4.67 | 4.67 | estimated | `api-leaderboard` | handler | `/predictions/leaderboards` |  | `api-leaderboard.handler.110def1f6c` |
| 222 | 4.55 | 1.52 | estimated | `game-open` | framework | `/events/games/{game_id}` |  | `game-open.framework.428243ee26` |
| 223 | 4.54 | 1.51 | estimated | `records-top` | handler | `/events/records` |  | `records-top.handler.616ff27f21` |
| 224 | 4.52 | 0.45 | estimated | `schedule-open` | statement | `/predictions/games` | `e04203d04d636374` `SELECT model_predictions.nba_game_id, prediction_models.key, model_predictions.home_win_prob, model_predictions.expec...` | `schedule-open.statement.341dcea911` |
| 225 | 4.47 | 0.45 | estimated | `home-user` | statement | `/feed` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `home-user.statement.82cad963a5` |
| 226 | 4.46 | 0.45 | estimated | `home-user` | statement | `/feed` | `378e51a3f03797fb` `SELECT posts.id FROM posts WHERE posts.id IN (...) AND posts.deleted_at IS NOT NULL` | `home-user.statement.3a6ff521f6` |
| 227 | 4.44 | 0.44 | estimated | `home-user` | statement | `/feed` | `fce1a5cdc0a70bb9` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `home-user.statement.8f3d30f14f` |
| 228 | 4.38 | 0.44 | estimated | `home-guest-mobile` | statement | `/events/games/recent` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `home-guest-mobile.statement.8740f6a4eb` |
| 229 | 4.35 | 4.35 | estimated | `post-like` | framework | `/feed` |  | `post-like.framework.f0254fa548` |
| 230 | 4.33 | 4.33 | estimated | `search-open` | framework | `/events/players` |  | `search-open.framework.22e0930507` |
| 231 | 4.27 | 4.27 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `fa02c80d4116816b` `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = %(status_1)s::VARCHAR) AS won, co...` | `api-leaderboard.statement.c5d0647bde` |
| 232 | 4.21 | 0.42 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `d4a8ab549f980851` `SELECT model_predictions.id, model_predictions.home_win_prob FROM model_predictions JOIN prediction_models ON predict...` | `pick-make.statement.b2ccd0fcd3` |
| 233 | 4.16 | 1.39 | estimated | `game-open` | statement | `/events/games/{game_id}` | `1fb0b2c89c24a00b` `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` | `game-open.statement.9b8ccc86a9` |
| 234 | 4.12 | 4.12 | estimated | `thread-open` | network | `/feed` |  | `thread-open.network.e4dcc77d92` |
| 235 | 4 | 0.8 | estimated | `season-open` | statement | `/events/seasons/{season}/standings` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `season-open.statement.058a9fd25b` |
| 236 | 4 | 0.8 | estimated | `season-open` | handler | `/events/seasons` |  | `season-open.handler.08fd00e945` |
| 237 | 3.97 | 3.97 | estimated | `api-feed-guest` | handler | `/feed` |  | `api-feed-guest.handler.7f3f9d8b25` |
| 238 | 3.92 | 0.39 | estimated | `home-guest-cold` | connection | `/predictions/model` |  | `home-guest-cold.connection.665ab567a3` |
| 239 | 3.87 | 0.39 | estimated | `schedule-open` | statement | `/predictions/games` | `4ed1f1c6e4e171aa` `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` | `schedule-open.statement.6b6d337a09` |
| 240 | 3.84 | 0.38 | estimated | `schedule-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `schedule-open.statement.2ab7c58c9c` |
| 241 | 3.83 | 1.28 | estimated | `feed-more` | statement | `/feed` | `14fee08409f2402f` `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` | `feed-more.statement.1962780bf2` |
| 242 | 3.83 | 0.38 | estimated | `home-guest-cold` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `home-guest-cold.statement.96b1dbb4d7` |
| 243 | 3.7 | 0.37 | estimated | `home-guest-cold` | connection | `/feed` |  | `home-guest-cold.connection.605730b51b` |
| 244 | 3.67 | 0.37 | estimated | `schedule-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `schedule-open.statement.eca5b29f73` |
| 245 | 3.65 | 0.73 | estimated | `player-ratings-open` | statement | `/ratings/players` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `player-ratings-open.statement.4a93237804` |
| 246 | 3.56 | 0.36 | estimated | `home-guest-cold` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `home-guest-cold.statement.247c8866b2` |
| 247 | 3.56 | 0.36 | estimated | `home-user` | statement | `/feed` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `home-user.statement.91ea08c40c` |
| 248 | 3.46 | 0.35 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `8dbbbdbadd5eae29` `SELECT pg_advisory_xact_lock(hashtextextended(%(key)s, ?))` | `pick-make.statement.d55f989745` |
| 249 | 3.45 | 0.34 | estimated | `schedule-open` | statement | `/users/me` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `schedule-open.statement.73c4918043` |
| 250 | 3.42 | 0.34 | estimated | `schedule-open` | statement | `/users/me` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `schedule-open.statement.1c78458fcf` |
| 251 | 3.39 | 0.68 | estimated | `player-ratings-open` | handler | `/notifications` |  | `player-ratings-open.handler.7875aea7f6` |
| 252 | 3.38 | 3.38 | estimated | `api-leaderboard` | framework | `/predictions/leaderboards` |  | `api-leaderboard.framework.868e15c3c9` |
| 253 | 3.38 | 3.38 | estimated | `api-feed-user` | framework | `/feed` |  | `api-feed-user.framework.eb23785e00` |
| 254 | 3.38 | 0.34 | estimated | `home-user` | statement | `/feed` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `home-user.statement.d03fccc046` |
| 255 | 3.37 | 0.34 | estimated | `schedule-open` | connection | `/users/me` |  | `schedule-open.connection.1a5876ac15` |
| 256 | 3.31 | 3.31 | estimated | `api-search-posts` | statement | `/search/posts` | `e5d53d3f1e3d0138` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `api-search-posts.statement.089c0f8151` |
| 257 | 3.29 | 0.33 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `pick-make.statement.2802759f99` |
| 258 | 3.19 | 0.64 | estimated | `rankings-open` | statement | `/users/me` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `rankings-open.statement.bcba32b1e7` |
| 259 | 3.18 | 1.06 | estimated | `player-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `player-open.statement.e0303c5d93` |
| 260 | 3.12 | 0.31 | estimated | `schedule-open` | statement | `/predictions/games` | `f410dd8a150240c1` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url ...` | `schedule-open.statement.c2a51f8275` |
| 261 | 3.1 | 0.31 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `pick-make.statement.10bca5c0ac` |
| 262 | 3.1 | 0.62 | estimated | `player-ratings-open` | statement | `/notifications` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `player-ratings-open.statement.a42fe1b27c` |
| 263 | 3.06 | 1.02 | estimated | `records-top` | handler | `/predictions/model` |  | `records-top.handler.26cb1d2f4c` |
| 264 | 3.01 | 0.3 | estimated | `home-guest-mobile` | statement | `/events/games/recent` | `f410dd8a150240c1` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url ...` | `home-guest-mobile.statement.d837bedfa7` |
| 265 | 2.98 | 0.6 | estimated | `rankings-open` | handler | `/notifications` |  | `rankings-open.handler.f0fe506b9c` |
| 266 | 2.97 | 0.99 | estimated | `records-top` | statement | `/events/records` | `3959cad6984cba5e` `SELECT min(games.season) AS min_1, max(games.season) AS max_1 FROM games` | `records-top.statement.4be1dfb357` |
| 267 | 2.94 | 0.59 | estimated | `player-ratings-open` | connection | `/notifications` |  | `player-ratings-open.connection.8fc22b9be4` |
| 268 | 2.92 | 0.29 | estimated | `pick-make` | connection | `/predictions/picks/{nba_game_id}` |  | `pick-make.connection.008e3208c0` |
| 269 | 2.92 | 0.29 | estimated | `home-user` | statement | `/feed` | `ef717d1053f74217` `SELECT post_likes.post_id FROM post_likes WHERE post_likes.user_id = %(user_id_1)s::BIGINT AND post_likes.post_id IN ...` | `home-user.statement.c97f0cf92a` |
| 270 | 2.91 | 0.58 | estimated | `season-open` | network | `/events/seasons/{season}/champion` |  | `season-open.network.3e06c27f9e` |
| 271 | 2.9 | 0.29 | estimated | `home-user` | statement | `/feed` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `home-user.statement.58eed4d411` |
| 272 | 2.83 | 0.94 | estimated | `game-open` | statement | `/predictions/games/{nba_game_id}` | `060ffb3ecbf439d6` `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` | `game-open.statement.58fdf9a2e6` |
| 273 | 2.8 | 0.28 | estimated | `schedule-open` | connection | `/predictions/model` |  | `schedule-open.connection.0755e273d5` |
| 274 | 2.69 | 0.27 | estimated | `home-guest-mobile` | connection | `/events/games/recent` |  | `home-guest-mobile.connection.15bf966476` |
| 275 | 2.65 | 0.88 | estimated | `records-top` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `records-top.statement.ca087099b4` |
| 276 | 2.63 | 0.88 | estimated | `game-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `game-open.statement.7458410aee` |
| 277 | 2.55 | 0.51 | estimated | `season-open` | connection | `/events/seasons` |  | `season-open.connection.b21d801715` |
| 278 | 2.52 | 0.25 | estimated | `home-guest-cold` | statement | `/feed` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `home-guest-cold.statement.bfd01d6910` |
| 279 | 2.52 | 0.5 | estimated | `rankings-open` | connection | `/predictions/leaderboards` |  | `rankings-open.connection.588b9fbef5` |
| 280 | 2.45 | 0.82 | estimated | `feed-more` | statement | `/feed` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `feed-more.statement.294cb0199d` |
| 281 | 2.44 | 2.44 | estimated | `post-create` | statement | `/posts` | `8a76ac3d7494247c` `INSERT INTO posts (author_id, text, is_reply, parent_post_id, is_repost, original_post_id, reported, deleted_at, link...` | `post-create.statement.05fb1ce03e` |
| 282 | 2.43 | 0.81 | estimated | `feed-more` | statement | `/feed` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `feed-more.statement.43b86bab4e` |
| 283 | 2.42 | 0.81 | estimated | `game-open` | statement | `/events/games/{game_id}` | `6fe61af4ac54292a` `SELECT player_game_stats.id, player_game_stats.game_id, player_game_stats.player_id, player_game_stats.team_id, playe...` | `game-open.statement.0c65159cbf` |
| 284 | 2.4 | 0.48 | estimated | `player-ratings-open` | statement | `/notifications` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `player-ratings-open.statement.f6eb3083b4` |
| 285 | 2.37 | 0.79 | estimated | `feed-more` | statement | `/feed` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `feed-more.statement.9ec3544f1c` |
| 286 | 2.31 | 0.46 | estimated | `player-ratings-open` | statement | `/users/me` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `player-ratings-open.statement.b82326522c` |
| 287 | 2.31 | 0.77 | estimated | `game-open` | statement | `/events/games/{game_id}` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `game-open.statement.77b1504557` |
| 288 | 2.24 | 0.45 | estimated | `rankings-open` | statement | `/notifications` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `rankings-open.statement.987d78b2c2` |
| 289 | 2.2 | 2.2 | estimated | `post-create` | statement | `/posts` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `post-create.statement.b7ee79556f` |
| 290 | 2.08 | 0.42 | estimated | `rankings-open` | statement | `/notifications` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `rankings-open.statement.a7e278bd86` |
| 291 | 2.07 | 0.41 | estimated | `rankings-open` | statement | `/notifications` | `603486c8fd217c25` `SELECT notifications.id, notifications.recipient_user_id, notifications.type, notifications.actor_user_id, notificati...` | `rankings-open.statement.4efe17f6ee` |
| 292 | 2.06 | 0.41 | estimated | `player-ratings-open` | connection | `/users/me` |  | `player-ratings-open.connection.8400ef9de7` |
| 293 | 2.03 | 2.03 | estimated | `search-open` | handler | `/search/posts` |  | `search-open.handler.50f44944cc` |
| 294 | 2.01 | 0.4 | estimated | `player-ratings-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `player-ratings-open.statement.8cbedbf4ef` |
| 295 | 2 | 0.4 | estimated | `season-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `season-open.statement.c0ea220afc` |
| 296 | 1.99 | 1.99 | estimated | `thread-open` | framework | `/feed` |  | `thread-open.framework.bf0bd324a2` |
| 297 | 1.98 | 0.4 | estimated | `player-ratings-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `player-ratings-open.statement.a3df756f86` |
| 298 | 1.97 | 1.97 | estimated | `search-open` | network | `/search/accounts` |  | `search-open.network.de1a1af6d0` |
| 299 | 1.96 | 0.2 | estimated | `schedule-open` | network | `/events/seasons/{season}/schedule` |  | `schedule-open.network.a36d91e8ae` |
| 300 | 1.93 | 1.93 | estimated | `api-feed-user` | statement | `/feed` | `f4c9737056eb2111` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `api-feed-user.statement.832912791d` |
| 301 | 1.91 | 1.91 | estimated | `post-like` | handler | `/feed` |  | `post-like.handler.ea581a041d` |
| 302 | 1.87 | 0.37 | estimated | `rankings-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `rankings-open.statement.3abb8ef67d` |
| 303 | 1.85 | 0.37 | estimated | `player-ratings-open` | statement | `/notifications` | `603486c8fd217c25` `SELECT notifications.id, notifications.recipient_user_id, notifications.type, notifications.actor_user_id, notificati...` | `player-ratings-open.statement.371c601a66` |
| 304 | 1.83 | 0.37 | estimated | `rankings-open` | statement | `/predictions/leaderboards` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `rankings-open.statement.a965e26f5b` |
| 305 | 1.82 | 0.61 | estimated | `feed-more` | statement | `/feed` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `feed-more.statement.9d6564a32f` |
| 306 | 1.79 | 0.6 | estimated | `player-open` | statement | `/events/players/{player_id}` | `78af02737dc92579` `SELECT players.id, players.nba_person_id, players.first_name, players.last_name, players.birth_date, players.height_i...` | `player-open.statement.8371d9b4e6` |
| 307 | 1.79 | 0.36 | estimated | `player-ratings-open` | connection | `/ratings/players` |  | `player-ratings-open.connection.8fdc8afb8c` |
| 308 | 1.77 | 0.35 | estimated | `rankings-open` | connection | `/predictions/model` |  | `rankings-open.connection.cddaa9c966` |
| 309 | 1.76 | 0.35 | estimated | `player-ratings-open` | connection | `/predictions/model` |  | `player-ratings-open.connection.6d4ff64b05` |
| 310 | 1.69 | 0.56 | estimated | `feed-more` | statement | `/feed` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `feed-more.statement.f351a64729` |
| 311 | 1.67 | 0.56 | estimated | `records-top` | connection | `/predictions/model` |  | `records-top.connection.620a21a670` |
| 312 | 1.66 | 0.55 | estimated | `feed-more` | statement | `/feed` | `fce1a5cdc0a70bb9` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `feed-more.statement.778ae21ccb` |
| 313 | 1.65 | 0.33 | estimated | `season-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `season-open.statement.78699788ca` |
| 314 | 1.65 | 0.33 | estimated | `rankings-open` | statement | `/predictions/leaderboards` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `rankings-open.statement.59503d5aed` |
| 315 | 1.64 | 1.64 | estimated | `api-search-posts` | framework | `/search/posts` |  | `api-search-posts.framework.b77cd74999` |
| 316 | 1.63 | 1.63 | estimated | `api-feed-guest` | statement | `/feed` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-feed-guest.statement.bd512dbde0` |
| 317 | 1.59 | 1.59 | estimated | `api-feed-guest` | framework | `/feed` |  | `api-feed-guest.framework.39341ec18a` |
| 318 | 1.56 | 0.31 | estimated | `rankings-open` | statement | `/predictions/leaderboards` | `4ed1f1c6e4e171aa` `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` | `rankings-open.statement.5c33a8acfb` |
| 319 | 1.53 | 0.31 | estimated | `season-open` | connection | `/predictions/model` |  | `season-open.connection.69f0f3db7a` |
| 320 | 1.43 | 1.43 | estimated | `api-feed-guest` | network | `/feed` |  | `api-feed-guest.network.42c60f7cc3` |
| 321 | 1.4 | 0.28 | estimated | `rankings-open` | connection | `/users/me` |  | `rankings-open.connection.af3f3edfab` |
| 322 | 1.38 | 0.28 | estimated | `rankings-open` | connection | `/notifications` |  | `rankings-open.connection.090bf54e12` |
| 323 | 1.37 | 0.46 | estimated | `feed-more` | statement | `/feed` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `feed-more.statement.b6f7b476a5` |
| 324 | 1.36 | 0.45 | estimated | `feed-more` | statement | `/feed` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `feed-more.statement.2cee0d5f4e` |
| 325 | 1.36 | 1.36 | estimated | `search-open` | handler | `/events/players` |  | `search-open.handler.6aad555559` |
| 326 | 1.21 | 0.4 | estimated | `feed-more` | statement | `/feed` | `ef717d1053f74217` `SELECT post_likes.post_id FROM post_likes WHERE post_likes.user_id = %(user_id_1)s::BIGINT AND post_likes.post_id IN ...` | `feed-more.statement.ee50ec910a` |
| 327 | 1.19 | 1.19 | estimated | `api-leaderboard` | network | `/predictions/leaderboards` |  | `api-leaderboard.network.0b7f87ac58` |
| 328 | 1.18 | 1.18 | estimated | `post-create` | statement | `/posts` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `post-create.statement.7bd5eb5383` |
| 329 | 1.13 | 0.23 | estimated | `rankings-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `rankings-open.statement.b52bed3d58` |
| 330 | 1.12 | 1.12 | estimated | `api-feed-user` | network | `/feed` |  | `api-feed-user.network.29e75b16b2` |
| 331 | 1.12 | 0.37 | estimated | `feed-more` | statement | `/feed` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `feed-more.statement.b70791e71d` |
| 332 | 1.1 | 1.1 | estimated | `post-like` | statement | `/feed` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `post-like.statement.6bd4de034d` |
| 333 | 1.09 | 0.36 | estimated | `feed-more` | statement | `/feed` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `feed-more.statement.f8699d093a` |
| 334 | 1.08 | 0.36 | estimated | `player-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `player-open.statement.a76b71b2f9` |
| 335 | 1.07 | 0.36 | estimated | `game-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `game-open.statement.05d0058638` |
| 336 | 1.06 | 0.35 | estimated | `feed-more` | statement | `/feed` | `378e51a3f03797fb` `SELECT posts.id FROM posts WHERE posts.id IN (...) AND posts.deleted_at IS NOT NULL` | `feed-more.statement.b23a54b737` |
| 337 | 1.05 | 0.35 | estimated | `game-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `game-open.statement.e97c5c75d5` |
| 338 | 1.05 | 1.05 | estimated | `api-search-posts` | network | `/search/posts` |  | `api-search-posts.network.e16ad11b31` |
| 339 | 1.02 | 1.02 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-leaderboard.statement.35d28171a1` |
| 340 | 1.02 | 0.34 | estimated | `player-open` | connection | `/predictions/model` |  | `player-open.connection.12b4bd2cdc` |
| 341 | 0.98 | 0.33 | estimated | `feed-more` | connection | `/feed` |  | `feed-more.connection.01514507cc` |
| 342 | 0.92 | 0.31 | estimated | `records-top` | connection | `/events/records/holders` |  | `records-top.connection.085992517c` |
| 343 | 0.91 | 0.3 | estimated | `records-top` | connection | `/events/records` |  | `records-top.connection.50452ae54d` |
| 344 | 0.9 | 0.3 | estimated | `game-open` | connection | `/events/games/{game_id}` |  | `game-open.connection.eb9340fa5f` |
| 345 | 0.89 | 0.3 | estimated | `player-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `player-open.statement.ecbeb79727` |
| 346 | 0.88 | 0.88 | estimated | `post-like` | connection | `/feed` |  | `post-like.connection.61fb7cc19d` |
| 347 | 0.87 | 0.87 | estimated | `post-like` | statement | `/feed` | `14fee08409f2402f` `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` | `post-like.statement.b82e6b0671` |
| 348 | 0.87 | 0.29 | estimated | `game-open` | connection | `/predictions/model` |  | `game-open.connection.f03f92fca6` |
| 349 | 0.86 | 0.29 | estimated | `player-open` | connection | `/events/players/{player_id}` |  | `player-open.connection.7c22003a34` |
| 350 | 0.82 | 0.82 | estimated | `post-like` | statement | `/feed` | `669ef55f2d330f96` `SELECT games.id FROM games WHERE games.home_team_id = %(home_team_id_1)s::BIGINT OR games.away_team_id = %(away_team_...` | `post-like.statement.122961dbf5` |
| 351 | 0.82 | 0.27 | estimated | `game-open` | connection | `/predictions/games/{nba_game_id}` |  | `game-open.connection.3f79cdcb3c` |
| 352 | 0.8 | 0.16 | estimated | `player-ratings-open` | handler | `/users/me` |  | `player-ratings-open.handler.b7f766318b` |
| 353 | 0.78 | 0.78 | estimated | `api-search-posts` | statement | `/search/posts` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `api-search-posts.statement.96e71df5c9` |
| 354 | 0.77 | 0.77 | estimated | `api-search-posts` | statement | `/search/posts` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `api-search-posts.statement.07637b926d` |
| 355 | 0.76 | 0.76 | estimated | `api-feed-user` | statement | `/feed` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `api-feed-user.statement.8205ce3616` |
| 356 | 0.72 | 0.72 | estimated | `api-feed-user` | statement | `/feed` | `669ef55f2d330f96` `SELECT games.id FROM games WHERE games.home_team_id = %(home_team_id_1)s::BIGINT OR games.away_team_id = %(away_team_...` | `api-feed-user.statement.878457b427` |
| 357 | 0.72 | 0.72 | estimated | `api-feed-user` | statement | `/feed` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `api-feed-user.statement.da324c8782` |
| 358 | 0.7 | 0.7 | estimated | `api-feed-guest` | statement | `/feed` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `api-feed-guest.statement.43d7650bc3` |
| 359 | 0.68 | 0.68 | estimated | `api-feed-guest` | statement | `/feed` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `api-feed-guest.statement.f4d5feaf0b` |
| 360 | 0.67 | 0.67 | estimated | `api-search-posts` | statement | `/search/posts` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-search-posts.statement.2d7385a562` |
| 361 | 0.64 | 0.64 | estimated | `post-create` | statement | `/posts` | `8f9b12610907b079` `SELECT count(*) FILTER (WHERE created_at > now() - interval ?), count(*) FROM posts WHERE author_id = %(author_id)s A...` | `post-create.statement.f3b2dbcc00` |
| 362 | 0.6 | 0.6 | estimated | `api-feed-user` | statement | `/feed` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `api-feed-user.statement.9afd0ec380` |
| 363 | 0.57 | 0.57 | estimated | `api-feed-user` | statement | `/feed` | `14fee08409f2402f` `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` | `api-feed-user.statement.3483fdbeb6` |
| 364 | 0.57 | 0.57 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `api-leaderboard.statement.6015e0b376` |
| 365 | 0.55 | 0.55 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `37539108e76eff86` `SELECT prediction_models.key, prediction_models.name, model_predictions.home_win_prob, model_predictions.home_won, co...` | `api-leaderboard.statement.23dbe61fc1` |
| 366 | 0.53 | 0.53 | estimated | `thread-open` | handler | `/feed` |  | `thread-open.handler.0733778582` |
| 367 | 0.52 | 0.52 | estimated | `api-feed-user` | statement | `/feed` | `fce1a5cdc0a70bb9` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `api-feed-user.statement.2046f6637f` |
| 368 | 0.51 | 0.51 | estimated | `api-feed-user` | statement | `/feed` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-feed-user.statement.fb86892734` |
| 369 | 0.5 | 0.5 | estimated | `thread-open` | connection | `/feed` |  | `thread-open.connection.5f21c35f9d` |
| 370 | 0.49 | 0.49 | estimated | `post-create` | statement | `/posts` | `751bc5a1ecb2a49b` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `post-create.statement.d315d3256e` |
| 371 | 0.44 | 0.44 | estimated | `api-search-posts` | statement | `/search/posts` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `api-search-posts.statement.3198f41ed4` |
| 372 | 0.44 | 0.44 | estimated | `post-like` | statement | `/feed` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `post-like.statement.ca481e33dc` |
| 373 | 0.43 | 0.09 | derived | `season-open` | network | `static:stylesheet` |  | `season-open.network.11db90ba4a` |
| 374 | 0.43 | 0.43 | estimated | `post-like` | statement | `/feed` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `post-like.statement.eccf060a05` |
| 375 | 0.41 | 0.41 | estimated | `api-search-posts` | statement | `/search/posts` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `api-search-posts.statement.01f0cfc454` |
| 376 | 0.4 | 0.4 | estimated | `post-create` | statement | `/posts` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `post-create.statement.aafb814483` |
| 377 | 0.39 | 0.39 | estimated | `post-create` | statement | `/posts` | `5dacbfdc4e3f164f` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `post-create.statement.7bb9940216` |
| 378 | 0.38 | 0.38 | estimated | `api-feed-user` | statement | `/feed` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `api-feed-user.statement.e7b91a798d` |
| 379 | 0.38 | 0.38 | estimated | `search-open` | connection | `/search/posts` |  | `search-open.connection.b322129984` |
| 380 | 0.37 | 0.37 | estimated | `api-feed-guest` | statement | `/feed` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `api-feed-guest.statement.73e90e48bb` |
| 381 | 0.36 | 0.36 | estimated | `api-feed-user` | statement | `/feed` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-feed-user.statement.c557b8bd12` |
| 382 | 0.36 | 0.36 | estimated | `api-feed-user` | statement | `/feed` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `api-feed-user.statement.dc567c43d0` |
| 383 | 0.35 | 0.35 | estimated | `api-feed-user` | statement | `/feed` | `ef717d1053f74217` `SELECT post_likes.post_id FROM post_likes WHERE post_likes.user_id = %(user_id_1)s::BIGINT AND post_likes.post_id IN ...` | `api-feed-user.statement.2d1e05d31e` |
| 384 | 0.34 | 0.34 | estimated | `post-create` | statement | `/posts` | `ec145ef4ade2e8ac` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `post-create.statement.ee2d67c8f0` |
| 385 | 0.33 | 0.33 | estimated | `api-search-posts` | statement | `/search/posts` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `api-search-posts.statement.a589e71ec3` |
| 386 | 0.32 | 0.32 | estimated | `api-feed-guest` | statement | `/feed` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `api-feed-guest.statement.281e2fe28e` |
| 387 | 0.32 | 0.32 | estimated | `api-feed-user` | statement | `/feed` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `api-feed-user.statement.52a22213c2` |
| 388 | 0.3 | 0.3 | estimated | `api-feed-user` | statement | `/feed` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `api-feed-user.statement.0f59f83981` |
| 389 | 0.29 | 0.29 | estimated | `api-feed-user` | statement | `/feed` | `378e51a3f03797fb` `SELECT posts.id FROM posts WHERE posts.id IN (...) AND posts.deleted_at IS NOT NULL` | `api-feed-user.statement.766f24e667` |
| 390 | 0.29 | 0.29 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-leaderboard.statement.6762d7648e` |
| 391 | 0.28 | 0.28 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `api-leaderboard.statement.d70bfc542d` |
| 392 | 0.28 | 0.28 | estimated | `post-create` | connection | `/posts` |  | `post-create.connection.cb74c19ed2` |
| 393 | 0.27 | 0.27 | estimated | `api-feed-guest` | statement | `/feed` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `api-feed-guest.statement.1a264f3e7e` |
| 394 | 0.23 | 0.23 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `4ed1f1c6e4e171aa` `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` | `api-leaderboard.statement.e788b9cff5` |
| 395 | 0.18 | 0.18 | estimated | `api-feed-user` | connection | `/feed` |  | `api-feed-user.connection.e0291b7791` |
| 396 | 0.17 | 0.17 | estimated | `api-feed-guest` | connection | `/feed` |  | `api-feed-guest.connection.24a8c84c79` |
| 397 | 0.17 | 0.17 | estimated | `api-leaderboard` | connection | `/predictions/leaderboards` |  | `api-leaderboard.connection.57de0cc77e` |
| 398 | 0.16 | 0.16 | estimated | `api-search-posts` | connection | `/search/posts` |  | `api-search-posts.connection.031e68ec9b` |
| 399 | 0.05 | 0.05 | derived | `api-feed-guest` | runner |  |  | `api-feed-guest.runner.0eb4375285` |
| 400 | 0.04 | 0.04 | derived | `api-leaderboard` | runner |  |  | `api-leaderboard.runner.c74691b557` |
| 401 | 0.04 | 0.04 | derived | `api-search-posts` | runner |  |  | `api-search-posts.runner.2094c08aa9` |
| 402 | 0.03 | 0.03 | derived | `api-feed-user` | runner |  |  | `api-feed-user.runner.6b7ce36962` |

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
| `api-feed-guest` | 30 | 64.08 | 69.26 | 74.8 | 77.21 | measured | [waterfall-api-feed-guest.txt](waterfall-api-feed-guest.txt) |
| `api-feed-user` | 30 | 80 | 83.1 | 102.22 | 103.5 | measured | [waterfall-api-feed-user.txt](waterfall-api-feed-user.txt) |
| `api-leaderboard` | 30 | 15.57 | 16.67 | 18.11 | 20.38 | measured | [waterfall-api-leaderboard.txt](waterfall-api-leaderboard.txt) |
| `api-search-posts` | 30 | 13.8 | 14.32 | 16.07 | 16.63 | measured | [waterfall-api-search-posts.txt](waterfall-api-search-posts.txt) |
| `feed-more` | 5 | 126.13 | 150.98 | none (5 samples; p95 needs at least 20) | 161.41 | measured | [waterfall-feed-more.txt](waterfall-feed-more.txt) |
| `game-open` | 5 | 219.78 | 228.84 | none (5 samples; p95 needs at least 20) | 255.44 | measured | [waterfall-game-open.txt](waterfall-game-open.txt) |
| `home-guest-cold` | 5 | 254.97 | 265.31 | none (5 samples; p95 needs at least 20) | 304.72 | measured | [waterfall-home-guest-cold.txt](waterfall-home-guest-cold.txt) |
| `home-guest-mobile` | 3 | 1699.35 | 1701.68 | none (3 samples; p95 needs at least 20) | 1703.47 | measured | [waterfall-home-guest-mobile.txt](waterfall-home-guest-mobile.txt) |
| `home-user` | 5 | 301.01 | 315.8 | none (5 samples; p95 needs at least 20) | 362.64 | measured | [waterfall-home-user.txt](waterfall-home-user.txt) |
| `pick-make` | 3 | 58.84 | 60.9 | none (3 samples; p95 needs at least 20) | 64.43 | measured | [waterfall-pick-make.txt](waterfall-pick-make.txt) |
| `player-open` | 5 | 219.42 | 230.65 | none (5 samples; p95 needs at least 20) | 273.3 | measured | [waterfall-player-open.txt](waterfall-player-open.txt) |
| `player-ratings-open` | 5 | 323.23 | 338.72 | none (5 samples; p95 needs at least 20) | 351.3 | measured | [waterfall-player-ratings-open.txt](waterfall-player-ratings-open.txt) |
| `post-create` | 5 | 64.39 | 75.24 | none (5 samples; p95 needs at least 20) | 78.76 | measured | [waterfall-post-create.txt](waterfall-post-create.txt) |
| `post-like` | 5 | 98.12 | 106.67 | none (5 samples; p95 needs at least 20) | 125.13 | measured | [waterfall-post-like.txt](waterfall-post-like.txt) |
| `rankings-open` | 5 | 207.02 | 218.82 | none (5 samples; p95 needs at least 20) | 274.9 | measured | [waterfall-rankings-open.txt](waterfall-rankings-open.txt) |
| `records-top` | 5 | 397.52 | 423.31 | none (5 samples; p95 needs at least 20) | 603.15 | measured | [waterfall-records-top.txt](waterfall-records-top.txt) |
| `schedule-open` | 5 | 248.49 | 260.14 | none (5 samples; p95 needs at least 20) | 302.78 | measured | [waterfall-schedule-open.txt](waterfall-schedule-open.txt) |
| `search-open` | 5 | 248.78 | 264.2 | none (5 samples; p95 needs at least 20) | 295.01 | measured | [waterfall-search-open.txt](waterfall-search-open.txt) |
| `season-open` | 5 | 260.85 | 279.17 | none (5 samples; p95 needs at least 20) | 319.37 | measured | [waterfall-season-open.txt](waterfall-season-open.txt) |
| `thread-open` | 5 | 218.52 | 237.53 | none (5 samples; p95 needs at least 20) | 280.05 | measured | [waterfall-thread-open.txt](waterfall-thread-open.txt) |

## How the page loaded

Medians over the iterations, as the browser reported them. Layout shift has no unit: 0 means that nothing moved.

| Scenario | First byte ms | First content ms | Largest content ms | Layout shift | Long tasks ms | JavaScript bytes | All bytes | Kind |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `feed-more` | not reported | not reported | not reported | 0 | 0 | 0 | 3019 | measured |
| `game-open` | 7.1 | 184 | 236 | 0.0012 | 0 | 3420 | 7741 | measured |
| `home-guest-cold` | 5.2 | 240 | 284 | 0.0012 | 55 | 182096 | 211731 | measured |
| `home-guest-mobile` | 155.8 | 1244 | 1272 | 0.0132 | 0 | 182096 | 216636 | measured |
| `home-user` | 6.5 | 176 | 328 | 0.0015 | 0 | 3240 | 11172 | measured |
| `pick-make` | not reported | not reported | not reported | 0 | 0 | 0 | 487 | measured |
| `player-open` | 5.1 | 168 | 236 | 0.0012 | 0 | 3240 | 44505 | measured |
| `player-ratings-open` | 9.6 | 204 | 296 | 0.0015 | 0 | 193342 | 234300 | measured |
| `post-create` | not reported | not reported | not reported | 0 | 0 | 0 | 3492 | measured |
| `post-like` | not reported | not reported | not reported | 0 | 0 | 0 | 6233 | measured |
| `rankings-open` | 5.7 | 172 | 204 | 0.0015 | 0 | 3420 | 17667 | measured |
| `records-top` | 7.3 | 196 | 316 | 0.0012 | 51 | 203368 | 290758 | measured |
| `schedule-open` | 7.8 | 180 | 268 | 0.0629 | 0 | 3240 | 47504 | measured |
| `search-open` | 6.9 | 196 | 276 | 0.0419 | 0 | 2520 | 17857 | measured |
| `season-open` | 7 | 172 | 228 | 0.0012 | 0 | 4140 | 22090 | measured |
| `thread-open` | 6.5 | 212 | 292 | 0.0425 | 0 | 2160 | 11324 | measured |

## Requests and their database statements

Statements and bytes are the largest seen in any single request, because a page can load different content each time.

| Scenario | Route | Requests | Statements (derived) | Response bytes (measured) | Median ms (measured) |
| --- | --- | --- | --- | --- | --- |
| `api-feed-guest` | `/feed` | 30 | 9 | 3968 | 69.21 |
| `api-feed-user` | `/feed` | 30 | 16 | 3994 | 83.07 |
| `api-leaderboard` | `/predictions/leaderboards` | 30 | 7 | 11296 | 16.63 |
| `api-search-posts` | `/search/posts` | 30 | 7 | 12680 | 14.28 |
| `feed-more` | `/feed` | 5 | 16 | 3442 | 99.44 |
| `game-open` | `/events/games/{game_id}` | 5 | 3 | 1253 | 16.96 |
| `game-open` | `/predictions/games/{nba_game_id}` | 5 | 7 | 241 | 18.67 |
| `game-open` | `/predictions/model` | 5 | 3 | 888 | 32.5 |
| `game-open` | `static:document` | 5 | not known (uninstrumented) | 2783 | 34.23 |
| `game-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 16.92 |
| `game-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 11.38 |
| `game-open` | `static:script` | 95 | not known (uninstrumented) | 427742 | 35.45 |
| `game-open` | `static:stylesheet` | 30 | not known (uninstrumented) | 36482 | 22.96 |
| `home-guest-cold` | `/events/games/recent` | 1 | 4 | 1788 | 29.84 |
| `home-guest-cold` | `/feed` | 5 | 9 | 3981 | 201.17 |
| `home-guest-cold` | `/predictions/model` | 5 | 3 | 888 | 43.51 |
| `home-guest-cold` | `static:document` | 5 | not known (uninstrumented) | 2783 | 33.99 |
| `home-guest-cold` | `static:image` | 5 | not known (uninstrumented) | 11385 | 29.5 |
| `home-guest-cold` | `static:other` | 5 | not known (uninstrumented) | 2893 | 28.42 |
| `home-guest-cold` | `static:script` | 60 | not known (uninstrumented) | 427742 | 46.33 |
| `home-guest-cold` | `static:stylesheet` | 20 | not known (uninstrumented) | 36482 | 28.64 |
| `home-guest-mobile` | `/events/games/recent` | 3 | 4 | 1788 | 161.09 |
| `home-guest-mobile` | `/feed` | 6 | 9 | 3392 | 356.24 |
| `home-guest-mobile` | `/predictions/model` | 3 | 3 | 888 | 316.51 |
| `home-guest-mobile` | `static:document` | 3 | not known (uninstrumented) | 2783 | 175.53 |
| `home-guest-mobile` | `static:image` | 3 | not known (uninstrumented) | 11385 | 408.83 |
| `home-guest-mobile` | `static:other` | 3 | not known (uninstrumented) | 2893 | 335.96 |
| `home-guest-mobile` | `static:script` | 36 | not known (uninstrumented) | 427742 | 196.15 |
| `home-guest-mobile` | `static:stylesheet` | 12 | not known (uninstrumented) | 36482 | 191.41 |
| `home-user` | `/events/games/recent` | 5 | 4 | 1788 | 37.48 |
| `home-user` | `/feed` | 5 | 16 | 3432 | 130.64 |
| `home-user` | `/notifications` | 5 | 4 | 2 | 25.17 |
| `home-user` | `/predictions/model` | 5 | 3 | 888 | 26.64 |
| `home-user` | `/users/me` | 5 | 5 | 324 | 28.24 |
| `home-user` | `static:document` | 5 | not known (uninstrumented) | 2783 | 34.85 |
| `home-user` | `static:image` | 5 | not known (uninstrumented) | 11385 | 12.26 |
| `home-user` | `static:other` | 5 | not known (uninstrumented) | 2893 | 16.56 |
| `home-user` | `static:script` | 90 | not known (uninstrumented) | 427742 | 32.37 |
| `home-user` | `static:stylesheet` | 25 | not known (uninstrumented) | 36482 | 22.12 |
| `pick-make` | `/predictions/picks/{nba_game_id}` | 3 | 10 | 276 | 22.39 |
| `player-open` | `/events/players/{player_id}` | 5 | 4 | 2395 | 26.57 |
| `player-open` | `/events/players/{player_id}/games` | 5 | 3 | 36581 | 23.05 |
| `player-open` | `/predictions/model` | 5 | 3 | 888 | 26.3 |
| `player-open` | `/ratings/players/{player_id}` | 5 | not known (uninstrumented) | 283 | 2.42 |
| `player-open` | `static:document` | 5 | not known (uninstrumented) | 2783 | 26.89 |
| `player-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 10.17 |
| `player-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 8.43 |
| `player-open` | `static:script` | 90 | not known (uninstrumented) | 427742 | 32.8 |
| `player-open` | `static:stylesheet` | 15 | not known (uninstrumented) | 36482 | 23.64 |
| `player-ratings-open` | `/notifications` | 5 | 4 | 2 | 34.36 |
| `player-ratings-open` | `/predictions/model` | 5 | 3 | 888 | 31.55 |
| `player-ratings-open` | `/ratings/players` | 5 | 4 | 8202 | 25.27 |
| `player-ratings-open` | `/users/me` | 5 | 5 | 324 | 31.92 |
| `player-ratings-open` | `static:document` | 5 | not known (uninstrumented) | 2783 | 29.89 |
| `player-ratings-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 5.81 |
| `player-ratings-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 10.3 |
| `player-ratings-open` | `static:script` | 110 | not known (uninstrumented) | 427742 | 39.85 |
| `player-ratings-open` | `static:stylesheet` | 40 | not known (uninstrumented) | 36482 | 30.8 |
| `post-create` | `/feed` | 3 | 16 | 4016 | 132.6 |
| `post-create` | `/posts` | 5 | 11 | 218 | 26.66 |
| `post-like` | `/feed` | 10 | 16 | 3385 | 134.16 |
| `post-like` | `/posts/{post_id}/like` | 5 | 12 | 0 | 32.44 |
| `rankings-open` | `/notifications` | 5 | 4 | 2 | 20.43 |
| `rankings-open` | `/predictions/leaderboards` | 5 | 7 | 11296 | 32.81 |
| `rankings-open` | `/predictions/model` | 5 | 3 | 888 | 19.93 |
| `rankings-open` | `/users/me` | 5 | 5 | 324 | 22.14 |
| `rankings-open` | `static:document` | 5 | not known (uninstrumented) | 2783 | 29.05 |
| `rankings-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 13.63 |
| `rankings-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 10.49 |
| `rankings-open` | `static:script` | 95 | not known (uninstrumented) | 427742 | 31.55 |
| `rankings-open` | `static:stylesheet` | 20 | not known (uninstrumented) | 36482 | 30.66 |
| `records-top` | `/events/records` | 5 | 1 | 39239 | 15.76 |
| `records-top` | `/events/records/holders` | 5 | 16 | 16808 | 118.52 |
| `records-top` | `/predictions/model` | 5 | 3 | 888 | 25.77 |
| `records-top` | `static:document` | 5 | not known (uninstrumented) | 2783 | 29.87 |
| `records-top` | `static:image` | 5 | not known (uninstrumented) | 11385 | 12.47 |
| `records-top` | `static:other` | 5 | not known (uninstrumented) | 2893 | 23.87 |
| `records-top` | `static:script` | 120 | not known (uninstrumented) | 427742 | 36.26 |
| `records-top` | `static:stylesheet` | 35 | not known (uninstrumented) | 36482 | 26.1 |
| `schedule-open` | `/events/seasons/{season}/schedule` | 5 | 5 | 37187 | 24.43 |
| `schedule-open` | `/notifications` | 5 | 4 | 2 | 27.31 |
| `schedule-open` | `/predictions/games` | 5 | 13 | 3786 | 40.92 |
| `schedule-open` | `/predictions/model` | 5 | 3 | 888 | 27.48 |
| `schedule-open` | `/users/me` | 5 | 5 | 324 | 20.72 |
| `schedule-open` | `static:document` | 5 | not known (uninstrumented) | 2783 | 28.87 |
| `schedule-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 16.69 |
| `schedule-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 8.09 |
| `schedule-open` | `static:script` | 90 | not known (uninstrumented) | 427742 | 36.68 |
| `schedule-open` | `static:stylesheet` | 25 | not known (uninstrumented) | 36482 | 28.62 |
| `search-open` | `/events/players` | 5 | 1 | 2 | 47.01 |
| `search-open` | `/predictions/model` | 5 | 3 | 888 | 37.87 |
| `search-open` | `/search/accounts` | 5 | 1 | 31 | 33.28 |
| `search-open` | `/search/posts` | 5 | 7 | 12680 | 53.31 |
| `search-open` | `static:document` | 5 | not known (uninstrumented) | 2783 | 31.45 |
| `search-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 9.92 |
| `search-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 24.64 |
| `search-open` | `static:script` | 70 | not known (uninstrumented) | 427742 | 29.4 |
| `search-open` | `static:stylesheet` | 20 | not known (uninstrumented) | 36482 | 25.6 |
| `season-open` | `/events/seasons` | 5 | 1 | 81 | 12.75 |
| `season-open` | `/events/seasons/{season}/champion` | 5 | 2 | 67 | 16.71 |
| `season-open` | `/events/seasons/{season}/standings` | 5 | 3 | 5695 | 22.21 |
| `season-open` | `/events/teams` | 5 | 1 | 8579 | 12.82 |
| `season-open` | `/predictions/model` | 5 | 3 | 888 | 24.79 |
| `season-open` | `/ratings/teams` | 5 | 1 | 27 | 19.51 |
| `season-open` | `static:document` | 5 | not known (uninstrumented) | 2783 | 31.33 |
| `season-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 13.36 |
| `season-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 7.62 |
| `season-open` | `static:script` | 115 | not known (uninstrumented) | not known (uninstrumented) | 21.21 |
| `season-open` | `static:stylesheet` | 35 | not known (uninstrumented) | 36482 | 17 |
| `thread-open` | `/events/games/recent` | 5 | 4 | 1788 | 30.83 |
| `thread-open` | `/feed` | 5 | 9 | 3398 | 115.89 |
| `thread-open` | `/feed/thread/{post_id}` | 5 | 11 | 1899 | 50.77 |
| `thread-open` | `/predictions/model` | 5 | 3 | 888 | 37.75 |
| `thread-open` | `static:document` | 5 | not known (uninstrumented) | 2783 | 27.71 |
| `thread-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 16.29 |
| `thread-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 17.92 |
| `thread-open` | `static:script` | 60 | not known (uninstrumented) | 427742 | 37.02 |
| `thread-open` | `static:stylesheet` | 20 | not known (uninstrumented) | 36482 | 22.82 |

### Statements that ran more than once in one request

Often a query inside a loop, which one query for all the rows could replace.

| Scenario | Route | Times in one request (derived) | Statement |
| --- | --- | --- | --- |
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
| 1584.88 | 52.83 | 30 | 120 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 3.41 | 0.11 | 30 | 13 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 1.62 | 0.05 | 30 | 31 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 1.39 | 0.05 | 30 | 24 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 1.31 | 0.04 | 30 | 133 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 1.24 | 0.04 | 30 | 120 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.38 | 0.03 | 11 | 11 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 0.26 | 0.01 | 18 | 0 | measured | `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` |
| 0.23 | 0.02 | 11 | 0 | measured | `SELECT posts.id FROM posts WHERE posts.id IN ($1::BIGINT) AND posts.deleted_at IS NOT NULL` |
| 0.16 | 0.01 | 11 | 0 | measured | `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` |

### `api-feed-user`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 1821.61 | 60.72 | 30 | 240 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 13.49 | 0.45 | 30 | 1290 | measured | `SELECT games.id FROM games WHERE games.home_team_id = $1::BIGINT OR games.away_team_id = $2::BIGINT` |
| 3.41 | 0.11 | 30 | 19 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 2.66 | 0.09 | 30 | 600 | measured | `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` |
| 1.6 | 0.05 | 30 | 29 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 1.37 | 0.05 | 30 | 25 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 1.3 | 0.04 | 30 | 124 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 1 | 0.03 | 30 | 120 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.89 | 0.03 | 30 | 30 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.82 | 0.03 | 30 | 30 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |

### `api-leaderboard`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 108.1 | 3.6 | 30 | 9000 | measured | `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = $1::VARCHAR) AS won, count(*) FIL...` |
| 5.25 | 0.17 | 30 | 1620 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 1.21 | 0.04 | 30 | 0 | measured | `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` |
| 0.9 | 0.03 | 30 | 30 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.9 | 0.03 | 30 | 30 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.76 | 0.03 | 30 | 30 | measured | `SELECT prediction_models.key, prediction_models.name, model_predictions.home_win_prob, model_predictions.home_won, co...` |
| 0.08 | 0 | 30 | 0 | measured | `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` |

### `api-search-posts`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 73.25 | 2.44 | 30 | 600 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 3.27 | 0.11 | 30 | 90 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 3.21 | 0.11 | 30 | 120 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 2.1 | 0.07 | 30 | 600 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 1.95 | 0.07 | 30 | 600 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 1.57 | 0.05 | 30 | 30 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.38 | 0.01 | 30 | 0 | measured | `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` |

### `feed-more`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 652.71 | 65.27 | 10 | 80 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 467.47 | 93.49 | 5 | 40 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 24.06 | 4.81 | 5 | 1500 | measured | `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = $1::VARCHAR) AS won, count(*) FIL...` |
| 9.38 | 0.63 | 15 | 645 | measured | `SELECT games.id FROM games WHERE games.home_team_id = $1::BIGINT OR games.away_team_id = $2::BIGINT` |
| 3.06 | 0.61 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 2.09 | 0.42 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 1.82 | 0.12 | 15 | 300 | measured | `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` |
| 1.8 | 0.09 | 20 | 331 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 1.68 | 0.11 | 15 | 6 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 1.56 | 0.04 | 35 | 35 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |

### `game-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 0.84 | 0.08 | 10 | 600 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.58 | 0.12 | 5 | 5 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |
| 0.57 | 0.11 | 5 | 5 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |
| 0.32 | 0.06 | 5 | 5 | measured | `SELECT picks.nba_game_id, count(*) FILTER (WHERE picks.picked_side = $1::VARCHAR) AS anon_1, count(*) AS count_1 FROM...` |
| 0.31 | 0.06 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.22 | 0.04 | 5 | 0 | measured | `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` |
| 0.21 | 0.04 | 5 | 0 | measured | `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` |
| 0.18 | 0.04 | 5 | 0 | measured | `SELECT player_game_stats.id, player_game_stats.game_id, player_game_stats.player_id, player_game_stats.team_id, playe...` |
| 0.04 | 0.01 | 5 | 0 | measured | `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` |
| 0.03 | 0.01 | 5 | 0 | measured | `SELECT model_predictions.nba_game_id, prediction_models.key, model_predictions.home_win_prob, model_predictions.expec...` |

### `home-guest-cold`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 467.76 | 93.55 | 5 | 20 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 278.36 | 69.59 | 4 | 16 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 1.49 | 0.17 | 9 | 4 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 0.8 | 0.4 | 2 | 60 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.68 | 0.08 | 9 | 12 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 0.57 | 0.06 | 9 | 40 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.5 | 0.06 | 9 | 6 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.43 | 0.05 | 9 | 36 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.29 | 0.06 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.24 | 0.12 | 2 | 30 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |

### `home-guest-mobile`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 173.39 | 57.8 | 3 | 12 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 171.86 | 57.29 | 3 | 12 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 0.71 | 0.24 | 3 | 90 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.65 | 0.11 | 6 | 1 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 0.47 | 0.08 | 6 | 10 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 0.3 | 0.05 | 6 | 26 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.3 | 0.05 | 6 | 3 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.28 | 0.05 | 6 | 24 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.26 | 0.09 | 3 | 45 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |
| 0.21 | 0.07 | 3 | 180 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |

### `home-user`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 453.48 | 90.7 | 5 | 40 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 324.26 | 64.85 | 5 | 40 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 16.26 | 8.13 | 2 | 600 | measured | `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = $1::VARCHAR) AS won, count(*) FIL...` |
| 5.7 | 0.57 | 10 | 430 | measured | `SELECT games.id FROM games WHERE games.home_team_id = $1::BIGINT OR games.away_team_id = $2::BIGINT` |
| 2.57 | 0.51 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.92 | 0.38 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 1.2 | 0.12 | 10 | 200 | measured | `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` |
| 1.16 | 0.05 | 24 | 24 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 1.11 | 0.11 | 10 | 2 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 1.05 | 0.09 | 12 | 148 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |

### `pick-make`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 1.89 | 0.32 | 6 | 36 | measured | `SELECT picks.nba_game_id, count(*) FILTER (WHERE picks.picked_side = $1::VARCHAR) AS anon_1, count(*) AS count_1 FROM...` |
| 1.86 | 0.62 | 3 | 3 | measured | `INSERT INTO picks (user_id, nba_game_id, season, game_date, picked_side, picked_team_id, model_prediction_id, model_p...` |
| 1.82 | 0.61 | 3 | 3 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.28 | 0.11 | 12 | 720 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.79 | 0.13 | 6 | 48 | measured | `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` |
| 0.75 | 0.13 | 6 | 18 | measured | `SELECT picks.id, picks.user_id, picks.nba_game_id, picks.season, picks.game_date, picks.picked_side, picks.picked_tea...` |
| 0.61 | 0.04 | 15 | 15 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.54 | 0.18 | 3 | 120 | measured | `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` |
| 0.53 | 0.06 | 9 | 9 | measured | `SELECT (EXISTS (SELECT * FROM games WHERE games.season = $1::VARCHAR)) OR (EXISTS (SELECT * FROM scheduled_games WHER...` |
| 0.51 | 0.06 | 9 | 540 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url ...` |

### `player-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 10.2 | 2.04 | 5 | 5 | measured | `SELECT games.season, games.game_type, count(*) AS games_played, count(*) FILTER (WHERE player_game_stats.starter) AS ...` |
| 10.17 | 2.03 | 5 | 5 | measured | `SELECT games.season, games.game_type, coalesce(team_eras.abbreviation, teams.abbreviation) AS coalesce_1 FROM player_...` |
| 10.04 | 2.01 | 5 | 250 | measured | `SELECT player_game_stats.id, player_game_stats.game_id, player_game_stats.player_id, player_game_stats.team_id, playe...` |
| 8.24 | 1.65 | 5 | 5 | measured | `SELECT games.game_type, count(*) AS games_played, count(*) FILTER (WHERE player_game_stats.starter) AS games_started,...` |
| 0.52 | 0.1 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.44 | 0.09 | 5 | 0 | measured | `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` |
| 0.39 | 0.04 | 10 | 10 | measured | `SELECT players.id, players.nba_person_id, players.first_name, players.last_name, players.birth_date, players.height_i...` |
| 0.3 | 0.06 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.02 | 0 | 5 | 0 | measured | `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` |

### `player-ratings-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 7.72 | 1.54 | 5 | 250 | measured | `SELECT player_ratings.player_id, rank() OVER (ORDER BY player_ratings.rating DESC) AS rank, count(*) OVER () AS total...` |
| 2.67 | 0.53 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 2.49 | 0.5 | 5 | 25 | measured | `SELECT DISTINCT player_season_ratings.season FROM player_season_ratings` |
| 0.63 | 0.13 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower_user...` |
| 0.57 | 0.11 | 5 | 250 | measured | `SELECT players.id, players.first_name, players.last_name FROM players WHERE players.id IN ($1 )` |
| 0.56 | 0.11 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.5 | 0.05 | 10 | 10 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.48 | 0.05 | 10 | 10 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.32 | 0.06 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.15 | 0.03 | 5 | 0 | measured | `SELECT notifications.id, notifications.recipient_user_id, notifications.type, notifications.actor_user_id, notificati...` |

### `post-create`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 530.14 | 106.03 | 5 | 40 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 440.03 | 88.01 | 5 | 40 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 34.16 | 6.83 | 5 | 1500 | measured | `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = $1::VARCHAR) AS won, count(*) FIL...` |
| 6.13 | 0.61 | 10 | 430 | measured | `SELECT games.id FROM games WHERE games.home_team_id = $1::BIGINT OR games.away_team_id = $2::BIGINT` |
| 5.99 | 1.2 | 5 | 5 | measured | `INSERT INTO posts (author_id, text, is_reply, parent_post_id, is_repost, original_post_id, reported, deleted_at, link...` |
| 3.17 | 0.63 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.91 | 0.04 | 45 | 45 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 1.83 | 0.12 | 15 | 315 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 1.81 | 0.18 | 10 | 200 | measured | `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` |
| 1.75 | 0.35 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |

### `post-like`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 827.57 | 82.76 | 10 | 80 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 522.51 | 104.5 | 5 | 40 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 31.83 | 6.37 | 5 | 1500 | measured | `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = $1::VARCHAR) AS won, count(*) FIL...` |
| 9.05 | 0.6 | 15 | 645 | measured | `SELECT games.id FROM games WHERE games.home_team_id = $1::BIGINT OR games.away_team_id = $2::BIGINT` |
| 2.37 | 0.12 | 20 | 334 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 2.32 | 0.05 | 50 | 50 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 2.2 | 0.44 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 2.15 | 0.14 | 15 | 9 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 2.04 | 0.14 | 15 | 300 | measured | `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` |
| 1.99 | 0.4 | 5 | 5 | measured | `INSERT INTO post_likes (user_id, post_id) VALUES ($1::BIGINT, $2::BIGINT) RETURNING post_likes.created_at` |

### `rankings-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 26.92 | 5.38 | 5 | 1500 | measured | `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = $1::VARCHAR) AS won, count(*) FIL...` |
| 2.22 | 0.44 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.18 | 0.24 | 5 | 270 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.69 | 0.05 | 15 | 15 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.68 | 0.07 | 10 | 10 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.68 | 0.14 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower_user...` |
| 0.32 | 0.06 | 5 | 0 | measured | `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` |
| 0.3 | 0.06 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.22 | 0.04 | 5 | 5 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.14 | 0.03 | 5 | 5 | measured | `SELECT prediction_models.key, prediction_models.name, model_predictions.home_win_prob, model_predictions.home_won, co...` |

### `records-top`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 38.51 | 7.7 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 31.47 | 6.29 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 29.04 | 5.81 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 27.05 | 5.41 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 8.02 | 1.6 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 7.73 | 1.55 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 7.38 | 1.48 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 6.34 | 1.27 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 5.41 | 1.08 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 5.37 | 1.07 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |

### `schedule-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 2.14 | 0.43 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.79 | 0.36 | 5 | 30 | measured | `SELECT picks.nba_game_id, count(*) FILTER (WHERE picks.picked_side = $1::VARCHAR) AS anon_1, count(*) AS count_1 FROM...` |
| 1.02 | 0.1 | 10 | 600 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.94 | 0.19 | 5 | 200 | measured | `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` |
| 0.79 | 0.16 | 5 | 40 | measured | `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` |
| 0.78 | 0.16 | 5 | 300 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |
| 0.75 | 0.15 | 5 | 15 | measured | `SELECT picks.id, picks.user_id, picks.nba_game_id, picks.season, picks.game_date, picks.picked_side, picks.picked_tea...` |
| 0.66 | 0.04 | 15 | 15 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.63 | 0.06 | 10 | 600 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url ...` |
| 0.56 | 0.11 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower_user...` |

### `search-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 28.1 | 5.62 | 5 | 100 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 9.3 | 1.86 | 5 | 0 | measured | `SELECT players.id, players.nba_person_id, players.first_name, players.last_name, players.birth_date, players.height_i...` |
| 0.95 | 0.19 | 5 | 100 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.89 | 0.18 | 5 | 0 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.76 | 0.15 | 5 | 20 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 0.75 | 0.15 | 5 | 15 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 0.5 | 0.1 | 5 | 100 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.37 | 0.07 | 5 | 5 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.26 | 0.05 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.14 | 0.03 | 5 | 0 | measured | `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` |

### `season-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 3.61 | 0.72 | 5 | 40 | measured | `SELECT DISTINCT games.season FROM games ORDER BY games.season DESC` |
| 1.8 | 0.36 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.74 | 0.15 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.61 | 0.12 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.39 | 0.04 | 10 | 10 | measured | `SELECT EXISTS (SELECT * FROM games WHERE games.season = $1::VARCHAR) AS anon_1` |
| 0.3 | 0.06 | 5 | 25 | measured | `SELECT DISTINCT team_season_ratings.season FROM team_season_ratings` |
| 0.27 | 0.05 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url ...` |
| 0.25 | 0.05 | 5 | 0 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.1 | 0.02 | 5 | 0 | measured | `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` |
| 0.02 | 0 | 5 | 0 | measured | `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` |

### `thread-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 442.08 | 88.42 | 5 | 20 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 277.29 | 55.46 | 5 | 20 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 2.06 | 0.14 | 15 | 4 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 1.83 | 0.37 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.9 | 0.06 | 15 | 14 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 0.74 | 0.05 | 15 | 55 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.67 | 0.04 | 15 | 7 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.58 | 0.04 | 15 | 45 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.5 | 0.1 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.48 | 0.1 | 5 | 75 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |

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
