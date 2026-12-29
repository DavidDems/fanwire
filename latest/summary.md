# Performance report

Where the time went when the scenarios below ran on one computer against a local copy of the app. A scenario is a scripted visit, and each repetition of it is an iteration. The times are not those of the live site; compare them only with another run on the same computer.

## What was run

|  | Value |
| --- | --- |
| Commit | 72bc3a4149e02f6cf359038042a6d93ddf267260 |
| Working tree | clean |
| Started | 2026-12-29T20:02:35Z |
| Operating system | Linux 7.0.0-1024-azure x64 |
| CPUs | 4 |
| Memory | 15.6 GiB |
| PostgreSQL | 18.7 |
| Backend worker processes | 2 |
| Rows in the test database | event_mentions: 1600, follows: 6000, games: 7260, picks: 10461, player_game_stats: 175609, player_ratings: 845, player_season_ratings: 2100, player_season_totals: 3219, players: 845, points_ledger: 4736, post_likes: 30000, posts: 20500, prediction_models: 1, scheduled_games: 40, team_game_totals: 14460, team_season_ratings: 150, teams: 60, users: 300 |
| Container images | backend-perf: sha256:95e88e3e06906acdaed6ec2d1f62c3f4e285475be5f9dfcb01254a6c0106d2f1, postgres-perf: sha256:8b91ad9fee480dd9c050dd82285299bd6922db2a7cf19afb00fdb936ec561ce5 |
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
| 1 | 10083.19 | 1008.32 | derived | `home-guest-mobile` | network | `static:script` |  | `home-guest-mobile.network.3f6c6fbc65` |
| 2 | 2959.91 | 295.99 | derived | `home-guest-mobile` | network | `static:image` |  | `home-guest-mobile.network.f1f5af045f` |
| 3 | 1680.04 | 168 | derived | `home-guest-mobile` | network | `static:document` |  | `home-guest-mobile.network.28344b719b` |
| 4 | 1514.62 | 151.46 | estimated | `home-guest-mobile` | network | `/events/games/recent` |  | `home-guest-mobile.network.5a0753e9b4` |
| 5 | 844.02 | 84.4 | derived | `schedule-open` | network | `static:script` |  | `schedule-open.network.427cc946de` |
| 6 | 807.46 | 80.75 | estimated | `home-user` | statement | `/feed` | `ee92da9c0e2ae736` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `home-user.statement.ab61997c79` |
| 7 | 757.5 | 75.75 | derived | `home-user` | browser |  |  | `home-user.browser.388d41a515` |
| 8 | 731.98 | 73.2 | estimated | `home-guest-cold` | statement | `/feed` | `cef5d7711aeed9b2` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `home-guest-cold.statement.8cda9dc778` |
| 9 | 706.23 | 141.25 | derived | `player-ratings-open` | network | `static:script` |  | `player-ratings-open.network.967fc7c55d` |
| 10 | 494.53 | 49.45 | derived | `home-guest-mobile` | browser |  |  | `home-guest-mobile.browser.418228b992` |
| 11 | 485.46 | 48.55 | derived | `home-user` | network | `static:script` |  | `home-user.network.3f941ba8a4` |
| 12 | 458.77 | 91.75 | derived | `season-open` | network | `static:script` |  | `season-open.network.42a2109ff0` |
| 13 | 430.97 | 86.19 | derived | `rankings-open` | network | `static:script` |  | `rankings-open.network.e42f2e47c9` |
| 14 | 415.35 | 138.45 | derived | `records-top` | network | `static:script` |  | `records-top.network.e0b0d24c0b` |
| 15 | 381.03 | 38.1 | derived | `pick-make` | browser |  |  | `pick-make.browser.54ae6d412d` |
| 16 | 363.15 | 36.31 | estimated | `home-guest-cold` | network | `/feed` |  | `home-guest-cold.network.66cc6458cd` |
| 17 | 345.35 | 34.54 | derived | `schedule-open` | browser |  |  | `schedule-open.browser.a9e4188e49` |
| 18 | 294.23 | 29.42 | estimated | `home-guest-cold` | network | `/predictions/model` |  | `home-guest-cold.network.4305e7414a` |
| 19 | 293.52 | 29.35 | derived | `home-guest-cold` | browser |  |  | `home-guest-cold.browser.3a1ff31041` |
| 20 | 267.4 | 89.13 | derived | `game-open` | network | `static:script` |  | `game-open.network.73e1a817bb` |
| 21 | 258.65 | 86.22 | derived | `player-open` | network | `static:script` |  | `player-open.network.8f30a21dc9` |
| 22 | 205.56 | 20.56 | derived | `home-guest-cold` | network | `static:document` |  | `home-guest-cold.network.5f133e0936` |
| 23 | 184.1 | 18.41 | derived | `home-user` | network | `static:document` |  | `home-user.network.e01f97d044` |
| 24 | 182.47 | 36.49 | derived | `season-open` | browser |  |  | `season-open.browser.53955dd8b7` |
| 25 | 177.3 | 59.1 | estimated | `feed-more` | statement | `/feed` | `fea454f35b84f483` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `feed-more.statement.dee89a6b71` |
| 26 | 169.6 | 16.96 | derived | `schedule-open` | network | `static:document` |  | `schedule-open.network.347bb0d801` |
| 27 | 141.66 | 14.17 | derived | `home-guest-cold` | network | `static:script` |  | `home-guest-cold.network.3a7690a702` |
| 28 | 127.99 | 12.8 | estimated | `schedule-open` | network | `/predictions/games` |  | `schedule-open.network.7bf9519d5a` |
| 29 | 117.23 | 23.45 | derived | `rankings-open` | browser |  |  | `rankings-open.browser.f5fe093070` |
| 30 | 112.23 | 37.41 | derived | `feed-more` | browser |  |  | `feed-more.browser.268ac08c6f` |
| 31 | 112.18 | 22.44 | derived | `season-open` | network | `static:document` |  | `season-open.network.6614b37696` |
| 32 | 108.14 | 21.63 | estimated | `player-ratings-open` | network | `/notifications` |  | `player-ratings-open.network.17cd340305` |
| 33 | 105.84 | 10.58 | estimated | `schedule-open` | network | `/predictions/model` |  | `schedule-open.network.7fd8090495` |
| 34 | 101.78 | 33.93 | derived | `player-open` | browser |  |  | `player-open.browser.e2ef979760` |
| 35 | 89.16 | 17.83 | derived | `rankings-open` | network | `static:document` |  | `rankings-open.network.cb910eefa4` |
| 36 | 78.53 | 15.71 | estimated | `player-ratings-open` | network | `/predictions/model` |  | `player-ratings-open.network.db706c2ec0` |
| 37 | 77.89 | 15.58 | derived | `player-ratings-open` | network | `static:document` |  | `player-ratings-open.network.687570c005` |
| 38 | 75.72 | 25.24 | derived | `player-open` | network | `static:document` |  | `player-open.network.97af5c2e49` |
| 39 | 75.28 | 7.53 | estimated | `home-user` | handler | `/feed` |  | `home-user.handler.023fdd4047` |
| 40 | 71.75 | 7.18 | estimated | `home-guest-cold` | handler | `/feed` |  | `home-guest-cold.handler.f74fa0642c` |
| 41 | 69.82 | 13.96 | derived | `player-ratings-open` | browser |  |  | `player-ratings-open.browser.1d7a174d24` |
| 42 | 68.49 | 68.49 | derived | `search-open` | browser |  |  | `search-open.browser.cb731dfdd2` |
| 43 | 67.97 | 6.8 | estimated | `home-user` | network | `/feed` |  | `home-user.network.200c0f86fe` |
| 44 | 67.49 | 67.49 | derived | `search-open` | network | `static:script` |  | `search-open.network.7a957d7f11` |
| 45 | 66.19 | 6.62 | estimated | `schedule-open` | framework | `/predictions/games` |  | `schedule-open.framework.d7e5534fdc` |
| 46 | 65.82 | 21.94 | derived | `game-open` | network | `static:document` |  | `game-open.network.ac2d179136` |
| 47 | 65.31 | 65.31 | derived | `thread-open` | network | `static:script` |  | `thread-open.network.9f1106007d` |
| 48 | 61.95 | 61.95 | estimated | `post-like` | statement | `/feed` | `fea454f35b84f483` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `post-like.statement.872032505f` |
| 49 | 61.78 | 20.59 | estimated | `records-top` | network | `/predictions/model` |  | `records-top.network.ff9724c332` |
| 50 | 58.87 | 5.89 | estimated | `schedule-open` | handler | `/predictions/games` |  | `schedule-open.handler.16aaf23e03` |
| 51 | 58.11 | 19.37 | derived | `records-top` | network | `static:document` |  | `records-top.network.c5c8ca9db9` |
| 52 | 52.63 | 10.53 | estimated | `season-open` | network | `/predictions/model` |  | `season-open.network.2084183695` |
| 53 | 51.51 | 51.51 | estimated | `api-feed-user` | statement | `/feed` | `ee92da9c0e2ae736` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `api-feed-user.statement.a323d09e26` |
| 54 | 49.99 | 5 | estimated | `home-user` | framework | `/feed` |  | `home-user.framework.c7c33f30a6` |
| 55 | 49.25 | 49.25 | estimated | `thread-open` | statement | `/feed` | `cef5d7711aeed9b2` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `thread-open.statement.d69bc0031d` |
| 56 | 49.22 | 16.41 | derived | `game-open` | browser |  |  | `game-open.browser.25e1059652` |
| 57 | 49.01 | 4.9 | estimated | `pick-make` | network | `/predictions/picks/{nba_game_id}` |  | `pick-make.network.83ab13c0a8` |
| 58 | 48.73 | 9.75 | estimated | `season-open` | network | `/events/teams` |  | `season-open.network.48827b6303` |
| 59 | 47.97 | 47.97 | estimated | `post-create` | statement | `/feed` | `fea454f35b84f483` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `post-create.statement.39204757f8` |
| 60 | 47.61 | 4.76 | estimated | `pick-make` | handler | `/predictions/picks/{nba_game_id}` |  | `pick-make.handler.73c3745312` |
| 61 | 44.43 | 44.43 | estimated | `api-feed-guest` | statement | `/feed` | `cef5d7711aeed9b2` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `api-feed-guest.statement.0ce5d2cbae` |
| 62 | 41.59 | 4.16 | estimated | `home-guest-mobile` | handler | `/events/games/recent` |  | `home-guest-mobile.handler.a37db6cf0a` |
| 63 | 40.92 | 40.92 | derived | `thread-open` | browser |  |  | `thread-open.browser.8df9111189` |
| 64 | 38.38 | 12.79 | derived | `records-top` | browser |  |  | `records-top.browser.1b3b26f684` |
| 65 | 37.91 | 3.79 | estimated | `pick-make` | framework | `/predictions/picks/{nba_game_id}` |  | `pick-make.framework.841008f547` |
| 66 | 35.06 | 7.01 | estimated | `player-ratings-open` | framework | `/notifications` |  | `player-ratings-open.framework.73148b6800` |
| 67 | 34.14 | 6.83 | estimated | `rankings-open` | network | `/predictions/model` |  | `rankings-open.network.ae08ce91c0` |
| 68 | 33.6 | 6.72 | derived | `player-ratings-open` | network | `static:image` |  | `player-ratings-open.network.1fe3f93df9` |
| 69 | 33.58 | 3.36 | estimated | `home-guest-cold` | framework | `/feed` |  | `home-guest-cold.framework.3c02b2dde2` |
| 70 | 33.46 | 3.35 | estimated | `schedule-open` | framework | `/users/me` |  | `schedule-open.framework.48258209d1` |
| 71 | 32.2 | 6.44 | estimated | `season-open` | network | `/events/seasons/{season}/standings` |  | `season-open.network.31acde1cc3` |
| 72 | 31.13 | 10.38 | estimated | `player-open` | network | `/predictions/model` |  | `player-open.network.07f17ef0a4` |
| 73 | 31.03 | 6.21 | estimated | `rankings-open` | network | `/notifications` |  | `rankings-open.network.4d48a71fe6` |
| 74 | 29.65 | 2.96 | estimated | `schedule-open` | network | `/users/me` |  | `schedule-open.network.10a6e8597a` |
| 75 | 29.27 | 2.93 | derived | `schedule-open` | network | `static:image` |  | `schedule-open.network.10e8741815` |
| 76 | 29.03 | 5.81 | estimated | `player-ratings-open` | network | `/users/me` |  | `player-ratings-open.network.41eb91d7b8` |
| 77 | 28.96 | 9.65 | estimated | `records-top` | statement | `/events/records/holders` | `d646d68a6970e682` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.e6683d39ac` |
| 78 | 28.91 | 2.89 | derived | `schedule-open` | network | `static:other` |  | `schedule-open.network.4250e2ddbc` |
| 79 | 28.3 | 9.43 | estimated | `records-top` | statement | `/events/records/holders` | `97b6e43ce9df1052` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.c04478d769` |
| 80 | 28.18 | 5.63 | derived | `player-ratings-open` | network | `static:other` |  | `player-ratings-open.network.251ac0d873` |
| 81 | 28.14 | 5.63 | derived | `season-open` | network | `static:other` |  | `season-open.network.c7b51d4462` |
| 82 | 28.06 | 5.61 | estimated | `season-open` | framework | `/events/seasons/{season}/standings` |  | `season-open.framework.83e0fc6081` |
| 83 | 27.83 | 9.28 | estimated | `game-open` | network | `/predictions/model` |  | `game-open.network.01fc0e0fcf` |
| 84 | 26.63 | 2.66 | estimated | `home-guest-cold` | statement | `/feed` | `f4c9737056eb2111` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `home-guest-cold.statement.cd0348cb09` |
| 85 | 26.46 | 8.82 | estimated | `records-top` | handler | `/events/records/holders` |  | `records-top.handler.b6e9f75038` |
| 86 | 26.27 | 8.76 | estimated | `records-top` | statement | `/events/records/holders` | `145405e417ef35f0` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.c3f333bb43` |
| 87 | 25.67 | 2.57 | estimated | `home-guest-cold` | handler | `/predictions/model` |  | `home-guest-cold.handler.33e1018476` |
| 88 | 24.69 | 8.23 | derived | `game-open` | network | `static:other` |  | `game-open.network.1c95459ae4` |
| 89 | 24.33 | 8.11 | estimated | `records-top` | network | `/events/records` |  | `records-top.network.4b7af72a85` |
| 90 | 23.45 | 4.69 | estimated | `rankings-open` | framework | `/predictions/leaderboards` |  | `rankings-open.framework.60c6bac88b` |
| 91 | 22.65 | 2.27 | estimated | `home-guest-cold` | network | `/events/games/recent` |  | `home-guest-cold.network.babb754cd9` |
| 92 | 21.21 | 4.24 | estimated | `player-ratings-open` | framework | `/users/me` |  | `player-ratings-open.framework.551c2654dc` |
| 93 | 20.58 | 4.12 | estimated | `player-ratings-open` | network | `/ratings/players` |  | `player-ratings-open.network.cfe7d8b749` |
| 94 | 20.47 | 6.82 | estimated | `feed-more` | handler | `/feed` |  | `feed-more.handler.6f7d5d0ea3` |
| 95 | 20.18 | 2.02 | estimated | `home-user` | statement | `/feed` | `f4c9737056eb2111` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `home-user.statement.60e850c9e9` |
| 96 | 19.95 | 6.65 | estimated | `player-open` | statement | `/events/players/{player_id}` | `b8edb9d1b985b5f2` `SELECT games.game_type, count(*) AS games_played, count(*) FILTER (WHERE player_game_stats.starter) AS games_started,...` | `player-open.statement.484ec4504b` |
| 97 | 19.7 | 6.57 | estimated | `records-top` | network | `/events/records/holders` |  | `records-top.network.4217e04c8a` |
| 98 | 18.82 | 18.82 | derived | `search-open` | network | `static:document` |  | `search-open.network.fb27a709f5` |
| 99 | 18.78 | 1.88 | estimated | `schedule-open` | handler | `/predictions/model` |  | `schedule-open.handler.4ee6ca841b` |
| 100 | 18.78 | 6.26 | estimated | `records-top` | statement | `/events/records/holders` | `16857c33e95fffe1` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.348c3a43a0` |
| 101 | 18.1 | 6.03 | derived | `player-open` | network | `static:other` |  | `player-open.network.c2d0342c9a` |
| 102 | 18.03 | 1.8 | estimated | `schedule-open` | framework | `/predictions/model` |  | `schedule-open.framework.0351499ee0` |
| 103 | 17.8 | 5.93 | estimated | `player-open` | network | `/events/players/{player_id}` |  | `player-open.network.9f79b516c7` |
| 104 | 17.51 | 1.75 | estimated | `home-guest-cold` | framework | `/predictions/model` |  | `home-guest-cold.framework.f09ae67700` |
| 105 | 16.85 | 3.37 | estimated | `rankings-open` | framework | `/notifications` |  | `rankings-open.framework.b1e8bc6114` |
| 106 | 16.02 | 16.02 | derived | `thread-open` | network | `static:document` |  | `thread-open.network.ef96813572` |
| 107 | 15.91 | 5.3 | estimated | `records-top` | statement | `/events/records/holders` | `f08a32fc30008d61` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.b8db3d40ba` |
| 108 | 15.61 | 3.12 | estimated | `rankings-open` | network | `/users/me` |  | `rankings-open.network.901e649939` |
| 109 | 15.57 | 3.11 | estimated | `rankings-open` | statement | `/predictions/leaderboards` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `rankings-open.statement.197f0eb79d` |
| 110 | 15.04 | 3.01 | estimated | `season-open` | handler | `/events/seasons/{season}/standings` |  | `season-open.handler.ccb777ca63` |
| 111 | 14.7 | 1.47 | estimated | `schedule-open` | network | `/events/seasons/{season}/schedule` |  | `schedule-open.network.a36d91e8ae` |
| 112 | 14.51 | 4.84 | estimated | `feed-more` | network | `/feed` |  | `feed-more.network.cacca4353a` |
| 113 | 14.02 | 4.67 | estimated | `records-top` | statement | `/events/records/holders` | `04d29e082a77ed2d` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.4a2555caa7` |
| 114 | 13.97 | 1.4 | estimated | `home-guest-mobile` | framework | `/events/games/recent` |  | `home-guest-mobile.framework.fc611c3888` |
| 115 | 13.83 | 4.61 | estimated | `player-open` | handler | `/events/players/{player_id}` |  | `player-open.handler.5e92fdf626` |
| 116 | 13.64 | 1.36 | estimated | `schedule-open` | statement | `/predictions/games` | `d7bd6b6aa33102a5` `SELECT picks.nba_game_id, count(*) FILTER (WHERE picks.picked_side = %(picked_side_1)s::VARCHAR) AS anon_1, count(*) ...` | `schedule-open.statement.c9bce4af4b` |
| 117 | 13.57 | 4.52 | estimated | `records-top` | statement | `/events/records/holders` | `3184bb910bb46152` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.2bb79c4122` |
| 118 | 13.49 | 4.5 | estimated | `records-top` | statement | `/events/records/holders` | `27d9853112daad0c` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.cafe972594` |
| 119 | 13.34 | 2.67 | derived | `rankings-open` | network | `static:image` |  | `rankings-open.network.b6ffcbb23c` |
| 120 | 13.25 | 2.65 | estimated | `rankings-open` | statement | `/predictions/leaderboards` | `23bea799fcaf1567` `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = %(status_1)s::VARCHAR) AS won, co...` | `rankings-open.statement.7e095a2724` |
| 121 | 13.19 | 2.64 | estimated | `rankings-open` | network | `/predictions/leaderboards` |  | `rankings-open.network.33f8a0dba2` |
| 122 | 12.57 | 1.26 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `a0bc57044f11f57a` `INSERT INTO picks (user_id, nba_game_id, season, game_date, picked_side, picked_team_id, model_prediction_id, model_p...` | `pick-make.statement.1dd936589c` |
| 123 | 12.4 | 1.24 | estimated | `home-guest-mobile` | statement | `/events/games/recent` | `0b240a80fb773534` `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` | `home-guest-mobile.statement.3232a05661` |
| 124 | 12.25 | 4.08 | estimated | `player-open` | statement | `/events/players/{player_id}` | `6a11f450c9348ada` `SELECT games.season, games.game_type, coalesce(team_eras.abbreviation, teams.abbreviation) AS coalesce_1 FROM player_...` | `player-open.statement.0cf06e207f` |
| 125 | 12.11 | 4.04 | estimated | `records-top` | statement | `/events/records/holders` | `1a59846943b9f29a` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.8239678e0d` |
| 126 | 12.05 | 2.41 | estimated | `player-ratings-open` | handler | `/predictions/model` |  | `player-ratings-open.handler.5072e8454c` |
| 127 | 11.79 | 3.93 | estimated | `records-top` | statement | `/events/records/holders` | `38781b215bd0ba48` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.415e4ab0e7` |
| 128 | 11.78 | 3.93 | estimated | `game-open` | statement | `/events/games/{game_id}` | `6fe61af4ac54292a` `SELECT player_game_stats.id, player_game_stats.game_id, player_game_stats.player_id, player_game_stats.team_id, playe...` | `game-open.statement.0c65159cbf` |
| 129 | 11.75 | 3.92 | estimated | `game-open` | network | `/events/games/{game_id}` |  | `game-open.network.bb13235fda` |
| 130 | 11.66 | 3.89 | estimated | `records-top` | statement | `/events/records/holders` | `fa709feead1d9612` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.45c6557ead` |
| 131 | 11.6 | 3.87 | estimated | `game-open` | handler | `/predictions/games/{nba_game_id}` |  | `game-open.handler.fd69847f24` |
| 132 | 11.49 | 2.3 | estimated | `player-ratings-open` | statement | `/ratings/players` | `9833ce55386104a6` `SELECT player_ratings.player_id, rank() OVER (ORDER BY player_ratings.rating DESC) AS rank, count(*) OVER () AS total...` | `player-ratings-open.statement.060f494ecf` |
| 133 | 10.81 | 1.08 | estimated | `schedule-open` | handler | `/users/me` |  | `schedule-open.handler.eb224909d0` |
| 134 | 10.69 | 2.14 | estimated | `season-open` | handler | `/predictions/model` |  | `season-open.handler.83048ed89c` |
| 135 | 10.02 | 2 | estimated | `rankings-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `rankings-open.statement.0e1a52e0cf` |
| 136 | 9.91 | 3.3 | estimated | `records-top` | statement | `/events/records/holders` | `f036a7065b650b1c` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.13a35bbb98` |
| 137 | 9.84 | 3.28 | estimated | `feed-more` | framework | `/feed` |  | `feed-more.framework.c20bd3ea0d` |
| 138 | 9.82 | 0.98 | estimated | `home-user` | statement | `/feed` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `home-user.statement.d76ed356e8` |
| 139 | 9.81 | 1.96 | estimated | `player-ratings-open` | framework | `/predictions/model` |  | `player-ratings-open.framework.b98d36e457` |
| 140 | 9.52 | 1.9 | estimated | `rankings-open` | framework | `/users/me` |  | `rankings-open.framework.f7f3f0c20d` |
| 141 | 9.48 | 9.48 | estimated | `search-open` | network | `/search/posts` |  | `search-open.network.7da3fa8078` |
| 142 | 9.47 | 3.16 | estimated | `records-top` | statement | `/events/records/holders` | `bbddb12ccfc080b9` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.a66ed49f69` |
| 143 | 9.29 | 0.93 | estimated | `home-guest-cold` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `home-guest-cold.statement.0e80418ab3` |
| 144 | 9.23 | 0.92 | estimated | `home-guest-mobile` | statement | `/events/games/recent` | `3891ad9204a8fc67` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `home-guest-mobile.statement.2fef11be18` |
| 145 | 9.22 | 0.92 | estimated | `home-guest-cold` | statement | `/feed` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `home-guest-cold.statement.d5b3a8c57d` |
| 146 | 9.14 | 1.83 | estimated | `season-open` | framework | `/events/teams` |  | `season-open.framework.b535ef2de9` |
| 147 | 9.08 | 0.91 | estimated | `home-guest-cold` | statement | `/feed` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `home-guest-cold.statement.bfd01d6910` |
| 148 | 9.02 | 3 | estimated | `game-open` | handler | `/events/games/{game_id}` |  | `game-open.handler.a090c2636a` |
| 149 | 8.92 | 0.89 | estimated | `schedule-open` | statement | `/predictions/games` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `schedule-open.statement.ac1fbc1836` |
| 150 | 8.88 | 0.89 | estimated | `home-user` | statement | `/feed` | `669ef55f2d330f96` `SELECT games.id FROM games WHERE games.home_team_id = %(home_team_id_1)s::BIGINT OR games.away_team_id = %(away_team_...` | `home-user.statement.ac9e018867` |
| 151 | 8.85 | 1.77 | estimated | `season-open` | framework | `/predictions/model` |  | `season-open.framework.bfd6c58fd3` |
| 152 | 8.79 | 0.88 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `pick-make.statement.c9d76724d0` |
| 153 | 8.66 | 1.73 | estimated | `season-open` | statement | `/events/seasons/{season}/standings` | `f0bbfd47dcb03c96` `SELECT EXISTS (SELECT * FROM games WHERE games.season = %(season_1)s::VARCHAR) AS anon_1` | `season-open.statement.1aa9186cf5` |
| 154 | 8.65 | 2.88 | estimated | `records-top` | statement | `/events/records/holders` | `0dc1e9109d04e164` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.3bfe123857` |
| 155 | 8.58 | 1.72 | derived | `season-open` | network | `static:image` |  | `season-open.network.fc386eaa90` |
| 156 | 8.28 | 0.83 | estimated | `schedule-open` | statement | `/users/me` | `3a4b47fec37a2fc7` `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` | `schedule-open.statement.12cdefd0be` |
| 157 | 8.21 | 2.74 | estimated | `records-top` | statement | `/events/records/holders` | `2ebcc751821c2b19` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.4625e5a2fa` |
| 158 | 8.2 | 0.82 | estimated | `schedule-open` | statement | `/users/me` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `schedule-open.statement.e5ff5bf0a3` |
| 159 | 7.99 | 0.8 | estimated | `home-guest-cold` | connection | `/feed` |  | `home-guest-cold.connection.605730b51b` |
| 160 | 7.95 | 1.59 | estimated | `player-ratings-open` | statement | `/ratings/players` | `fb1821c7e3193280` `SELECT DISTINCT player_season_ratings.season FROM player_season_ratings` | `player-ratings-open.statement.0378e8d22a` |
| 161 | 7.89 | 2.63 | estimated | `player-open` | statement | `/events/players/{player_id}` | `eb02e358a9ea613b` `SELECT games.season, games.game_type, count(*) AS games_played, count(*) FILTER (WHERE player_game_stats.starter) AS ...` | `player-open.statement.6aa5d17f64` |
| 162 | 7.55 | 0.76 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `060ffb3ecbf439d6` `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` | `pick-make.statement.bb37b2d144` |
| 163 | 7.55 | 1.51 | estimated | `player-ratings-open` | handler | `/ratings/players` |  | `player-ratings-open.handler.d3cedb7034` |
| 164 | 7.44 | 0.74 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `pick-make.statement.2d25071461` |
| 165 | 7.32 | 7.32 | derived | `post-create` | browser |  |  | `post-create.browser.2f1652975a` |
| 166 | 7.31 | 1.46 | estimated | `rankings-open` | handler | `/predictions/leaderboards` |  | `rankings-open.handler.ceb92436ea` |
| 167 | 7.27 | 0.73 | estimated | `schedule-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `schedule-open.statement.ccb96f3e74` |
| 168 | 7.18 | 2.39 | estimated | `records-top` | framework | `/predictions/model` |  | `records-top.framework.5940ced9f3` |
| 169 | 7.15 | 2.38 | estimated | `records-top` | handler | `/predictions/model` |  | `records-top.handler.26cb1d2f4c` |
| 170 | 7.14 | 1.43 | estimated | `rankings-open` | statement | `/notifications` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `rankings-open.statement.11c42d4c8e` |
| 171 | 7.01 | 0.7 | estimated | `home-guest-mobile` | connection | `/events/games/recent` |  | `home-guest-mobile.connection.15bf966476` |
| 172 | 6.95 | 0.7 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `4804884ecd6b7bae` `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` | `pick-make.statement.8c961ea734` |
| 173 | 6.93 | 0.69 | estimated | `home-user` | statement | `/feed` | `14fee08409f2402f` `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` | `home-user.statement.ef3461b493` |
| 174 | 6.92 | 0.69 | estimated | `home-user` | statement | `/feed` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `home-user.statement.2ae0768d69` |
| 175 | 6.76 | 2.25 | estimated | `records-top` | framework | `/events/records/holders` |  | `records-top.framework.3595ad9e77` |
| 176 | 6.74 | 2.25 | estimated | `records-top` | framework | `/events/records` |  | `records-top.framework.47cfd8505f` |
| 177 | 6.71 | 6.71 | estimated | `search-open` | handler | `/search/posts` |  | `search-open.handler.50f44944cc` |
| 178 | 6.67 | 0.67 | estimated | `schedule-open` | statement | `/users/me` | `7990830da09eac0c` `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower_user...` | `schedule-open.statement.5a4fa73f51` |
| 179 | 6.65 | 0.66 | estimated | `home-user` | statement | `/feed` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `home-user.statement.5dded6b72d` |
| 180 | 6.5 | 0.65 | estimated | `home-guest-cold` | statement | `/feed` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `home-guest-cold.statement.053f1fffac` |
| 181 | 6.39 | 0.64 | estimated | `schedule-open` | statement | `/predictions/games` | `fb7b7ef90560867e` `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` | `schedule-open.statement.d0bfd5d20c` |
| 182 | 6.19 | 2.06 | estimated | `feed-more` | statement | `/feed` | `f4c9737056eb2111` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `feed-more.statement.ebc7a20b98` |
| 183 | 6.16 | 0.62 | estimated | `schedule-open` | statement | `/predictions/games` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `schedule-open.statement.d882b11880` |
| 184 | 6.15 | 2.05 | estimated | `records-top` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `records-top.statement.ca087099b4` |
| 185 | 6.03 | 1.21 | estimated | `season-open` | statement | `/events/seasons/{season}/standings` | `3891ad9204a8fc67` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `season-open.statement.cee5e6c5c6` |
| 186 | 5.94 | 1.98 | estimated | `records-top` | statement | `/events/records/holders` | `1efa8784f23c8fa6` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.c53f2f4e48` |
| 187 | 5.93 | 5.93 | estimated | `api-feed-user` | handler | `/feed` |  | `api-feed-user.handler.48453598b6` |
| 188 | 5.86 | 1.95 | estimated | `game-open` | network | `/predictions/games/{nba_game_id}` |  | `game-open.network.f9f71d216f` |
| 189 | 5.71 | 0.57 | estimated | `schedule-open` | statement | `/predictions/games` | `9aae0dc9bc2a25db` `SELECT picks.id, picks.user_id, picks.nba_game_id, picks.season, picks.game_date, picks.picked_side, picks.picked_tea...` | `schedule-open.statement.f47f8f1552` |
| 190 | 5.7 | 1.9 | estimated | `player-open` | handler | `/predictions/model` |  | `player-open.handler.1fcf686391` |
| 191 | 5.68 | 1.14 | estimated | `season-open` | statement | `/events/seasons/{season}/standings` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `season-open.statement.058a9fd25b` |
| 192 | 5.65 | 1.88 | estimated | `records-top` | connection | `/events/records` |  | `records-top.connection.50452ae54d` |
| 193 | 5.6 | 1.87 | estimated | `game-open` | handler | `/predictions/model` |  | `game-open.handler.072ae88e28` |
| 194 | 5.58 | 1.86 | estimated | `player-open` | framework | `/predictions/model` |  | `player-open.framework.c5ce0f92bb` |
| 195 | 5.53 | 1.84 | derived | `player-open` | network | `/ratings/players/{player_id}` |  | `player-open.network.da843c7cc7` |
| 196 | 5.2 | 1.04 | estimated | `player-ratings-open` | statement | `/users/me` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `player-ratings-open.statement.6cb39769c7` |
| 197 | 5.12 | 0.51 | estimated | `home-user` | statement | `/feed` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `home-user.statement.ec134587b8` |
| 198 | 5.12 | 0.51 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `becce2e7014b7977` `SELECT count(*) FROM picks WHERE user_id = %(user_id)s AND updated_at > now() - interval ?` | `pick-make.statement.b8b275b721` |
| 199 | 5.12 | 1.02 | estimated | `rankings-open` | framework | `/predictions/model` |  | `rankings-open.framework.6349ee01d6` |
| 200 | 4.98 | 4.98 | estimated | `search-open` | statement | `/search/posts` | `e5d53d3f1e3d0138` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `search-open.statement.358502dbd7` |
| 201 | 4.94 | 1.65 | estimated | `player-open` | framework | `/events/players/{player_id}` |  | `player-open.framework.c762b0f8dc` |
| 202 | 4.91 | 4.91 | derived | `post-like` | browser |  |  | `post-like.browser.d68b9792eb` |
| 203 | 4.8 | 0.48 | estimated | `home-guest-cold` | statement | `/feed` | `378e51a3f03797fb` `SELECT posts.id FROM posts WHERE posts.id IN (...) AND posts.deleted_at IS NOT NULL` | `home-guest-cold.statement.70cb4e42b5` |
| 204 | 4.73 | 0.95 | estimated | `player-ratings-open` | framework | `/ratings/players` |  | `player-ratings-open.framework.eeed0f97a0` |
| 205 | 4.69 | 0.94 | estimated | `player-ratings-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `player-ratings-open.statement.ade4dd4178` |
| 206 | 4.65 | 0.93 | estimated | `season-open` | handler | `/events/teams` |  | `season-open.handler.a32ae961bc` |
| 207 | 4.62 | 0.46 | estimated | `home-guest-cold` | statement | `/feed` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `home-guest-cold.statement.b79872e049` |
| 208 | 4.51 | 0.45 | estimated | `home-user` | statement | `/feed` | `fce1a5cdc0a70bb9` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `home-user.statement.8f3d30f14f` |
| 209 | 4.49 | 0.9 | estimated | `player-ratings-open` | statement | `/notifications` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `player-ratings-open.statement.4549049104` |
| 210 | 4.45 | 1.48 | estimated | `game-open` | framework | `/predictions/model` |  | `game-open.framework.b62db722b4` |
| 211 | 4.33 | 0.43 | estimated | `schedule-open` | statement | `/predictions/games` | `04d04023c90f7f3e` `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` | `schedule-open.statement.08f86c566d` |
| 212 | 4.27 | 0.43 | estimated | `schedule-open` | statement | `/predictions/games` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `schedule-open.statement.a0c5751e1d` |
| 213 | 4.24 | 4.24 | estimated | `search-open` | network | `/search/accounts` |  | `search-open.network.de1a1af6d0` |
| 214 | 4.23 | 0.42 | estimated | `schedule-open` | statement | `/predictions/games` | `e04203d04d636374` `SELECT model_predictions.nba_game_id, prediction_models.key, model_predictions.home_win_prob, model_predictions.expec...` | `schedule-open.statement.341dcea911` |
| 215 | 4.2 | 0.84 | estimated | `rankings-open` | handler | `/predictions/model` |  | `rankings-open.handler.2480384e73` |
| 216 | 4.15 | 0.41 | estimated | `home-guest-mobile` | statement | `/events/games/recent` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `home-guest-mobile.statement.8740f6a4eb` |
| 217 | 4.09 | 0.82 | estimated | `season-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `season-open.statement.08e3970dd9` |
| 218 | 3.94 | 0.39 | estimated | `schedule-open` | statement | `/predictions/games` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `schedule-open.statement.d32ee10602` |
| 219 | 3.91 | 1.3 | estimated | `game-open` | framework | `/events/games/{game_id}` |  | `game-open.framework.428243ee26` |
| 220 | 3.9 | 3.9 | estimated | `api-leaderboard` | handler | `/predictions/leaderboards` |  | `api-leaderboard.handler.110def1f6c` |
| 221 | 3.9 | 0.39 | estimated | `home-guest-cold` | statement | `/feed` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `home-guest-cold.statement.bb20a755e4` |
| 222 | 3.89 | 3.89 | estimated | `api-search-posts` | handler | `/search/posts` |  | `api-search-posts.handler.96a5802521` |
| 223 | 3.84 | 1.28 | estimated | `player-open` | statement | `/events/players/{player_id}` | `78af02737dc92579` `SELECT players.id, players.nba_person_id, players.first_name, players.last_name, players.birth_date, players.height_i...` | `player-open.statement.8371d9b4e6` |
| 224 | 3.83 | 3.83 | estimated | `post-like` | network | `/feed` |  | `post-like.network.f66b36a737` |
| 225 | 3.79 | 0.38 | estimated | `home-user` | statement | `/feed` | `378e51a3f03797fb` `SELECT posts.id FROM posts WHERE posts.id IN (...) AND posts.deleted_at IS NOT NULL` | `home-user.statement.3a6ff521f6` |
| 226 | 3.69 | 0.37 | estimated | `schedule-open` | statement | `/predictions/games` | `775c69aaffc6ebef` `SELECT (EXISTS (SELECT * FROM games WHERE games.season = %(season_1)s::VARCHAR)) OR (EXISTS (SELECT * FROM scheduled_...` | `schedule-open.statement.7d788822c6` |
| 227 | 3.69 | 0.74 | estimated | `player-ratings-open` | statement | `/users/me` | `3a4b47fec37a2fc7` `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` | `player-ratings-open.statement.4d6b9b5b5c` |
| 228 | 3.66 | 0.37 | estimated | `home-user` | statement | `/feed` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `home-user.statement.82cad963a5` |
| 229 | 3.65 | 0.37 | estimated | `home-guest-cold` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `home-guest-cold.statement.96b1dbb4d7` |
| 230 | 3.63 | 3.63 | estimated | `post-create` | framework | `/feed` |  | `post-create.framework.4cd3759240` |
| 231 | 3.63 | 3.63 | estimated | `api-feed-guest` | handler | `/feed` |  | `api-feed-guest.handler.7f3f9d8b25` |
| 232 | 3.63 | 0.36 | estimated | `home-guest-cold` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `home-guest-cold.statement.247c8866b2` |
| 233 | 3.59 | 0.36 | estimated | `home-user` | statement | `/feed` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `home-user.statement.44387741b9` |
| 234 | 3.51 | 0.35 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `d4a8ab549f980851` `SELECT model_predictions.id, model_predictions.home_win_prob FROM model_predictions JOIN prediction_models ON predict...` | `pick-make.statement.b2ccd0fcd3` |
| 235 | 3.45 | 0.35 | estimated | `home-user` | connection | `/feed` |  | `home-user.connection.7bd138f2ba` |
| 236 | 3.4 | 3.4 | estimated | `search-open` | framework | `/search/posts` |  | `search-open.framework.6daca5d74a` |
| 237 | 3.39 | 3.39 | estimated | `thread-open` | network | `/feed` |  | `thread-open.network.e4dcc77d92` |
| 238 | 3.38 | 3.38 | estimated | `thread-open` | framework | `/feed` |  | `thread-open.framework.bf0bd324a2` |
| 239 | 3.37 | 0.34 | estimated | `home-user` | statement | `/feed` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `home-user.statement.d03fccc046` |
| 240 | 3.33 | 0.33 | estimated | `home-guest-cold` | connection | `/predictions/model` |  | `home-guest-cold.connection.665ab567a3` |
| 241 | 3.33 | 0.33 | estimated | `schedule-open` | statement | `/users/me` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `schedule-open.statement.1c78458fcf` |
| 242 | 3.32 | 3.32 | estimated | `post-like` | framework | `/feed` |  | `post-like.framework.f0254fa548` |
| 243 | 3.31 | 3.31 | estimated | `post-create` | network | `/feed` |  | `post-create.network.dc217b8e3e` |
| 244 | 3.27 | 0.33 | estimated | `home-guest-cold` | statement | `/feed` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `home-guest-cold.statement.7e69440b91` |
| 245 | 3.27 | 1.09 | estimated | `game-open` | statement | `/predictions/games/{nba_game_id}` | `060ffb3ecbf439d6` `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` | `game-open.statement.58fdf9a2e6` |
| 246 | 3.26 | 0.65 | estimated | `player-ratings-open` | statement | `/notifications` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `player-ratings-open.statement.a42fe1b27c` |
| 247 | 3.26 | 3.26 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `fa02c80d4116816b` `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = %(status_1)s::VARCHAR) AS won, co...` | `api-leaderboard.statement.c5d0647bde` |
| 248 | 3.24 | 0.32 | estimated | `schedule-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `schedule-open.statement.eca5b29f73` |
| 249 | 3.24 | 0.65 | estimated | `player-ratings-open` | handler | `/notifications` |  | `player-ratings-open.handler.7875aea7f6` |
| 250 | 3.17 | 0.32 | estimated | `schedule-open` | statement | `/users/me` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `schedule-open.statement.73c4918043` |
| 251 | 3.13 | 0.31 | estimated | `schedule-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `schedule-open.statement.2ab7c58c9c` |
| 252 | 3.13 | 0.31 | estimated | `schedule-open` | statement | `/predictions/games` | `f410dd8a150240c1` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url ...` | `schedule-open.statement.c2a51f8275` |
| 253 | 3.08 | 0.31 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `8dbbbdbadd5eae29` `SELECT pg_advisory_xact_lock(hashtextextended(%(key)s, ?))` | `pick-make.statement.d55f989745` |
| 254 | 3.07 | 0.31 | estimated | `home-user` | statement | `/feed` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `home-user.statement.91ea08c40c` |
| 255 | 3 | 0.3 | estimated | `schedule-open` | connection | `/users/me` |  | `schedule-open.connection.1a5876ac15` |
| 256 | 2.98 | 0.3 | estimated | `home-guest-mobile` | statement | `/events/games/recent` | `f410dd8a150240c1` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url ...` | `home-guest-mobile.statement.d837bedfa7` |
| 257 | 2.87 | 0.29 | estimated | `pick-make` | connection | `/predictions/picks/{nba_game_id}` |  | `pick-make.connection.008e3208c0` |
| 258 | 2.83 | 0.28 | estimated | `schedule-open` | statement | `/predictions/games` | `4ed1f1c6e4e171aa` `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` | `schedule-open.statement.6b6d337a09` |
| 259 | 2.83 | 0.28 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `pick-make.statement.2802759f99` |
| 260 | 2.78 | 0.93 | estimated | `game-open` | framework | `/predictions/games/{nba_game_id}` |  | `game-open.framework.cdc8b51996` |
| 261 | 2.77 | 2.77 | estimated | `api-search-posts` | statement | `/search/posts` | `e5d53d3f1e3d0138` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `api-search-posts.statement.089c0f8151` |
| 262 | 2.76 | 0.28 | estimated | `home-user` | statement | `/feed` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `home-user.statement.58eed4d411` |
| 263 | 2.75 | 0.92 | estimated | `game-open` | statement | `/events/games/{game_id}` | `1fb0b2c89c24a00b` `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` | `game-open.statement.9b8ccc86a9` |
| 264 | 2.74 | 0.55 | estimated | `player-ratings-open` | statement | `/notifications` | `603486c8fd217c25` `SELECT notifications.id, notifications.recipient_user_id, notifications.type, notifications.actor_user_id, notificati...` | `player-ratings-open.statement.371c601a66` |
| 265 | 2.72 | 0.91 | estimated | `records-top` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `records-top.statement.5ab5351a04` |
| 266 | 2.7 | 2.7 | estimated | `api-feed-user` | framework | `/feed` |  | `api-feed-user.framework.eb23785e00` |
| 267 | 2.66 | 0.27 | estimated | `schedule-open` | connection | `/predictions/model` |  | `schedule-open.connection.0755e273d5` |
| 268 | 2.65 | 0.27 | estimated | `schedule-open` | connection | `/predictions/games` |  | `schedule-open.connection.6edc05fb49` |
| 269 | 2.61 | 0.26 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `pick-make.statement.10bca5c0ac` |
| 270 | 2.59 | 2.59 | estimated | `api-leaderboard` | framework | `/predictions/leaderboards` |  | `api-leaderboard.framework.868e15c3c9` |
| 271 | 2.57 | 0.86 | estimated | `player-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `player-open.statement.e0303c5d93` |
| 272 | 2.53 | 0.25 | estimated | `home-user` | statement | `/feed` | `ef717d1053f74217` `SELECT post_likes.post_id FROM post_likes WHERE post_likes.user_id = %(user_id_1)s::BIGINT AND post_likes.post_id IN ...` | `home-user.statement.c97f0cf92a` |
| 273 | 2.44 | 0.81 | estimated | `records-top` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `records-top.statement.76b918a092` |
| 274 | 2.41 | 0.48 | estimated | `player-ratings-open` | handler | `/users/me` |  | `player-ratings-open.handler.b7f766318b` |
| 275 | 2.38 | 0.48 | estimated | `season-open` | network | `/events/seasons/{season}/champion` |  | `season-open.network.3e06c27f9e` |
| 276 | 2.29 | 2.29 | estimated | `search-open` | statement | `/search/posts` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `search-open.statement.298f334b21` |
| 277 | 2.29 | 0.46 | estimated | `rankings-open` | connection | `/predictions/leaderboards` |  | `rankings-open.connection.588b9fbef5` |
| 278 | 2.27 | 0.76 | estimated | `records-top` | statement | `/events/records` | `3959cad6984cba5e` `SELECT min(games.season) AS min_1, max(games.season) AS max_1 FROM games` | `records-top.statement.4be1dfb357` |
| 279 | 2.27 | 0.76 | estimated | `records-top` | handler | `/events/records` |  | `records-top.handler.616ff27f21` |
| 280 | 2.26 | 0.75 | estimated | `feed-more` | statement | `/feed` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `feed-more.statement.43b86bab4e` |
| 281 | 2.24 | 0.75 | estimated | `feed-more` | statement | `/feed` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `feed-more.statement.294cb0199d` |
| 282 | 2.2 | 0.44 | estimated | `player-ratings-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `player-ratings-open.statement.8cbedbf4ef` |
| 283 | 2.14 | 0.71 | estimated | `feed-more` | statement | `/feed` | `669ef55f2d330f96` `SELECT games.id FROM games WHERE games.home_team_id = %(home_team_id_1)s::BIGINT OR games.away_team_id = %(away_team_...` | `feed-more.statement.f8a3105a24` |
| 284 | 2.12 | 0.7 | estimated | `game-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `game-open.statement.7458410aee` |
| 285 | 2.05 | 0.41 | estimated | `season-open` | statement | `/events/teams` | `f410dd8a150240c1` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url ...` | `season-open.statement.1af00d7d2e` |
| 286 | 2.05 | 0.41 | estimated | `rankings-open` | connection | `/users/me` |  | `rankings-open.connection.af3f3edfab` |
| 287 | 2.05 | 0.41 | estimated | `player-ratings-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `player-ratings-open.statement.a3df756f86` |
| 288 | 2.05 | 0.41 | estimated | `rankings-open` | connection | `/predictions/model` |  | `rankings-open.connection.cddaa9c966` |
| 289 | 2.03 | 0.41 | estimated | `player-ratings-open` | statement | `/users/me` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `player-ratings-open.statement.6e790eee8a` |
| 290 | 2.03 | 0.41 | estimated | `player-ratings-open` | statement | `/users/me` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `player-ratings-open.statement.b82326522c` |
| 291 | 2.01 | 0.67 | estimated | `feed-more` | statement | `/feed` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `feed-more.statement.9ec3544f1c` |
| 292 | 1.99 | 1.99 | estimated | `post-like` | handler | `/feed` |  | `post-like.handler.ea581a041d` |
| 293 | 1.99 | 0.4 | estimated | `rankings-open` | statement | `/predictions/leaderboards` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `rankings-open.statement.59503d5aed` |
| 294 | 1.96 | 0.39 | estimated | `player-ratings-open` | statement | `/notifications` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `player-ratings-open.statement.f6eb3083b4` |
| 295 | 1.87 | 0.19 | estimated | `schedule-open` | statement | `/predictions/games` | `2685d46490744f3f` `SELECT now()` | `schedule-open.statement.aad09907cd` |
| 296 | 1.83 | 0.37 | estimated | `season-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `season-open.statement.c0ea220afc` |
| 297 | 1.78 | 1.78 | estimated | `api-feed-user` | statement | `/feed` | `f4c9737056eb2111` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `api-feed-user.statement.832912791d` |
| 298 | 1.78 | 0.36 | estimated | `player-ratings-open` | connection | `/users/me` |  | `player-ratings-open.connection.8400ef9de7` |
| 299 | 1.77 | 0.35 | estimated | `player-ratings-open` | connection | `/predictions/model` |  | `player-ratings-open.connection.6d4ff64b05` |
| 300 | 1.77 | 0.35 | estimated | `season-open` | network | `/events/seasons` |  | `season-open.network.40dfc68aa0` |
| 301 | 1.68 | 0.34 | estimated | `rankings-open` | statement | `/notifications` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `rankings-open.statement.987d78b2c2` |
| 302 | 1.64 | 1.64 | estimated | `search-open` | statement | `/search/posts` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `search-open.statement.c3c731e9a1` |
| 303 | 1.62 | 0.32 | estimated | `season-open` | connection | `/predictions/model` |  | `season-open.connection.69f0f3db7a` |
| 304 | 1.62 | 0.54 | estimated | `game-open` | statement | `/predictions/games/{nba_game_id}` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `game-open.statement.ef788f6a63` |
| 305 | 1.58 | 1.58 | estimated | `api-feed-guest` | statement | `/feed` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-feed-guest.statement.bd512dbde0` |
| 306 | 1.58 | 0.32 | estimated | `rankings-open` | statement | `/predictions/leaderboards` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `rankings-open.statement.a965e26f5b` |
| 307 | 1.54 | 0.51 | estimated | `feed-more` | statement | `/feed` | `14fee08409f2402f` `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` | `feed-more.statement.1962780bf2` |
| 308 | 1.51 | 0.3 | estimated | `player-ratings-open` | connection | `/notifications` |  | `player-ratings-open.connection.8fc22b9be4` |
| 309 | 1.49 | 1.49 | estimated | `search-open` | statement | `/search/posts` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `search-open.statement.2cd5a3096f` |
| 310 | 1.47 | 0.29 | estimated | `season-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `season-open.statement.78699788ca` |
| 311 | 1.45 | 0.48 | estimated | `feed-more` | statement | `/feed` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `feed-more.statement.9d6564a32f` |
| 312 | 1.45 | 1.45 | estimated | `api-feed-guest` | network | `/feed` |  | `api-feed-guest.network.42c60f7cc3` |
| 313 | 1.4 | 1.4 | estimated | `api-feed-guest` | framework | `/feed` |  | `api-feed-guest.framework.39341ec18a` |
| 314 | 1.37 | 0.46 | estimated | `game-open` | statement | `/events/games/{game_id}` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `game-open.statement.77b1504557` |
| 315 | 1.36 | 0.27 | estimated | `season-open` | connection | `/events/teams` |  | `season-open.connection.5d68b04b40` |
| 316 | 1.34 | 0.45 | estimated | `records-top` | connection | `/events/records/holders` |  | `records-top.connection.085992517c` |
| 317 | 1.31 | 1.31 | estimated | `api-search-posts` | framework | `/search/posts` |  | `api-search-posts.framework.b77cd74999` |
| 318 | 1.24 | 1.24 | estimated | `post-create` | handler | `/feed` |  | `post-create.handler.20198e10f9` |
| 319 | 1.23 | 0.25 | estimated | `rankings-open` | statement | `/predictions/leaderboards` | `4ed1f1c6e4e171aa` `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` | `rankings-open.statement.5c33a8acfb` |
| 320 | 1.21 | 1.21 | estimated | `post-like` | statement | `/feed` | `669ef55f2d330f96` `SELECT games.id FROM games WHERE games.home_team_id = %(home_team_id_1)s::BIGINT OR games.away_team_id = %(away_team_...` | `post-like.statement.122961dbf5` |
| 321 | 1.21 | 0.4 | estimated | `feed-more` | statement | `/feed` | `fce1a5cdc0a70bb9` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `feed-more.statement.778ae21ccb` |
| 322 | 1.18 | 1.18 | estimated | `search-open` | statement | `/search/posts` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `search-open.statement.4adb026731` |
| 323 | 1.11 | 0.37 | estimated | `game-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `game-open.statement.e97c5c75d5` |
| 324 | 1.09 | 0.22 | estimated | `season-open` | connection | `/events/seasons/{season}/standings` |  | `season-open.connection.2b0ec6c647` |
| 325 | 1.09 | 1.09 | estimated | `api-search-posts` | network | `/search/posts` |  | `api-search-posts.network.e16ad11b31` |
| 326 | 1.07 | 1.07 | estimated | `api-feed-user` | network | `/feed` |  | `api-feed-user.network.29e75b16b2` |
| 327 | 1.04 | 0.35 | estimated | `feed-more` | statement | `/feed` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `feed-more.statement.f8699d093a` |
| 328 | 1.02 | 0.34 | estimated | `feed-more` | statement | `/feed` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `feed-more.statement.2cee0d5f4e` |
| 329 | 1.01 | 0.34 | estimated | `player-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `player-open.statement.a76b71b2f9` |
| 330 | 1 | 0.2 | estimated | `player-ratings-open` | connection | `/ratings/players` |  | `player-ratings-open.connection.8fdc8afb8c` |
| 331 | 0.97 | 0.32 | estimated | `records-top` | connection | `/predictions/model` |  | `records-top.connection.620a21a670` |
| 332 | 0.96 | 0.32 | estimated | `player-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `player-open.statement.ecbeb79727` |
| 333 | 0.96 | 0.96 | estimated | `api-leaderboard` | network | `/predictions/leaderboards` |  | `api-leaderboard.network.0b7f87ac58` |
| 334 | 0.93 | 0.19 | estimated | `rankings-open` | connection | `/notifications` |  | `rankings-open.connection.090bf54e12` |
| 335 | 0.93 | 0.31 | estimated | `player-open` | connection | `/events/players/{player_id}` |  | `player-open.connection.7c22003a34` |
| 336 | 0.92 | 0.31 | estimated | `feed-more` | statement | `/feed` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `feed-more.statement.b70791e71d` |
| 337 | 0.89 | 0.3 | estimated | `feed-more` | statement | `/feed` | `378e51a3f03797fb` `SELECT posts.id FROM posts WHERE posts.id IN (...) AND posts.deleted_at IS NOT NULL` | `feed-more.statement.b23a54b737` |
| 338 | 0.89 | 0.3 | estimated | `player-open` | connection | `/predictions/model` |  | `player-open.connection.12b4bd2cdc` |
| 339 | 0.88 | 0.29 | estimated | `feed-more` | statement | `/feed` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `feed-more.statement.b6f7b476a5` |
| 340 | 0.88 | 0.29 | derived | `records-top` | network | `static:image` |  | `records-top.network.8eb2712511` |
| 341 | 0.85 | 0.28 | estimated | `feed-more` | statement | `/feed` | `ef717d1053f74217` `SELECT post_likes.post_id FROM post_likes WHERE post_likes.user_id = %(user_id_1)s::BIGINT AND post_likes.post_id IN ...` | `feed-more.statement.ee50ec910a` |
| 342 | 0.82 | 0.82 | estimated | `post-like` | statement | `/feed` | `14fee08409f2402f` `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` | `post-like.statement.b82e6b0671` |
| 343 | 0.82 | 0.27 | estimated | `game-open` | connection | `/events/games/{game_id}` |  | `game-open.connection.eb9340fa5f` |
| 344 | 0.79 | 0.79 | estimated | `post-like` | statement | `/feed` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `post-like.statement.6bd4de034d` |
| 345 | 0.79 | 0.26 | estimated | `game-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `game-open.statement.05d0058638` |
| 346 | 0.79 | 0.26 | estimated | `feed-more` | connection | `/feed` |  | `feed-more.connection.01514507cc` |
| 347 | 0.77 | 0.77 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-leaderboard.statement.35d28171a1` |
| 348 | 0.76 | 0.76 | estimated | `search-open` | connection | `/search/posts` |  | `search-open.connection.b322129984` |
| 349 | 0.75 | 0.25 | estimated | `game-open` | connection | `/predictions/model` |  | `game-open.connection.f03f92fca6` |
| 350 | 0.74 | 0.25 | estimated | `feed-more` | statement | `/feed` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `feed-more.statement.f351a64729` |
| 351 | 0.71 | 0.71 | estimated | `post-create` | statement | `/feed` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `post-create.statement.56cdddf8f8` |
| 352 | 0.64 | 0.21 | estimated | `game-open` | connection | `/predictions/games/{nba_game_id}` |  | `game-open.connection.3f79cdcb3c` |
| 353 | 0.64 | 0.64 | estimated | `api-search-posts` | statement | `/search/posts` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `api-search-posts.statement.07637b926d` |
| 354 | 0.62 | 0.62 | estimated | `api-feed-user` | statement | `/feed` | `669ef55f2d330f96` `SELECT games.id FROM games WHERE games.home_team_id = %(home_team_id_1)s::BIGINT OR games.away_team_id = %(away_team_...` | `api-feed-user.statement.878457b427` |
| 355 | 0.6 | 0.6 | estimated | `post-create` | statement | `/feed` | `669ef55f2d330f96` `SELECT games.id FROM games WHERE games.home_team_id = %(home_team_id_1)s::BIGINT OR games.away_team_id = %(away_team_...` | `post-create.statement.dc47914edb` |
| 356 | 0.6 | 0.6 | estimated | `api-feed-guest` | statement | `/feed` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `api-feed-guest.statement.43d7650bc3` |
| 357 | 0.59 | 0.59 | estimated | `api-search-posts` | statement | `/search/posts` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `api-search-posts.statement.96e71df5c9` |
| 358 | 0.57 | 0.57 | estimated | `api-feed-user` | statement | `/feed` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `api-feed-user.statement.8205ce3616` |
| 359 | 0.57 | 0.57 | estimated | `api-feed-user` | statement | `/feed` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `api-feed-user.statement.da324c8782` |
| 360 | 0.56 | 0.56 | estimated | `search-open` | statement | `/search/posts` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `search-open.statement.9c3c42eeec` |
| 361 | 0.54 | 0.54 | estimated | `api-search-posts` | statement | `/search/posts` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-search-posts.statement.2d7385a562` |
| 362 | 0.53 | 0.53 | estimated | `api-feed-guest` | statement | `/feed` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `api-feed-guest.statement.f4d5feaf0b` |
| 363 | 0.48 | 0.48 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `api-leaderboard.statement.6015e0b376` |
| 364 | 0.48 | 0.48 | estimated | `api-feed-user` | statement | `/feed` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `api-feed-user.statement.9afd0ec380` |
| 365 | 0.47 | 0.47 | estimated | `post-create` | statement | `/feed` | `14fee08409f2402f` `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` | `post-create.statement.9942700d77` |
| 366 | 0.44 | 0.44 | estimated | `thread-open` | handler | `/feed` |  | `thread-open.handler.0733778582` |
| 367 | 0.43 | 0.43 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `37539108e76eff86` `SELECT prediction_models.key, prediction_models.name, model_predictions.home_win_prob, model_predictions.home_won, co...` | `api-leaderboard.statement.23dbe61fc1` |
| 368 | 0.41 | 0.41 | estimated | `api-feed-user` | statement | `/feed` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-feed-user.statement.fb86892734` |
| 369 | 0.41 | 0.41 | estimated | `api-feed-user` | statement | `/feed` | `14fee08409f2402f` `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` | `api-feed-user.statement.3483fdbeb6` |
| 370 | 0.37 | 0.37 | estimated | `search-open` | statement | `/search/posts` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `search-open.statement.5d46cd2494` |
| 371 | 0.36 | 0.36 | estimated | `api-feed-user` | statement | `/feed` | `fce1a5cdc0a70bb9` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `api-feed-user.statement.2046f6637f` |
| 372 | 0.36 | 0.36 | estimated | `api-search-posts` | statement | `/search/posts` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `api-search-posts.statement.3198f41ed4` |
| 373 | 0.33 | 0.33 | estimated | `post-like` | statement | `/feed` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `post-like.statement.eccf060a05` |
| 374 | 0.32 | 0.32 | estimated | `api-search-posts` | statement | `/search/posts` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `api-search-posts.statement.01f0cfc454` |
| 375 | 0.31 | 0.31 | estimated | `post-like` | connection | `/feed` |  | `post-like.connection.61fb7cc19d` |
| 376 | 0.3 | 0.3 | estimated | `post-create` | connection | `/feed` |  | `post-create.connection.06ccaf9e15` |
| 377 | 0.3 | 0.3 | estimated | `post-like` | statement | `/feed` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `post-like.statement.ca481e33dc` |
| 378 | 0.28 | 0.28 | estimated | `api-feed-guest` | statement | `/feed` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `api-feed-guest.statement.281e2fe28e` |
| 379 | 0.28 | 0.28 | estimated | `api-feed-user` | statement | `/feed` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `api-feed-user.statement.e7b91a798d` |
| 380 | 0.28 | 0.28 | estimated | `api-feed-user` | statement | `/feed` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `api-feed-user.statement.dc567c43d0` |
| 381 | 0.27 | 0.27 | estimated | `api-feed-guest` | statement | `/feed` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `api-feed-guest.statement.73e90e48bb` |
| 382 | 0.27 | 0.27 | estimated | `post-create` | statement | `/feed` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `post-create.statement.43712003e5` |
| 383 | 0.27 | 0.27 | estimated | `thread-open` | connection | `/feed` |  | `thread-open.connection.5f21c35f9d` |
| 384 | 0.26 | 0.26 | estimated | `api-search-posts` | statement | `/search/posts` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `api-search-posts.statement.a589e71ec3` |
| 385 | 0.26 | 0.26 | estimated | `post-create` | statement | `/feed` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `post-create.statement.0edb8ab063` |
| 386 | 0.25 | 0.25 | estimated | `api-feed-user` | statement | `/feed` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `api-feed-user.statement.0f59f83981` |
| 387 | 0.25 | 0.25 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-leaderboard.statement.6762d7648e` |
| 388 | 0.24 | 0.24 | estimated | `api-feed-user` | statement | `/feed` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `api-feed-user.statement.52a22213c2` |
| 389 | 0.24 | 0.24 | estimated | `api-feed-user` | statement | `/feed` | `378e51a3f03797fb` `SELECT posts.id FROM posts WHERE posts.id IN (...) AND posts.deleted_at IS NOT NULL` | `api-feed-user.statement.766f24e667` |
| 390 | 0.23 | 0.23 | estimated | `api-feed-user` | statement | `/feed` | `ef717d1053f74217` `SELECT post_likes.post_id FROM post_likes WHERE post_likes.user_id = %(user_id_1)s::BIGINT AND post_likes.post_id IN ...` | `api-feed-user.statement.2d1e05d31e` |
| 391 | 0.23 | 0.23 | estimated | `api-feed-user` | statement | `/feed` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-feed-user.statement.c557b8bd12` |
| 392 | 0.22 | 0.22 | estimated | `api-feed-guest` | statement | `/feed` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `api-feed-guest.statement.1a264f3e7e` |
| 393 | 0.22 | 0.22 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `api-leaderboard.statement.d70bfc542d` |
| 394 | 0.19 | 0.19 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `4ed1f1c6e4e171aa` `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` | `api-leaderboard.statement.e788b9cff5` |
| 395 | 0.15 | 0.15 | estimated | `api-feed-user` | connection | `/feed` |  | `api-feed-user.connection.e0291b7791` |
| 396 | 0.15 | 0.15 | estimated | `api-feed-guest` | connection | `/feed` |  | `api-feed-guest.connection.24a8c84c79` |
| 397 | 0.14 | 0.14 | estimated | `api-search-posts` | connection | `/search/posts` |  | `api-search-posts.connection.031e68ec9b` |
| 398 | 0.14 | 0.14 | estimated | `api-leaderboard` | connection | `/predictions/leaderboards` |  | `api-leaderboard.connection.57de0cc77e` |
| 399 | 0.04 | 0.04 | derived | `api-search-posts` | runner |  |  | `api-search-posts.runner.2094c08aa9` |
| 400 | 0.03 | 0.03 | derived | `api-leaderboard` | runner |  |  | `api-leaderboard.runner.c74691b557` |
| 401 | 0.03 | 0.03 | derived | `api-feed-guest` | runner |  |  | `api-feed-guest.runner.0eb4375285` |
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
| `api-feed-guest` | 30 | 53.06 | 54.55 | 61.06 | 105.38 | measured | [waterfall-api-feed-guest.txt](waterfall-api-feed-guest.txt) |
| `api-feed-user` | 30 | 66.73 | 68.33 | 72.24 | 72.32 | measured | [waterfall-api-feed-user.txt](waterfall-api-feed-user.txt) |
| `api-leaderboard` | 30 | 12.75 | 13.22 | 14.83 | 15.56 | measured | [waterfall-api-leaderboard.txt](waterfall-api-leaderboard.txt) |
| `api-search-posts` | 30 | 11.38 | 11.94 | 13.6 | 14.45 | measured | [waterfall-api-search-posts.txt](waterfall-api-search-posts.txt) |
| `feed-more` | 5 | 113.95 | 120.17 | none (5 samples; p95 needs at least 20) | 124.8 | measured | [waterfall-feed-more.txt](waterfall-feed-more.txt) |
| `game-open` | 5 | 160.66 | 172.31 | none (5 samples; p95 needs at least 20) | 205.92 | measured | [waterfall-game-open.txt](waterfall-game-open.txt) |
| `home-guest-cold` | 5 | 215.68 | 229.72 | none (5 samples; p95 needs at least 20) | 236.64 | measured | [waterfall-home-guest-cold.txt](waterfall-home-guest-cold.txt) |
| `home-guest-mobile` | 3 | 1680.81 | 1682.36 | none (3 samples; p95 needs at least 20) | 1687.45 | measured | [waterfall-home-guest-mobile.txt](waterfall-home-guest-mobile.txt) |
| `home-user` | 5 | 238.86 | 252.3 | none (5 samples; p95 needs at least 20) | 275.31 | measured | [waterfall-home-user.txt](waterfall-home-user.txt) |
| `pick-make` | 3 | 55.2 | 57.89 | none (3 samples; p95 needs at least 20) | 76.06 | measured | [waterfall-pick-make.txt](waterfall-pick-make.txt) |
| `player-open` | 5 | 190.61 | 196.36 | none (5 samples; p95 needs at least 20) | 220.53 | measured | [waterfall-player-open.txt](waterfall-player-open.txt) |
| `player-ratings-open` | 5 | 253.31 | 261.58 | none (5 samples; p95 needs at least 20) | 268.15 | measured | [waterfall-player-ratings-open.txt](waterfall-player-ratings-open.txt) |
| `post-create` | 5 | 58.08 | 66.09 | none (5 samples; p95 needs at least 20) | 71.41 | measured | [waterfall-post-create.txt](waterfall-post-create.txt) |
| `post-like` | 5 | 73.48 | 79.78 | none (5 samples; p95 needs at least 20) | 103.79 | measured | [waterfall-post-like.txt](waterfall-post-like.txt) |
| `rankings-open` | 5 | 164.86 | 174.18 | none (5 samples; p95 needs at least 20) | 216.11 | measured | [waterfall-rankings-open.txt](waterfall-rankings-open.txt) |
| `records-top` | 5 | 281.97 | 311.24 | none (5 samples; p95 needs at least 20) | 422.79 | measured | [waterfall-records-top.txt](waterfall-records-top.txt) |
| `schedule-open` | 5 | 189.84 | 202.22 | none (5 samples; p95 needs at least 20) | 218.01 | measured | [waterfall-schedule-open.txt](waterfall-schedule-open.txt) |
| `search-open` | 5 | 181.41 | 191.89 | none (5 samples; p95 needs at least 20) | 220.63 | measured | [waterfall-search-open.txt](waterfall-search-open.txt) |
| `season-open` | 5 | 202.58 | 207.64 | none (5 samples; p95 needs at least 20) | 236.76 | measured | [waterfall-season-open.txt](waterfall-season-open.txt) |
| `thread-open` | 5 | 175.69 | 178.98 | none (5 samples; p95 needs at least 20) | 262.13 | measured | [waterfall-thread-open.txt](waterfall-thread-open.txt) |

## How the page loaded

Medians over the iterations, as the browser reported them. Layout shift has no unit: 0 means that nothing moved.

| Scenario | First byte ms | First content ms | Largest content ms | Layout shift | Long tasks ms | JavaScript bytes | All bytes | Kind |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `feed-more` | not reported | not reported | not reported | 0 | 0 | 0 | 3033 | measured |
| `game-open` | 6.1 | 140 | 184 | 0.0012 | 0 | 3420 | 7741 | measured |
| `home-guest-cold` | 6.4 | 204 | 248 | 0.0012 | 0 | 182161 | 212758 | measured |
| `home-guest-mobile` | 156.4 | 1216 | 1240 | 0.0132 | 0 | 182161 | 218243 | measured |
| `home-user` | 6.8 | 152 | 268 | 0.0015 | 0 | 3240 | 11182 | measured |
| `pick-make` | not reported | not reported | not reported | 0 | 0 | 0 | 487 | measured |
| `player-open` | 6.8 | 144 | 200 | 0.0012 | 0 | 3420 | 44865 | measured |
| `player-ratings-open` | 6 | 192 | 232 | 0.0012 | 0 | 193930 | 237421 | measured |
| `post-create` | not reported | not reported | not reported | 0 | 0 | 0 | 435 | measured |
| `post-like` | not reported | not reported | not reported | 0 | 0 | 0 | 3796 | measured |
| `rankings-open` | 6.4 | 136 | 168 | 0.0015 | 0 | 3420 | 17667 | measured |
| `records-top` | 4.6 | 172 | 228 | 0.0012 | 53 | 203353 | 292102 | measured |
| `schedule-open` | 4.8 | 140 | 220 | 0.0633 | 0 | 3240 | 47504 | measured |
| `search-open` | 5.6 | 128 | 160 | 0.0402 | 0 | 2520 | 17857 | measured |
| `season-open` | 5 | 140 | 184 | 0.0012 | 0 | 4140 | 22090 | measured |
| `thread-open` | 5.2 | 168 | 240 | 0.0425 | 0 | 2160 | 11307 | measured |

## Requests and their database statements

Statements and bytes are the largest seen in any single request, because a page can load different content each time.

| Scenario | Route | Requests | Statements (derived) | Response bytes (measured) | Median ms (measured) |
| --- | --- | --- | --- | --- | --- |
| `api-feed-guest` | `/feed` | 30 | 9 | 3988 | 54.53 |
| `api-feed-user` | `/feed` | 30 | 16 | 3996 | 68.31 |
| `api-leaderboard` | `/predictions/leaderboards` | 30 | 7 | 11296 | 13.19 |
| `api-search-posts` | `/search/posts` | 30 | 7 | 12680 | 11.9 |
| `feed-more` | `/feed` | 5 | 16 | 3448 | 79.11 |
| `game-open` | `/events/games/{game_id}` | 5 | 3 | 1253 | 12.39 |
| `game-open` | `/predictions/games/{nba_game_id}` | 5 | 7 | 241 | 18.29 |
| `game-open` | `/predictions/model` | 5 | 3 | 888 | 18.92 |
| `game-open` | `static:document` | 5 | not known (uninstrumented) | 6010 | 23.25 |
| `game-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 9.17 |
| `game-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 7.86 |
| `game-open` | `static:script` | 95 | not known (uninstrumented) | 427898 | 35.55 |
| `game-open` | `static:stylesheet` | 30 | not known (uninstrumented) | 36632 | 34.99 |
| `home-guest-cold` | `/events/games/recent` | 2 | 4 | 1788 | 23.54 |
| `home-guest-cold` | `/feed` | 5 | 9 | 3387 | 165.11 |
| `home-guest-cold` | `/predictions/model` | 5 | 3 | 888 | 34.49 |
| `home-guest-cold` | `static:document` | 5 | not known (uninstrumented) | 6010 | 27.14 |
| `home-guest-cold` | `static:image` | 5 | not known (uninstrumented) | 11385 | 20.19 |
| `home-guest-cold` | `static:other` | 5 | not known (uninstrumented) | 2893 | 25.79 |
| `home-guest-cold` | `static:script` | 60 | not known (uninstrumented) | 427898 | 39.27 |
| `home-guest-cold` | `static:stylesheet` | 20 | not known (uninstrumented) | 36632 | 25.66 |
| `home-guest-mobile` | `/events/games/recent` | 3 | 4 | 1788 | 161.1 |
| `home-guest-mobile` | `/feed` | 6 | 9 | 3418 | 362.31 |
| `home-guest-mobile` | `/predictions/model` | 3 | 3 | 888 | 313.22 |
| `home-guest-mobile` | `static:document` | 3 | not known (uninstrumented) | 6010 | 176.09 |
| `home-guest-mobile` | `static:image` | 3 | not known (uninstrumented) | 11385 | 407.39 |
| `home-guest-mobile` | `static:other` | 3 | not known (uninstrumented) | 2893 | 346.57 |
| `home-guest-mobile` | `static:script` | 36 | not known (uninstrumented) | 427898 | 182.86 |
| `home-guest-mobile` | `static:stylesheet` | 12 | not known (uninstrumented) | 36632 | 271.66 |
| `home-user` | `/events/games/recent` | 5 | 4 | 1788 | 29.1 |
| `home-user` | `/feed` | 5 | 16 | 3446 | 113.69 |
| `home-user` | `/notifications` | 5 | 4 | 2 | 26.24 |
| `home-user` | `/predictions/model` | 5 | 3 | 888 | 29.73 |
| `home-user` | `/users/me` | 5 | 5 | 324 | 21.21 |
| `home-user` | `static:document` | 5 | not known (uninstrumented) | 6010 | 24.3 |
| `home-user` | `static:image` | 5 | not known (uninstrumented) | 11385 | 14.86 |
| `home-user` | `static:other` | 5 | not known (uninstrumented) | 2893 | 12.19 |
| `home-user` | `static:script` | 90 | not known (uninstrumented) | 427898 | 25.01 |
| `home-user` | `static:stylesheet` | 25 | not known (uninstrumented) | 36632 | 20.72 |
| `pick-make` | `/predictions/picks/{nba_game_id}` | 3 | 10 | 276 | 19.79 |
| `player-open` | `/events/players/{player_id}` | 5 | 4 | 2395 | 29.05 |
| `player-open` | `/events/players/{player_id}/games` | 5 | 3 | 36581 | 23.93 |
| `player-open` | `/predictions/model` | 5 | 3 | 888 | 19.85 |
| `player-open` | `/ratings/players/{player_id}` | 5 | not known (uninstrumented) | 283 | 1.86 |
| `player-open` | `static:document` | 5 | not known (uninstrumented) | 6010 | 27.36 |
| `player-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 11.33 |
| `player-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 7.22 |
| `player-open` | `static:script` | 95 | not known (uninstrumented) | 427898 | 39.3 |
| `player-open` | `static:stylesheet` | 20 | not known (uninstrumented) | 36632 | 25.46 |
| `player-ratings-open` | `/notifications` | 5 | 4 | 2 | 34.99 |
| `player-ratings-open` | `/predictions/model` | 5 | 3 | 888 | 26.53 |
| `player-ratings-open` | `/ratings/players` | 5 | 4 | 8202 | 25.7 |
| `player-ratings-open` | `/users/me` | 5 | 5 | 324 | 20.25 |
| `player-ratings-open` | `static:document` | 5 | not known (uninstrumented) | 6010 | 24.39 |
| `player-ratings-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 16.12 |
| `player-ratings-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 12.21 |
| `player-ratings-open` | `static:script` | 115 | not known (uninstrumented) | 427898 | 55.3 |
| `player-ratings-open` | `static:stylesheet` | 45 | not known (uninstrumented) | 36632 | 46.13 |
| `post-create` | `/feed` | 2 | 14 | 2854 | 101.8 |
| `post-create` | `/posts` | 5 | 11 | 218 | 20.12 |
| `post-like` | `/feed` | 6 | 16 | 3448 | 95.35 |
| `post-like` | `/posts/{post_id}/like` | 5 | 12 | 0 | 23.04 |
| `rankings-open` | `/notifications` | 5 | 4 | 2 | 20.52 |
| `rankings-open` | `/predictions/leaderboards` | 5 | 7 | 11296 | 26.54 |
| `rankings-open` | `/predictions/model` | 5 | 3 | 888 | 18.6 |
| `rankings-open` | `/users/me` | 5 | 5 | 324 | 19.19 |
| `rankings-open` | `static:document` | 5 | not known (uninstrumented) | 6010 | 22.14 |
| `rankings-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 7.5 |
| `rankings-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 6.83 |
| `rankings-open` | `static:script` | 95 | not known (uninstrumented) | 427898 | 37.42 |
| `rankings-open` | `static:stylesheet` | 20 | not known (uninstrumented) | 36632 | 33.98 |
| `records-top` | `/events/records` | 5 | 1 | 39239 | 13.76 |
| `records-top` | `/events/records/holders` | 5 | 16 | 16808 | 88.44 |
| `records-top` | `/predictions/model` | 5 | 3 | 888 | 18.86 |
| `records-top` | `static:document` | 5 | not known (uninstrumented) | 6010 | 24.95 |
| `records-top` | `static:image` | 5 | not known (uninstrumented) | 11385 | 11.09 |
| `records-top` | `static:other` | 5 | not known (uninstrumented) | 2893 | 8.05 |
| `records-top` | `static:script` | 120 | not known (uninstrumented) | 427898 | 52.66 |
| `records-top` | `static:stylesheet` | 35 | not known (uninstrumented) | 36632 | 46.29 |
| `schedule-open` | `/events/seasons/{season}/schedule` | 5 | 5 | 37187 | 22.32 |
| `schedule-open` | `/notifications` | 5 | 4 | 2 | 20.5 |
| `schedule-open` | `/predictions/games` | 5 | 13 | 3786 | 32.48 |
| `schedule-open` | `/predictions/model` | 5 | 3 | 888 | 19.45 |
| `schedule-open` | `/users/me` | 5 | 5 | 324 | 16.01 |
| `schedule-open` | `static:document` | 5 | not known (uninstrumented) | 6010 | 24.05 |
| `schedule-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 3.55 |
| `schedule-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 7.95 |
| `schedule-open` | `static:script` | 90 | not known (uninstrumented) | 427898 | 37.16 |
| `schedule-open` | `static:stylesheet` | 25 | not known (uninstrumented) | 36632 | 34.23 |
| `search-open` | `/events/players` | 5 | 1 | 2 | 18.5 |
| `search-open` | `/predictions/model` | 5 | 3 | 888 | 26.48 |
| `search-open` | `/search/accounts` | 5 | 1 | 31 | 22.78 |
| `search-open` | `/search/posts` | 5 | 7 | 12680 | 32.88 |
| `search-open` | `static:document` | 5 | not known (uninstrumented) | 6010 | 25.23 |
| `search-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 7.37 |
| `search-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 12.44 |
| `search-open` | `static:script` | 70 | not known (uninstrumented) | 427898 | 21.15 |
| `search-open` | `static:stylesheet` | 20 | not known (uninstrumented) | 36632 | 17.34 |
| `season-open` | `/events/seasons` | 5 | 1 | 81 | 11.8 |
| `season-open` | `/events/seasons/{season}/champion` | 5 | 2 | 67 | 15.8 |
| `season-open` | `/events/seasons/{season}/standings` | 5 | 3 | 5695 | 19.1 |
| `season-open` | `/events/teams` | 5 | 1 | 8579 | 12.44 |
| `season-open` | `/predictions/model` | 5 | 3 | 888 | 19.56 |
| `season-open` | `/ratings/teams` | 5 | 1 | 27 | 13.01 |
| `season-open` | `static:document` | 5 | not known (uninstrumented) | 6010 | 22.44 |
| `season-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 9.84 |
| `season-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 6.36 |
| `season-open` | `static:script` | 115 | not known (uninstrumented) | 427898 | 40.59 |
| `season-open` | `static:stylesheet` | 35 | not known (uninstrumented) | 36632 | 34.45 |
| `thread-open` | `/events/games/recent` | 5 | 4 | 1788 | 21.43 |
| `thread-open` | `/feed` | 5 | 9 | 3394 | 90.85 |
| `thread-open` | `/feed/thread/{post_id}` | 5 | 11 | 1899 | 39.71 |
| `thread-open` | `/predictions/model` | 5 | 3 | 888 | 31.53 |
| `thread-open` | `static:document` | 5 | not known (uninstrumented) | 6010 | 22.36 |
| `thread-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 13.16 |
| `thread-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 9.88 |
| `thread-open` | `static:script` | 60 | not known (uninstrumented) | 427898 | 30.97 |
| `thread-open` | `static:stylesheet` | 20 | not known (uninstrumented) | 36632 | 19.34 |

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
| 1237.14 | 41.24 | 30 | 120 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 2.6 | 0.09 | 30 | 17 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 1.56 | 0.05 | 30 | 37 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 1.2 | 0.04 | 30 | 22 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 1.19 | 0.04 | 30 | 130 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 1.14 | 0.04 | 30 | 120 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.27 | 0.03 | 8 | 8 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 0.23 | 0.01 | 21 | 0 | measured | `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` |
| 0.14 | 0.02 | 8 | 0 | measured | `SELECT posts.id FROM posts WHERE posts.id IN ($1::BIGINT) AND posts.deleted_at IS NOT NULL` |
| 0.08 | 0.01 | 8 | 0 | measured | `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` |

### `api-feed-user`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 1437.14 | 47.9 | 30 | 240 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 11.24 | 0.37 | 30 | 1290 | measured | `SELECT games.id FROM games WHERE games.home_team_id = $1::BIGINT OR games.away_team_id = $2::BIGINT` |
| 2.64 | 0.09 | 30 | 13 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 2.33 | 0.08 | 30 | 600 | measured | `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` |
| 1.43 | 0.05 | 30 | 32 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 1.17 | 0.04 | 30 | 123 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 1.1 | 0.04 | 30 | 17 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.97 | 0.03 | 30 | 120 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.81 | 0.03 | 30 | 30 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.76 | 0.03 | 30 | 30 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |

### `api-leaderboard`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 84.72 | 2.82 | 30 | 9000 | measured | `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = $1::VARCHAR) AS won, count(*) FIL...` |
| 3.93 | 0.13 | 30 | 1620 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 1.07 | 0.04 | 30 | 0 | measured | `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` |
| 0.77 | 0.03 | 30 | 30 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.74 | 0.02 | 30 | 30 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.65 | 0.02 | 30 | 30 | measured | `SELECT prediction_models.key, prediction_models.name, model_predictions.home_win_prob, model_predictions.home_won, co...` |
| 0.09 | 0 | 30 | 0 | measured | `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` |

### `api-search-posts`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 60.59 | 2.02 | 30 | 600 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 2.89 | 0.1 | 30 | 90 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 2.7 | 0.09 | 30 | 120 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 1.75 | 0.06 | 30 | 600 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 1.72 | 0.06 | 30 | 600 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 1.42 | 0.05 | 30 | 30 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.31 | 0.01 | 30 | 0 | measured | `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` |

### `feed-more`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 524.09 | 52.41 | 10 | 80 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 379.38 | 75.88 | 5 | 40 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 19.5 | 3.9 | 5 | 1500 | measured | `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = $1::VARCHAR) AS won, count(*) FIL...` |
| 7.95 | 0.53 | 15 | 645 | measured | `SELECT games.id FROM games WHERE games.home_team_id = $1::BIGINT OR games.away_team_id = $2::BIGINT` |
| 2.03 | 0.41 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.6 | 0.11 | 15 | 300 | measured | `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` |
| 1.49 | 0.07 | 20 | 334 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 1.45 | 0.29 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 1.4 | 0.09 | 15 | 13 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 1.29 | 0.04 | 35 | 35 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |

### `game-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 0.64 | 0.06 | 10 | 600 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.48 | 0.1 | 5 | 5 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |
| 0.4 | 0.08 | 5 | 5 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |
| 0.32 | 0.06 | 5 | 5 | measured | `SELECT picks.nba_game_id, count(*) FILTER (WHERE picks.picked_side = $1::VARCHAR) AS anon_1, count(*) AS count_1 FROM...` |
| 0.26 | 0.05 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.23 | 0.05 | 5 | 0 | measured | `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` |
| 0.15 | 0.03 | 5 | 0 | measured | `SELECT player_game_stats.id, player_game_stats.game_id, player_game_stats.player_id, player_game_stats.team_id, playe...` |
| 0.11 | 0.02 | 5 | 0 | measured | `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` |
| 0.03 | 0.01 | 5 | 0 | measured | `SELECT model_predictions.nba_game_id, prediction_models.key, model_predictions.home_win_prob, model_predictions.expec...` |
| 0.02 | 0 | 5 | 0 | measured | `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` |

