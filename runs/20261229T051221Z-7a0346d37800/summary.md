# Performance report

Where the time went when the scenarios below ran on one computer against a local copy of the app. A scenario is a scripted visit, and each repetition of it is an iteration. The times are not those of the live site; compare them only with another run on the same computer.

## What was run

|  | Value |
| --- | --- |
| Commit | 7a0346d37800d6aa97b113547609460faac5be1a |
| Working tree | clean |
| Started | 2026-12-29T05:12:21Z |
| Operating system | Linux 7.0.0-1024-azure x64 |
| CPUs | 4 |
| Memory | 15.6 GiB |
| PostgreSQL | 18.7 |
| Backend worker processes | 2 |
| Rows in the test database | event_mentions: 1600, follows: 6000, games: 7260, picks: 10461, player_game_stats: 175609, player_ratings: 845, player_season_ratings: 2100, player_season_totals: 3219, players: 845, points_ledger: 4736, post_likes: 30000, posts: 20500, prediction_models: 1, scheduled_games: 40, team_game_totals: 14460, team_season_ratings: 150, teams: 60, users: 300 |
| Container images | backend-perf: sha256:deef82355df1b451283903cc7839af2a0732c114fdd32b9398c16a7b260f54f0, postgres-perf: sha256:8b91ad9fee480dd9c050dd82285299bd6922db2a7cf19afb00fdb936ec561ce5 |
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
| 1 | 10099.75 | 1009.98 | derived | `home-guest-mobile` | network | `static:script` |  | `home-guest-mobile.network.3f6c6fbc65` |
| 2 | 2972.66 | 297.27 | derived | `home-guest-mobile` | network | `static:image` |  | `home-guest-mobile.network.f1f5af045f` |
| 3 | 1647.78 | 164.78 | derived | `home-guest-mobile` | network | `static:document` |  | `home-guest-mobile.network.28344b719b` |
| 4 | 1533.24 | 153.32 | estimated | `home-guest-mobile` | network | `/events/games/recent` |  | `home-guest-mobile.network.5a0753e9b4` |
| 5 | 775.99 | 77.6 | estimated | `home-user` | statement | `/feed` | `ee92da9c0e2ae736` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `home-user.statement.ab61997c79` |
| 6 | 716.09 | 71.61 | estimated | `home-guest-cold` | statement | `/feed` | `cef5d7711aeed9b2` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `home-guest-cold.statement.8cda9dc778` |
| 7 | 682.33 | 68.23 | derived | `home-user` | browser |  |  | `home-user.browser.388d41a515` |
| 8 | 612.47 | 61.25 | derived | `schedule-open` | browser |  |  | `schedule-open.browser.a9e4188e49` |
| 9 | 487.19 | 48.72 | derived | `schedule-open` | network | `static:script` |  | `schedule-open.network.427cc946de` |
| 10 | 486.08 | 48.61 | derived | `home-guest-mobile` | browser |  |  | `home-guest-mobile.browser.418228b992` |
| 11 | 475.37 | 95.07 | derived | `player-ratings-open` | network | `static:script` |  | `player-ratings-open.network.967fc7c55d` |
| 12 | 441.39 | 44.14 | derived | `pick-make` | browser |  |  | `pick-make.browser.54ae6d412d` |
| 13 | 397.82 | 39.78 | derived | `home-user` | network | `static:script` |  | `home-user.network.3f941ba8a4` |
| 14 | 390.35 | 78.07 | derived | `season-open` | network | `static:script` |  | `season-open.network.42a2109ff0` |
| 15 | 351.49 | 70.3 | derived | `player-ratings-open` | browser |  |  | `player-ratings-open.browser.1d7a174d24` |
| 16 | 337.2 | 33.72 | estimated | `home-guest-cold` | network | `/feed` |  | `home-guest-cold.network.66cc6458cd` |
| 17 | 287.34 | 57.47 | derived | `season-open` | browser |  |  | `season-open.browser.53955dd8b7` |
| 18 | 252.63 | 25.26 | derived | `home-guest-cold` | network | `static:other` |  | `home-guest-cold.network.e87fe56370` |
| 19 | 239.16 | 47.83 | derived | `rankings-open` | browser |  |  | `rankings-open.browser.f5fe093070` |
| 20 | 234.37 | 46.87 | derived | `rankings-open` | network | `static:script` |  | `rankings-open.network.e42f2e47c9` |
| 21 | 228.52 | 22.85 | derived | `home-user` | network | `static:document` |  | `home-user.network.e01f97d044` |
| 22 | 214.99 | 21.5 | estimated | `home-guest-cold` | network | `/predictions/model` |  | `home-guest-cold.network.4305e7414a` |
| 23 | 214.49 | 71.5 | derived | `records-top` | network | `static:script` |  | `records-top.network.e0b0d24c0b` |
| 24 | 187.72 | 62.57 | derived | `game-open` | network | `static:script` |  | `game-open.network.73e1a817bb` |
| 25 | 186.12 | 62.04 | derived | `records-top` | browser |  |  | `records-top.browser.1b3b26f684` |
| 26 | 184.93 | 18.49 | derived | `schedule-open` | network | `static:document` |  | `schedule-open.network.347bb0d801` |
| 27 | 181.83 | 60.61 | derived | `player-open` | network | `static:script` |  | `player-open.network.8f30a21dc9` |
| 28 | 172.37 | 57.46 | derived | `player-open` | browser |  |  | `player-open.browser.e2ef979760` |
| 29 | 170 | 17 | derived | `home-guest-cold` | network | `static:document` |  | `home-guest-cold.network.5f133e0936` |
| 30 | 164.29 | 54.76 | estimated | `feed-more` | statement | `/feed` | `fea454f35b84f483` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `feed-more.statement.dee89a6b71` |
| 31 | 161.38 | 16.14 | derived | `home-guest-cold` | network | `static:script` |  | `home-guest-cold.network.3a7690a702` |
| 32 | 132.87 | 44.29 | derived | `feed-more` | browser |  |  | `feed-more.browser.268ac08c6f` |
| 33 | 130.01 | 43.34 | derived | `records-top` | network | `static:document` |  | `records-top.network.c5c8ca9db9` |
| 34 | 120.53 | 24.11 | estimated | `player-ratings-open` | network | `/notifications` |  | `player-ratings-open.network.17cd340305` |
| 35 | 119.6 | 11.96 | estimated | `schedule-open` | network | `/predictions/games` |  | `schedule-open.network.7bf9519d5a` |
| 36 | 118.41 | 39.47 | derived | `game-open` | browser |  |  | `game-open.browser.25e1059652` |
| 37 | 116.88 | 11.69 | estimated | `schedule-open` | network | `/predictions/model` |  | `schedule-open.network.7fd8090495` |
| 38 | 111.22 | 22.24 | derived | `rankings-open` | network | `static:document` |  | `rankings-open.network.cb910eefa4` |
| 39 | 107.75 | 21.55 | derived | `season-open` | network | `static:document` |  | `season-open.network.6614b37696` |
| 40 | 91 | 30.33 | derived | `records-top` | network | `static:stylesheet` |  | `records-top.network.6218d3a6ac` |
| 41 | 80.89 | 16.18 | derived | `player-ratings-open` | network | `static:document` |  | `player-ratings-open.network.687570c005` |
| 42 | 75.28 | 15.06 | estimated | `player-ratings-open` | network | `/predictions/model` |  | `player-ratings-open.network.db706c2ec0` |
| 43 | 67.73 | 67.73 | derived | `thread-open` | network | `static:script` |  | `thread-open.network.9f1106007d` |
| 44 | 67.61 | 6.76 | estimated | `home-user` | handler | `/feed` |  | `home-user.handler.023fdd4047` |
| 45 | 65.85 | 21.95 | derived | `game-open` | network | `static:document` |  | `game-open.network.ac2d179136` |
| 46 | 64.64 | 21.55 | derived | `player-open` | network | `static:document` |  | `player-open.network.97af5c2e49` |
| 47 | 61.52 | 6.15 | derived | `home-guest-cold` | browser |  |  | `home-guest-cold.browser.3a1ff31041` |
| 48 | 60.55 | 60.55 | estimated | `post-like` | statement | `/feed` | `fea454f35b84f483` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `post-like.statement.872032505f` |
| 49 | 56.55 | 5.66 | estimated | `schedule-open` | handler | `/predictions/games` |  | `schedule-open.handler.16aaf23e03` |
| 50 | 55.35 | 5.53 | estimated | `home-guest-cold` | handler | `/feed` |  | `home-guest-cold.handler.f74fa0642c` |
| 51 | 54.19 | 5.42 | estimated | `home-user` | framework | `/feed` |  | `home-user.framework.c7c33f30a6` |
| 52 | 53.23 | 5.32 | estimated | `schedule-open` | framework | `/predictions/games` |  | `schedule-open.framework.d7e5534fdc` |
| 53 | 53.15 | 53.15 | derived | `search-open` | network | `static:script` |  | `search-open.network.7a957d7f11` |
| 54 | 50.89 | 5.09 | derived | `schedule-open` | network | `static:other` |  | `schedule-open.network.4250e2ddbc` |
| 55 | 50.38 | 50.38 | estimated | `api-feed-user` | statement | `/feed` | `ee92da9c0e2ae736` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `api-feed-user.statement.a323d09e26` |
| 56 | 50.34 | 10.07 | estimated | `season-open` | network | `/predictions/model` |  | `season-open.network.2084183695` |
| 57 | 49.36 | 49.36 | estimated | `thread-open` | statement | `/feed` | `cef5d7711aeed9b2` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `thread-open.statement.d69bc0031d` |
| 58 | 43.66 | 43.66 | derived | `search-open` | browser |  |  | `search-open.browser.cb731dfdd2` |
| 59 | 42.99 | 4.3 | estimated | `home-user` | network | `/feed` |  | `home-user.network.200c0f86fe` |
| 60 | 42.38 | 42.38 | derived | `thread-open` | browser |  |  | `thread-open.browser.8df9111189` |
| 61 | 42.14 | 42.14 | estimated | `api-feed-guest` | statement | `/feed` | `cef5d7711aeed9b2` `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` | `api-feed-guest.statement.0ce5d2cbae` |
| 62 | 41.64 | 8.33 | estimated | `player-ratings-open` | network | `/ratings/players` |  | `player-ratings-open.network.cfe7d8b749` |
| 63 | 41.38 | 4.14 | estimated | `schedule-open` | network | `/users/me` |  | `schedule-open.network.10a6e8597a` |
| 64 | 41.26 | 8.25 | estimated | `player-ratings-open` | network | `/users/me` |  | `player-ratings-open.network.41eb91d7b8` |
| 65 | 40.88 | 4.09 | estimated | `pick-make` | handler | `/predictions/picks/{nba_game_id}` |  | `pick-make.handler.73c3745312` |
| 66 | 39.32 | 7.86 | estimated | `season-open` | framework | `/ratings/teams` |  | `season-open.framework.492dffe40b` |
| 67 | 39 | 3.9 | estimated | `pick-make` | network | `/predictions/picks/{nba_game_id}` |  | `pick-make.network.83ab13c0a8` |
| 68 | 37.94 | 3.79 | estimated | `home-guest-cold` | framework | `/feed` |  | `home-guest-cold.framework.3c02b2dde2` |
| 69 | 37.47 | 37.47 | derived | `post-create` | browser |  |  | `post-create.browser.2f1652975a` |
| 70 | 37.42 | 3.74 | estimated | `home-guest-mobile` | handler | `/events/games/recent` |  | `home-guest-mobile.handler.a37db6cf0a` |
| 71 | 34.9 | 3.49 | estimated | `schedule-open` | framework | `/users/me` |  | `schedule-open.framework.48258209d1` |
| 72 | 34.48 | 3.45 | estimated | `pick-make` | framework | `/predictions/picks/{nba_game_id}` |  | `pick-make.framework.841008f547` |
| 73 | 32.53 | 10.84 | estimated | `player-open` | network | `/predictions/model` |  | `player-open.network.07f17ef0a4` |
| 74 | 30.79 | 3.08 | estimated | `home-guest-cold` | statement | `/feed` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `home-guest-cold.statement.d5b3a8c57d` |
| 75 | 29.29 | 5.86 | derived | `season-open` | network | `static:other` |  | `season-open.network.c7b51d4462` |
| 76 | 28.54 | 28.54 | estimated | `search-open` | network | `/events/players` |  | `search-open.network.62d4f9d2f0` |
| 77 | 27.41 | 5.48 | estimated | `rankings-open` | network | `/predictions/leaderboards` |  | `rankings-open.network.33f8a0dba2` |
| 78 | 26.87 | 8.96 | estimated | `records-top` | statement | `/events/records/holders` | `145405e417ef35f0` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.c3f333bb43` |
| 79 | 26.55 | 8.85 | estimated | `game-open` | network | `/predictions/model` |  | `game-open.network.01fc0e0fcf` |
| 80 | 26.05 | 8.69 | derived | `game-open` | network | `static:other` |  | `game-open.network.1c95459ae4` |
| 81 | 25.91 | 5.18 | estimated | `season-open` | network | `/events/teams` |  | `season-open.network.48827b6303` |
| 82 | 25.66 | 5.13 | estimated | `rankings-open` | handler | `/predictions/leaderboards` |  | `rankings-open.handler.ceb92436ea` |
| 83 | 25.39 | 8.46 | estimated | `records-top` | network | `/events/records` |  | `records-top.network.4b7af72a85` |
| 84 | 24.61 | 4.92 | estimated | `season-open` | network | `/ratings/teams` |  | `season-open.network.9e8fe73e58` |
| 85 | 24.55 | 8.18 | estimated | `records-top` | statement | `/events/records/holders` | `d646d68a6970e682` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.e6683d39ac` |
| 86 | 24.12 | 4.82 | estimated | `rankings-open` | network | `/predictions/model` |  | `rankings-open.network.ae08ce91c0` |
| 87 | 23.9 | 4.78 | estimated | `player-ratings-open` | framework | `/notifications` |  | `player-ratings-open.framework.73148b6800` |
| 88 | 23.89 | 7.96 | estimated | `records-top` | network | `/predictions/model` |  | `records-top.network.ff9724c332` |
| 89 | 22.71 | 4.54 | estimated | `rankings-open` | statement | `/predictions/leaderboards` | `23bea799fcaf1567` `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = %(status_1)s::VARCHAR) AS won, co...` | `rankings-open.statement.7e095a2724` |
| 90 | 22.41 | 2.24 | estimated | `home-guest-cold` | statement | `/feed` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `home-guest-cold.statement.053f1fffac` |
| 91 | 21.98 | 4.4 | estimated | `player-ratings-open` | handler | `/ratings/players` |  | `player-ratings-open.handler.d3cedb7034` |
| 92 | 21.93 | 2.19 | estimated | `home-guest-cold` | handler | `/predictions/model` |  | `home-guest-cold.handler.33e1018476` |
| 93 | 21.14 | 2.11 | estimated | `home-guest-cold` | framework | `/predictions/model` |  | `home-guest-cold.framework.f09ae67700` |
| 94 | 21 | 2.1 | estimated | `home-user` | statement | `/feed` | `f4c9737056eb2111` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `home-user.statement.60e850c9e9` |
| 95 | 20.8 | 6.93 | estimated | `records-top` | handler | `/events/records/holders` |  | `records-top.handler.b6e9f75038` |
| 96 | 20.42 | 2.04 | estimated | `schedule-open` | handler | `/predictions/model` |  | `schedule-open.handler.4ee6ca841b` |
| 97 | 18.54 | 6.18 | estimated | `records-top` | statement | `/events/records/holders` | `97b6e43ce9df1052` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.c04478d769` |
| 98 | 18.03 | 6.01 | estimated | `records-top` | statement | `/events/records/holders` | `16857c33e95fffe1` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.348c3a43a0` |
| 99 | 16.94 | 16.94 | derived | `search-open` | network | `static:document` |  | `search-open.network.fb27a709f5` |
| 100 | 16.78 | 5.59 | estimated | `game-open` | handler | `/predictions/games/{nba_game_id}` |  | `game-open.handler.fd69847f24` |
| 101 | 16.51 | 3.3 | estimated | `rankings-open` | framework | `/predictions/leaderboards` |  | `rankings-open.framework.60c6bac88b` |
| 102 | 16.33 | 1.63 | estimated | `schedule-open` | framework | `/predictions/model` |  | `schedule-open.framework.0351499ee0` |
| 103 | 16.2 | 5.4 | derived | `player-open` | network | `static:other` |  | `player-open.network.c2d0342c9a` |
| 104 | 16.07 | 5.36 | estimated | `feed-more` | handler | `/feed` |  | `feed-more.handler.6f7d5d0ea3` |
| 105 | 15.39 | 5.13 | derived | `records-top` | network | `static:other` |  | `records-top.network.9bfcd519c1` |
| 106 | 15.2 | 5.07 | estimated | `player-open` | network | `/events/players/{player_id}` |  | `player-open.network.9f79b516c7` |
| 107 | 14.89 | 4.96 | estimated | `records-top` | network | `/events/records/holders` |  | `records-top.network.4217e04c8a` |
| 108 | 14.55 | 2.91 | estimated | `rankings-open` | framework | `/users/me` |  | `rankings-open.framework.f7f3f0c20d` |
| 109 | 14.25 | 1.43 | estimated | `home-user` | statement | `/feed` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `home-user.statement.44387741b9` |
| 110 | 14.15 | 4.72 | estimated | `records-top` | statement | `/events/records/holders` | `04d29e082a77ed2d` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.4a2555caa7` |
| 111 | 13.4 | 1.34 | estimated | `home-guest-cold` | statement | `/feed` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `home-guest-cold.statement.bfd01d6910` |
| 112 | 13 | 1.3 | estimated | `home-guest-mobile` | framework | `/events/games/recent` |  | `home-guest-mobile.framework.fc611c3888` |
| 113 | 12.48 | 12.48 | derived | `thread-open` | network | `static:document` |  | `thread-open.network.ef96813572` |
| 114 | 12.32 | 1.23 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `a0bc57044f11f57a` `INSERT INTO picks (user_id, nba_game_id, season, game_date, picked_side, picked_team_id, model_prediction_id, model_p...` | `pick-make.statement.1dd936589c` |
| 115 | 11.99 | 4 | estimated | `feed-more` | network | `/feed` |  | `feed-more.network.cacca4353a` |
| 116 | 11.75 | 3.92 | estimated | `player-open` | handler | `/events/players/{player_id}` |  | `player-open.handler.5e92fdf626` |
| 117 | 11.49 | 2.3 | estimated | `rankings-open` | network | `/users/me` |  | `rankings-open.network.901e649939` |
| 118 | 11.39 | 1.14 | estimated | `home-user` | statement | `/feed` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `home-user.statement.d76ed356e8` |
| 119 | 11.35 | 3.78 | estimated | `records-top` | statement | `/events/records/holders` | `3184bb910bb46152` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.2bb79c4122` |
| 120 | 11.04 | 2.21 | derived | `rankings-open` | network | `static:other` |  | `rankings-open.network.a0552a392e` |
| 121 | 10.71 | 10.71 | estimated | `search-open` | connection | `/events/players` |  | `search-open.connection.d975187d38` |
| 122 | 10.62 | 3.54 | estimated | `game-open` | network | `/events/games/{game_id}` |  | `game-open.network.bb13235fda` |
| 123 | 10.5 | 3.5 | estimated | `game-open` | statement | `/events/games/{game_id}` | `6fe61af4ac54292a` `SELECT player_game_stats.id, player_game_stats.game_id, player_game_stats.player_id, player_game_stats.team_id, playe...` | `game-open.statement.0c65159cbf` |
| 124 | 10.32 | 2.06 | estimated | `season-open` | handler | `/predictions/model` |  | `season-open.handler.83048ed89c` |
| 125 | 10.13 | 3.38 | estimated | `records-top` | statement | `/events/records/holders` | `1a59846943b9f29a` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.8239678e0d` |
| 126 | 10.04 | 1 | estimated | `schedule-open` | statement | `/users/me` | `3a4b47fec37a2fc7` `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` | `schedule-open.statement.12cdefd0be` |
| 127 | 9.93 | 1.99 | estimated | `rankings-open` | handler | `/predictions/model` |  | `rankings-open.handler.2480384e73` |
| 128 | 9.86 | 0.99 | estimated | `home-guest-cold` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `home-guest-cold.statement.0e80418ab3` |
| 129 | 9.86 | 1.97 | estimated | `player-ratings-open` | statement | `/ratings/players` | `9833ce55386104a6` `SELECT player_ratings.player_id, rank() OVER (ORDER BY player_ratings.rating DESC) AS rank, count(*) OVER () AS total...` | `player-ratings-open.statement.060f494ecf` |
| 130 | 9.85 | 3.28 | estimated | `records-top` | statement | `/events/records/holders` | `27d9853112daad0c` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.cafe972594` |
| 131 | 9.73 | 0.97 | estimated | `home-guest-mobile` | statement | `/events/games/recent` | `0b240a80fb773534` `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` | `home-guest-mobile.statement.3232a05661` |
| 132 | 9.7 | 0.97 | estimated | `schedule-open` | statement | `/predictions/games` | `9aae0dc9bc2a25db` `SELECT picks.id, picks.user_id, picks.nba_game_id, picks.season, picks.game_date, picks.picked_side, picks.picked_tea...` | `schedule-open.statement.f47f8f1552` |
| 133 | 9.46 | 3.15 | estimated | `records-top` | statement | `/events/records/holders` | `f036a7065b650b1c` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.13a35bbb98` |
| 134 | 9.44 | 1.89 | estimated | `season-open` | framework | `/predictions/model` |  | `season-open.framework.bfd6c58fd3` |
| 135 | 9.41 | 3.14 | estimated | `feed-more` | framework | `/feed` |  | `feed-more.framework.c20bd3ea0d` |
| 136 | 9.4 | 1.88 | estimated | `season-open` | statement | `/ratings/teams` | `5577debdd88af10c` `SELECT DISTINCT team_season_ratings.season FROM team_season_ratings` | `season-open.statement.9eca1b2e37` |
| 137 | 9.36 | 1.87 | estimated | `player-ratings-open` | handler | `/predictions/model` |  | `player-ratings-open.handler.5072e8454c` |
| 138 | 9.34 | 0.93 | estimated | `schedule-open` | statement | `/predictions/games` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `schedule-open.statement.ac1fbc1836` |
| 139 | 9.32 | 3.11 | estimated | `records-top` | statement | `/events/records/holders` | `f08a32fc30008d61` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.b8db3d40ba` |
| 140 | 9.31 | 1.86 | estimated | `rankings-open` | framework | `/predictions/model` |  | `rankings-open.framework.6349ee01d6` |
| 141 | 9.13 | 1.83 | derived | `player-ratings-open` | network | `static:other` |  | `player-ratings-open.network.251ac0d873` |
| 142 | 9.12 | 0.91 | estimated | `schedule-open` | statement | `/users/me` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `schedule-open.statement.e5ff5bf0a3` |
| 143 | 9.11 | 3.04 | estimated | `records-top` | statement | `/events/records/holders` | `38781b215bd0ba48` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.415e4ab0e7` |
| 144 | 9.11 | 3.04 | estimated | `records-top` | statement | `/events/records/holders` | `fa709feead1d9612` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.45c6557ead` |
| 145 | 8.99 | 0.9 | estimated | `home-user` | connection | `/feed` |  | `home-user.connection.7bd138f2ba` |
| 146 | 8.89 | 2.96 | estimated | `game-open` | handler | `/events/games/{game_id}` |  | `game-open.handler.a090c2636a` |
| 147 | 8.86 | 0.89 | estimated | `schedule-open` | handler | `/users/me` |  | `schedule-open.handler.eb224909d0` |
| 148 | 8.62 | 1.72 | estimated | `player-ratings-open` | framework | `/ratings/players` |  | `player-ratings-open.framework.eeed0f97a0` |
| 149 | 8.59 | 1.72 | estimated | `player-ratings-open` | framework | `/predictions/model` |  | `player-ratings-open.framework.b98d36e457` |
| 150 | 8.57 | 8.57 | estimated | `post-create` | framework | `/posts` |  | `post-create.framework.1d04427808` |
| 151 | 8.42 | 0.84 | estimated | `schedule-open` | connection | `/predictions/games` |  | `schedule-open.connection.6edc05fb49` |
| 152 | 8.17 | 0.82 | estimated | `home-guest-mobile` | statement | `/events/games/recent` | `3891ad9204a8fc67` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `home-guest-mobile.statement.2fef11be18` |
| 153 | 8.07 | 8.07 | estimated | `search-open` | statement | `/events/players` | `094ab75777806f17` `SELECT players.id, players.nba_person_id, players.first_name, players.last_name, players.birth_date, players.height_i...` | `search-open.statement.aaf96f5092` |
| 154 | 8.03 | 0.8 | estimated | `schedule-open` | statement | `/predictions/games` | `d7bd6b6aa33102a5` `SELECT picks.nba_game_id, count(*) FILTER (WHERE picks.picked_side = %(picked_side_1)s::VARCHAR) AS anon_1, count(*) ...` | `schedule-open.statement.c9bce4af4b` |
| 155 | 7.93 | 2.64 | estimated | `records-top` | statement | `/events/records/holders` | `2ebcc751821c2b19` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.4625e5a2fa` |
| 156 | 7.91 | 0.79 | estimated | `home-user` | statement | `/feed` | `669ef55f2d330f96` `SELECT games.id FROM games WHERE games.home_team_id = %(home_team_id_1)s::BIGINT OR games.away_team_id = %(away_team_...` | `home-user.statement.ac9e018867` |
| 157 | 7.86 | 2.62 | estimated | `records-top` | framework | `/predictions/model` |  | `records-top.framework.5940ced9f3` |
| 158 | 7.84 | 1.57 | estimated | `player-ratings-open` | statement | `/ratings/players` | `bfd5b31f209d9c72` `SELECT players.id, players.first_name, players.last_name FROM players WHERE players.id IN (...)` | `player-ratings-open.statement.6cb7341977` |
| 159 | 7.64 | 1.53 | estimated | `season-open` | framework | `/events/teams` |  | `season-open.framework.b535ef2de9` |
| 160 | 7.58 | 0.76 | estimated | `schedule-open` | statement | `/predictions/games` | `04d04023c90f7f3e` `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` | `schedule-open.statement.08f86c566d` |
| 161 | 7.55 | 0.76 | estimated | `schedule-open` | statement | `/predictions/games` | `fb7b7ef90560867e` `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` | `schedule-open.statement.d0bfd5d20c` |
| 162 | 7.44 | 0.74 | estimated | `schedule-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `schedule-open.statement.ccb96f3e74` |
| 163 | 7.44 | 2.48 | estimated | `records-top` | statement | `/events/records/holders` | `0dc1e9109d04e164` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.3bfe123857` |
| 164 | 7.37 | 2.46 | estimated | `records-top` | statement | `/events/records/holders` | `bbddb12ccfc080b9` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.a66ed49f69` |
| 165 | 7.3 | 2.43 | estimated | `player-open` | statement | `/events/players/{player_id}` | `6a11f450c9348ada` `SELECT games.season, games.game_type, coalesce(team_eras.abbreviation, teams.abbreviation) AS coalesce_1 FROM player_...` | `player-open.statement.0cf06e207f` |
| 166 | 7.18 | 0.72 | estimated | `home-user` | statement | `/feed` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `home-user.statement.2ae0768d69` |
| 167 | 7.06 | 0.71 | estimated | `home-user` | statement | `/feed` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `home-user.statement.82cad963a5` |
| 168 | 7.05 | 7.05 | derived | `search-open` | network | `static:image` |  | `search-open.network.e5b10c3f32` |
| 169 | 7.05 | 0.7 | estimated | `home-user` | statement | `/feed` | `14fee08409f2402f` `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` | `home-user.statement.ef3461b493` |
| 170 | 7 | 0.7 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `060ffb3ecbf439d6` `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` | `pick-make.statement.bb37b2d144` |
| 171 | 6.98 | 0.7 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `pick-make.statement.2d25071461` |
| 172 | 6.87 | 2.29 | estimated | `player-open` | framework | `/predictions/model` |  | `player-open.framework.c5ce0f92bb` |
| 173 | 6.85 | 0.69 | estimated | `home-user` | statement | `/feed` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `home-user.statement.5dded6b72d` |
| 174 | 6.71 | 1.34 | estimated | `player-ratings-open` | framework | `/users/me` |  | `player-ratings-open.framework.551c2654dc` |
| 175 | 6.68 | 0.67 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `becce2e7014b7977` `SELECT count(*) FROM picks WHERE user_id = %(user_id)s AND updated_at > now() - interval ?` | `pick-make.statement.b8b275b721` |
| 176 | 6.58 | 0.66 | estimated | `schedule-open` | statement | `/predictions/games` | `4ed1f1c6e4e171aa` `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` | `schedule-open.statement.6b6d337a09` |
| 177 | 6.54 | 2.18 | estimated | `game-open` | framework | `/predictions/games/{nba_game_id}` |  | `game-open.framework.cdc8b51996` |
| 178 | 6.47 | 6.47 | derived | `post-like` | browser |  |  | `post-like.browser.d68b9792eb` |
| 179 | 6.43 | 2.14 | estimated | `player-open` | statement | `/events/players/{player_id}` | `b8edb9d1b985b5f2` `SELECT games.game_type, count(*) AS games_played, count(*) FILTER (WHERE player_game_stats.starter) AS games_started,...` | `player-open.statement.484ec4504b` |
| 180 | 6.32 | 0.63 | estimated | `home-user` | statement | `/feed` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `home-user.statement.ec134587b8` |
| 181 | 6.29 | 6.29 | estimated | `post-create` | handler | `/posts` |  | `post-create.handler.e2dbce8e18` |
| 182 | 6.2 | 0.62 | estimated | `home-guest-cold` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `home-guest-cold.statement.247c8866b2` |
| 183 | 6.18 | 1.24 | estimated | `rankings-open` | statement | `/predictions/leaderboards` | `bb514e2ea7cf3b4f` `SELECT prediction_models.key, prediction_models.name, model_predictions.home_win_prob, model_predictions.home_won, co...` | `rankings-open.statement.30e2ed38f6` |
| 184 | 6.17 | 0.62 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `4804884ecd6b7bae` `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` | `pick-make.statement.8c961ea734` |
| 185 | 6.15 | 0.62 | estimated | `home-guest-cold` | statement | `/feed` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `home-guest-cold.statement.b79872e049` |
| 186 | 6.14 | 2.05 | estimated | `game-open` | handler | `/predictions/model` |  | `game-open.handler.072ae88e28` |
| 187 | 6.07 | 2.02 | estimated | `player-open` | handler | `/predictions/model` |  | `player-open.handler.1fcf686391` |
| 188 | 6.04 | 6.04 | estimated | `search-open` | network | `/search/accounts` |  | `search-open.network.de1a1af6d0` |
| 189 | 5.95 | 1.19 | estimated | `season-open` | handler | `/events/teams` |  | `season-open.handler.a32ae961bc` |
| 190 | 5.94 | 0.59 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `8dbbbdbadd5eae29` `SELECT pg_advisory_xact_lock(hashtextextended(%(key)s, ?))` | `pick-make.statement.d55f989745` |
| 191 | 5.71 | 1.9 | estimated | `player-open` | statement | `/events/players/{player_id}` | `eb02e358a9ea613b` `SELECT games.season, games.game_type, count(*) AS games_played, count(*) FILTER (WHERE player_game_stats.starter) AS ...` | `player-open.statement.6aa5d17f64` |
| 192 | 5.69 | 5.69 | estimated | `post-create` | network | `/posts` |  | `post-create.network.a22fd3ee53` |
| 193 | 5.68 | 1.89 | estimated | `records-top` | statement | `/events/records/holders` | `1efa8784f23c8fa6` `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` | `records-top.statement.c53f2f4e48` |
| 194 | 5.67 | 1.89 | estimated | `records-top` | framework | `/events/records/holders` |  | `records-top.framework.3595ad9e77` |
| 195 | 5.61 | 0.56 | estimated | `home-guest-cold` | statement | `/feed` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `home-guest-cold.statement.7e69440b91` |
| 196 | 5.57 | 1.11 | estimated | `player-ratings-open` | statement | `/notifications` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `player-ratings-open.statement.4549049104` |
| 197 | 5.52 | 1.1 | estimated | `season-open` | connection | `/ratings/teams` |  | `season-open.connection.5ad39c9597` |
| 198 | 5.41 | 0.54 | estimated | `schedule-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `schedule-open.statement.2ab7c58c9c` |
| 199 | 5.4 | 0.54 | estimated | `schedule-open` | statement | `/predictions/games` | `e04203d04d636374` `SELECT model_predictions.nba_game_id, prediction_models.key, model_predictions.home_win_prob, model_predictions.expec...` | `schedule-open.statement.341dcea911` |
| 200 | 5.33 | 0.53 | estimated | `schedule-open` | statement | `/predictions/games` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `schedule-open.statement.d32ee10602` |
| 201 | 5.23 | 5.23 | estimated | `search-open` | framework | `/events/players` |  | `search-open.framework.22e0930507` |
| 202 | 5.13 | 1.71 | estimated | `player-open` | framework | `/events/players/{player_id}` |  | `player-open.framework.c762b0f8dc` |
| 203 | 5.13 | 1.03 | estimated | `rankings-open` | statement | `/predictions/leaderboards` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `rankings-open.statement.3fb99e16b2` |
| 204 | 5.06 | 1.69 | estimated | `feed-more` | statement | `/feed` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `feed-more.statement.9d6564a32f` |
| 205 | 5.06 | 5.06 | estimated | `api-feed-user` | handler | `/feed` |  | `api-feed-user.handler.48453598b6` |
| 206 | 4.94 | 0.49 | estimated | `schedule-open` | network | `/events/seasons/{season}/schedule` |  | `schedule-open.network.a36d91e8ae` |
| 207 | 4.9 | 1.63 | estimated | `game-open` | framework | `/events/games/{game_id}` |  | `game-open.framework.428243ee26` |
| 208 | 4.86 | 4.86 | estimated | `search-open` | network | `/search/posts` |  | `search-open.network.7da3fa8078` |
| 209 | 4.65 | 0.47 | estimated | `schedule-open` | statement | `/predictions/games` | `f410dd8a150240c1` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url ...` | `schedule-open.statement.c2a51f8275` |
| 210 | 4.63 | 1.54 | estimated | `game-open` | network | `/predictions/games/{nba_game_id}` |  | `game-open.network.f9f71d216f` |
| 211 | 4.62 | 1.54 | estimated | `records-top` | framework | `/events/records` |  | `records-top.framework.47cfd8505f` |
| 212 | 4.58 | 0.92 | estimated | `player-ratings-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `player-ratings-open.statement.ade4dd4178` |
| 213 | 4.57 | 0.91 | estimated | `player-ratings-open` | statement | `/notifications` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `player-ratings-open.statement.a42fe1b27c` |
| 214 | 4.44 | 0.44 | estimated | `home-user` | statement | `/feed` | `fce1a5cdc0a70bb9` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `home-user.statement.8f3d30f14f` |
| 215 | 4.33 | 1.44 | derived | `player-open` | network | `/ratings/players/{player_id}` |  | `player-open.network.da843c7cc7` |
| 216 | 4.29 | 0.43 | estimated | `schedule-open` | statement | `/predictions/games` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `schedule-open.statement.a0c5751e1d` |
| 217 | 4.24 | 0.85 | estimated | `rankings-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `rankings-open.statement.0e1a52e0cf` |
| 218 | 4.22 | 0.84 | estimated | `rankings-open` | handler | `/users/me` |  | `rankings-open.handler.df24fc8484` |
| 219 | 4.16 | 1.39 | estimated | `game-open` | framework | `/predictions/model` |  | `game-open.framework.b62db722b4` |
| 220 | 4.09 | 0.82 | estimated | `rankings-open` | statement | `/users/me` | `3a4b47fec37a2fc7` `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` | `rankings-open.statement.91f0773a2c` |
| 221 | 4.02 | 0.4 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `d4a8ab549f980851` `SELECT model_predictions.id, model_predictions.home_win_prob FROM model_predictions JOIN prediction_models ON predict...` | `pick-make.statement.b2ccd0fcd3` |
| 222 | 4 | 0.4 | estimated | `home-guest-cold` | statement | `/feed` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `home-guest-cold.statement.bb20a755e4` |
| 223 | 3.96 | 0.79 | estimated | `rankings-open` | statement | `/users/me` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `rankings-open.statement.bcba32b1e7` |
| 224 | 3.96 | 0.79 | estimated | `season-open` | statement | `/events/teams` | `f410dd8a150240c1` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url ...` | `season-open.statement.1af00d7d2e` |
| 225 | 3.86 | 0.39 | estimated | `home-guest-mobile` | statement | `/events/games/recent` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `home-guest-mobile.statement.8740f6a4eb` |
| 226 | 3.8 | 0.76 | derived | `season-open` | network | `static:stylesheet` |  | `season-open.network.11db90ba4a` |
| 227 | 3.74 | 1.25 | estimated | `records-top` | statement | `/events/records` | `3959cad6984cba5e` `SELECT min(games.season) AS min_1, max(games.season) AS max_1 FROM games` | `records-top.statement.4be1dfb357` |
| 228 | 3.67 | 0.73 | estimated | `rankings-open` | statement | `/predictions/leaderboards` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `rankings-open.statement.197f0eb79d` |
| 229 | 3.66 | 0.37 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `pick-make.statement.c9d76724d0` |
| 230 | 3.6 | 3.6 | estimated | `api-search-posts` | handler | `/search/posts` |  | `api-search-posts.handler.96a5802521` |
| 231 | 3.53 | 3.53 | estimated | `api-feed-guest` | handler | `/feed` |  | `api-feed-guest.handler.7f3f9d8b25` |
| 232 | 3.52 | 0.7 | estimated | `player-ratings-open` | statement | `/ratings/players` | `fb1821c7e3193280` `SELECT DISTINCT player_season_ratings.season FROM player_season_ratings` | `player-ratings-open.statement.0378e8d22a` |
| 233 | 3.49 | 0.7 | estimated | `season-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `season-open.statement.08e3970dd9` |
| 234 | 3.4 | 0.34 | estimated | `schedule-open` | connection | `/users/me` |  | `schedule-open.connection.1a5876ac15` |
| 235 | 3.4 | 0.34 | estimated | `home-user` | statement | `/feed` | `378e51a3f03797fb` `SELECT posts.id FROM posts WHERE posts.id IN (...) AND posts.deleted_at IS NOT NULL` | `home-user.statement.3a6ff521f6` |
| 236 | 3.39 | 0.34 | estimated | `schedule-open` | statement | `/predictions/games` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `schedule-open.statement.d882b11880` |
| 237 | 3.37 | 0.34 | estimated | `schedule-open` | statement | `/predictions/games` | `775c69aaffc6ebef` `SELECT (EXISTS (SELECT * FROM games WHERE games.season = %(season_1)s::VARCHAR)) OR (EXISTS (SELECT * FROM scheduled_...` | `schedule-open.statement.7d788822c6` |
| 238 | 3.37 | 3.37 | estimated | `api-leaderboard` | handler | `/predictions/leaderboards` |  | `api-leaderboard.handler.110def1f6c` |
| 239 | 3.34 | 0.33 | estimated | `schedule-open` | connection | `/predictions/model` |  | `schedule-open.connection.0755e273d5` |
| 240 | 3.26 | 0.33 | estimated | `home-user` | statement | `/feed` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `home-user.statement.91ea08c40c` |
| 241 | 3.25 | 0.32 | estimated | `home-guest-cold` | connection | `/feed` |  | `home-guest-cold.connection.605730b51b` |
| 242 | 3.23 | 0.32 | estimated | `home-guest-cold` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `home-guest-cold.statement.96b1dbb4d7` |
| 243 | 3.22 | 3.22 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `fa02c80d4116816b` `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = %(status_1)s::VARCHAR) AS won, co...` | `api-leaderboard.statement.c5d0647bde` |
| 244 | 3.16 | 0.32 | estimated | `home-guest-cold` | connection | `/predictions/model` |  | `home-guest-cold.connection.665ab567a3` |
| 245 | 3.11 | 0.31 | estimated | `home-user` | statement | `/feed` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `home-user.statement.d03fccc046` |
| 246 | 3.03 | 3.03 | estimated | `post-like` | framework | `/feed` |  | `post-like.framework.f0254fa548` |
| 247 | 2.99 | 0.3 | estimated | `home-guest-mobile` | connection | `/events/games/recent` |  | `home-guest-mobile.connection.15bf966476` |
| 248 | 2.95 | 2.95 | estimated | `api-feed-user` | framework | `/feed` |  | `api-feed-user.framework.eb23785e00` |
| 249 | 2.95 | 0.29 | estimated | `home-guest-mobile` | statement | `/events/games/recent` | `f410dd8a150240c1` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url ...` | `home-guest-mobile.statement.d837bedfa7` |
| 250 | 2.92 | 0.29 | estimated | `schedule-open` | statement | `/users/me` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `schedule-open.statement.1c78458fcf` |
| 251 | 2.84 | 0.57 | estimated | `player-ratings-open` | statement | `/ratings/players` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `player-ratings-open.statement.4a93237804` |
| 252 | 2.83 | 0.57 | estimated | `rankings-open` | connection | `/predictions/model` |  | `rankings-open.connection.cddaa9c966` |
| 253 | 2.8 | 0.28 | estimated | `schedule-open` | statement | `/users/me` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `schedule-open.statement.73c4918043` |
| 254 | 2.79 | 0.93 | estimated | `game-open` | statement | `/events/games/{game_id}` | `1fb0b2c89c24a00b` `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` | `game-open.statement.9b8ccc86a9` |
| 255 | 2.77 | 2.77 | estimated | `post-like` | network | `/feed` |  | `post-like.network.f66b36a737` |
| 256 | 2.75 | 0.27 | estimated | `schedule-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `schedule-open.statement.eca5b29f73` |
| 257 | 2.71 | 0.27 | estimated | `home-user` | statement | `/feed` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `home-user.statement.58eed4d411` |
| 258 | 2.68 | 0.89 | estimated | `game-open` | statement | `/predictions/games/{nba_game_id}` | `060ffb3ecbf439d6` `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` | `game-open.statement.58fdf9a2e6` |
| 259 | 2.66 | 0.89 | estimated | `game-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `game-open.statement.7458410aee` |
| 260 | 2.57 | 0.86 | estimated | `player-open` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `player-open.statement.e0303c5d93` |
| 261 | 2.55 | 0.85 | estimated | `records-top` | statement | `/predictions/model` | `9530e37a5f1415fd` `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` | `records-top.statement.ca087099b4` |
| 262 | 2.53 | 2.53 | estimated | `api-leaderboard` | framework | `/predictions/leaderboards` |  | `api-leaderboard.framework.868e15c3c9` |
| 263 | 2.52 | 0.25 | estimated | `home-user` | statement | `/feed` | `ef717d1053f74217` `SELECT post_likes.post_id FROM post_likes WHERE post_likes.user_id = %(user_id_1)s::BIGINT AND post_likes.post_id IN ...` | `home-user.statement.c97f0cf92a` |
| 264 | 2.45 | 0.24 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `pick-make.statement.2802759f99` |
| 265 | 2.43 | 0.24 | estimated | `pick-make` | connection | `/predictions/picks/{nba_game_id}` |  | `pick-make.connection.008e3208c0` |
| 266 | 2.41 | 0.48 | estimated | `player-ratings-open` | handler | `/notifications` |  | `player-ratings-open.handler.7875aea7f6` |
| 267 | 2.4 | 2.4 | estimated | `api-search-posts` | statement | `/search/posts` | `e5d53d3f1e3d0138` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `api-search-posts.statement.089c0f8151` |
| 268 | 2.39 | 0.48 | estimated | `season-open` | handler | `/ratings/teams` |  | `season-open.handler.01ebe1bef4` |
| 269 | 2.38 | 0.24 | estimated | `pick-make` | statement | `/predictions/picks/{nba_game_id}` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `pick-make.statement.10bca5c0ac` |
| 270 | 2.38 | 0.48 | estimated | `player-ratings-open` | statement | `/notifications` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `player-ratings-open.statement.f6eb3083b4` |
| 271 | 2.38 | 2.38 | estimated | `thread-open` | network | `/feed` |  | `thread-open.network.e4dcc77d92` |
| 272 | 2.32 | 0.77 | estimated | `records-top` | handler | `/predictions/model` |  | `records-top.handler.26cb1d2f4c` |
| 273 | 2.1 | 0.7 | estimated | `feed-more` | statement | `/feed` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `feed-more.statement.294cb0199d` |
| 274 | 1.96 | 1.96 | estimated | `search-open` | handler | `/events/players` |  | `search-open.handler.6aad555559` |
| 275 | 1.91 | 0.64 | estimated | `records-top` | handler | `/events/records` |  | `records-top.handler.616ff27f21` |
| 276 | 1.88 | 0.63 | estimated | `feed-more` | statement | `/feed` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `feed-more.statement.9ec3544f1c` |
| 277 | 1.86 | 0.62 | estimated | `feed-more` | statement | `/feed` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `feed-more.statement.43b86bab4e` |
| 278 | 1.84 | 0.61 | estimated | `feed-more` | statement | `/feed` | `669ef55f2d330f96` `SELECT games.id FROM games WHERE games.home_team_id = %(home_team_id_1)s::BIGINT OR games.away_team_id = %(away_team_...` | `feed-more.statement.f8a3105a24` |
| 279 | 1.81 | 0.6 | estimated | `game-open` | statement | `/predictions/games/{nba_game_id}` | `a2ebfda64b15affe` `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` | `game-open.statement.211468fda0` |
| 280 | 1.79 | 0.18 | estimated | `schedule-open` | statement | `/predictions/games` | `2685d46490744f3f` `SELECT now()` | `schedule-open.statement.aad09907cd` |
| 281 | 1.79 | 0.36 | estimated | `player-ratings-open` | statement | `/notifications` | `603486c8fd217c25` `SELECT notifications.id, notifications.recipient_user_id, notifications.type, notifications.actor_user_id, notificati...` | `player-ratings-open.statement.371c601a66` |
| 282 | 1.78 | 1.78 | estimated | `post-create` | statement | `/posts` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `post-create.statement.b7ee79556f` |
| 283 | 1.76 | 1.76 | estimated | `post-create` | statement | `/posts` | `8a76ac3d7494247c` `INSERT INTO posts (author_id, text, is_reply, parent_post_id, is_repost, original_post_id, reported, deleted_at, link...` | `post-create.statement.05fb1ce03e` |
| 284 | 1.71 | 1.71 | estimated | `api-feed-guest` | network | `/feed` |  | `api-feed-guest.network.42c60f7cc3` |
| 285 | 1.7 | 0.34 | estimated | `season-open` | connection | `/events/teams` |  | `season-open.connection.5d68b04b40` |
| 286 | 1.66 | 0.33 | estimated | `season-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `season-open.statement.c0ea220afc` |
| 287 | 1.6 | 0.32 | estimated | `player-ratings-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `player-ratings-open.statement.8cbedbf4ef` |
| 288 | 1.57 | 0.31 | estimated | `rankings-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `rankings-open.statement.b52bed3d58` |
| 289 | 1.55 | 1.55 | estimated | `api-feed-user` | statement | `/feed` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-feed-user.statement.fb86892734` |
| 290 | 1.54 | 1.54 | estimated | `thread-open` | framework | `/feed` |  | `thread-open.framework.bf0bd324a2` |
| 291 | 1.54 | 0.31 | estimated | `season-open` | connection | `/predictions/model` |  | `season-open.connection.69f0f3db7a` |
| 292 | 1.52 | 0.15 | estimated | `schedule-open` | statement | `/users/me` | `7990830da09eac0c` `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower_user...` | `schedule-open.statement.5a4fa73f51` |
| 293 | 1.52 | 0.3 | estimated | `player-ratings-open` | connection | `/notifications` |  | `player-ratings-open.connection.8fc22b9be4` |
| 294 | 1.47 | 0.49 | estimated | `player-open` | statement | `/events/players/{player_id}` | `78af02737dc92579` `SELECT players.id, players.nba_person_id, players.first_name, players.last_name, players.birth_date, players.height_i...` | `player-open.statement.8371d9b4e6` |
| 295 | 1.45 | 0.29 | estimated | `rankings-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `rankings-open.statement.3abb8ef67d` |
| 296 | 1.42 | 1.42 | estimated | `api-feed-guest` | framework | `/feed` |  | `api-feed-guest.framework.39341ec18a` |
| 297 | 1.41 | 0.47 | estimated | `feed-more` | statement | `/feed` | `14fee08409f2402f` `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` | `feed-more.statement.1962780bf2` |
| 298 | 1.4 | 0.28 | estimated | `player-ratings-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `player-ratings-open.statement.a3df756f86` |
| 299 | 1.4 | 0.28 | estimated | `rankings-open` | statement | `/users/me` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `rankings-open.statement.1fb7126eea` |
| 300 | 1.39 | 1.39 | estimated | `api-feed-guest` | statement | `/feed` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-feed-guest.statement.bd512dbde0` |
| 301 | 1.33 | 0.27 | estimated | `rankings-open` | statement | `/predictions/leaderboards` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `rankings-open.statement.59503d5aed` |
| 302 | 1.33 | 0.44 | estimated | `game-open` | statement | `/events/games/{game_id}` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `game-open.statement.77b1504557` |
| 303 | 1.32 | 0.26 | estimated | `rankings-open` | statement | `/users/me` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `rankings-open.statement.200f78b768` |
| 304 | 1.31 | 0.26 | estimated | `season-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `season-open.statement.78699788ca` |
| 305 | 1.29 | 0.26 | estimated | `rankings-open` | connection | `/users/me` |  | `rankings-open.connection.af3f3edfab` |
| 306 | 1.28 | 0.26 | estimated | `player-ratings-open` | connection | `/predictions/model` |  | `player-ratings-open.connection.6d4ff64b05` |
| 307 | 1.28 | 0.26 | estimated | `rankings-open` | statement | `/predictions/leaderboards` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `rankings-open.statement.a965e26f5b` |
| 308 | 1.26 | 0.25 | estimated | `player-ratings-open` | connection | `/ratings/players` |  | `player-ratings-open.connection.8fdc8afb8c` |
| 309 | 1.26 | 1.26 | estimated | `api-feed-user` | network | `/feed` |  | `api-feed-user.network.29e75b16b2` |
| 310 | 1.26 | 0.42 | estimated | `game-open` | statement | `/predictions/games/{nba_game_id}` | `8687ff34ed2e072c` `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` | `game-open.statement.ef788f6a63` |
| 311 | 1.22 | 1.22 | estimated | `post-like` | handler | `/feed` |  | `post-like.handler.ea581a041d` |
| 312 | 1.22 | 0.24 | estimated | `season-open` | network | `/events/seasons/{season}/champion` |  | `season-open.network.3e06c27f9e` |
| 313 | 1.19 | 0.4 | estimated | `feed-more` | statement | `/feed` | `fce1a5cdc0a70bb9` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `feed-more.statement.778ae21ccb` |
| 314 | 1.11 | 1.11 | estimated | `api-search-posts` | framework | `/search/posts` |  | `api-search-posts.framework.b77cd74999` |
| 315 | 1.04 | 0.35 | estimated | `records-top` | connection | `/predictions/model` |  | `records-top.connection.620a21a670` |
| 316 | 1.02 | 0.34 | estimated | `player-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `player-open.statement.a76b71b2f9` |
| 317 | 1.02 | 0.2 | estimated | `rankings-open` | statement | `/predictions/leaderboards` | `4ed1f1c6e4e171aa` `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` | `rankings-open.statement.5c33a8acfb` |
| 318 | 1.01 | 0.34 | estimated | `player-open` | connection | `/predictions/model` |  | `player-open.connection.12b4bd2cdc` |
| 319 | 1.01 | 0.34 | estimated | `game-open` | connection | `/predictions/model` |  | `game-open.connection.f03f92fca6` |
| 320 | 0.94 | 0.31 | estimated | `feed-more` | statement | `/feed` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `feed-more.statement.2cee0d5f4e` |
| 321 | 0.92 | 0.31 | estimated | `feed-more` | statement | `/feed` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `feed-more.statement.b6f7b476a5` |
| 322 | 0.92 | 0.31 | estimated | `records-top` | connection | `/events/records/holders` |  | `records-top.connection.085992517c` |
| 323 | 0.91 | 0.91 | estimated | `post-create` | statement | `/posts` | `5dacbfdc4e3f164f` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `post-create.statement.7bb9940216` |
| 324 | 0.91 | 0.18 | estimated | `rankings-open` | connection | `/predictions/leaderboards` |  | `rankings-open.connection.588b9fbef5` |
| 325 | 0.9 | 0.9 | estimated | `post-like` | statement | `/feed` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `post-like.statement.6bd4de034d` |
| 326 | 0.9 | 0.18 | estimated | `season-open` | network | `/events/seasons` |  | `season-open.network.40dfc68aa0` |
| 327 | 0.9 | 0.3 | estimated | `player-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `player-open.statement.ecbeb79727` |
| 328 | 0.89 | 0.3 | estimated | `game-open` | statement | `/predictions/model` | `269bf8611ebc1497` `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` | `game-open.statement.e97c5c75d5` |
| 329 | 0.87 | 0.29 | estimated | `feed-more` | statement | `/feed` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `feed-more.statement.b70791e71d` |
| 330 | 0.85 | 0.85 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-leaderboard.statement.35d28171a1` |
| 331 | 0.84 | 0.28 | estimated | `feed-more` | statement | `/feed` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `feed-more.statement.f351a64729` |
| 332 | 0.82 | 0.82 | estimated | `api-search-posts` | network | `/search/posts` |  | `api-search-posts.network.e16ad11b31` |
| 333 | 0.8 | 0.27 | estimated | `feed-more` | statement | `/feed` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `feed-more.statement.f8699d093a` |
| 334 | 0.79 | 0.26 | estimated | `game-open` | connection | `/events/games/{game_id}` |  | `game-open.connection.eb9340fa5f` |
| 335 | 0.79 | 0.26 | estimated | `game-open` | statement | `/predictions/model` | `52151a36a761ea23` `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` | `game-open.statement.05d0058638` |
| 336 | 0.78 | 0.26 | estimated | `feed-more` | statement | `/feed` | `ef717d1053f74217` `SELECT post_likes.post_id FROM post_likes WHERE post_likes.user_id = %(user_id_1)s::BIGINT AND post_likes.post_id IN ...` | `feed-more.statement.ee50ec910a` |
| 337 | 0.75 | 0.25 | estimated | `feed-more` | connection | `/feed` |  | `feed-more.connection.01514507cc` |
| 338 | 0.74 | 0.25 | estimated | `records-top` | connection | `/events/records` |  | `records-top.connection.50452ae54d` |
| 339 | 0.71 | 0.24 | estimated | `player-open` | connection | `/events/players/{player_id}` |  | `player-open.connection.7c22003a34` |
| 340 | 0.68 | 0.68 | estimated | `api-search-posts` | statement | `/search/posts` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `api-search-posts.statement.07637b926d` |
| 341 | 0.68 | 0.14 | derived | `player-ratings-open` | network | `static:stylesheet` |  | `player-ratings-open.network.e66edd2db0` |
| 342 | 0.67 | 0.67 | estimated | `api-leaderboard` | network | `/predictions/leaderboards` |  | `api-leaderboard.network.0b7f87ac58` |
| 343 | 0.66 | 0.66 | estimated | `api-search-posts` | statement | `/search/posts` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `api-search-posts.statement.96e71df5c9` |
| 344 | 0.66 | 0.66 | estimated | `post-like` | statement | `/feed` | `669ef55f2d330f96` `SELECT games.id FROM games WHERE games.home_team_id = %(home_team_id_1)s::BIGINT OR games.away_team_id = %(away_team_...` | `post-like.statement.122961dbf5` |
| 345 | 0.64 | 0.64 | estimated | `post-create` | statement | `/posts` | `751bc5a1ecb2a49b` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `post-create.statement.d315d3256e` |
| 346 | 0.62 | 0.62 | estimated | `post-create` | statement | `/posts` | `8f9b12610907b079` `SELECT count(*) FILTER (WHERE created_at > now() - interval ?), count(*) FROM posts WHERE author_id = %(author_id)s A...` | `post-create.statement.f3b2dbcc00` |
| 347 | 0.6 | 0.12 | estimated | `season-open` | network | `/events/seasons/{season}/standings` |  | `season-open.network.31acde1cc3` |
| 348 | 0.59 | 0.59 | estimated | `api-feed-user` | statement | `/feed` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `api-feed-user.statement.da324c8782` |
| 349 | 0.59 | 0.59 | estimated | `api-feed-user` | statement | `/feed` | `669ef55f2d330f96` `SELECT games.id FROM games WHERE games.home_team_id = %(home_team_id_1)s::BIGINT OR games.away_team_id = %(away_team_...` | `api-feed-user.statement.878457b427` |
| 350 | 0.58 | 0.58 | estimated | `api-feed-guest` | statement | `/feed` | `1d0bd4496b8a9bc1` `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN (...) AND posts.is_reply IS...` | `api-feed-guest.statement.43d7650bc3` |
| 351 | 0.58 | 0.58 | estimated | `api-feed-user` | statement | `/feed` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `api-feed-user.statement.8205ce3616` |
| 352 | 0.58 | 0.58 | estimated | `api-feed-guest` | statement | `/feed` | `4c2584649ad41cf1` `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN (...) AND posts.is_repo...` | `api-feed-guest.statement.f4d5feaf0b` |
| 353 | 0.57 | 0.19 | estimated | `game-open` | connection | `/predictions/games/{nba_game_id}` |  | `game-open.connection.3f79cdcb3c` |
| 354 | 0.56 | 0.56 | estimated | `post-like` | statement | `/feed` | `14fee08409f2402f` `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` | `post-like.statement.b82e6b0671` |
| 355 | 0.56 | 0.56 | estimated | `api-search-posts` | statement | `/search/posts` | `e9ddfdf037a90053` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-search-posts.statement.2d7385a562` |
| 356 | 0.54 | 0.54 | estimated | `post-create` | statement | `/posts` | `ec145ef4ade2e8ac` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `post-create.statement.ee2d67c8f0` |
| 357 | 0.54 | 0.54 | estimated | `post-create` | statement | `/posts` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `post-create.statement.7bd5eb5383` |
| 358 | 0.53 | 0.53 | estimated | `api-feed-user` | statement | `/feed` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `api-feed-user.statement.9afd0ec380` |
| 359 | 0.51 | 0.51 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` | `api-leaderboard.statement.6015e0b376` |
| 360 | 0.44 | 0.44 | estimated | `api-feed-user` | statement | `/feed` | `14fee08409f2402f` `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` | `api-feed-user.statement.3483fdbeb6` |
| 361 | 0.44 | 0.44 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `37539108e76eff86` `SELECT prediction_models.key, prediction_models.name, model_predictions.home_win_prob, model_predictions.home_won, co...` | `api-leaderboard.statement.23dbe61fc1` |
| 362 | 0.39 | 0.39 | estimated | `api-search-posts` | statement | `/search/posts` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `api-search-posts.statement.3198f41ed4` |
| 363 | 0.39 | 0.39 | estimated | `api-feed-user` | statement | `/feed` | `fce1a5cdc0a70bb9` `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` | `api-feed-user.statement.2046f6637f` |
| 364 | 0.36 | 0.36 | estimated | `api-search-posts` | statement | `/search/posts` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `api-search-posts.statement.01f0cfc454` |
| 365 | 0.34 | 0.34 | estimated | `thread-open` | handler | `/feed` |  | `thread-open.handler.0733778582` |
| 366 | 0.33 | 0.33 | estimated | `api-feed-user` | statement | `/feed` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `api-feed-user.statement.e7b91a798d` |
| 367 | 0.33 | 0.33 | estimated | `api-feed-user` | statement | `/feed` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `api-feed-user.statement.dc567c43d0` |
| 368 | 0.32 | 0.32 | estimated | `post-like` | statement | `/feed` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `post-like.statement.eccf060a05` |
| 369 | 0.31 | 0.31 | estimated | `api-feed-guest` | statement | `/feed` | `410ef4dafe61270a` `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN (...) GROUP BY post_likes....` | `api-feed-guest.statement.281e2fe28e` |
| 370 | 0.31 | 0.31 | estimated | `post-create` | statement | `/posts` | `ef2fb35cdd8a76ca` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `post-create.statement.aafb814483` |
| 371 | 0.3 | 0.3 | estimated | `api-feed-guest` | statement | `/feed` | `0e5d1ed7c88a419d` `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN (...)` | `api-feed-guest.statement.73e90e48bb` |
| 372 | 0.29 | 0.29 | estimated | `api-search-posts` | statement | `/search/posts` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `api-search-posts.statement.a589e71ec3` |
| 373 | 0.29 | 0.29 | estimated | `post-like` | statement | `/feed` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `post-like.statement.ca481e33dc` |
| 374 | 0.28 | 0.28 | estimated | `post-like` | connection | `/feed` |  | `post-like.connection.61fb7cc19d` |
| 375 | 0.28 | 0.28 | estimated | `api-feed-user` | statement | `/feed` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-feed-user.statement.c557b8bd12` |
| 376 | 0.28 | 0.28 | estimated | `post-create` | connection | `/posts` |  | `post-create.connection.cb74c19ed2` |
| 377 | 0.28 | 0.06 | estimated | `rankings-open` | statement | `/users/me` | `7990830da09eac0c` `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower_user...` | `rankings-open.statement.dcfe16b9c7` |
| 378 | 0.27 | 0.27 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `api-leaderboard.statement.d70bfc542d` |
| 379 | 0.27 | 0.27 | estimated | `api-feed-user` | statement | `/feed` | `ef717d1053f74217` `SELECT post_likes.post_id FROM post_likes WHERE post_likes.user_id = %(user_id_1)s::BIGINT AND post_likes.post_id IN ...` | `api-feed-user.statement.2d1e05d31e` |
| 380 | 0.27 | 0.27 | estimated | `api-feed-user` | statement | `/feed` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `api-feed-user.statement.52a22213c2` |
| 381 | 0.27 | 0.27 | estimated | `api-feed-guest` | statement | `/feed` | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` | `api-feed-guest.statement.1a264f3e7e` |
| 382 | 0.26 | 0.26 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `e95365367b1322f8` `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` | `api-leaderboard.statement.6762d7648e` |
| 383 | 0.26 | 0.26 | estimated | `thread-open` | connection | `/feed` |  | `thread-open.connection.5f21c35f9d` |
| 384 | 0.26 | 0.26 | estimated | `api-feed-user` | statement | `/feed` | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` | `api-feed-user.statement.0f59f83981` |
| 385 | 0.2 | 0.2 | estimated | `api-leaderboard` | statement | `/predictions/leaderboards` | `4ed1f1c6e4e171aa` `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` | `api-leaderboard.statement.e788b9cff5` |
| 386 | 0.2 | 0.2 | estimated | `api-feed-user` | connection | `/feed` |  | `api-feed-user.connection.e0291b7791` |
| 387 | 0.19 | 0.19 | estimated | `api-feed-guest` | connection | `/feed` |  | `api-feed-guest.connection.24a8c84c79` |
| 388 | 0.15 | 0.15 | estimated | `api-leaderboard` | connection | `/predictions/leaderboards` |  | `api-leaderboard.connection.57de0cc77e` |
| 389 | 0.14 | 0.14 | estimated | `api-search-posts` | connection | `/search/posts` |  | `api-search-posts.connection.031e68ec9b` |
| 390 | 0.07 | 0.07 | derived | `api-feed-guest` | runner |  |  | `api-feed-guest.runner.0eb4375285` |
| 391 | 0.02 | 0.02 | derived | `api-feed-user` | runner |  |  | `api-feed-user.runner.6b7ce36962` |
| 392 | 0.02 | 0.02 | derived | `api-leaderboard` | runner |  |  | `api-leaderboard.runner.c74691b557` |
| 393 | 0.02 | 0.02 | derived | `api-search-posts` | runner |  |  | `api-search-posts.runner.2094c08aa9` |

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
| `api-feed-guest` | 30 | 51.2 | 52.49 | 62.04 | 85.76 | measured | [waterfall-api-feed-guest.txt](waterfall-api-feed-guest.txt) |
| `api-feed-user` | 30 | 64.6 | 66.26 | 68.22 | 70.48 | measured | [waterfall-api-feed-user.txt](waterfall-api-feed-user.txt) |
| `api-leaderboard` | 30 | 11.89 | 12.49 | 14.65 | 16.86 | measured | [waterfall-api-leaderboard.txt](waterfall-api-leaderboard.txt) |
| `api-search-posts` | 30 | 10.45 | 11.03 | 13.07 | 14.31 | measured | [waterfall-api-search-posts.txt](waterfall-api-search-posts.txt) |
| `feed-more` | 5 | 108.52 | 118.63 | none (5 samples; p95 needs at least 20) | 135.95 | measured | [waterfall-feed-more.txt](waterfall-feed-more.txt) |
| `game-open` | 5 | 159.3 | 171.44 | none (5 samples; p95 needs at least 20) | 213.48 | measured | [waterfall-game-open.txt](waterfall-game-open.txt) |
| `home-guest-cold` | 5 | 205.85 | 215.82 | none (5 samples; p95 needs at least 20) | 221.9 | measured | [waterfall-home-guest-cold.txt](waterfall-home-guest-cold.txt) |
| `home-guest-mobile` | 3 | 1674.77 | 1681.76 | none (3 samples; p95 needs at least 20) | 1689.08 | measured | [waterfall-home-guest-mobile.txt](waterfall-home-guest-mobile.txt) |
| `home-user` | 5 | 224.01 | 236.69 | none (5 samples; p95 needs at least 20) | 262.55 | measured | [waterfall-home-user.txt](waterfall-home-user.txt) |
| `pick-make` | 3 | 53.51 | 61.58 | none (3 samples; p95 needs at least 20) | 70.16 | measured | [waterfall-pick-make.txt](waterfall-pick-make.txt) |
| `player-open` | 5 | 163.07 | 181.35 | none (5 samples; p95 needs at least 20) | 197.79 | measured | [waterfall-player-open.txt](waterfall-player-open.txt) |
| `player-ratings-open` | 5 | 258.38 | 265.57 | none (5 samples; p95 needs at least 20) | 275.83 | measured | [waterfall-player-ratings-open.txt](waterfall-player-ratings-open.txt) |
| `post-create` | 5 | 54.29 | 65.4 | none (5 samples; p95 needs at least 20) | 68.58 | measured | [waterfall-post-create.txt](waterfall-post-create.txt) |
| `post-like` | 5 | 70.42 | 77.06 | none (5 samples; p95 needs at least 20) | 78.82 | measured | [waterfall-post-like.txt](waterfall-post-like.txt) |
| `rankings-open` | 5 | 153.35 | 160.72 | none (5 samples; p95 needs at least 20) | 198.57 | measured | [waterfall-rankings-open.txt](waterfall-rankings-open.txt) |
| `records-top` | 5 | 294.16 | 317.42 | none (5 samples; p95 needs at least 20) | 414.75 | measured | [waterfall-records-top.txt](waterfall-records-top.txt) |
| `schedule-open` | 5 | 193.11 | 194.27 | none (5 samples; p95 needs at least 20) | 214.32 | measured | [waterfall-schedule-open.txt](waterfall-schedule-open.txt) |
| `search-open` | 5 | 175.85 | 186.2 | none (5 samples; p95 needs at least 20) | 239.35 | measured | [waterfall-search-open.txt](waterfall-search-open.txt) |
| `season-open` | 5 | 192.42 | 205.14 | none (5 samples; p95 needs at least 20) | 246.79 | measured | [waterfall-season-open.txt](waterfall-season-open.txt) |
| `thread-open` | 5 | 169.95 | 176.48 | none (5 samples; p95 needs at least 20) | 206.22 | measured | [waterfall-thread-open.txt](waterfall-thread-open.txt) |

## How the page loaded

Medians over the iterations, as the browser reported them. Layout shift has no unit: 0 means that nothing moved.

| Scenario | First byte ms | First content ms | Largest content ms | Layout shift | Long tasks ms | JavaScript bytes | All bytes | Kind |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `feed-more` | not reported | not reported | not reported | 0 | 0 | 0 | 3024 | measured |
| `game-open` | 5.5 | 136 | 188 | 0.0012 | 0 | 3420 | 7741 | measured |
| `home-guest-cold` | 4.8 | 188 | 232 | 0.0012 | 0 | 182096 | 211716 | measured |
| `home-guest-mobile` | 154.3 | 1216 | 1240 | 0.0132 | 0 | 182096 | 216083 | measured |
| `home-user` | 6.4 | 148 | 248 | 0.0015 | 0 | 3240 | 11182 | measured |
| `pick-make` | not reported | not reported | not reported | 0 | 0 | 0 | 487 | measured |
| `player-open` | 5 | 136 | 188 | 0.0012 | 0 | 3240 | 44505 | measured |
| `player-ratings-open` | 4.7 | 160 | 232 | 0.0015 | 0 | 193342 | 234300 | measured |
| `post-create` | not reported | not reported | not reported | 0 | 0 | 0 | 435 | measured |
| `post-like` | not reported | not reported | not reported | 0 | 0 | 0 | 3233 | measured |
| `rankings-open` | 4.6 | 128 | 160 | 0.0015 | 0 | 3420 | 17667 | measured |
| `records-top` | 5.6 | 140 | 224 | 0.0012 | 0 | 203368 | 290758 | measured |
| `schedule-open` | 4.8 | 136 | 208 | 0.0633 | 0 | 3240 | 47504 | measured |
| `search-open` | 7.6 | 124 | 188 | 0.0402 | 0 | 2520 | 17857 | measured |
| `season-open` | 4.3 | 136 | 184 | 0.0012 | 0 | 4140 | 22090 | measured |
| `thread-open` | 5.9 | 160 | 236 | 0.0455 | 0 | 2160 | 11299 | measured |

## Requests and their database statements

Statements and bytes are the largest seen in any single request, because a page can load different content each time.

| Scenario | Route | Requests | Statements (derived) | Response bytes (measured) | Median ms (measured) |
| --- | --- | --- | --- | --- | --- |
| `api-feed-guest` | `/feed` | 30 | 9 | 3959 | 52.42 |
| `api-feed-user` | `/feed` | 30 | 17 | 4005 | 66.24 |
| `api-leaderboard` | `/predictions/leaderboards` | 30 | 7 | 11296 | 12.47 |
| `api-search-posts` | `/search/posts` | 30 | 7 | 12680 | 11.01 |
| `feed-more` | `/feed` | 5 | 14 | 2887 | 77.63 |
| `game-open` | `/events/games/{game_id}` | 5 | 3 | 1253 | 13.27 |
| `game-open` | `/predictions/games/{nba_game_id}` | 5 | 7 | 241 | 13.39 |
| `game-open` | `/predictions/model` | 5 | 3 | 888 | 23.98 |
| `game-open` | `static:document` | 5 | not known (uninstrumented) | 2783 | 20.2 |
| `game-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 11.24 |
| `game-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 8.45 |
| `game-open` | `static:script` | 95 | not known (uninstrumented) | 427742 | 28.4 |
| `game-open` | `static:stylesheet` | 30 | not known (uninstrumented) | 36482 | 17.15 |
| `home-guest-cold` | `/feed` | 5 | 9 | 3398 | 159.41 |
| `home-guest-cold` | `/predictions/model` | 5 | 3 | 888 | 33.66 |
| `home-guest-cold` | `static:document` | 5 | not known (uninstrumented) | 2783 | 22.47 |
| `home-guest-cold` | `static:image` | 5 | not known (uninstrumented) | 11385 | 19.22 |
| `home-guest-cold` | `static:other` | 5 | not known (uninstrumented) | 2893 | 21.95 |
| `home-guest-cold` | `static:script` | 60 | not known (uninstrumented) | 427742 | 37.05 |
| `home-guest-cold` | `static:stylesheet` | 20 | not known (uninstrumented) | 36482 | 19.67 |
| `home-guest-mobile` | `/events/games/recent` | 3 | 4 | 1788 | 161.13 |
| `home-guest-mobile` | `/feed` | 6 | 9 | 3410 | 356.68 |
| `home-guest-mobile` | `/predictions/model` | 3 | 3 | 888 | 314.7 |
| `home-guest-mobile` | `static:document` | 3 | not known (uninstrumented) | 2783 | 169.88 |
| `home-guest-mobile` | `static:image` | 3 | not known (uninstrumented) | 11385 | 401.47 |
| `home-guest-mobile` | `static:other` | 3 | not known (uninstrumented) | 2893 | 341.06 |
| `home-guest-mobile` | `static:script` | 36 | not known (uninstrumented) | 427742 | 194.47 |
| `home-guest-mobile` | `static:stylesheet` | 12 | not known (uninstrumented) | 36482 | 183.43 |
| `home-user` | `/events/games/recent` | 5 | 4 | 1788 | 23.82 |
| `home-user` | `/feed` | 5 | 16 | 3424 | 105.83 |
| `home-user` | `/notifications` | 5 | 4 | 2 | 21.13 |
| `home-user` | `/predictions/model` | 5 | 3 | 888 | 26.32 |
| `home-user` | `/users/me` | 5 | 5 | 324 | 18.09 |
| `home-user` | `static:document` | 5 | not known (uninstrumented) | 2783 | 27.85 |
| `home-user` | `static:image` | 5 | not known (uninstrumented) | 11385 | 14.47 |
| `home-user` | `static:other` | 5 | not known (uninstrumented) | 2893 | 11.55 |
| `home-user` | `static:script` | 90 | not known (uninstrumented) | 427742 | 21.73 |
| `home-user` | `static:stylesheet` | 25 | not known (uninstrumented) | 36482 | 16.5 |
| `pick-make` | `/predictions/picks/{nba_game_id}` | 3 | 10 | 276 | 17.44 |
| `player-open` | `/events/players/{player_id}` | 5 | 4 | 2395 | 18.82 |
| `player-open` | `/events/players/{player_id}/games` | 5 | 3 | 36581 | 17.18 |
| `player-open` | `/predictions/model` | 5 | 3 | 888 | 19.98 |
| `player-open` | `/ratings/players/{player_id}` | 5 | not known (uninstrumented) | 283 | 1.45 |
| `player-open` | `static:document` | 5 | not known (uninstrumented) | 2783 | 22.93 |
| `player-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 8.53 |
| `player-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 5.78 |
| `player-open` | `static:script` | 90 | not known (uninstrumented) | 427742 | 25.17 |
| `player-open` | `static:stylesheet` | 15 | not known (uninstrumented) | 36482 | 20.15 |
| `player-ratings-open` | `/notifications` | 5 | 4 | 2 | 26.12 |
| `player-ratings-open` | `/predictions/model` | 5 | 3 | 888 | 24.32 |
| `player-ratings-open` | `/ratings/players` | 5 | 4 | 8202 | 20.27 |
| `player-ratings-open` | `/users/me` | 5 | 5 | 324 | 24.84 |
| `player-ratings-open` | `static:document` | 5 | not known (uninstrumented) | 2783 | 23.52 |
| `player-ratings-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 4.78 |
| `player-ratings-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 19.38 |
| `player-ratings-open` | `static:script` | 110 | not known (uninstrumented) | 427742 | 32.65 |
| `player-ratings-open` | `static:stylesheet` | 40 | not known (uninstrumented) | 36482 | 23.72 |
| `post-create` | `/feed` | 2 | 14 | 2865 | 94.3 |
| `post-create` | `/posts` | 5 | 11 | 218 | 18.95 |
| `post-like` | `/feed` | 5 | 17 | 3438 | 86.35 |
| `post-like` | `/posts/{post_id}/like` | 5 | 12 | 0 | 19.95 |
| `rankings-open` | `/notifications` | 5 | 4 | 2 | 16.58 |
| `rankings-open` | `/predictions/leaderboards` | 5 | 7 | 11296 | 23.9 |
| `rankings-open` | `/predictions/model` | 5 | 3 | 888 | 16.71 |
| `rankings-open` | `/users/me` | 5 | 5 | 324 | 17.22 |
| `rankings-open` | `static:document` | 5 | not known (uninstrumented) | 2783 | 25.19 |
| `rankings-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 9.4 |
| `rankings-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 8.29 |
| `rankings-open` | `static:script` | 95 | not known (uninstrumented) | 427742 | 20.94 |
| `rankings-open` | `static:stylesheet` | 20 | not known (uninstrumented) | 36482 | 15.28 |
| `records-top` | `/events/records` | 5 | 1 | 39239 | 12.42 |
| `records-top` | `/events/records/holders` | 5 | 16 | 16808 | 81.39 |
| `records-top` | `/predictions/model` | 5 | 3 | 888 | 20.77 |
| `records-top` | `static:document` | 5 | not known (uninstrumented) | 2783 | 22.36 |
| `records-top` | `static:image` | 5 | not known (uninstrumented) | 11385 | 11.43 |
| `records-top` | `static:other` | 5 | not known (uninstrumented) | 2893 | 16.35 |
| `records-top` | `static:script` | 120 | not known (uninstrumented) | not known (uninstrumented) | 24.01 |
| `records-top` | `static:stylesheet` | 35 | not known (uninstrumented) | 36482 | 19.76 |
| `schedule-open` | `/events/seasons/{season}/schedule` | 5 | 5 | 37187 | 18.59 |
| `schedule-open` | `/notifications` | 5 | 4 | 2 | 17.22 |
| `schedule-open` | `/predictions/games` | 5 | 13 | 3786 | 31.48 |
| `schedule-open` | `/predictions/model` | 5 | 3 | 888 | 22.5 |
| `schedule-open` | `/users/me` | 5 | 5 | 324 | 16.68 |
| `schedule-open` | `static:document` | 5 | not known (uninstrumented) | 2783 | 23.95 |
| `schedule-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 9.56 |
| `schedule-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 7.57 |
| `schedule-open` | `static:script` | 90 | not known (uninstrumented) | 427742 | 29.59 |
| `schedule-open` | `static:stylesheet` | 25 | not known (uninstrumented) | 36482 | 17.84 |
| `search-open` | `/events/players` | 5 | 1 | 2 | 37.2 |
| `search-open` | `/predictions/model` | 5 | 3 | 888 | 18.37 |
| `search-open` | `/search/accounts` | 5 | 1 | 31 | 18.6 |
| `search-open` | `/search/posts` | 5 | 7 | 12680 | 28.81 |
| `search-open` | `static:document` | 5 | not known (uninstrumented) | 2783 | 22.73 |
| `search-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 6.92 |
| `search-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 10.18 |
| `search-open` | `static:script` | 70 | not known (uninstrumented) | 427742 | 18.32 |
| `search-open` | `static:stylesheet` | 20 | not known (uninstrumented) | 36482 | 17.26 |
| `season-open` | `/events/seasons` | 5 | 1 | 81 | 8.72 |
| `season-open` | `/events/seasons/{season}/champion` | 5 | 2 | 67 | 12.48 |
| `season-open` | `/events/seasons/{season}/standings` | 5 | 3 | 5695 | 14.85 |
| `season-open` | `/events/teams` | 5 | 1 | 8579 | 8 |
| `season-open` | `/predictions/model` | 5 | 3 | 888 | 19.36 |
| `season-open` | `/ratings/teams` | 5 | 1 | 27 | 14.87 |
| `season-open` | `static:document` | 5 | not known (uninstrumented) | 2783 | 21.55 |
| `season-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 9.97 |
| `season-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 5.83 |
| `season-open` | `static:script` | 115 | not known (uninstrumented) | 427742 | 15.41 |
| `season-open` | `static:stylesheet` | 35 | not known (uninstrumented) | 36482 | 12.69 |
| `thread-open` | `/events/games/recent` | 5 | 4 | 1788 | 20.94 |
| `thread-open` | `/feed` | 5 | 9 | 3406 | 88.93 |
| `thread-open` | `/feed/thread/{post_id}` | 5 | 11 | 1899 | 40.9 |
| `thread-open` | `/predictions/model` | 5 | 3 | 888 | 29.5 |
| `thread-open` | `static:document` | 5 | not known (uninstrumented) | 2783 | 18.79 |
| `thread-open` | `static:image` | 5 | not known (uninstrumented) | 11385 | 11.56 |
| `thread-open` | `static:other` | 5 | not known (uninstrumented) | 2893 | 12.26 |
| `thread-open` | `static:script` | 60 | not known (uninstrumented) | 427742 | 25.55 |
| `thread-open` | `static:stylesheet` | 20 | not known (uninstrumented) | 36482 | 18.01 |

### Statements that ran more than once in one request

Often a query inside a loop, which one query for all the rows could replace.

| Scenario | Route | Times in one request (derived) | Statement |
| --- | --- | --- | --- |
| `api-feed-user` | `/feed` | 2 | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` |
| `post-create` | `/posts` | 3 | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| `post-create` | `/posts` | 2 | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` |
| `post-like` | `/feed` | 2 | `95cb5a9ec5c1fcc1` `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` |
| `post-like` | `/posts/{post_id}/like` | 3 | `63673a857a581565` `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| `post-like` | `/posts/{post_id}/like` | 2 | `c424fbe9cef7d909` `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` |
| `thread-open` | `/feed/thread/{post_id}` | 2 | `378e51a3f03797fb` `SELECT posts.id FROM posts WHERE posts.id IN (...) AND posts.deleted_at IS NOT NULL` |

## Slowest database statements

The 10 with the most time in total, as PostgreSQL counted them over all iterations after the warm-up. They include the steps before a measurement starts, so they do not match the single iterations above.

### `api-feed-guest`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 1199.02 | 39.97 | 30 | 120 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 2.56 | 0.09 | 30 | 4 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 1.34 | 0.04 | 30 | 30 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 1.11 | 0.04 | 30 | 19 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 1.08 | 0.04 | 30 | 128 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.95 | 0.03 | 30 | 120 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.23 | 0.01 | 23 | 0 | measured | `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` |
| 0.17 | 0.03 | 6 | 6 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 0.13 | 0.02 | 6 | 0 | measured | `SELECT posts.id FROM posts WHERE posts.id IN ($1::BIGINT) AND posts.deleted_at IS NOT NULL` |
| 0.08 | 0.08 | 1 | 2 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |

### `api-feed-user`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 1384.37 | 46.15 | 30 | 240 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 10.84 | 0.36 | 30 | 1290 | measured | `SELECT games.id FROM games WHERE games.home_team_id = $1::BIGINT OR games.away_team_id = $2::BIGINT` |
| 2.55 | 0.08 | 30 | 19 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 1.98 | 0.07 | 30 | 600 | measured | `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` |
| 1.43 | 0.05 | 30 | 38 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 1.24 | 0.04 | 30 | 29 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 1.03 | 0.03 | 30 | 130 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.93 | 0.03 | 30 | 120 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.79 | 0.03 | 30 | 30 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.68 | 0.02 | 30 | 30 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |

### `api-leaderboard`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 82.69 | 2.76 | 30 | 9000 | measured | `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = $1::VARCHAR) AS won, count(*) FIL...` |
| 3.87 | 0.13 | 30 | 1620 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.72 | 0.02 | 30 | 0 | measured | `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` |
| 0.69 | 0.02 | 30 | 30 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.62 | 0.02 | 30 | 30 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.57 | 0.02 | 30 | 30 | measured | `SELECT prediction_models.key, prediction_models.name, model_predictions.home_win_prob, model_predictions.home_won, co...` |
| 0.07 | 0 | 30 | 0 | measured | `SELECT account_authorities.id, account_authorities.issuer, account_authorities.cognito_sub, account_authorities.state...` |

### `api-search-posts`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 51.69 | 1.72 | 30 | 600 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 2.72 | 0.09 | 30 | 90 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 2.57 | 0.09 | 30 | 120 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 1.66 | 0.06 | 30 | 600 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 1.35 | 0.05 | 30 | 600 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 1.28 | 0.04 | 30 | 30 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.33 | 0.01 | 30 | 0 | measured | `SELECT media.id, media.uploader_id, media.post_id, media.s3_key_quarantine, media.s3_key_thumbnail, media.s3_key_publ...` |

### `feed-more`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 512.91 | 51.29 | 10 | 80 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 353.96 | 70.79 | 5 | 40 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 20.8 | 4.16 | 5 | 1500 | measured | `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = $1::VARCHAR) AS won, count(*) FIL...` |
| 6.9 | 0.46 | 15 | 645 | measured | `SELECT games.id FROM games WHERE games.home_team_id = $1::BIGINT OR games.away_team_id = $2::BIGINT` |
| 2.03 | 0.41 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.53 | 0.1 | 15 | 10 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 1.49 | 0.07 | 20 | 339 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 1.45 | 0.1 | 15 | 300 | measured | `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` |
| 1.44 | 0.29 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 1.29 | 0.04 | 35 | 35 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |

### `game-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 0.59 | 0.06 | 10 | 600 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.41 | 0.08 | 5 | 5 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |
| 0.41 | 0.08 | 5 | 5 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |
| 0.32 | 0.06 | 5 | 5 | measured | `SELECT picks.nba_game_id, count(*) FILTER (WHERE picks.picked_side = $1::VARCHAR) AS anon_1, count(*) AS count_1 FROM...` |
| 0.27 | 0.05 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.22 | 0.04 | 5 | 0 | measured | `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` |
| 0.16 | 0.03 | 5 | 0 | measured | `SELECT player_game_stats.id, player_game_stats.game_id, player_game_stats.player_id, player_game_stats.team_id, playe...` |
| 0.1 | 0.02 | 5 | 0 | measured | `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` |
| 0.02 | 0 | 5 | 5 | measured | `SELECT now()` |
| 0.02 | 0 | 5 | 0 | measured | `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` |

### `home-guest-cold`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 327.38 | 65.48 | 5 | 20 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 304.7 | 60.94 | 5 | 20 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 1.36 | 0.14 | 10 | 5 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 0.91 | 0.3 | 3 | 90 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.58 | 0.06 | 10 | 8 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 0.51 | 0.05 | 10 | 44 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.49 | 0.05 | 10 | 6 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.45 | 0.04 | 10 | 40 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.28 | 0.06 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.28 | 0.09 | 3 | 180 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |

### `home-guest-mobile`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 135.57 | 45.19 | 3 | 12 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 127.39 | 42.46 | 3 | 12 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 0.66 | 0.22 | 3 | 90 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.55 | 0.09 | 6 | 2 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 0.25 | 0.04 | 6 | 4 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 0.25 | 0.04 | 6 | 26 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.24 | 0.04 | 6 | 24 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.23 | 0.08 | 3 | 45 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |
| 0.22 | 0.04 | 6 | 2 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.18 | 0.06 | 3 | 180 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |

### `home-user`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 361.89 | 72.38 | 5 | 40 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 241.97 | 48.39 | 5 | 40 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 4.59 | 0.46 | 10 | 430 | measured | `SELECT games.id FROM games WHERE games.home_team_id = $1::BIGINT OR games.away_team_id = $2::BIGINT` |
| 1.95 | 0.39 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.35 | 0.27 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 1.1 | 0.11 | 10 | 200 | measured | `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` |
| 0.91 | 0.09 | 10 | 7 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 0.88 | 0.04 | 20 | 20 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.58 | 0.06 | 10 | 14 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 0.52 | 0.05 | 10 | 38 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |

### `pick-make`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 1.48 | 0.25 | 6 | 36 | measured | `SELECT picks.nba_game_id, count(*) FILTER (WHERE picks.picked_side = $1::VARCHAR) AS anon_1, count(*) AS count_1 FROM...` |
| 1.39 | 0.12 | 12 | 720 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 1.22 | 0.41 | 3 | 3 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.17 | 0.39 | 3 | 3 | measured | `INSERT INTO picks (user_id, nba_game_id, season, game_date, picked_side, picked_team_id, model_prediction_id, model_p...` |
| 0.61 | 0.1 | 6 | 48 | measured | `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` |
| 0.6 | 0.1 | 6 | 18 | measured | `SELECT picks.id, picks.user_id, picks.nba_game_id, picks.season, picks.game_date, picks.picked_side, picks.picked_tea...` |
| 0.5 | 0.03 | 15 | 15 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.36 | 0.12 | 3 | 120 | measured | `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` |
| 0.36 | 0.04 | 9 | 540 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url ...` |
| 0.33 | 0.04 | 9 | 9 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |

### `player-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 8.28 | 1.66 | 5 | 250 | measured | `SELECT player_game_stats.id, player_game_stats.game_id, player_game_stats.player_id, player_game_stats.team_id, playe...` |
| 6.89 | 1.38 | 5 | 5 | measured | `SELECT games.game_type, count(*) AS games_played, count(*) FILTER (WHERE player_game_stats.starter) AS games_started,...` |
| 6.24 | 1.25 | 5 | 5 | measured | `SELECT games.season, games.game_type, coalesce(team_eras.abbreviation, teams.abbreviation) AS coalesce_1 FROM player_...` |
| 5.92 | 1.18 | 5 | 5 | measured | `SELECT games.season, games.game_type, count(*) AS games_played, count(*) FILTER (WHERE player_game_stats.starter) AS ...` |
| 0.44 | 0.09 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.33 | 0.03 | 10 | 10 | measured | `SELECT players.id, players.nba_person_id, players.first_name, players.last_name, players.birth_date, players.height_i...` |
| 0.25 | 0.05 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.11 | 0.02 | 5 | 0 | measured | `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` |
| 0.02 | 0 | 5 | 0 | measured | `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` |

### `player-ratings-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 5.07 | 1.01 | 5 | 250 | measured | `SELECT player_ratings.player_id, rank() OVER (ORDER BY player_ratings.rating DESC) AS rank, count(*) OVER () AS total...` |
| 2.05 | 0.41 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.56 | 0.31 | 5 | 25 | measured | `SELECT DISTINCT player_season_ratings.season FROM player_season_ratings` |
| 0.49 | 0.1 | 5 | 250 | measured | `SELECT players.id, players.first_name, players.last_name FROM players WHERE players.id IN ($1 )` |
| 0.48 | 0.1 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower_user...` |
| 0.46 | 0.05 | 10 | 10 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.39 | 0.04 | 10 | 10 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.38 | 0.08 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.25 | 0.05 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.13 | 0.03 | 5 | 0 | measured | `SELECT notifications.id, notifications.recipient_user_id, notifications.type, notifications.actor_user_id, notificati...` |

### `post-create`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 387.18 | 77.44 | 5 | 40 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 311.76 | 62.35 | 5 | 40 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 21.27 | 4.25 | 5 | 1500 | measured | `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = $1::VARCHAR) AS won, count(*) FIL...` |
| 4.85 | 0.97 | 5 | 5 | measured | `INSERT INTO posts (author_id, text, is_reply, parent_post_id, is_repost, original_post_id, reported, deleted_at, link...` |
| 4.64 | 0.46 | 10 | 430 | measured | `SELECT games.id FROM games WHERE games.home_team_id = $1::BIGINT OR games.away_team_id = $2::BIGINT` |
| 1.99 | 0.4 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.52 | 0.03 | 45 | 45 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 1.44 | 0.29 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 1.38 | 0.09 | 15 | 310 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 1.09 | 0.11 | 10 | 4 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |

### `post-like`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 525.72 | 52.57 | 10 | 80 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 357.29 | 71.46 | 5 | 40 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 20.39 | 4.08 | 5 | 1500 | measured | `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = $1::VARCHAR) AS won, count(*) FIL...` |
| 6.76 | 0.45 | 15 | 645 | measured | `SELECT games.id FROM games WHERE games.home_team_id = $1::BIGINT OR games.away_team_id = $2::BIGINT` |
| 1.86 | 0.37 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.7 | 0.03 | 50 | 50 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 1.64 | 0.08 | 20 | 333 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 1.51 | 0.1 | 15 | 300 | measured | `SELECT follows.followed_user_id FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower...` |
| 1.36 | 0.27 | 5 | 5 | measured | `INSERT INTO post_likes (user_id, post_id) VALUES ($1::BIGINT, $2::BIGINT) RETURNING post_likes.created_at` |
| 1.33 | 0.27 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |

### `rankings-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 21.4 | 4.28 | 5 | 1500 | measured | `WITH rec AS (SELECT picks.user_id AS user_id, count(*) FILTER (WHERE picks.status = $1::VARCHAR) AS won, count(*) FIL...` |
| 1.66 | 0.33 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 0.94 | 0.19 | 5 | 270 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.56 | 0.04 | 15 | 15 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.42 | 0.08 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower_user...` |
| 0.39 | 0.04 | 10 | 10 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.29 | 0.06 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.19 | 0.04 | 5 | 5 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.17 | 0.03 | 5 | 0 | measured | `SELECT users.id FROM users WHERE users.deleted_at IS NOT NULL` |
| 0.13 | 0.03 | 5 | 5 | measured | `SELECT prediction_models.key, prediction_models.name, model_predictions.home_win_prob, model_predictions.home_won, co...` |

### `records-top`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 25.56 | 5.11 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 24.9 | 4.98 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 22.68 | 4.54 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 20.45 | 4.09 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 6.75 | 1.35 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 6.59 | 1.32 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 5.79 | 1.16 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 5.18 | 1.04 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 4.33 | 0.87 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |
| 3.81 | 0.76 | 5 | 15 | measured | `SELECT counted.value, counted.team_id, counted.player_id, counted.season, counted.game_id, counted.opponent_id, count...` |

### `schedule-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 1.99 | 0.4 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.follower_user_id WHERE follows.followed_user...` |
| 1.3 | 0.26 | 5 | 30 | measured | `SELECT picks.nba_game_id, count(*) FILTER (WHERE picks.picked_side = $1::VARCHAR) AS anon_1, count(*) AS count_1 FROM...` |
| 0.77 | 0.08 | 10 | 600 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.66 | 0.13 | 5 | 200 | measured | `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` |
| 0.59 | 0.12 | 5 | 40 | measured | `SELECT scheduled_games.id, scheduled_games.nba_game_id, scheduled_games.season, scheduled_games.date, scheduled_games...` |
| 0.55 | 0.11 | 5 | 15 | measured | `SELECT picks.id, picks.user_id, picks.nba_game_id, picks.season, picks.game_date, picks.picked_side, picks.picked_tea...` |
| 0.54 | 0.11 | 5 | 300 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |
| 0.53 | 0.04 | 15 | 15 | measured | `SELECT pg_catalog.pg_class.relname FROM pg_catalog.pg_class JOIN pg_catalog.pg_namespace ON pg_catalog.pg_namespace.o...` |
| 0.38 | 0.08 | 5 | 5 | measured | `SELECT count(*) AS count_1 FROM follows JOIN users ON users.id = follows.followed_user_id WHERE follows.follower_user...` |
| 0.38 | 0.04 | 10 | 10 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |

### `search-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 18.87 | 3.77 | 5 | 100 | measured | `SELECT posts.id, posts.author_id, posts.text, posts.is_reply, posts.parent_post_id, posts.is_repost, posts.original_p...` |
| 6.35 | 1.27 | 5 | 0 | measured | `SELECT players.id, players.nba_person_id, players.first_name, players.last_name, players.birth_date, players.height_i...` |
| 0.68 | 0.14 | 5 | 20 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 0.67 | 0.13 | 5 | 15 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 0.51 | 0.1 | 5 | 0 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.46 | 0.09 | 5 | 100 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.44 | 0.09 | 5 | 100 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.32 | 0.06 | 5 | 5 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.26 | 0.05 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.11 | 0.02 | 5 | 0 | measured | `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` |

### `season-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 2.65 | 0.53 | 5 | 40 | measured | `SELECT DISTINCT games.season FROM games ORDER BY games.season DESC` |
| 1.35 | 0.27 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.39 | 0.08 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.3 | 0.03 | 10 | 10 | measured | `SELECT EXISTS (SELECT * FROM games WHERE games.season = $1::VARCHAR) AS anon_1` |
| 0.24 | 0.05 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url ...` |
| 0.23 | 0.05 | 5 | 25 | measured | `SELECT DISTINCT team_season_ratings.season FROM team_season_ratings` |
| 0.22 | 0.04 | 5 | 5 | measured | `SELECT prediction_models.id, prediction_models.key, prediction_models.name, prediction_models.description, prediction...` |
| 0.2 | 0.04 | 5 | 0 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.12 | 0.02 | 5 | 0 | measured | `SELECT prediction_backtests.id, prediction_backtests.model_id, prediction_backtests.first_season, prediction_backtest...` |
| 0.02 | 0 | 5 | 0 | measured | `SELECT model_predictions.season, model_predictions.home_win_prob, model_predictions.home_won FROM model_predictions W...` |

### `thread-open`

| Total ms | Mean ms | Calls | Rows | Kind | Statement |
| --- | --- | --- | --- | --- | --- |
| 328.52 | 65.7 | 5 | 20 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 211.02 | 42.2 | 5 | 20 | measured | `WITH weighted AS MATERIALIZED (SELECT counted.id AS id, counted.author_id AS author_id, counted.likes AS likes, count...` |
| 1.58 | 0.11 | 15 | 4 | measured | `SELECT event_mentions.post_id, event_mentions.game_id FROM event_mentions WHERE event_mentions.post_id IN ($1 )` |
| 1.36 | 0.27 | 5 | 150 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.78 | 0.05 | 15 | 17 | measured | `SELECT posts.parent_post_id, count(*) AS count_1 FROM posts WHERE posts.parent_post_id IN ($1 ) AND posts.is_reply IS...` |
| 0.7 | 0.05 | 15 | 45 | measured | `SELECT post_likes.post_id, count(*) AS count_1 FROM post_likes WHERE post_likes.post_id IN ($1 ) GROUP BY post_likes....` |
| 0.63 | 0.04 | 15 | 52 | measured | `SELECT users.id, users.cognito_sub, users.username, users.description, users.date_of_birth, users.preferred_team_id, ...` |
| 0.51 | 0.03 | 15 | 4 | measured | `SELECT posts.original_post_id, count(*) AS count_1 FROM posts WHERE posts.original_post_id IN ($1 ) AND posts.is_repo...` |
| 0.39 | 0.08 | 5 | 300 | measured | `SELECT teams.id, teams.nba_team_id, teams.name, teams.abbreviation, teams.conference, teams.division, teams.logo_url,...` |
| 0.37 | 0.07 | 5 | 75 | measured | `SELECT games.id, games.nba_game_id, games.home_team_id, games.away_team_id, games.date, games.season, games.home_scor...` |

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
