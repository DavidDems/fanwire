# Where the test time goes

## frontend: 4.0 min

5148 tests in 310 files.
667 s of work in 240 s, so about 2.8 at a time.

| Phase | Seconds | Share |
| --- | ---: | ---: |
| tests | 288.2 | 43% |
| environment | 231.4 | 35% |
| setup | 76.2 | 11% |
| import | 71.1 | 11% |

| Slowest files | Tests | Seconds | Mostly |
| --- | ---: | ---: | --- |
| src/features/stats/RecordsHome.test.tsx | 61 | 13.7 | tests |
| src/routes/AppLayout.test.tsx | 174 | 10.3 | tests |
| src/routes/sidebar-nav.test.tsx | 135 | 9.1 | tests |
| src/features/compose/AttachmentPicker.test.tsx | 31 | 8.8 | tests |
| src/features/schedule/schedule-picks.test.tsx | 64 | 8.2 | tests |
| src/routes/compose-modal.test.tsx | 44 | 7.2 | tests |
| src/features/compose/ComposePage.test.tsx | 25 | 6.7 | tests |
| src/features/stats/stats-requests.test.tsx | 8 | 6.0 | tests |
| src/features/stats/RecordsTab.test.tsx | 50 | 5.8 | tests |
| src/routes/home-rail.test.tsx | 46 | 5.7 | tests |
| src/routes/modal-flow.test.tsx | 28 | 5.6 | tests |
| src/features/stats/records-requests.test.tsx | 6 | 5.4 | tests |
| src/routes/detail-flow.test.tsx | 24 | 5.4 | tests |
| src/features/predictions/RankingsPage.test.tsx | 62 | 5.2 | tests |
| src/features/stats/RecordLevel.test.tsx | 45 | 5.1 | tests |
| src/features/compose/stats-picker-requests.test.tsx | 8 | 5.1 | tests |
| src/features/feed/post-menu.test.tsx | 32 | 5.0 | tests |
| src/auth/ForgotPasswordPage.test.tsx | 29 | 4.8 | tests |
| src/features/thread/ThreadModal.test.tsx | 28 | 4.8 | tests |
| src/routes/routes.test.tsx | 24 | 4.6 | tests |