### `home-guest-cold`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 360.27 | 72.05 | 5 | 20 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 308.16 | 61.63 | 5 | 20 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 1.19 | 0.12 | 10 | 4 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 0.91 | 0.3 | 3 | 90 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.61 | 0.06 | 10 | 10 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 0.58 | 0.06 | 10 | 44 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.52 | 0.05 | 10 | 9 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.46 | 0.05 | 10 | 40 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.27 | 0.05 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.26 | 0.09 | 3 | 45 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |

### `home-guest-mobile`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 140.67 | 46.89 | 3 | 12 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 132.87 | 44.29 | 3 | 12 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 0.62 | 0.21 | 3 | 90 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.55 | 0.09 | 6 | 1 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 0.29 | 0.05 | 6 | 6 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 0.27 | 0.04 | 6 | 26 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.23 | 0.04 | 6 | 24 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.22 | 0.04 | 6 | 3 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.2 | 0.07 | 3 | 180 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.2 | 0.07 | 3 | 45 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |

### `home-user`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 389.41 | 77.88 | 5 | 40 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 264.22 | 52.84 | 5 | 40 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 5.75 | 0.57 | 10 | 430 | measured | `SELECT games.id FROM games WHERE games.home_team_id = $1::BIGINT OR games.away_team_id = $2::BIGINT` |
| 3.59 | 0.72 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.51 | 0.3 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 1.11 | 0.11 | 10 | 200 | measured | `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` |
| 0.94 | 0.05 | 20 | 20 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.91 | 0.09 | 10 | 7 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 0.5 | 0.05 | 10 | 44 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.49 | 0.1 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower_user...` |

### `pick-make`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 1.39 | 0.23 | 6 | 36 | measured | `SELECT picks.nba_game_id, count(*) FILTER (WHERE picks.picked_side = $1::VARCHAR) AS anon_1, count(*) AS count_1 FROM...` |
| 1.26 | 0.42 | 3 | 3 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 0.92 | 0.31 | 3 | 3 | measured | `INSERT INTO picks (user_id, nba_game_id, season, game_date, picked_side, picked_team_id, model_prediction_id, model_p...` |
| 0.9 | 0.08 | 12 | 720 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.68 | 0.11 | 6 | 18 | measured | `SELECT picks.id, picks.user_id, picks.nba_game_id, picks.season, picks.game_date, picks.picked_side, picks.picked_tea...` |
| 0.62 | 0.1 | 6 | 48 | measured | `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` |
| 0.58 | 0.04 | 15 | 15 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.47 | 0.16 | 3 | 120 | measured | `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` |
| 0.36 | 0.04 | 9 | 540 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url ...` |
| 0.35 | 0.04 | 9 | 9 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |

### `player-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 8.8 | 1.76 | 5 | 250 | measured | `SELECT player_game_stats.id, player_game_stats.game_id, player_game_stats.player_id, player_game_stats.team_id, playe...` |
| 8.25 | 1.65 | 5 | 5 | measured | `SELECT games.game_type, count(*) AS games_played, count(*) FILTER (WHERE player_game_stats.starter) AS games_started,...` |
| 7.51 | 1.5 | 5 | 5 | measured | `SELECT games.season, games.game_type, coalesce(team_eras.abbreviation, teams.abbreviation) AS coalesce_1 FROM player_...` |
| 6.99 | 1.4 | 5 | 5 | measured | `SELECT games.season, games.game_type, count(*) AS games_played, count(*) FILTER (WHERE player_game_stats.starter) AS ...` |
| 0.4 | 0.08 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.39 | 0.04 | 10 | 10 | measured | `SELECT players.id, players.nba_person_id, players.first_name, players.last_name, players.birth_date, players.height_i...` |
| 0.27 | 0.05 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.12 | 0.02 | 5 | 0 | measured | `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` |
| 0.02 | 0 | 5 | 0 | measured | `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` |

### `player-ratings-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 5.2 | 1.04 | 5 | 250 | measured | `SELECT player_ratings.player_id, rank() OVER (ORDER BY player_ratings.rating DESC) AS rank, count(*) OVER () AS total...` |
| 1.93 | 0.39 | 5 | 25 | measured | `SELECT DISTINCT player_season_ratings.season FROM player_season_ratings` |
| 1.91 | 0.38 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 0.47 | 0.09 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower_user...` |
| 0.45 | 0.05 | 10 | 10 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.45 | 0.09 | 5 | 250 | measured | `SELECT players.id, players.first_name, players.last_name FROM players WHERE players.id IN ($1 )` |
| 0.43 | 0.04 | 10 | 10 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.34 | 0.07 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.25 | 0.05 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.14 | 0.03 | 5 | 0 | measured | `SELECT notifications.id, notifications.recipient_user_id, notifications.type, notifications.actor_user_id, notificati...` |

### `post-create`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 390.76 | 78.15 | 5 | 40 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 328.52 | 65.7 | 5 | 40 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 20.7 | 4.14 | 5 | 1500 | measured | `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = $1::VARCHAR) AS won, count(*) FIL...` |
| 5.18 | 1.04 | 5 | 5 | measured | `INSERT INTO posts (author_id, text, is_reply, parent_post_id, is_repost, original_post_id, reported, deleted_at, link...` |
| 5.11 | 0.51 | 10 | 430 | measured | `SELECT games.id FROM games WHERE games.home_team_id = $1::BIGINT OR games.away_team_id = $2::BIGINT` |
| 2.01 | 0.4 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.64 | 0.04 | 45 | 45 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 1.48 | 0.1 | 15 | 307 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 1.46 | 0.29 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 1.15 | 0.11 | 10 | 6 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |

### `post-like`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 570.63 | 57.06 | 10 | 80 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 372.32 | 74.46 | 5 | 40 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 20.48 | 4.1 | 5 | 1500 | measured | `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = $1::VARCHAR) AS won, count(*) FIL...` |
| 6.87 | 0.46 | 15 | 645 | measured | `SELECT games.id FROM games WHERE games.home_team_id = $1::BIGINT OR games.away_team_id = $2::BIGINT` |
| 1.96 | 0.39 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.8 | 0.04 | 50 | 50 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 1.75 | 0.09 | 20 | 334 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 1.63 | 0.11 | 15 | 300 | measured | `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` |
| 1.47 | 0.29 | 5 | 5 | measured | `INSERT INTO post_likes (user_id, post_id) VALUES ($1::BIGINT, $2::BIGINT) RETURNING post_likes.created_at` |
| 1.39 | 0.09 | 15 | 7 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |

### `rankings-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 18.8 | 3.76 | 5 | 1500 | measured | `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = $1::VARCHAR) AS won, count(*) FIL...` |
| 1.72 | 0.34 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 0.98 | 0.2 | 5 | 270 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.57 | 0.04 | 15 | 15 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.49 | 0.1 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower_user...` |
| 0.41 | 0.04 | 10 | 10 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.27 | 0.05 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.26 | 0.05 | 5 | 0 | measured | `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` |
| 0.21 | 0.04 | 5 | 5 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.15 | 0.03 | 5 | 5 | measured | `SELECT prediction_models.key, prediction_models.name, model_predictions.home_win_prob, model_predictions.home_won, co...` |

### `records-top`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 31.27 | 6.25 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 26.99 | 5.4 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 25.04 | 5.01 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 20.63 | 4.13 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 7.61 | 1.52 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 6.23 | 1.25 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 6.14 | 1.23 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 4.77 | 0.95 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 4.36 | 0.87 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 4.03 | 0.81 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |

### `schedule-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 1.77 | 0.35 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.37 | 0.27 | 5 | 30 | measured | `SELECT picks.nba_game_id, count(*) FILTER (WHERE picks.picked_side = $1::VARCHAR) AS anon_1, count(*) AS count_1 FROM...` |
| 0.82 | 0.08 | 10 | 600 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.62 | 0.12 | 5 | 40 | measured | `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` |
| 0.61 | 0.04 | 15 | 15 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.6 | 0.12 | 5 | 200 | measured | `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` |
| 0.55 | 0.11 | 5 | 15 | measured | `SELECT picks.id, picks.user_id, picks.nba_game_id, picks.season, picks.game_date, picks.picked_side, picks.picked_tea...` |
| 0.5 | 0.1 | 5 | 300 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |
| 0.47 | 0.09 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower_user...` |
| 0.46 | 0.05 | 10 | 600 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url ...` |

