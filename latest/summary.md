# Performance report

Where the time went when the scenarios below ran on one computer against a local copy of the app. A scenario is a scripted visit, and each repetition of it is an iteration. The times are not those of the live site; compare them only with another run on the same computer.

## What was run

|  | Value |
| --- | --- |
| Commit | 5b216d7cb4fd218fe542386f0188fd9f7b37b786 |
| Working tree | clean |
| Started | 2026-12-31T16:01:32Z |
| Operating system | Linux 7.0.0-1021-aws x64 |
| CPUs | 4 |
| Memory | 15.3 GiB |
| PostgreSQL | 18.7 |
| Backend worker processes | 2 |
| Rows in the test database | event_mentions: 1600, follows: 6000, games: 7260, picks: 10461, player_game_stats: 175609, player_ratings: 845, player_season_ratings: 2100, player_season_totals: 3219, players: 845, points_ledger: 4736, post_likes: 30000, posts: 20500, prediction_models: 1, scheduled_games: 40, team_game_totals: 14460, team_season_ratings: 150, teams: 60, users: 300 |
| Container images | backend-perf: sha256:871040d41fede5b293e49c596a48c940107e12c42978d6b85f93ea704d3a732a, postgres-perf: sha256:8b91ad9fee480dd9c050dd82285299bd6922db2a7cf19afb00fdb936ec561ce5 |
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
| 1 | 9971.95 | 997.2 | derived | `home-guest-mobile` | network | `static:script` |  | `home-guest-mobile.network.3f6c6fbc65` |
| 2 | 2985 | 298.5 | derived | `home-guest-mobile` | network | `static:image` |  | `home-guest-mobile.network.f1f5af045f` |
| 3 | 1707.23 | 170.72 | derived | `home-guest-mobile` | network | `static:document` |  | `home-guest-mobile.network.28344b719b` |
| 4 | 1548.17 | 154.82 | estimated | `home-guest-mobile` | network | `/events/games/recent` |  | `home-guest-mobile.network.5a0753e9b4` |
| 5 | 639.81 | 63.98 | derived | `home-user` | browser |  |  | `home-user.browser.388d41a515` |
| 6 | 638.34 | 63.83 | derived | `schedule-open` | network | `static:script` |  | `schedule-open.network.427cc946de` |
| 7 | 598.69 | 59.87 | estimated | `home-guest-cold` | statement | `/feed` | `cef5d7711aeed9b2` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `home-guest-cold.statement.8cda9dc778` |
| 8 | 593.42 | 59.34 | estimated | `home-user` | statement | `/feed` | `ee92da9c0e2ae736` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `home-user.statement.ab61997c79` |
| 9 | 567.18 | 113.44 | derived | `player-ratings-open` | network | `static:script` |  | `player-ratings-open.network.967fc7c55d` |
| 10 | 472.81 | 47.28 | derived | `home-guest-mobile` | browser |  |  | `home-guest-mobile.browser.418228b992` |
| 11 | 430.04 | 86.01 | derived | `season-open` | network | `static:script` |  | `season-open.network.42a2109ff0` |
| 12 | 378.59 | 37.86 | derived | `home-user` | network | `static:script` |  | `home-user.network.3f941ba8a4` |
| 13 | 356.1 | 35.61 | derived | `pick-make` | browser |  |  | `pick-make.browser.54ae6d412d` |
| 14 | 350.65 | 70.13 | derived | `rankings-open` | network | `static:script` |  | `rankings-open.network.e42f2e47c9` |
| 15 | 339.4 | 113.13 | derived | `records-top` | network | `static:script` |  | `records-top.network.e0b0d24c0b` |
| 16 | 326.01 | 32.6 | derived | `schedule-open` | browser |  |  | `schedule-open.browser.a9e4188e49` |
| 17 | 267.76 | 26.78 | estimated | `home-guest-cold` | handler | `/feed` |  | `home-guest-cold.handler.f74fa0642c` |
| 18 | 251.96 | 83.99 | derived | `game-open` | network | `static:script` |  | `game-open.network.73e1a817bb` |
| 19 | 240.52 | 80.17 | derived | `player-open` | network | `static:script` |  | `player-open.network.8f30a21dc9` |
| 20 | 235.99 | 23.6 | estimated | `home-guest-cold` | network | `/feed` |  | `home-guest-cold.network.66cc6458cd` |
| 21 | 197.94 | 19.79 | derived | `home-guest-cold` | network | `static:document` |  | `home-guest-cold.network.5f133e0936` |
| 22 | 180.98 | 18.1 | derived | `schedule-open` | network | `static:document` |  | `schedule-open.network.347bb0d801` |
| 23 | 178.41 | 17.84 | derived | `home-guest-cold` | browser |  |  | `home-guest-cold.browser.3a1ff31041` |
| 24 | 152.78 | 15.28 | derived | `home-user` | network | `static:document` |  | `home-user.network.e01f97d044` |
| 25 | 139.23 | 13.92 | estimated | `home-guest-cold` | network | `/predictions/model` |  | `home-guest-cold.network.4305e7414a` |
| 26 | 135.3 | 45.1 | estimated | `feed-more` | statement | `/feed` | `fea454f35b84f483` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `feed-more.statement.dee89a6b71` |
| 27 | 117.97 | 23.59 | derived | `season-open` | browser |  |  | `season-open.browser.53955dd8b7` |
| 28 | 111.48 | 37.16 | derived | `feed-more` | browser |  |  | `feed-more.browser.268ac08c6f` |
| 29 | 102.07 | 10.21 | derived | `home-guest-cold` | network | `static:other` |  | `home-guest-cold.network.e87fe56370` |
| 30 | 98.26 | 9.83 | estimated | `schedule-open` | network | `/predictions/games` |  | `schedule-open.network.7bf9519d5a` |
| 31 | 91.91 | 30.64 | derived | `player-open` | browser |  |  | `player-open.browser.e2ef979760` |
| 32 | 91.62 | 18.32 | estimated | `player-ratings-open` | network | `/notifications` |  | `player-ratings-open.network.17cd340305` |
| 33 | 88.3 | 17.66 | derived | `rankings-open` | browser |  |  | `rankings-open.browser.f5fe093070` |
| 34 | 85.04 | 17.01 | derived | `season-open` | network | `static:document` |  | `season-open.network.6614b37696` |
| 35 | 80.11 | 26.7 | derived | `records-top` | browser |  |  | `records-top.browser.1b3b26f684` |
| 36 | 79.06 | 7.91 | estimated | `schedule-open` | network | `/predictions/model` |  | `schedule-open.network.7fd8090495` |
| 37 | 74.08 | 14.82 | derived | `player-ratings-open` | network | `static:document` |  | `player-ratings-open.network.687570c005` |
| 38 | 67.1 | 13.42 | derived | `rankings-open` | network | `static:document` |  | `rankings-open.network.cb910eefa4` |
| 39 | 61.96 | 6.2 | estimated | `home-user` | handler | `/feed` |  | `home-user.handler.023fdd4047` |
| 40 | 61.66 | 61.66 | derived | `search-open` | browser |  |  | `search-open.browser.cb731dfdd2` |
| 41 | 57.58 | 5.76 | estimated | `schedule-open` | handler | `/predictions/games` |  | `schedule-open.handler.16aaf23e03` |
| 42 | 57.07 | 57.07 | derived | `search-open` | network | `static:script` |  | `search-open.network.7a957d7f11` |
| 43 | 51.82 | 51.82 | derived | `thread-open` | network | `static:script` |  | `thread-open.network.9f1106007d` |
| 44 | 51.71 | 17.24 | derived | `records-top` | network | `static:document` |  | `records-top.network.c5c8ca9db9` |
| 45 | 50.1 | 10.02 | estimated | `player-ratings-open` | network | `/predictions/model` |  | `player-ratings-open.network.db706c2ec0` |
| 46 | 49.69 | 4.97 | estimated | `schedule-open` | framework | `/predictions/games` |  | `schedule-open.framework.d7e5534fdc` |
| 47 | 46.38 | 9.28 | estimated | `season-open` | network | `/predictions/model` |  | `season-open.network.2084183695` |
| 48 | 46.03 | 15.34 | derived | `player-open` | network | `static:document` |  | `player-open.network.97af5c2e49` |
| 49 | 45.2 | 4.52 | estimated | `home-user` | framework | `/feed` |  | `home-user.framework.c7c33f30a6` |
| 50 | 44.8 | 14.93 | derived | `game-open` | network | `static:document` |  | `game-open.network.ac2d179136` |
| 51 | 44.68 | 4.47 | estimated | `pick-make` | handler | `/predictions/picks/{nba_game_id}` |  | `pick-make.handler.73c3745312` |
| 52 | 41.74 | 41.74 | estimated | `post-like` | statement | `/feed` | `fea454f35b84f483` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `post-like.statement.872032505f` |
| 53 | 41.33 | 41.33 | estimated | `thread-open` | statement | `/feed` | `cef5d7711aeed9b2` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `thread-open.statement.d69bc0031d` |
| 54 | 40.82 | 40.82 | derived | `post-create` | browser |  |  | `post-create.browser.2f1652975a` |
| 55 | 40.77 | 40.77 | derived | `thread-open` | browser |  |  | `thread-open.browser.8df9111189` |
| 56 | 40.54 | 4.05 | derived | `home-guest-cold` | network | `static:script` |  | `home-guest-cold.network.3a7690a702` |
| 57 | 40.05 | 40.05 | estimated | `api-feed-user` | statement | `/feed` | `ee92da9c0e2ae736` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `api-feed-user.statement.a323d09e26` |
| 58 | 38.69 | 12.9 | derived | `game-open` | browser |  |  | `game-open.browser.25e1059652` |
| 59 | 37.98 | 3.8 | estimated | `home-user` | network | `/feed` |  | `home-user.network.200c0f86fe` |
| 60 | 37.9 | 12.63 | estimated | `records-top` | network | `/predictions/model` |  | `records-top.network.ff9724c332` |
| 61 | 34.74 | 3.47 | estimated | `pick-make` | framework | `/predictions/picks/{nba_game_id}` |  | `pick-make.framework.841008f547` |
| 62 | 34.3 | 34.3 | estimated | `api-feed-guest` | statement | `/feed` | `cef5d7711aeed9b2` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `api-feed-guest.statement.0ce5d2cbae` |
| 63 | 34.05 | 6.81 | estimated | `player-ratings-open` | framework | `/notifications` |  | `player-ratings-open.framework.73148b6800` |
| 64 | 33.26 | 6.65 | estimated | `player-ratings-open` | network | `/users/me` |  | `player-ratings-open.network.41eb91d7b8` |
| 65 | 33.04 | 3.3 | estimated | `schedule-open` | framework | `/users/me` |  | `schedule-open.framework.48258209d1` |
| 66 | 32.91 | 3.29 | estimated | `home-guest-mobile` | handler | `/events/games/recent` |  | `home-guest-mobile.handler.a37db6cf0a` |
| 67 | 32.12 | 3.21 | estimated | `pick-make` | network | `/predictions/picks/{nba_game_id}` |  | `pick-make.network.83ab13c0a8` |
| 68 | 30.48 | 6.1 | estimated | `season-open` | network | `/events/teams` |  | `season-open.network.48827b6303` |
| 69 | 29.48 | 5.9 | estimated | `season-open` | network | `/events/seasons/{season}/standings` |  | `season-open.network.31acde1cc3` |
| 70 | 27.94 | 5.59 | estimated | `rankings-open` | network | `/notifications` |  | `rankings-open.network.4d48a71fe6` |
| 71 | 27.61 | 2.76 | estimated | `home-guest-cold` | framework | `/feed` |  | `home-guest-cold.framework.3c02b2dde2` |
| 72 | 26.66 | 2.67 | derived | `schedule-open` | network | `static:image` |  | `schedule-open.network.10e8741815` |
| 73 | 26.57 | 8.86 | estimated | `records-top` | network | `/events/records` |  | `records-top.network.4b7af72a85` |
| 74 | 25.57 | 2.56 | derived | `schedule-open` | network | `static:other` |  | `schedule-open.network.4250e2ddbc` |
| 75 | 24 | 2.4 | estimated | `schedule-open` | network | `/users/me` |  | `schedule-open.network.10a6e8597a` |
| 76 | 23.04 | 4.61 | estimated | `rankings-open` | network | `/users/me` |  | `rankings-open.network.901e649939` |
| 77 | 23 | 7.67 | estimated | `game-open` | network | `/predictions/model` |  | `game-open.network.01fc0e0fcf` |
| 78 | 22.53 | 2.25 | estimated | `schedule-open` | handler | `/predictions/model` |  | `schedule-open.handler.4ee6ca841b` |
| 79 | 22.23 | 4.45 | derived | `player-ratings-open` | network | `static:image` |  | `player-ratings-open.network.1fe3f93df9` |
| 80 | 21.89 | 4.38 | derived | `season-open` | network | `static:other` |  | `season-open.network.c7b51d4462` |
| 81 | 21.13 | 7.04 | estimated | `records-top` | statement | `/events/records/holders` | `d646d68a6970e682` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.e6683d39ac` |
| 82 | 20.97 | 4.19 | derived | `player-ratings-open` | network | `static:other` |  | `player-ratings-open.network.251ac0d873` |
| 83 | 20.2 | 4.04 | estimated | `player-ratings-open` | framework | `/users/me` |  | `player-ratings-open.framework.551c2654dc` |
| 84 | 20.1 | 6.7 | estimated | `records-top` | handler | `/events/records/holders` |  | `records-top.handler.b6e9f75038` |
| 85 | 20.02 | 6.67 | derived | `game-open` | network | `static:other` |  | `game-open.network.1c95459ae4` |
| 86 | 19.93 | 6.64 | estimated | `player-open` | network | `/predictions/model` |  | `player-open.network.07f17ef0a4` |
| 87 | 19.36 | 3.87 | estimated | `rankings-open` | network | `/predictions/model` |  | `rankings-open.network.ae08ce91c0` |
| 88 | 18.65 | 3.73 | estimated | `player-ratings-open` | network | `/ratings/players` |  | `player-ratings-open.network.cfe7d8b749` |
| 89 | 18.49 | 6.16 | estimated | `game-open` | handler | `/predictions/games/{nba_game_id}` |  | `game-open.handler.fd69847f24` |
| 90 | 18.42 | 1.84 | derived | `home-guest-mobile` | network | `static:stylesheet` |  | `home-guest-mobile.network.7e161d5fcb` |
| 91 | 18.38 | 1.84 | estimated | `home-guest-cold` | handler | `/predictions/model` |  | `home-guest-cold.handler.33e1018476` |
| 92 | 18.24 | 3.65 | derived | `player-ratings-open` | browser |  |  | `player-ratings-open.browser.1d7a174d24` |
| 93 | 17.77 | 3.55 | estimated | `rankings-open` | framework | `/predictions/leaderboards` |  | `rankings-open.framework.60c6bac88b` |
| 94 | 17.71 | 5.9 | estimated | `records-top` | statement | `/events/records/holders` | `145405e417ef35f0` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.c3f333bb43` |
| 95 | 17.27 | 5.76 | estimated | `feed-more` | handler | `/feed` |  | `feed-more.handler.6f7d5d0ea3` |
| 96 | 16.94 | 1.69 | estimated | `schedule-open` | framework | `/predictions/model` |  | `schedule-open.framework.0351499ee0` |
| 97 | 16.8 | 3.36 | estimated | `season-open` | handler | `/events/seasons/{season}/standings` |  | `season-open.handler.ccb777ca63` |
| 98 | 16.41 | 5.47 | derived | `player-open` | network | `static:other` |  | `player-open.network.c2d0342c9a` |
| 99 | 16.27 | 5.42 | estimated | `records-top` | statement | `/events/records/holders` | `97b6e43ce9df1052` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.c04478d769` |
| 100 | 15.89 | 1.59 | estimated | `home-guest-cold` | statement | `/feed` | `f4c9737056eb2111` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `home-guest-cold.statement.cd0348cb09` |
| 101 | 15.52 | 15.52 | derived | `thread-open` | network | `static:document` |  | `thread-open.network.ef96813572` |
| 102 | 15.31 | 1.53 | estimated | `home-guest-mobile` | framework | `/events/games/recent` |  | `home-guest-mobile.framework.fc611c3888` |
| 103 | 15.23 | 1.52 | estimated | `home-guest-cold` | framework | `/predictions/model` |  | `home-guest-cold.framework.f09ae67700` |
| 104 | 14.27 | 14.27 | derived | `search-open` | network | `static:document` |  | `search-open.network.fb27a709f5` |
| 105 | 13.97 | 2.79 | derived | `rankings-open` | network | `static:image` |  | `rankings-open.network.b6ffcbb23c` |
| 106 | 13.43 | 2.69 | estimated | `rankings-open` | statement | `/predictions/leaderboards` | `23bea799fcaf1567` `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = %(status_1)s::VARCHAR) AS won, co...` | `rankings-open.statement.7e095a2724` |
| 107 | 13.03 | 4.34 | estimated | `records-top` | statement | `/events/records/holders` | `16857c33e95fffe1` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.348c3a43a0` |
| 108 | 13.03 | 2.61 | estimated | `season-open` | framework | `/events/teams` |  | `season-open.framework.b535ef2de9` |
| 109 | 12.64 | 4.21 | estimated | `player-open` | handler | `/events/players/{player_id}` |  | `player-open.handler.5e92fdf626` |
| 110 | 12.62 | 4.21 | estimated | `records-top` | network | `/events/records/holders` |  | `records-top.network.4217e04c8a` |
| 111 | 11.82 | 3.94 | estimated | `records-top` | framework | `/events/records/holders` |  | `records-top.framework.3595ad9e77` |
| 112 | 11.82 | 2.36 | estimated | `player-ratings-open` | handler | `/predictions/model` |  | `player-ratings-open.handler.5072e8454c` |
| 113 | 11.81 | 2.36 | estimated | `season-open` | handler | `/predictions/model` |  | `season-open.handler.83048ed89c` |
| 114 | 11.21 | 2.24 | estimated | `rankings-open` | network | `/predictions/leaderboards` |  | `rankings-open.network.33f8a0dba2` |
| 115 | 11.2 | 1.12 | estimated | `home-user` | statement | `/feed` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `home-user.statement.d76ed356e8` |
| 116 | 11.01 | 11.01 | estimated | `search-open` | handler | `/search/posts` |  | `search-open.handler.50f44944cc` |
| 117 | 10.97 | 1.1 | estimated | `schedule-open` | handler | `/users/me` |  | `schedule-open.handler.eb224909d0` |
| 118 | 10.87 | 1.09 | estimated | `home-user` | statement | `/feed` | `f4c9737056eb2111` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `home-user.statement.60e850c9e9` |
| 119 | 10.59 | 1.06 | estimated | `home-user` | statement | `/feed` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `home-user.statement.44387741b9` |
| 120 | 10.51 | 3.5 | estimated | `player-open` | network | `/events/players/{player_id}` |  | `player-open.network.9f79b516c7` |
| 121 | 10.3 | 3.43 | estimated | `feed-more` | network | `/feed` |  | `feed-more.network.cacca4353a` |
| 122 | 9.86 | 0.99 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `a0bc57044f11f57a` `INSERT INTO picks (user_id, nba_game_id, season, game_date, picked_side, picked_team_id, model_prediction_id, model_p...` | `pick-make.statement.1dd936589c` |
| 123 | 9.81 | 0.98 | estimated | `schedule-open` | statement | `/predictions/games` | `f410dd8a150240c1` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url ...` | `schedule-open.statement.c2a51f8275` |
| 124 | 9.76 | 3.25 | estimated | `records-top` | statement | `/events/records/holders` | `1a59846943b9f29a` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.8239678e0d` |
| 125 | 9.65 | 1.93 | estimated | `rankings-open` | handler | `/predictions/leaderboards` |  | `rankings-open.handler.ceb92436ea` |
| 126 | 9.63 | 3.21 | estimated | `feed-more` | framework | `/feed` |  | `feed-more.framework.c20bd3ea0d` |
| 127 | 9.4 | 9.4 | estimated | `search-open` | network | `/search/posts` |  | `search-open.network.7da3fa8078` |
| 128 | 9.33 | 3.11 | estimated | `records-top` | statement | `/events/records/holders` | `f08a32fc30008d61` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.b8db3d40ba` |
| 129 | 9.05 | 1.81 | estimated | `season-open` | framework | `/predictions/model` |  | `season-open.framework.bfd6c58fd3` |
| 130 | 8.99 | 3 | estimated | `records-top` | handler | `/predictions/model` |  | `records-top.handler.26cb1d2f4c` |
| 131 | 8.98 | 0.9 | estimated | `home-user` | statement | `/feed` | `669ef55f2d330f96` `SELECT games.id FROM games WHERE games.home_team_id = %(home_team_id_1)s::BIGINT OR games.away_team_id = %(away_team_...` | `home-user.statement.ac9e018867` |
| 132 | 8.88 | 2.96 | estimated | `game-open` | handler | `/events/games/{game_id}` |  | `game-open.handler.a090c2636a` |
| 133 | 8.87 | 2.96 | estimated | `records-top` | statement | `/events/records/holders` | `04d29e082a77ed2d` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.4a2555caa7` |
| 134 | 8.49 | 1.7 | estimated | `player-ratings-open` | framework | `/predictions/model` |  | `player-ratings-open.framework.b98d36e457` |
| 135 | 8.46 | 1.69 | estimated | `rankings-open` | connection | `/notifications` |  | `rankings-open.connection.090bf54e12` |
| 136 | 8.39 | 2.8 | estimated | `game-open` | network | `/events/games/{game_id}` |  | `game-open.network.bb13235fda` |
| 137 | 8.23 | 0.82 | estimated | `schedule-open` | statement | `/users/me` | `3a4b47fec37a2fc7` `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` | `schedule-open.statement.12cdefd0be` |
| 138 | 7.99 | 0.8 | estimated | `home-guest-cold` | statement | `/feed` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `home-guest-cold.statement.d5b3a8c57d` |
| 139 | 7.78 | 0.78 | estimated | `schedule-open` | statement | `/predictions/games` | `d7bd6b6aa33102a5` `SELECT picks.nba_game_id, count(*) FILTER (WHERE picks.picked_side = %(picked_side_1)s::VARCHAR) AS anon_1, count(*) ...` | `schedule-open.statement.c9bce4af4b` |
| 140 | 7.65 | 1.53 | estimated | `season-open` | framework | `/events/seasons/{season}/standings` |  | `season-open.framework.83e0fc6081` |
| 141 | 7.6 | 2.53 | estimated | `player-open` | handler | `/predictions/model` |  | `player-open.handler.1fcf686391` |
| 142 | 7.53 | 2.51 | estimated | `records-top` | statement | `/events/records/holders` | `38781b215bd0ba48` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.415e4ab0e7` |
| 143 | 7.52 | 0.75 | estimated | `home-guest-mobile` | statement | `/events/games/recent` | `3891ad9204a8fc67` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `home-guest-mobile.statement.2fef11be18` |
| 144 | 7.5 | 1.5 | estimated | `rankings-open` | statement | `/notifications` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `rankings-open.statement.11c42d4c8e` |
| 145 | 7.48 | 2.49 | estimated | `records-top` | statement | `/events/records/holders` | `3184bb910bb46152` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.2bb79c4122` |
| 146 | 7.45 | 2.48 | estimated | `game-open` | handler | `/predictions/model` |  | `game-open.handler.072ae88e28` |
| 147 | 7.44 | 1.49 | derived | `season-open` | network | `static:image` |  | `season-open.network.fc386eaa90` |
| 148 | 7.44 | 0.74 | estimated | `schedule-open` | statement | `/predictions/games` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `schedule-open.statement.ac1fbc1836` |
| 149 | 7.23 | 2.41 | estimated | `records-top` | framework | `/events/records` |  | `records-top.framework.47cfd8505f` |
| 150 | 7.21 | 1.44 | estimated | `rankings-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `rankings-open.statement.0e1a52e0cf` |
| 151 | 7.16 | 1.43 | estimated | `rankings-open` | handler | `/predictions/model` |  | `rankings-open.handler.2480384e73` |
| 152 | 7 | 2.33 | estimated | `records-top` | framework | `/predictions/model` |  | `records-top.framework.5940ced9f3` |
| 153 | 6.96 | 2.32 | estimated | `records-top` | statement | `/events/records/holders` | `fa709feead1d9612` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.45c6557ead` |
| 154 | 6.94 | 0.69 | estimated | `home-guest-cold` | statement | `/feed` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `home-guest-cold.statement.bfd01d6910` |
| 155 | 6.84 | 2.28 | estimated | `game-open` | statement | `/events/games/{game_id}` | `6fe61af4ac54292a` `SELECT player_game_stats.id, player_game_stats.game_id, player_game_stats.player_id, player_game_stats.team_id, playe...` | `game-open.statement.0c65159cbf` |
| 156 | 6.81 | 0.68 | estimated | `home-guest-cold` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `home-guest-cold.statement.0e80418ab3` |
| 157 | 6.78 | 2.26 | estimated | `records-top` | statement | `/events/records/holders` | `27d9853112daad0c` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.cafe972594` |
| 158 | 6.77 | 2.26 | estimated | `player-open` | statement | `/events/players/{player_id}` | `6a11f450c9348ada` `SELECT games.season, games.game_type, coalesce(team_eras.abbreviation, teams.abbreviation) AS coalesce_1 FROM player_...` | `player-open.statement.0cf06e207f` |
| 159 | 6.69 | 2.23 | estimated | `records-top` | statement | `/events/records/holders` | `0dc1e9109d04e164` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.3bfe123857` |
| 160 | 6.67 | 0.67 | estimated | `home-guest-mobile` | statement | `/events/games/recent` | `0b240a80fb773534` `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` | `home-guest-mobile.statement.3232a05661` |
| 161 | 6.65 | 0.66 | estimated | `schedule-open` | statement | `/predictions/games` | `e04203d04d636374` `SELECT model_predictions.nba_game_id, prediction_models.key, model_predictions.home_win_prob, model_predictions.expec...` | `schedule-open.statement.341dcea911` |
| 162 | 6.56 | 2.19 | estimated | `player-open` | statement | `/events/players/{player_id}` | `b8edb9d1b985b5f2` `SELECT games.game_type, count(*) AS games_played, count(*) FILTER (WHERE player_game_stats.starter) AS games_started,...` | `player-open.statement.484ec4504b` |
| 163 | 6.55 | 1.31 | estimated | `player-ratings-open` | connection | `/notifications` |  | `player-ratings-open.connection.8fc22b9be4` |
| 164 | 6.53 | 1.31 | estimated | `rankings-open` | framework | `/notifications` |  | `rankings-open.framework.b1e8bc6114` |
| 165 | 6.52 | 1.3 | estimated | `player-ratings-open` | statement | `/notifications` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `player-ratings-open.statement.4549049104` |
| 166 | 6.4 | 6.4 | estimated | `search-open` | statement | `/search/posts` | `e5d53d3f1e3d0138` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `search-open.statement.358502dbd7` |
| 167 | 6.33 | 0.63 | estimated | `schedule-open` | statement | `/predictions/games` | `9aae0dc9bc2a25db` `SELECT picks.id, picks.user_id, picks.nba_game_id, picks.season, picks.game_date, picks.picked_side, picks.picked_tea...` | `schedule-open.statement.f47f8f1552` |
| 168 | 6.33 | 1.27 | estimated | `rankings-open` | framework | `/users/me` |  | `rankings-open.framework.f7f3f0c20d` |
| 169 | 6.24 | 0.62 | estimated | `schedule-open` | statement | `/users/me` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `schedule-open.statement.e5ff5bf0a3` |
| 170 | 6.18 | 0.62 | estimated | `home-guest-cold` | statement | `/feed` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `home-guest-cold.statement.053f1fffac` |
| 171 | 6.16 | 0.62 | estimated | `schedule-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `schedule-open.statement.ccb96f3e74` |
| 172 | 6.06 | 1.21 | estimated | `season-open` | statement | `/events/seasons/{season}/standings` | `3891ad9204a8fc67` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `season-open.statement.cee5e6c5c6` |
| 173 | 5.95 | 0.6 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `060ffb3ecbf439d6` `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` | `pick-make.statement.bb37b2d144` |
| 174 | 5.95 | 0.6 | estimated | `schedule-open` | statement | `/predictions/games` | `fb7b7ef90560867e` `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` | `schedule-open.statement.d0bfd5d20c` |
| 175 | 5.91 | 0.59 | estimated | `schedule-open` | statement | `/users/me` | `7990830da09eac0c` `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower_user...` | `schedule-open.statement.5a4fa73f51` |
| 176 | 5.88 | 1.96 | estimated | `records-top` | statement | `/events/records/holders` | `2ebcc751821c2b19` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.4625e5a2fa` |
| 177 | 5.77 | 0.58 | estimated | `home-user` | statement | `/feed` | `14fee08409f2402f` `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` | `home-user.statement.ef3461b493` |
| 178 | 5.76 | 1.92 | estimated | `player-open` | framework | `/events/players/{player_id}` |  | `player-open.framework.c762b0f8dc` |
| 179 | 5.6 | 1.87 | estimated | `game-open` | network | `/predictions/games/{nba_game_id}` |  | `game-open.network.f9f71d216f` |
| 180 | 5.56 | 1.11 | estimated | `rankings-open` | framework | `/predictions/model` |  | `rankings-open.framework.6349ee01d6` |
| 181 | 5.46 | 1.82 | estimated | `player-open` | statement | `/events/players/{player_id}` | `eb02e358a9ea613b` `SELECT games.season, games.game_type, count(*) AS games_played, count(*) FILTER (WHERE player_game_stats.starter) AS ...` | `player-open.statement.6aa5d17f64` |
| 182 | 5.38 | 1.79 | estimated | `records-top` | statement | `/events/records/holders` | `f036a7065b650b1c` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.13a35bbb98` |
| 183 | 5.37 | 0.54 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `4804884ecd6b7bae` `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` | `pick-make.statement.8c961ea734` |
| 184 | 5.34 | 1.07 | estimated | `player-ratings-open` | handler | `/users/me` |  | `player-ratings-open.handler.b7f766318b` |
| 185 | 5.27 | 0.53 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `becce2e7014b7977` `SELECT count(*) FROM picks WHERE user_id = %(user_id)s AND updated_at > now() - interval ?` | `pick-make.statement.b8b275b721` |
| 186 | 5.2 | 0.52 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `pick-make.statement.2d25071461` |
| 187 | 4.94 | 0.99 | estimated | `season-open` | handler | `/events/teams` |  | `season-open.handler.a32ae961bc` |
| 188 | 4.93 | 1.64 | estimated | `records-top` | statement | `/events/records/holders` | `bbddb12ccfc080b9` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.a66ed49f69` |
| 189 | 4.9 | 4.9 | estimated | `api-feed-user` | handler | `/feed` |  | `api-feed-user.handler.48453598b6` |
| 190 | 4.86 | 4.86 | estimated | `post-like` | handler | `/posts/{post_id}/like` |  | `post-like.handler.bb32f9ab59` |
| 191 | 4.75 | 1.58 | derived | `records-top` | network | `static:image` |  | `records-top.network.8eb2712511` |
| 192 | 4.7 | 4.7 | estimated | `post-create` | framework | `/posts` |  | `post-create.framework.1d04427808` |
| 193 | 4.67 | 0.47 | estimated | `home-user` | statement | `/feed` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `home-user.statement.2ae0768d69` |
| 194 | 4.65 | 0.47 | estimated | `home-guest-cold` | statement | `/feed` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `home-guest-cold.statement.b79872e049` |
| 195 | 4.64 | 1.55 | estimated | `player-open` | framework | `/predictions/model` |  | `player-open.framework.c5ce0f92bb` |
| 196 | 4.61 | 0.46 | estimated | `schedule-open` | statement | `/predictions/games` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `schedule-open.statement.a0c5751e1d` |
| 197 | 4.58 | 0.46 | estimated | `home-guest-cold` | statement | `/feed` | `378e51a3f03797fb` `SELECT posts.id FROM posts WHERE posts.id IN (...) AND posts.deleted_at IS NOT NULL` | `home-guest-cold.statement.70cb4e42b5` |
| 198 | 4.57 | 0.46 | estimated | `schedule-open` | statement | `/predictions/games` | `4ed1f1c6e4e171aa` `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` | `schedule-open.statement.6b6d337a09` |
| 199 | 4.51 | 1.5 | estimated | `game-open` | framework | `/predictions/model` |  | `game-open.framework.b62db722b4` |
| 200 | 4.44 | 0.89 | estimated | `player-ratings-open` | connection | `/users/me` |  | `player-ratings-open.connection.8400ef9de7` |
| 201 | 4.43 | 0.44 | estimated | `home-user` | statement | `/feed` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `home-user.statement.5dded6b72d` |
| 202 | 4.42 | 1.48 | estimated | `game-open` | framework | `/predictions/games/{nba_game_id}` |  | `game-open.framework.cdc8b51996` |
| 203 | 4.38 | 0.88 | estimated | `player-ratings-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `player-ratings-open.statement.ade4dd4178` |
| 204 | 4.3 | 0.43 | estimated | `home-guest-cold` | statement | `/feed` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `home-guest-cold.statement.bb20a755e4` |
| 205 | 4.27 | 4.27 | estimated | `search-open` | framework | `/search/posts` |  | `search-open.framework.6daca5d74a` |
| 206 | 4.19 | 0.42 | estimated | `schedule-open` | statement | `/predictions/games` | `775c69aaffc6ebef` `SELECT (EXISTS (SELECT * FROM games WHERE games.season = %(season_1)s::VARCHAR)) OR (EXISTS (SELECT * FROM scheduled_...` | `schedule-open.statement.7d788822c6` |
| 207 | 4.17 | 0.42 | estimated | `home-user` | statement | `/feed` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `home-user.statement.82cad963a5` |
| 208 | 4.14 | 1.38 | estimated | `records-top` | statement | `/events/records/holders` | `1efa8784f23c8fa6` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.c53f2f4e48` |
| 209 | 4.09 | 0.82 | estimated | `player-ratings-open` | statement | `/users/me` | `3a4b47fec37a2fc7` `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` | `player-ratings-open.statement.4d6b9b5b5c` |
| 210 | 4.05 | 0.41 | estimated | `home-guest-cold` | statement | `/feed` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `home-guest-cold.statement.7e69440b91` |
| 211 | 4.05 | 1.35 | estimated | `game-open` | framework | `/events/games/{game_id}` |  | `game-open.framework.428243ee26` |
| 212 | 3.98 | 0.4 | estimated | `schedule-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `schedule-open.statement.2ab7c58c9c` |
| 213 | 3.94 | 0.39 | estimated | `home-guest-cold` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `home-guest-cold.statement.96b1dbb4d7` |
| 214 | 3.94 | 3.94 | estimated | `post-like` | network | `/feed` |  | `post-like.network.f66b36a737` |
| 215 | 3.91 | 0.39 | estimated | `schedule-open` | statement | `/predictions/games` | `04d04023c90f7f3e` `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` | `schedule-open.statement.08f86c566d` |
| 216 | 3.85 | 0.38 | estimated | `home-guest-cold` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `home-guest-cold.statement.247c8866b2` |
| 217 | 3.83 | 0.77 | estimated | `season-open` | statement | `/events/seasons/{season}/standings` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `season-open.statement.058a9fd25b` |
| 218 | 3.82 | 0.38 | estimated | `schedule-open` | statement | `/users/me` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `schedule-open.statement.73c4918043` |
| 219 | 3.79 | 0.38 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `d4a8ab549f980851` `SELECT model_predictions.id, model_predictions.home_win_prob FROM model_predictions JOIN prediction_models ON predict...` | `pick-make.statement.b2ccd0fcd3` |
| 220 | 3.72 | 3.72 | estimated | `post-create` | network | `/posts` |  | `post-create.network.a22fd3ee53` |
| 221 | 3.71 | 0.37 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `pick-make.statement.c9d76724d0` |
| 222 | 3.68 | 1.23 | estimated | `records-top` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `records-top.statement.ca087099b4` |
| 223 | 3.65 | 3.65 | estimated | `post-like` | framework | `/posts/{post_id}/like` |  | `post-like.framework.942a543db5` |
| 224 | 3.6 | 0.72 | estimated | `rankings-open` | statement | `/predictions/leaderboards` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `rankings-open.statement.197f0eb79d` |
| 225 | 3.55 | 3.55 | estimated | `api-search-posts` | handler | `/search/posts` |  | `api-search-posts.handler.96a5802521` |
| 226 | 3.47 | 3.47 | estimated | `post-create` | handler | `/posts` |  | `post-create.handler.e2dbce8e18` |
| 227 | 3.47 | 0.35 | estimated | `schedule-open` | statement | `/predictions/games` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `schedule-open.statement.d882b11880` |
| 228 | 3.43 | 0.34 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `8dbbbdbadd5eae29` `SELECT pg_advisory_xact_lock(hashtextextended(%(key)s, ?))` | `pick-make.statement.d55f989745` |
| 229 | 3.4 | 1.13 | derived | `player-open` | network | `/ratings/players/{player_id}` |  | `player-open.network.da843c7cc7` |
| 230 | 3.39 | 0.34 | estimated | `home-user` | statement | `/feed` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `home-user.statement.ec134587b8` |
| 231 | 3.37 | 3.37 | derived | `post-like` | browser |  |  | `post-like.browser.d68b9792eb` |
| 232 | 3.29 | 3.29 | estimated | `api-feed-guest` | handler | `/feed` |  | `api-feed-guest.handler.7f3f9d8b25` |
| 233 | 3.29 | 0.33 | estimated | `home-guest-cold` | connection | `/feed` |  | `home-guest-cold.connection.605730b51b` |
| 234 | 3.28 | 3.28 | estimated | `thread-open` | network | `/feed` |  | `thread-open.network.e4dcc77d92` |
| 235 | 3.24 | 0.65 | estimated | `player-ratings-open` | handler | `/notifications` |  | `player-ratings-open.handler.7875aea7f6` |
| 236 | 3.22 | 3.22 | estimated | `post-like` | network | `/posts/{post_id}/like` |  | `post-like.network.5f9e750b28` |
| 237 | 3.19 | 0.64 | estimated | `season-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `season-open.statement.08e3970dd9` |
| 238 | 3.18 | 0.32 | estimated | `schedule-open` | statement | `/predictions/games` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `schedule-open.statement.d32ee10602` |
| 239 | 3.17 | 3.17 | estimated | `api-leaderboard` | handler | `/predictions/leaderboards` |  | `api-leaderboard.handler.110def1f6c` |
| 240 | 3.12 | 0.62 | estimated | `season-open` | statement | `/events/seasons/{season}/standings` | `f0bbfd47dcb03c96` `SELECT EXISTS (SELECT * FROM games WHERE games.season = %(season_1)s::VARCHAR) AS anon_1` | `season-open.statement.1aa9186cf5` |
| 241 | 3.1 | 0.31 | estimated | `schedule-open` | statement | `/users/me` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `schedule-open.statement.1c78458fcf` |
| 242 | 3.08 | 1.03 | derived | `player-open` | network | `static:image` |  | `player-open.network.2199389631` |
| 243 | 3.06 | 0.31 | estimated | `schedule-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `schedule-open.statement.eca5b29f73` |
| 244 | 3.03 | 1.01 | estimated | `feed-more` | statement | `/feed` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `feed-more.statement.9d6564a32f` |
| 245 | 3.01 | 0.6 | estimated | `player-ratings-open` | statement | `/users/me` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `player-ratings-open.statement.6cb39769c7` |
| 246 | 2.99 | 0.3 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `pick-make.statement.2802759f99` |
| 247 | 2.97 | 2.97 | estimated | `post-like` | framework | `/feed` |  | `post-like.framework.f0254fa548` |
| 248 | 2.94 | 0.29 | estimated | `home-guest-mobile` | statement | `/events/games/recent` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `home-guest-mobile.statement.8740f6a4eb` |
| 249 | 2.93 | 2.93 | estimated | `api-feed-user` | framework | `/feed` |  | `api-feed-user.framework.eb23785e00` |
| 250 | 2.92 | 0.29 | estimated | `schedule-open` | connection | `/predictions/model` |  | `schedule-open.connection.0755e273d5` |
| 251 | 2.91 | 0.29 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `pick-make.statement.10bca5c0ac` |
| 252 | 2.81 | 0.94 | estimated | `records-top` | connection | `/predictions/model` |  | `records-top.connection.620a21a670` |
| 253 | 2.79 | 2.79 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `fa02c80d4116816b` `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = %(status_1)s::VARCHAR) AS won, co...` | `api-leaderboard.statement.c5d0647bde` |
| 254 | 2.73 | 0.27 | estimated | `home-user` | statement | `/feed` | `fce1a5cdc0a70bb9` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `home-user.statement.8f3d30f14f` |
| 255 | 2.71 | 2.71 | estimated | `api-leaderboard` | framework | `/predictions/leaderboards` |  | `api-leaderboard.framework.868e15c3c9` |
| 256 | 2.67 | 0.53 | estimated | `player-ratings-open` | statement | `/users/me` | `7990830da09eac0c` `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower_user...` | `player-ratings-open.statement.738a0ed26d` |
| 257 | 2.61 | 0.52 | estimated | `rankings-open` | connection | `/predictions/model` |  | `rankings-open.connection.cddaa9c966` |
| 258 | 2.59 | 0.26 | estimated | `home-user` | connection | `/feed` |  | `home-user.connection.7bd138f2ba` |
| 259 | 2.55 | 0.26 | estimated | `home-guest-cold` | connection | `/predictions/model` |  | `home-guest-cold.connection.665ab567a3` |
| 260 | 2.54 | 0.51 | estimated | `rankings-open` | statement | `/users/me` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `rankings-open.statement.bcba32b1e7` |
| 261 | 2.54 | 0.84 | estimated | `records-top` | handler | `/events/records` |  | `records-top.handler.616ff27f21` |
| 262 | 2.44 | 0.24 | estimated | `home-guest-mobile` | connection | `/events/games/recent` |  | `home-guest-mobile.connection.15bf966476` |
| 263 | 2.36 | 0.47 | estimated | `season-open` | connection | `/events/teams` |  | `season-open.connection.5d68b04b40` |
| 264 | 2.35 | 0.24 | estimated | `home-user` | statement | `/feed` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `home-user.statement.d03fccc046` |
| 265 | 2.34 | 0.23 | estimated | `home-user` | statement | `/feed` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `home-user.statement.91ea08c40c` |
| 266 | 2.33 | 0.23 | estimated | `schedule-open` | connection | `/predictions/games` |  | `schedule-open.connection.6edc05fb49` |
| 267 | 2.32 | 2.32 | estimated | `api-search-posts` | statement | `/search/posts` | `e5d53d3f1e3d0138` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `api-search-posts.statement.089c0f8151` |
| 268 | 2.29 | 0.76 | estimated | `game-open` | statement | `/predictions/games/{nba_game_id}` | `060ffb3ecbf439d6` `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` | `game-open.statement.58fdf9a2e6` |
| 269 | 2.27 | 0.45 | estimated | `player-ratings-open` | framework | `/ratings/players` |  | `player-ratings-open.framework.eeed0f97a0` |
| 270 | 2.12 | 0.71 | estimated | `game-open` | statement | `/events/games/{game_id}` | `1fb0b2c89c24a00b` `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` | `game-open.statement.9b8ccc86a9` |
| 271 | 2.08 | 0.21 | estimated | `home-user` | statement | `/feed` | `378e51a3f03797fb` `SELECT posts.id FROM posts WHERE posts.id IN (...) AND posts.deleted_at IS NOT NULL` | `home-user.statement.3a6ff521f6` |
| 272 | 2.08 | 0.69 | estimated | `game-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `game-open.statement.7458410aee` |
| 273 | 2.02 | 0.2 | estimated | `schedule-open` | connection | `/users/me` |  | `schedule-open.connection.1a5876ac15` |
| 274 | 1.99 | 0.4 | estimated | `season-open` | statement | `/events/teams` | `f410dd8a150240c1` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url ...` | `season-open.statement.1af00d7d2e` |
| 275 | 1.98 | 0.4 | estimated | `season-open` | connection | `/events/seasons/{season}/standings` |  | `season-open.connection.2b0ec6c647` |
| 276 | 1.97 | 1.97 | estimated | `thread-open` | framework | `/feed` |  | `thread-open.framework.bf0bd324a2` |
| 277 | 1.96 | 0.39 | estimated | `player-ratings-open` | statement | `/notifications` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `player-ratings-open.statement.f6eb3083b4` |
| 278 | 1.94 | 0.39 | estimated | `season-open` | network | `/events/seasons/{season}/champion` |  | `season-open.network.3e06c27f9e` |
| 279 | 1.91 | 0.64 | estimated | `records-top` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `records-top.statement.76b918a092` |
| 280 | 1.88 | 0.19 | estimated | `schedule-open` | statement | `/predictions/games` | `2685d46490744f3f` `SELECT now()` | `schedule-open.statement.aad09907cd` |
| 281 | 1.87 | 0.19 | estimated | `home-guest-mobile` | statement | `/events/games/recent` | `f410dd8a150240c1` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url ...` | `home-guest-mobile.statement.d837bedfa7` |
| 282 | 1.85 | 0.37 | estimated | `player-ratings-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `player-ratings-open.statement.a3df756f86` |
| 283 | 1.84 | 0.37 | estimated | `player-ratings-open` | statement | `/notifications` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `player-ratings-open.statement.a42fe1b27c` |
| 284 | 1.83 | 0.61 | estimated | `player-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `player-open.statement.e0303c5d93` |
| 285 | 1.81 | 0.18 | estimated | `home-user` | statement | `/feed` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `home-user.statement.58eed4d411` |
| 286 | 1.78 | 0.36 | estimated | `player-ratings-open` | connection | `/predictions/model` |  | `player-ratings-open.connection.6d4ff64b05` |
| 287 | 1.78 | 1.78 | estimated | `post-like` | statement | `/posts/{post_id}/like` | `a823b1462d20a2c2` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `post-like.statement.68c7e2a78e` |
| 288 | 1.75 | 1.75 | estimated | `post-create` | statement | `/posts` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `post-create.statement.b7ee79556f` |
| 289 | 1.71 | 0.34 | estimated | `rankings-open` | statement | `/predictions/leaderboards` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `rankings-open.statement.a965e26f5b` |
| 290 | 1.71 | 0.17 | estimated | `pick-make` | connection | `/predictions/picks/{nba_game_id}` |  | `pick-make.connection.008e3208c0` |
| 291 | 1.69 | 1.69 | estimated | `post-like` | handler | `/feed` |  | `post-like.handler.ea581a041d` |
| 292 | 1.65 | 0.17 | estimated | `schedule-open` | network | `/events/seasons/{season}/schedule` |  | `schedule-open.network.a36d91e8ae` |
| 293 | 1.65 | 0.55 | estimated | `feed-more` | statement | `/feed` | `669ef55f2d330f96` `SELECT games.id FROM games WHERE games.home_team_id = %(home_team_id_1)s::BIGINT OR games.away_team_id = %(away_team_...` | `feed-more.statement.f8a3105a24` |
| 294 | 1.63 | 0.54 | estimated | `records-top` | statement | `/events/records` | `3959cad6984cba5e` `SELECT min(games.season) AS min_1, max(games.season) AS max_1 FROM games` | `records-top.statement.4be1dfb357` |
| 295 | 1.62 | 0.16 | estimated | `home-user` | statement | `/feed` | `ef717d1053f74217` `SELECT post_likes.post_id FROM post_likes WHERE post_likes.user_id = %(user_id_1)s::BIGINT AND post_likes.post_id IN ...` | `home-user.statement.c97f0cf92a` |
| 296 | 1.61 | 0.54 | estimated | `feed-more` | statement | `/feed` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `feed-more.statement.43b86bab4e` |
| 297 | 1.6 | 0.53 | estimated | `feed-more` | statement | `/feed` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `feed-more.statement.294cb0199d` |
| 298 | 1.6 | 0.32 | estimated | `player-ratings-open` | statement | `/users/me` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `player-ratings-open.statement.b82326522c` |
| 299 | 1.6 | 0.32 | estimated | `player-ratings-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `player-ratings-open.statement.8cbedbf4ef` |
| 300 | 1.57 | 0.52 | estimated | `feed-more` | statement | `/feed` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `feed-more.statement.9ec3544f1c` |
| 301 | 1.55 | 0.31 | estimated | `player-ratings-open` | statement | `/notifications` | `603486c8fd217c25` `SELECT notifications.id, notifications.recipient_user_id, notifications.type, notifications.actor_user_id, notificati...` | `player-ratings-open.statement.371c601a66` |
| 302 | 1.55 | 0.31 | estimated | `season-open` | connection | `/predictions/model` |  | `season-open.connection.69f0f3db7a` |
| 303 | 1.51 | 0.3 | estimated | `player-ratings-open` | statement | `/users/me` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `player-ratings-open.statement.6e790eee8a` |
| 304 | 1.49 | 1.49 | estimated | `api-search-posts` | framework | `/search/posts` |  | `api-search-posts.framework.b77cd74999` |
| 305 | 1.49 | 0.3 | estimated | `rankings-open` | statement | `/predictions/leaderboards` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `rankings-open.statement.59503d5aed` |
| 306 | 1.48 | 0.49 | estimated | `records-top` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `records-top.statement.5ab5351a04` |
| 307 | 1.43 | 0.29 | estimated | `rankings-open` | connection | `/users/me` |  | `rankings-open.connection.af3f3edfab` |
| 308 | 1.42 | 0.47 | estimated | `feed-more` | statement | `/feed` | `14fee08409f2402f` `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` | `feed-more.statement.1962780bf2` |
| 309 | 1.41 | 0.47 | estimated | `game-open` | statement | `/predictions/games/{nba_game_id}` | `d7bd6b6aa33102a5` `SELECT picks.nba_game_id, count(*) FILTER (WHERE picks.picked_side = %(picked_side_1)s::VARCHAR) AS anon_1, count(*) ...` | `game-open.statement.451ab2d03d` |
| 310 | 1.38 | 1.38 | estimated | `post-like` | statement | `/posts/{post_id}/like` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `post-like.statement.d124b975a4` |
| 311 | 1.37 | 0.46 | estimated | `player-open` | statement | `/events/players/{player_id}` | `78af02737dc92579` `SELECT players.id, players.nba_person_id, players.first_name, players.last_name, players.birth_date, players.height_i...` | `player-open.statement.8371d9b4e6` |
| 312 | 1.37 | 0.46 | estimated | `game-open` | statement | `/predictions/games/{nba_game_id}` | `e04203d04d636374` `SELECT model_predictions.nba_game_id, prediction_models.key, model_predictions.home_win_prob, model_predictions.expec...` | `game-open.statement.d94c14d1d3` |
| 313 | 1.36 | 0.27 | estimated | `season-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `season-open.statement.78699788ca` |
| 314 | 1.36 | 0.45 | estimated | `game-open` | statement | `/predictions/games/{nba_game_id}` | `a2ebfda64b15affe` `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` | `game-open.statement.211468fda0` |
| 315 | 1.33 | 0.27 | estimated | `rankings-open` | connection | `/predictions/leaderboards` |  | `rankings-open.connection.588b9fbef5` |
| 316 | 1.29 | 0.43 | estimated | `game-open` | statement | `/predictions/games/{nba_game_id}` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `game-open.statement.ef788f6a63` |
| 317 | 1.24 | 0.25 | estimated | `rankings-open` | statement | `/predictions/leaderboards` | `4ed1f1c6e4e171aa` `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` | `rankings-open.statement.5c33a8acfb` |
| 318 | 1.23 | 0.41 | estimated | `feed-more` | statement | `/feed` | `fce1a5cdc0a70bb9` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `feed-more.statement.778ae21ccb` |
| 319 | 1.2 | 0.24 | estimated | `season-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `season-open.statement.c0ea220afc` |
| 320 | 1.2 | 1.2 | estimated | `api-feed-guest` | framework | `/feed` |  | `api-feed-guest.framework.39341ec18a` |
| 321 | 1.17 | 0.39 | estimated | `player-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `player-open.statement.a76b71b2f9` |
| 322 | 1.14 | 0.38 | estimated | `game-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `game-open.statement.e97c5c75d5` |
| 323 | 1.14 | 1.14 | estimated | `search-open` | statement | `/search/posts` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `search-open.statement.c3c731e9a1` |
| 324 | 1.12 | 1.12 | estimated | `api-feed-user` | network | `/feed` |  | `api-feed-user.network.29e75b16b2` |
| 325 | 1.05 | 0.21 | estimated | `season-open` | network | `/events/seasons` |  | `season-open.network.40dfc68aa0` |
| 326 | 1.04 | 0.35 | estimated | `feed-more` | statement | `/feed` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `feed-more.statement.b6f7b476a5` |
| 327 | 1.04 | 0.35 | estimated | `records-top` | connection | `/events/records/holders` |  | `records-top.connection.085992517c` |
| 328 | 1.01 | 0.34 | estimated | `game-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `game-open.statement.05d0058638` |
| 329 | 0.96 | 0.32 | estimated | `records-top` | connection | `/events/records` |  | `records-top.connection.50452ae54d` |
| 330 | 0.95 | 0.32 | estimated | `player-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `player-open.statement.ecbeb79727` |
| 331 | 0.95 | 0.32 | estimated | `feed-more` | statement | `/feed` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `feed-more.statement.b70791e71d` |
| 332 | 0.95 | 0.32 | estimated | `feed-more` | statement | `/feed` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `feed-more.statement.2cee0d5f4e` |
| 333 | 0.95 | 0.95 | estimated | `api-feed-user` | statement | `/feed` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-feed-user.statement.fb86892734` |
| 334 | 0.93 | 0.31 | estimated | `game-open` | statement | `/events/games/{game_id}` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `game-open.statement.77b1504557` |
| 335 | 0.92 | 0.31 | estimated | `feed-more` | statement | `/feed` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `feed-more.statement.f8699d093a` |
| 336 | 0.92 | 0.92 | estimated | `search-open` | network | `/search/accounts` |  | `search-open.network.de1a1af6d0` |
| 337 | 0.9 | 0.3 | estimated | `player-open` | connection | `/events/players/{player_id}` |  | `player-open.connection.7c22003a34` |
| 338 | 0.9 | 0.3 | estimated | `feed-more` | statement | `/feed` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `feed-more.statement.f351a64729` |
| 339 | 0.88 | 0.88 | estimated | `api-feed-guest` | statement | `/feed` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-feed-guest.statement.bd512dbde0` |
| 340 | 0.85 | 0.28 | estimated | `game-open` | connection | `/predictions/model` |  | `game-open.connection.f03f92fca6` |
| 341 | 0.83 | 0.28 | estimated | `feed-more` | statement | `/feed` | `ef717d1053f74217` `SELECT post_likes.post_id FROM post_likes WHERE post_likes.user_id = %(user_id_1)s::BIGINT AND post_likes.post_id IN ...` | `feed-more.statement.ee50ec910a` |
| 342 | 0.81 | 0.81 | estimated | `api-feed-guest` | network | `/feed` |  | `api-feed-guest.network.42c60f7cc3` |
| 343 | 0.8 | 0.27 | estimated | `player-open` | connection | `/predictions/model` |  | `player-open.connection.12b4bd2cdc` |
| 344 | 0.8 | 0.8 | estimated | `search-open` | statement | `/search/posts` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `search-open.statement.4adb026731` |
| 345 | 0.79 | 0.79 | estimated | `api-leaderboard` | network | `/predictions/leaderboards` |  | `api-leaderboard.network.0b7f87ac58` |
| 346 | 0.77 | 0.26 | estimated | `feed-more` | connection | `/feed` |  | `feed-more.connection.01514507cc` |
| 347 | 0.76 | 0.76 | estimated | `api-search-posts` | network | `/search/posts` |  | `api-search-posts.network.e16ad11b31` |
| 348 | 0.74 | 0.74 | estimated | `post-like` | statement | `/feed` | `669ef55f2d330f96` `SELECT games.id FROM games WHERE games.home_team_id = %(home_team_id_1)s::BIGINT OR games.away_team_id = %(away_team_...` | `post-like.statement.122961dbf5` |
| 349 | 0.74 | 0.25 | estimated | `game-open` | statement | `/predictions/games/{nba_game_id}` | `4ed1f1c6e4e171aa` `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` | `game-open.statement.1e9938c3db` |
| 350 | 0.72 | 0.72 | estimated | `search-open` | statement | `/search/posts` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `search-open.statement.298f334b21` |
| 351 | 0.69 | 0.23 | estimated | `game-open` | connection | `/predictions/games/{nba_game_id}` |  | `game-open.connection.3f79cdcb3c` |
| 352 | 0.67 | 0.22 | estimated | `game-open` | connection | `/events/games/{game_id}` |  | `game-open.connection.eb9340fa5f` |
| 353 | 0.65 | 0.65 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-leaderboard.statement.35d28171a1` |
| 354 | 0.59 | 0.2 | estimated | `game-open` | statement | `/predictions/games/{nba_game_id}` | `2685d46490744f3f` `SELECT now()` | `game-open.statement.d8ae949726` |
| 355 | 0.58 | 0.58 | estimated | `search-open` | statement | `/search/posts` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `search-open.statement.2cd5a3096f` |
| 356 | 0.57 | 0.57 | estimated | `api-feed-guest` | statement | `/feed` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `api-feed-guest.statement.43d7650bc3` |
| 357 | 0.56 | 0.56 | estimated | `thread-open` | handler | `/feed` |  | `thread-open.handler.0733778582` |
| 358 | 0.54 | 0.54 | estimated | `api-feed-guest` | statement | `/feed` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `api-feed-guest.statement.f4d5feaf0b` |
| 359 | 0.53 | 0.53 | estimated | `post-like` | statement | `/feed` | `14fee08409f2402f` `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` | `post-like.statement.b82e6b0671` |
| 360 | 0.52 | 0.52 | estimated | `post-create` | statement | `/posts` | `8a76ac3d7494247c` `INSERT INTO posts (author_id, text, is_reply, parent_post_id, is_repost, original_post_id, reported, deleted_at, link...` | `post-create.statement.05fb1ce03e` |
| 361 | 0.49 | 0.49 | estimated | `api-search-posts` | statement | `/search/posts` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `api-search-posts.statement.07637b926d` |
| 362 | 0.49 | 0.49 | estimated | `api-search-posts` | statement | `/search/posts` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-search-posts.statement.2d7385a562` |
| 363 | 0.47 | 0.47 | estimated | `post-create` | statement | `/posts` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `post-create.statement.7bd5eb5383` |
| 364 | 0.47 | 0.47 | estimated | `post-like` | statement | `/posts/{post_id}/like` | `3b121db43112366e` `SELECT count(*) AS count_1 FROM post_likes WHERE post_likes.post_id = %(post_id_1)s::BIGINT AND (post_likes.created_a...` | `post-like.statement.9abb0d4197` |
| 365 | 0.46 | 0.46 | estimated | `post-like` | statement | `/feed` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `post-like.statement.6bd4de034d` |
| 366 | 0.46 | 0.46 | estimated | `search-open` | connection | `/search/posts` |  | `search-open.connection.b322129984` |
| 367 | 0.45 | 0.45 | estimated | `api-search-posts` | statement | `/search/posts` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `api-search-posts.statement.96e71df5c9` |
| 368 | 0.44 | 0.44 | estimated | `api-feed-user` | statement | `/feed` | `669ef55f2d330f96` `SELECT games.id FROM games WHERE games.home_team_id = %(home_team_id_1)s::BIGINT OR games.away_team_id = %(away_team_...` | `api-feed-user.statement.878457b427` |
| 369 | 0.44 | 0.44 | estimated | `api-feed-user` | statement | `/feed` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `api-feed-user.statement.9afd0ec380` |
| 370 | 0.44 | 0.44 | estimated | `search-open` | statement | `/search/posts` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `search-open.statement.5d46cd2494` |
| 371 | 0.43 | 0.43 | estimated | `api-feed-user` | statement | `/feed` | `fce1a5cdc0a70bb9` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `api-feed-user.statement.2046f6637f` |
| 372 | 0.42 | 0.42 | estimated | `post-like` | statement | `/posts/{post_id}/like` | `ad9048c01e1e744f` `INSERT INTO post_likes (user_id, post_id) VALUES (%(user_id)s::BIGINT, %(post_id)s::BIGINT) RETURNING post_likes.crea...` | `post-like.statement.790386cf77` |
| 373 | 0.41 | 0.41 | estimated | `api-feed-user` | statement | `/feed` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `api-feed-user.statement.da324c8782` |
| 374 | 0.41 | 0.41 | estimated | `post-create` | statement | `/posts` | `751bc5a1ecb2a49b` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `post-create.statement.d315d3256e` |
| 375 | 0.4 | 0.4 | estimated | `api-feed-user` | statement | `/feed` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `api-feed-user.statement.8205ce3616` |
| 376 | 0.4 | 0.4 | estimated | `api-feed-user` | statement | `/feed` | `14fee08409f2402f` `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` | `api-feed-user.statement.3483fdbeb6` |
| 377 | 0.39 | 0.39 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `api-leaderboard.statement.6015e0b376` |
| 378 | 0.36 | 0.36 | estimated | `post-like` | statement | `/posts/{post_id}/like` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `post-like.statement.4105666255` |
| 379 | 0.35 | 0.35 | estimated | `thread-open` | connection | `/feed` |  | `thread-open.connection.5f21c35f9d` |
| 380 | 0.35 | 0.35 | estimated | `search-open` | statement | `/search/posts` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `search-open.statement.9c3c42eeec` |
| 381 | 0.34 | 0.34 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `37539108e76eff86` `SELECT prediction_models.key, prediction_models.name, model_predictions.home_win_prob, model_predictions.home_won, co...` | `api-leaderboard.statement.23dbe61fc1` |
| 382 | 0.34 | 0.34 | estimated | `post-like` | connection | `/posts/{post_id}/like` |  | `post-like.connection.1b417e312f` |
| 383 | 0.34 | 0.34 | estimated | `post-create` | statement | `/posts` | `8f9b12610907b079` `SELECT count(*) FILTER (WHERE created_at > now() - interval ?), count(*) FROM posts WHERE author_id = %(author_id)s A...` | `post-create.statement.f3b2dbcc00` |
| 384 | 0.31 | 0.31 | estimated | `api-feed-guest` | statement | `/feed` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `api-feed-guest.statement.73e90e48bb` |
| 385 | 0.31 | 0.31 | estimated | `post-create` | statement | `/posts` | `5dacbfdc4e3f164f` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `post-create.statement.7bb9940216` |
| 386 | 0.3 | 0.3 | estimated | `api-feed-guest` | statement | `/feed` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `api-feed-guest.statement.281e2fe28e` |
| 387 | 0.29 | 0.29 | estimated | `api-search-posts` | statement | `/search/posts` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `api-search-posts.statement.3198f41ed4` |
| 388 | 0.29 | 0.29 | estimated | `post-create` | statement | `/posts` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `post-create.statement.aafb814483` |
| 389 | 0.28 | 0.28 | estimated | `post-like` | statement | `/posts/{post_id}/like` | `5dacbfdc4e3f164f` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `post-like.statement.a61d723ee7` |
| 390 | 0.28 | 0.28 | estimated | `post-create` | statement | `/posts` | `ec145ef4ade2e8ac` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `post-create.statement.ee2d67c8f0` |
| 391 | 0.28 | 0.28 | estimated | `api-search-posts` | statement | `/search/posts` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `api-search-posts.statement.01f0cfc454` |
| 392 | 0.27 | 0.27 | estimated | `api-feed-guest` | statement | `/feed` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `api-feed-guest.statement.1a264f3e7e` |
| 393 | 0.26 | 0.26 | estimated | `post-like` | statement | `/posts/{post_id}/like` | `ec145ef4ade2e8ac` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `post-like.statement.3ae9e0e316` |
| 394 | 0.26 | 0.26 | estimated | `post-like` | statement | `/posts/{post_id}/like` | `ab1661d0753ba43d` `SELECT post_likes.user_id, post_likes.post_id, post_likes.created_at FROM post_likes WHERE post_likes.user_id = %(use...` | `post-like.statement.eb76468eb3` |
| 395 | 0.25 | 0.25 | estimated | `api-feed-user` | statement | `/feed` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `api-feed-user.statement.dc567c43d0` |
| 396 | 0.24 | 0.24 | estimated | `post-create` | connection | `/posts` |  | `post-create.connection.cb74c19ed2` |
| 397 | 0.24 | 0.24 | estimated | `post-like` | statement | `/feed` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `post-like.statement.eccf060a05` |
| 398 | 0.24 | 0.24 | estimated | `api-feed-user` | statement | `/feed` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `api-feed-user.statement.e7b91a798d` |
| 399 | 0.24 | 0.24 | estimated | `api-search-posts` | statement | `/search/posts` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `api-search-posts.statement.a589e71ec3` |
| 400 | 0.23 | 0.23 | estimated | `post-like` | statement | `/feed` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `post-like.statement.ca481e33dc` |
| 401 | 0.23 | 0.23 | estimated | `post-like` | connection | `/feed` |  | `post-like.connection.61fb7cc19d` |
| 402 | 0.23 | 0.23 | estimated | `api-feed-user` | statement | `/feed` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `api-feed-user.statement.52a22213c2` |
| 403 | 0.22 | 0.22 | estimated | `post-like` | statement | `/posts/{post_id}/like` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `post-like.statement.0a5488f2a9` |
| 404 | 0.2 | 0.2 | estimated | `api-feed-user` | statement | `/feed` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-feed-user.statement.c557b8bd12` |
| 405 | 0.19 | 0.19 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `4ed1f1c6e4e171aa` `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` | `api-leaderboard.statement.e788b9cff5` |
| 406 | 0.18 | 0.18 | estimated | `api-feed-user` | statement | `/feed` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `api-feed-user.statement.0f59f83981` |
| 407 | 0.17 | 0.17 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `api-leaderboard.statement.d70bfc542d` |
| 408 | 0.17 | 0.17 | estimated | `api-feed-user` | statement | `/feed` | `ef717d1053f74217` `SELECT post_likes.post_id FROM post_likes WHERE post_likes.user_id = %(user_id_1)s::BIGINT AND post_likes.post_id IN ...` | `api-feed-user.statement.2d1e05d31e` |
| 409 | 0.16 | 0.16 | estimated | `api-feed-user` | connection | `/feed` |  | `api-feed-user.connection.e0291b7791` |
| 410 | 0.16 | 0.16 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-leaderboard.statement.6762d7648e` |
| 411 | 0.16 | 0.16 | estimated | `api-search-posts` | connection | `/search/posts` |  | `api-search-posts.connection.031e68ec9b` |
| 412 | 0.15 | 0.15 | estimated | `api-leaderboard` | connection | `/predictions/leaderboards` |  | `api-leaderboard.connection.57de0cc77e` |
| 413 | 0.14 | 0.14 | estimated | `api-feed-guest` | connection | `/feed` |  | `api-feed-guest.connection.24a8c84c79` |
| 414 | 0.02 | 0.02 | derived | `api-feed-user` | runner |  |  | `api-feed-user.runner.6b7ce36962` |
| 415 | 0.02 | 0.02 | derived | `api-feed-guest` | runner |  |  | `api-feed-guest.runner.0eb4375285` |
| 416 | 0.02 | 0.02 | derived | `api-search-posts` | runner |  |  | `api-search-posts.runner.2094c08aa9` |
| 417 | 0.02 | 0.02 | derived | `api-leaderboard` | runner |  |  | `api-leaderboard.runner.c74691b557` |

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
| `api-feed-guest` | 30 | 40.53 | 42.63 | 45.15 | 45.87 | measured | [waterfall-api-feed-guest.txt](waterfall-api-feed-guest.txt) |
| `api-feed-user` | 30 | 51.47 | 53.94 | 62.36 | 67.6 | measured | [waterfall-api-feed-user.txt](waterfall-api-feed-user.txt) |
| `api-leaderboard` | 30 | 10.9 | 11.54 | 13.21 | 14.28 | measured | [waterfall-api-leaderboard.txt](waterfall-api-leaderboard.txt) |
| `api-search-posts` | 30 | 9.9 | 10.52 | 11.58 | 12.57 | measured | [waterfall-api-search-posts.txt](waterfall-api-search-posts.txt) |
| `feed-more` | 5 | 97.66 | 100.82 | none (5 samples; p95 needs at least 20) | 109.89 | measured | [waterfall-feed-more.txt](waterfall-feed-more.txt) |
| `game-open` | 5 | 146.16 | 155.21 | none (5 samples; p95 needs at least 20) | 188.18 | measured | [waterfall-game-open.txt](waterfall-game-open.txt) |
| `home-guest-cold` | 5 | 184.45 | 189.69 | none (5 samples; p95 needs at least 20) | 212.47 | measured | [waterfall-home-guest-cold.txt](waterfall-home-guest-cold.txt) |
| `home-guest-mobile` | 3 | 1673 | 1677.32 | none (3 samples; p95 needs at least 20) | 1685.85 | measured | [waterfall-home-guest-mobile.txt](waterfall-home-guest-mobile.txt) |
| `home-user` | 5 | 198.3 | 198.93 | none (5 samples; p95 needs at least 20) | 245.99 | measured | [waterfall-home-user.txt](waterfall-home-user.txt) |
| `pick-make` | 3 | 50.53 | 51.78 | none (3 samples; p95 needs at least 20) | 54.3 | measured | [waterfall-pick-make.txt](waterfall-pick-make.txt) |
| `player-open` | 5 | 161.57 | 162.75 | none (5 samples; p95 needs at least 20) | 178.69 | measured | [waterfall-player-open.txt](waterfall-player-open.txt) |
| `player-ratings-open` | 5 | 197.51 | 205.41 | none (5 samples; p95 needs at least 20) | 252.57 | measured | [waterfall-player-ratings-open.txt](waterfall-player-ratings-open.txt) |
| `post-create` | 5 | 46.57 | 57.32 | none (5 samples; p95 needs at least 20) | 58.47 | measured | [waterfall-post-create.txt](waterfall-post-create.txt) |
| `post-like` | 5 | 70.8 | 73.64 | none (5 samples; p95 needs at least 20) | 80.13 | measured | [waterfall-post-like.txt](waterfall-post-like.txt) |
| `rankings-open` | 5 | 139.07 | 141.43 | none (5 samples; p95 needs at least 20) | 170.3 | measured | [waterfall-rankings-open.txt](waterfall-rankings-open.txt) |
| `records-top` | 5 | 244.69 | 258.71 | none (5 samples; p95 needs at least 20) | 376.82 | measured | [waterfall-records-top.txt](waterfall-records-top.txt) |
| `schedule-open` | 5 | 162.44 | 170.88 | none (5 samples; p95 needs at least 20) | 193.13 | measured | [waterfall-schedule-open.txt](waterfall-schedule-open.txt) |
| `search-open` | 5 | 162.94 | 169.49 | none (5 samples; p95 needs at least 20) | 187.55 | measured | [waterfall-search-open.txt](waterfall-search-open.txt) |
| `season-open` | 5 | 165.22 | 172.33 | none (5 samples; p95 needs at least 20) | 204.95 | measured | [waterfall-season-open.txt](waterfall-season-open.txt) |
| `thread-open` | 5 | 149.55 | 155.6 | none (5 samples; p95 needs at least 20) | 198.3 | measured | [waterfall-thread-open.txt](waterfall-thread-open.txt) |

## How the page loaded

Medians over the iterations, as the browser reported them. Layout shift has no unit: 0 means that nothing moved.

| Scenario | First byte ms | First content ms | Largest content ms | Layout shift | Long tasks ms | JavaScript bytes | All bytes | Kind |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `feed-more` | not reported | not reported | not reported | 0 | 0 | 0 | 3011 | measured |
| `game-open` | 5.3 | 120 | 168 | 0.0012 | 0 | 3420 | 7741 | measured |
| `home-guest-cold` | 5.3 | 168 | 204 | 0.0012 | 0 | 182222 | 213403 | measured |
| `home-guest-mobile` | 153.5 | 1212 | 1228 | 0.0136 | 0 | 182222 | 217790 | measured |
| `home-user` | 4.6 | 128 | 212 | 0.0015 | 0 | 3240 | 11179 | measured |
| `pick-make` | not reported | not reported | not reported | 0 | 0 | 0 | 487 | measured |
| `player-open` | 5.9 | 120 | 168 | 0.0012 | 0 | 3420 | 44865 | measured |
| `player-ratings-open` | 4.8 | 156 | 196 | 0.0015 | 0 | 193994 | 237512 | measured |
| `post-create` | not reported | not reported | not reported | 0 | 0 | 0 | 435 | measured |
| `post-like` | not reported | not reported | not reported | 0 | 0 | 0 | 3224 | measured |
| `rankings-open` | 4.9 | 120 | 140 | 0.0015 | 0 | 3420 | 17667 | measured |
| `records-top` | 6.1 | 148 | 208 | 0.0012 | 0 | 203414 | 292190 | measured |
| `schedule-open` | 4.1 | 124 | 184 | 0.0012 | 0 | 3240 | 47504 | measured |
| `search-open` | 6 | 112 | 148 | 0.0419 | 0 | 2520 | 17857 | measured |
| `season-open` | 4.7 | 124 | 160 | 0.0012 | 0 | 4140 | 22090 | measured |
| `thread-open` | 4.2 | 140 | 204 | 0.0455 | 0 | 2160 | 11692 | measured |

## Requests and their database statements

Statements and bytes are the largest seen in any single request, because a page can load different content each time.

| Scenario | Route | Requests | Statements (derived) | Response bytes (measured) | Median ms (measured) |
| --- | --- | --- | --- | --- | --- |
| `api-feed-guest` | `/feed` | 30 | 9 | 3976 | 42.61 |
| `api-feed-user` | `/feed` | 30 | 16 | 3439 | 53.91 |
| `api-leaderboard` | `/predictions/leaderboards` | 30 | 7 | 11296 | 11.52 |
| `api-search-posts` | `/search/posts` | 30 | 7 | 12680 | 10.5 |
| `feed-more` | `/feed` | 5 | 16 | 3429 | 63.52 |
| `game-open` | `/events/games/{game_id}` | 5 | 3 | 1253 | 9.82 |
| `game-open` | `/predictions/games/{nba_game_id}` | 5 | 7 | 241 | 12.8 |
| `game-open` | `/predictions/model` | 5 | 3 | 888 | 16.33 |
| `game-open` | `static:document` | 5 | not known (uninstrumented) | 6010 | 21.57 |
| `game-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 7.93 |
| `game-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 5.99 |
| `game-open` | `static:script` | 95 | not known (uninstrumented) | 427972 | 37.56 |
| `game-open` | `static:stylesheet` | 30 | not known (uninstrumented) | 36755 | 34.1 |
| `home-guest-cold` | `/feed` | 5 | 9 | 3401 | 143.44 |
| `home-guest-cold` | `/predictions/model` | 5 | 3 | 888 | 33.74 |
| `home-guest-cold` | `static:document` | 5 | not known (uninstrumented) | 6010 | 21.23 |
| `home-guest-cold` | `static:image` | 5 | not known (uninstrumented) | 11385 | 19.6 |
| `home-guest-cold` | `static:other` | 5 | not known (uninstrumented) | 2893 | 15.73 |
| `home-guest-cold` | `static:script` | 60 | not known (uninstrumented) | 427972 | 33.87 |
| `home-guest-cold` | `static:stylesheet` | 20 | not known (uninstrumented) | 36755 | 21.66 |
| `home-guest-mobile` | `/events/games/recent` | 3 | 4 | 1788 | 160.75 |
| `home-guest-mobile` | `/feed` | 6 | 9 | 3393 | 356.48 |
| `home-guest-mobile` | `/predictions/model` | 3 | 3 | 888 | 316.99 |
| `home-guest-mobile` | `static:document` | 3 | not known (uninstrumented) | 6010 | 172.17 |
| `home-guest-mobile` | `static:image` | 3 | not known (uninstrumented) | 11385 | 402.69 |
| `home-guest-mobile` | `static:other` | 3 | not known (uninstrumented) | 2893 | 335.91 |
| `home-guest-mobile` | `static:script` | 36 | not known (uninstrumented) | 427972 | 189.29 |
| `home-guest-mobile` | `static:stylesheet` | 12 | not known (uninstrumented) | 36755 | 184.12 |
| `home-user` | `/events/games/recent` | 5 | 4 | 1788 | 21.87 |
| `home-user` | `/feed` | 5 | 16 | 3435 | 81.81 |
| `home-user` | `/notifications` | 5 | 4 | 2 | 17.04 |
| `home-user` | `/predictions/model` | 5 | 3 | 888 | 23.33 |
| `home-user` | `/users/me` | 5 | 5 | 324 | 17.14 |
| `home-user` | `static:document` | 5 | not known (uninstrumented) | 6010 | 20.03 |
| `home-user` | `static:image` | 5 | not known (uninstrumented) | 11385 | 12.59 |
| `home-user` | `static:other` | 5 | not known (uninstrumented) | 2893 | 7.4 |
| `home-user` | `static:script` | 90 | not known (uninstrumented) | 427972 | 19.99 |
| `home-user` | `static:stylesheet` | 25 | not known (uninstrumented) | 36755 | 16.09 |
| `pick-make` | `/predictions/picks/{nba_game_id}` | 3 | 10 | 276 | 16.17 |
| `player-open` | `/events/players/{player_id}` | 5 | 4 | 2395 | 19.4 |
| `player-open` | `/events/players/{player_id}/games` | 5 | 3 | 36581 | 17.47 |
| `player-open` | `/predictions/model` | 5 | 3 | 888 | 15.84 |
| `player-open` | `/ratings/players/{player_id}` | 5 | not known (uninstrumented) | 283 | 1.24 |
| `player-open` | `static:document` | 5 | not known (uninstrumented) | 6010 | 21.59 |
| `player-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 8.07 |
| `player-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 5.54 |
| `player-open` | `static:script` | 95 | not known (uninstrumented) | 427972 | 31.68 |
| `player-open` | `static:stylesheet` | 20 | not known (uninstrumented) | 36755 | 23.13 |
| `player-ratings-open` | `/notifications` | 5 | 4 | 2 | 32.95 |
| `player-ratings-open` | `/predictions/model` | 5 | 3 | 888 | 21.43 |
| `player-ratings-open` | `/ratings/players` | 5 | 4 | 8202 | 19.84 |
| `player-ratings-open` | `/users/me` | 5 | 5 | 324 | 16.69 |
| `player-ratings-open` | `static:document` | 5 | not known (uninstrumented) | 6010 | 22.29 |
| `player-ratings-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 10.6 |
| `player-ratings-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 8.45 |
| `player-ratings-open` | `static:script` | 115 | not known (uninstrumented) | 427972 | 45.52 |
| `player-ratings-open` | `static:stylesheet` | 45 | not known (uninstrumented) | 36755 | 36.81 |
| `post-create` | `/posts` | 5 | 11 | 218 | 18 |
| `post-like` | `/feed` | 5 | 14 | 2884 | 69.7 |
| `post-like` | `/posts/{post_id}/like` | 5 | 12 | 0 | 17.49 |
| `rankings-open` | `/notifications` | 5 | 4 | 2 | 15.5 |
| `rankings-open` | `/predictions/leaderboards` | 5 | 7 | 11296 | 22.12 |
| `rankings-open` | `/predictions/model` | 5 | 3 | 888 | 15.5 |
| `rankings-open` | `/users/me` | 5 | 5 | 324 | 16.02 |
| `rankings-open` | `static:document` | 5 | not known (uninstrumented) | 6010 | 18.79 |
| `rankings-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 3 |
| `rankings-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 6.74 |
| `rankings-open` | `static:script` | 95 | not known (uninstrumented) | 427972 | 30.8 |
| `rankings-open` | `static:stylesheet` | 20 | not known (uninstrumented) | 36755 | 24.17 |
| `records-top` | `/events/records` | 5 | 1 | 39239 | 11.39 |
| `records-top` | `/events/records/holders` | 5 | 16 | 16808 | 71.52 |
| `records-top` | `/predictions/model` | 5 | 3 | 888 | 17.38 |
| `records-top` | `static:document` | 5 | not known (uninstrumented) | 6010 | 19.52 |
| `records-top` | `static:image` | 5 | not known (uninstrumented) | 11385 | 7.64 |
| `records-top` | `static:other` | 5 | not known (uninstrumented) | 2893 | 8.11 |
| `records-top` | `static:script` | 120 | not known (uninstrumented) | not known (uninstrumented) | 46 |
| `records-top` | `static:stylesheet` | 35 | not known (uninstrumented) | 36755 | 37.17 |
| `schedule-open` | `/events/seasons/{season}/schedule` | 5 | 5 | 37187 | 19.12 |
| `schedule-open` | `/notifications` | 5 | 4 | 2 | 17.29 |
| `schedule-open` | `/predictions/games` | 5 | 13 | 3786 | 26 |
| `schedule-open` | `/predictions/model` | 5 | 3 | 888 | 16.96 |
| `schedule-open` | `/users/me` | 5 | 5 | 324 | 15.09 |
| `schedule-open` | `static:document` | 5 | not known (uninstrumented) | 6010 | 19.43 |
| `schedule-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 3.01 |
| `schedule-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 5.52 |
| `schedule-open` | `static:script` | 90 | not known (uninstrumented) | 427972 | 34.01 |
| `schedule-open` | `static:stylesheet` | 25 | not known (uninstrumented) | 36755 | 28.95 |
| `search-open` | `/events/players` | 5 | 1 | 2 | 15.73 |
| `search-open` | `/predictions/model` | 5 | 3 | 888 | 20.62 |
| `search-open` | `/search/accounts` | 5 | 1 | 31 | 19.92 |
| `search-open` | `/search/posts` | 5 | 7 | 12680 | 29.66 |
| `search-open` | `static:document` | 5 | not known (uninstrumented) | 6010 | 19.45 |
| `search-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 6.68 |
| `search-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 10.18 |
| `search-open` | `static:script` | 70 | not known (uninstrumented) | 427972 | 16.71 |
| `search-open` | `static:stylesheet` | 20 | not known (uninstrumented) | 36755 | 13.04 |
| `season-open` | `/events/seasons` | 5 | 1 | 81 | 7.88 |
| `season-open` | `/events/seasons/{season}/champion` | 5 | 2 | 67 | 14.25 |
| `season-open` | `/events/seasons/{season}/standings` | 5 | 3 | 5695 | 15.53 |
| `season-open` | `/events/teams` | 5 | 1 | 8579 | 9.57 |
| `season-open` | `/predictions/model` | 5 | 3 | 888 | 17.08 |
| `season-open` | `/ratings/teams` | 5 | 1 | 27 | 14.28 |
| `season-open` | `static:document` | 5 | not known (uninstrumented) | 6010 | 17.96 |
| `season-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 8.36 |
| `season-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 5.64 |
| `season-open` | `static:script` | 115 | not known (uninstrumented) | 427972 | 36.6 |
| `season-open` | `static:stylesheet` | 35 | not known (uninstrumented) | 36755 | 32.78 |
| `thread-open` | `/events/games/recent` | 5 | 4 | 1788 | 17.23 |
| `thread-open` | `/feed` | 5 | 9 | 4005 | 69.66 |
| `thread-open` | `/feed/thread/{post_id}` | 5 | 11 | 1899 | 36.71 |
| `thread-open` | `/predictions/model` | 5 | 3 | 888 | 28.22 |
| `thread-open` | `static:document` | 5 | not known (uninstrumented) | 6010 | 16.15 |
| `thread-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 9.26 |
| `thread-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 10.97 |
| `thread-open` | `static:script` | 60 | not known (uninstrumented) | not known (uninstrumented) | 24.67 |
| `thread-open` | `static:stylesheet` | 20 | not known (uninstrumented) | 36755 | 17.45 |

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
| 946.1 | 31.54 | 30 | 120 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 2.33 | 0.08 | 30 | 12 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 0.9 | 0.03 | 30 | 28 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 0.85 | 0.03 | 30 | 127 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.83 | 0.03 | 30 | 120 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.77 | 0.03 | 30 | 22 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.15 | 0.01 | 22 | 0 | measured | `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` |
| 0.14 | 0.02 | 7 | 7 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 0.07 | 0.01 | 7 | 0 | measured | `SELECT posts.id FROM posts WHERE posts.id IN ($1::BIGINT) AND posts.deleted_at IS NOT NULL` |
| 0.05 | 0.05 | 1 | 2 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |

### `api-feed-user`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 1118.14 | 37.27 | 30 | 240 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 8.46 | 0.28 | 30 | 1290 | measured | `SELECT games.id FROM games WHERE games.home_team_id = $1::BIGINT OR games.away_team_id = $2::BIGINT` |
| 2.04 | 0.07 | 30 | 19 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 1.51 | 0.05 | 30 | 600 | measured | `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` |
| 0.9 | 0.03 | 30 | 29 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 0.86 | 0.03 | 30 | 123 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.71 | 0.02 | 30 | 18 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.66 | 0.02 | 30 | 120 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.61 | 0.02 | 30 | 30 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.51 | 0.02 | 30 | 30 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |

### `api-leaderboard`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 68.92 | 2.3 | 30 | 9000 | measured | `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = $1::VARCHAR) AS won, count(*) FIL...` |
| 2.98 | 0.1 | 30 | 1620 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.63 | 0.02 | 30 | 0 | measured | `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` |
| 0.53 | 0.02 | 30 | 30 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.49 | 0.02 | 30 | 30 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.38 | 0.01 | 30 | 30 | measured | `SELECT prediction_models.key, prediction_models.name, model_predictions.home_win_prob, model_predictions.home_won, co...` |
| 0.04 | 0 | 30 | 0 | measured | `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` |

### `api-search-posts`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 47.96 | 1.6 | 30 | 600 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 2.38 | 0.08 | 30 | 120 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 1.89 | 0.06 | 30 | 90 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 1.5 | 0.05 | 30 | 600 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 1.2 | 0.04 | 30 | 600 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.85 | 0.03 | 30 | 30 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.18 | 0.01 | 30 | 0 | measured | `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` |

### `feed-more`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 400.06 | 40.01 | 10 | 80 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 268.35 | 53.67 | 5 | 40 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 15.48 | 3.1 | 5 | 1500 | measured | `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = $1::VARCHAR) AS won, count(*) FIL...` |
| 5.03 | 0.34 | 15 | 645 | measured | `SELECT games.id FROM games WHERE games.home_team_id = $1::BIGINT OR games.away_team_id = $2::BIGINT` |
| 1.56 | 0.31 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.13 | 0.06 | 20 | 332 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 1.11 | 0.07 | 15 | 3 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 1.05 | 0.07 | 15 | 300 | measured | `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` |
| 1.03 | 0.21 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.99 | 0.03 | 35 | 35 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |

### `game-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 0.58 | 0.06 | 10 | 600 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.29 | 0.06 | 5 | 5 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |
| 0.29 | 0.06 | 5 | 5 | measured | `SELECT picks.nba_game_id, count(*) FILTER (WHERE picks.picked_side = $1::VARCHAR) AS anon_1, count(*) AS count_1 FROM...` |
| 0.29 | 0.06 | 5 | 5 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |
| 0.23 | 0.05 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.16 | 0.03 | 5 | 0 | measured | `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` |
| 0.13 | 0.03 | 5 | 0 | measured | `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` |
| 0.12 | 0.02 | 5 | 0 | measured | `SELECT player_game_stats.id, player_game_stats.game_id, player_game_stats.player_id, player_game_stats.team_id, playe...` |
| 0.03 | 0.01 | 5 | 0 | measured | `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` |
| 0.02 | 0 | 5 | 5 | measured | `SELECT now()` |

### `home-guest-cold`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 260.53 | 52.11 | 5 | 20 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 208.69 | 41.74 | 5 | 20 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 1.04 | 0.1 | 10 | 3 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 0.43 | 0.04 | 10 | 45 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.43 | 0.04 | 10 | 40 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.42 | 0.04 | 10 | 8 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 0.39 | 0.04 | 10 | 10 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.31 | 0.15 | 2 | 60 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.19 | 0.03 | 6 | 6 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 0.18 | 0.04 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |

### `home-guest-mobile`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 102.41 | 34.14 | 3 | 12 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 100.23 | 33.41 | 3 | 12 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 0.48 | 0.16 | 3 | 90 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.48 | 0.08 | 6 | 3 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 0.22 | 0.04 | 6 | 5 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 0.21 | 0.03 | 6 | 24 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.2 | 0.03 | 6 | 25 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.19 | 0.06 | 3 | 180 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.18 | 0.03 | 6 | 5 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.16 | 0.05 | 3 | 45 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |

### `home-user`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 287.43 | 57.49 | 5 | 40 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 195.99 | 39.2 | 5 | 40 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 3.5 | 0.35 | 10 | 430 | measured | `SELECT games.id FROM games WHERE games.home_team_id = $1::BIGINT OR games.away_team_id = $2::BIGINT` |
| 1.34 | 0.27 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.06 | 0.21 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.95 | 0.05 | 20 | 20 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.79 | 0.08 | 10 | 6 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 0.75 | 0.08 | 10 | 200 | measured | `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` |
| 0.35 | 0.07 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.34 | 0.03 | 10 | 10 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |

### `pick-make`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 1.22 | 0.2 | 6 | 36 | measured | `SELECT picks.nba_game_id, count(*) FILTER (WHERE picks.picked_side = $1::VARCHAR) AS anon_1, count(*) AS count_1 FROM...` |
| 1 | 0.33 | 3 | 3 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 0.92 | 0.31 | 3 | 3 | measured | `INSERT INTO picks (user_id, nba_game_id, season, game_date, picked_side, picked_team_id, model_prediction_id, model_p...` |
| 0.62 | 0.05 | 12 | 720 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.5 | 0.08 | 6 | 48 | measured | `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` |
| 0.43 | 0.07 | 6 | 18 | measured | `SELECT picks.id, picks.user_id, picks.nba_game_id, picks.season, picks.game_date, picks.picked_side, picks.picked_tea...` |
| 0.39 | 0.03 | 15 | 15 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.38 | 0.13 | 3 | 180 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |
| 0.35 | 0.12 | 3 | 120 | measured | `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` |
| 0.32 | 0.04 | 9 | 9 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |

### `player-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 5.92 | 1.18 | 5 | 5 | measured | `SELECT games.game_type, count(*) AS games_played, count(*) FILTER (WHERE player_game_stats.starter) AS games_started,...` |
| 5.57 | 1.11 | 5 | 250 | measured | `SELECT player_game_stats.id, player_game_stats.game_id, player_game_stats.player_id, player_game_stats.team_id, playe...` |
| 5.15 | 1.03 | 5 | 5 | measured | `SELECT games.season, games.game_type, count(*) AS games_played, count(*) FILTER (WHERE player_game_stats.starter) AS ...` |
| 4.91 | 0.98 | 5 | 5 | measured | `SELECT games.season, games.game_type, coalesce(team_eras.abbreviation, teams.abbreviation) AS coalesce_1 FROM player_...` |
| 0.4 | 0.04 | 10 | 10 | measured | `SELECT players.id, players.nba_person_id, players.first_name, players.last_name, players.birth_date, players.height_i...` |
| 0.29 | 0.06 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.21 | 0.04 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.11 | 0.02 | 5 | 0 | measured | `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` |
| 0.02 | 0 | 5 | 0 | measured | `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` |

### `player-ratings-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 5.07 | 1.01 | 5 | 250 | measured | `SELECT player_ratings.player_id, rank() OVER (ORDER BY player_ratings.rating DESC) AS rank, count(*) OVER () AS total...` |
| 1.54 | 0.31 | 5 | 25 | measured | `SELECT DISTINCT player_season_ratings.season FROM player_season_ratings` |
| 1.51 | 0.3 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 0.46 | 0.05 | 10 | 10 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.43 | 0.09 | 5 | 250 | measured | `SELECT players.id, players.first_name, players.last_name FROM players WHERE players.id IN ($1 )` |
| 0.38 | 0.08 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower_user...` |
| 0.34 | 0.03 | 10 | 10 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.31 | 0.06 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.24 | 0.05 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.13 | 0.03 | 5 | 0 | measured | `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` |

### `post-create`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 292.03 | 58.41 | 5 | 40 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 247.73 | 49.55 | 5 | 40 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 14.93 | 2.99 | 5 | 1500 | measured | `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = $1::VARCHAR) AS won, count(*) FIL...` |
| 3.62 | 0.36 | 10 | 430 | measured | `SELECT games.id FROM games WHERE games.home_team_id = $1::BIGINT OR games.away_team_id = $2::BIGINT` |
| 2.83 | 0.57 | 5 | 5 | measured | `INSERT INTO posts (author_id, text, is_reply, parent_post_id, is_repost, original_post_id, reported, deleted_at, link...` |
| 1.48 | 0.3 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.19 | 0.03 | 45 | 45 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 1.15 | 0.23 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 1.03 | 0.07 | 15 | 310 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.81 | 0.08 | 10 | 6 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |

### `post-like`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 404.99 | 40.5 | 10 | 80 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 283.9 | 56.78 | 5 | 40 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 15.3 | 3.06 | 5 | 1500 | measured | `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = $1::VARCHAR) AS won, count(*) FIL...` |
| 5.25 | 0.35 | 15 | 645 | measured | `SELECT games.id FROM games WHERE games.home_team_id = $1::BIGINT OR games.away_team_id = $2::BIGINT` |
| 1.59 | 0.32 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.29 | 0.06 | 20 | 330 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 1.25 | 0.03 | 50 | 50 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 1.25 | 0.08 | 15 | 11 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 1.23 | 0.25 | 5 | 5 | measured | `INSERT INTO post_likes (user_id, post_id) VALUES ($1::BIGINT, $2::BIGINT) RETURNING post_likes.created_at` |
| 1.14 | 0.23 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |

### `rankings-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 15.7 | 3.14 | 5 | 1500 | measured | `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = $1::VARCHAR) AS won, count(*) FIL...` |
| 1.45 | 0.29 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 0.63 | 0.13 | 5 | 270 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.42 | 0.04 | 10 | 10 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.42 | 0.03 | 15 | 15 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.39 | 0.08 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower_user...` |
| 0.25 | 0.05 | 5 | 0 | measured | `SELECT notifications.id, notifications.recipient_user_id, notifications.type, notifications.actor_user_id, notificati...` |
| 0.24 | 0.05 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.17 | 0.03 | 5 | 5 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.15 | 0.03 | 5 | 0 | measured | `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` |

### `records-top`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 22.18 | 4.44 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 21.05 | 4.21 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 19.09 | 3.82 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 15.5 | 3.1 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 6.09 | 1.22 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 5.32 | 1.06 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 5.04 | 1.01 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 4.11 | 0.82 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 3.9 | 0.78 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 2.88 | 0.58 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |

### `schedule-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 1.28 | 0.26 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.11 | 0.22 | 5 | 30 | measured | `SELECT picks.nba_game_id, count(*) FILTER (WHERE picks.picked_side = $1::VARCHAR) AS anon_1, count(*) AS count_1 FROM...` |
| 0.65 | 0.13 | 5 | 200 | measured | `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` |
| 0.63 | 0.06 | 10 | 600 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.49 | 0.1 | 5 | 300 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |
| 0.48 | 0.03 | 15 | 15 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.45 | 0.09 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower_user...` |
| 0.45 | 0.09 | 5 | 40 | measured | `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` |
| 0.42 | 0.08 | 5 | 15 | measured | `SELECT picks.id, picks.user_id, picks.nba_game_id, picks.season, picks.game_date, picks.picked_side, picks.picked_tea...` |
| 0.4 | 0.04 | 10 | 600 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url ...` |

### `search-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 16.73 | 3.35 | 5 | 100 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 6.41 | 1.28 | 5 | 0 | measured | `SELECT players.id, players.nba_person_id, players.first_name, players.last_name, players.birth_date, players.height_i...` |
| 0.58 | 0.12 | 5 | 20 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 0.52 | 0.1 | 5 | 0 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.43 | 0.09 | 5 | 15 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 0.4 | 0.08 | 5 | 100 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.35 | 0.07 | 5 | 100 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.24 | 0.05 | 5 | 5 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.2 | 0.04 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.09 | 0.02 | 5 | 0 | measured | `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` |

### `season-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 2.05 | 0.41 | 5 | 40 | measured | `SELECT DISTINCT games.season FROM games ORDER BY games.season DESC` |
| 1.18 | 0.24 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.49 | 0.1 | 5 | 25 | measured | `SELECT DISTINCT team_season_ratings.season FROM team_season_ratings` |
| 0.34 | 0.07 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.26 | 0.03 | 10 | 10 | measured | `SELECT EXISTS (SELECT * FROM games WHERE games.season = $1::VARCHAR) AS anon_1` |
| 0.25 | 0.05 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.2 | 0.04 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url ...` |
| 0.13 | 0.03 | 5 | 0 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.1 | 0.02 | 5 | 0 | measured | `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` |
| 0.01 | 0 | 5 | 0 | measured | `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` |

### `thread-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 244.35 | 48.87 | 5 | 20 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 134.05 | 33.51 | 4 | 16 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 1.23 | 0.09 | 14 | 5 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 1.06 | 0.21 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.5 | 0.04 | 14 | 13 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 0.46 | 0.03 | 14 | 50 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.44 | 0.09 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url ...` |
| 0.43 | 0.03 | 14 | 41 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.37 | 0.03 | 14 | 5 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.35 | 0.07 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |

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