| Slowest tests | Seconds |
| --- | ---: |
| src/features/stats/RecordsHome.test.tsx > Team and Player: the group's whole library, 24 at a time > asks once per page, with that page's ids sorted, and nothing for a page already read | 2.0 |
| src/features/stats/RecordsHome.test.tsx > the search: where it looks > filters in the browser: typing asks for the catalog never again, and makes at most one holders read | 1.3 |
| src/features/stats/RecordsHome.test.tsx > the count, announced > is debounced: a ten-character query changes what it says at most twice | 1.1 |
| src/features/compose/ComposePage.test.tsx > a refused data_link keeps the draft and says why (criterion 7) > gives each of the six codes a different message | 1.1 |
| src/features/stats/records-requests.test.tsx > requests per screen on Records (Baseline c; FRONTEND-030's counts) > switching to Team and to Player makes 1 each, its first page; back to either, or to Top records, makes 0 | 1.1 |
| src/features/compose/MediaWidget.test.tsx > only processed media is attached > polls GET /media/{id} until it is processed, then attaches it by itself | 1.0 |
| src/features/stats/RecordsHome.test.tsx > no match > shows an empty state naming the query, with a button that clears it, and asks for no holders | 1.0 |
| src/features/compose/stats-picker-requests.test.tsx > picker API request counts and private navigation > Back does not refetch search after its freshness window expires on a player | 1.0 |
| src/routes/deletion-finish.test.tsx > finishing an account deletion > ends at home, and the next page is shown, not the finishing line | 0.9 |
| src/features/stats/records-requests.test.tsx > requests per screen on Records (Baseline c; FRONTEND-030's counts) > opening a card makes exactly 1, its list at limit=100; Back makes 0; the same card again makes 0 | 0.9 |
| src/features/stats/detail-modal.test.tsx > a team level's game card > opens the game in the modal over the team level, its href (with ?season=) unchanged | 0.9 |
| src/features/search/search-previews.test.tsx > a search result's data-link preview > shows the game and opens it in the modal over the search page | 0.8 |
| src/features/stats/team-chart-labels.test.tsx > the team chart's labels never scale (F5) > fixes the chart's height in rem and gives the axis labels a 4rem column | 0.8 |
| src/routes/home-rail.test.tsx > recent games in the mounted home rail > makes no read below R and mounts the section when crossing R | 0.8 |
| src/features/stats/stats-requests.test.tsx > the same counts with predictions on (FRONTEND-080) > East, West and back to All make 0; opening a team makes 1 (its season); Back makes 0 | 0.8 |
| src/features/thread/delete-focus.test.tsx > after deleting inside the thread modal, focus stays in it > a reply: the next reply's More options | 0.8 |
| src/features/compose/stats-picker-requests.test.tsx > picker API request counts and private navigation > uses shared paging, debounce, minimum length and API order for player search | 0.7 |
| src/routes/detail-flow.test.tsx > thread, then game, then player: one flow in one modal > has exactly one dialog, the same element, at every step, with the feed underneath | 0.7 |
| src/features/notifications/notifications-dropdown.test.tsx > opening and closing > is closed until the bell is pressed, and the bell says so | 0.7 |
| src/auth/predictions-cache.test.tsx > prediction viewer data across account changes > forgets A's game, boards and own picks before the same cache serves guests and B | 0.7 |

## backend: 3.7 min

5095 tests in 292 files.
760 s of work in 219 s, so about 3.5 at a time.

| Phase | Seconds | Share |
| --- | ---: | ---: |
| call | 416.4 | 55% |
| setup | 265.1 | 35% |
| teardown | 78.5 | 10% |

| Slowest files | Tests | Seconds | Mostly |
| --- | ---: | ---: | --- |
| tests/predictions/test_seed_dev_predictions.py | 30 | 48.4 | call |
| tests/events/test_records_queries.py | 19 | 34.2 | call |
| tests/events/test_records_value_kind.py | 134 | 24.6 | setup |
| tests/test_seed_perf_season.py | 25 | 23.5 | call |
| tests/events/test_records.py | 122 | 22.9 | setup |
| tests/test_seed_perf.py | 18 | 22.4 | call |
| tests/feed/test_home_sequence.py | 59 | 20.9 | call |
| tests/posts/test_feed_pool.py | 60 | 16.3 | setup |
| tests/ratings/test_scale.py | 1 | 15.6 | call |
| tests/predictions/test_measure_predictions_boards.py | 14 | 13.7 | call |
| tests/events/test_refresh_handler.py | 68 | 10.8 | setup |
| tests/test_generate_scale_fixture.py | 17 | 10.2 | call |
| tests/test_perf_tracing.py | 21 | 9.9 | setup |
| tests/events/test_nba_history.py | 58 | 9.5 | setup |
| tests/events/test_load_handler.py | 40 | 8.8 | setup |
| tests/test_mint_perf_tokens.py | 13 | 8.6 | call |
| tests/events/test_schedule_route.py | 28 | 7.6 | call |
| tests/posts/test_repost_routes.py | 21 | 7.4 | call |
| tests/test_migrations_drop_api_sports.py | 10 | 7.3 | setup |
| tests/test_cold_start.py | 18 | 7.1 | call |

| Slowest tests | Seconds |
| --- | ---: |
| tests/ratings/test_scale.py::test_sixty_thousand_games_replay_under_thirty_seconds | 15.6 |
| tests/feed/test_home_sequence.py::test_the_viewers_preferred_team_boosts_its_posts | 11.8 |
| tests/test_seed_perf_season.py::test_this_seed_runs_after_the_scale_fixture | 8.0 |
| tests/test_seed_perf.py::test_runs_in_development_too | 7.0 |
| tests/test_seed_perf_season.py::test_adds_60_finished_games_in_the_last_30_days | 7.0 |
| tests/test_seed_perf.py::test_seed_finishes_in_bulk_time | 7.0 |
| tests/predictions/test_seed_dev_predictions.py::test_a_later_run_refeatures_dev_fixture_when_no_other_model_is | 6.3 |
| tests/events/test_records.py::test_the_catalog_lists_the_registry_with_the_twelve_among_it | 5.2 |
| tests/posts/test_feed_pool.py::test_hashtextextended_is_the_pinned_function[1:1--3452849985614690916] | 5.1 |
| tests/events/test_records_value_kind.py::test_both_routes_return_each_records_value_kind | 4.8 |
| tests/predictions/test_models.py::test_server_defaults | 4.6 |
| tests/predictions/test_seed_dev_predictions.py::test_a_later_run_leaves_another_featured_model_alone | 4.0 |
| tests/test_export_openapi.py::test_export_writes_backend_openapi_json_identically_on_a_second_run | 3.4 |
| tests/predictions/test_measure_predictions_boards.py::test_prints_p50_and_p95_for_every_board | 3.3 |
| tests/posts/test_repost_routes.py::test_two_concurrent_reposts_by_the_same_user_create_one | 3.2 |
| tests/events/test_schedule_route.py::test_no_existing_route_changes_when_a_schedule_is_loaded | 3.2 |
| tests/predictions/test_seed_dev_predictions.py::test_after_unfeature_another_model_can_be_featured | 3.1 |
| tests/predictions/test_seed_dev_predictions.py::test_a_second_run_with_the_same_data_writes_nothing | 2.9 |
| tests/predictions/test_seed_dev_predictions.py::test_unfeature_retires_dev_fixture_and_writes_no_prediction | 2.7 |
| tests/predictions/test_measure_predictions_boards.py::test_a_second_run_adds_no_rows | 2.7 |