### `search-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 18.54 | 3.71 | 5 | 100 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 7.45 | 1.49 | 5 | 0 | measured | `SELECT players.id, players.nba_person_id, players.first_name, players.last_name, players.birth_date, players.height_i...` |
| 0.67 | 0.13 | 5 | 20 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 0.67 | 0.13 | 5 | 15 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 0.59 | 0.12 | 5 | 0 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.51 | 0.1 | 5 | 100 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.45 | 0.09 | 5 | 100 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.29 | 0.06 | 5 | 5 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.25 | 0.05 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.11 | 0.02 | 5 | 0 | measured | `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` |

### `season-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 2.72 | 0.54 | 5 | 40 | measured | `SELECT DISTINCT games.season FROM games ORDER BY games.season DESC` |
| 1.49 | 0.3 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.43 | 0.09 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.34 | 0.03 | 10 | 10 | measured | `SELECT EXISTS (SELECT * FROM games WHERE games.season = $1::VARCHAR) AS anon_1` |
| 0.26 | 0.05 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.21 | 0.04 | 5 | 25 | measured | `SELECT DISTINCT team_season_ratings.season FROM team_season_ratings` |
| 0.2 | 0.04 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url ...` |
| 0.19 | 0.04 | 5 | 0 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.09 | 0.02 | 5 | 0 | measured | `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` |
| 0.02 | 0 | 5 | 0 | measured | `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` |

### `thread-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 332.26 | 66.45 | 5 | 20 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 225.23 | 45.05 | 5 | 20 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 1.5 | 0.1 | 15 | 4 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 1.36 | 0.27 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.76 | 0.05 | 15 | 13 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 0.65 | 0.04 | 15 | 52 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.54 | 0.04 | 15 | 45 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.51 | 0.03 | 15 | 5 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.42 | 0.08 | 5 | 75 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |
| 0.36 | 0.07 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |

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
