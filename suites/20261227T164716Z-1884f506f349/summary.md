# Where the test time goes

## backend: 8.3 min

5082 tests in 289 files.
1832 s of work in 499 s, so about 3.7 at a time.

| Phase | Seconds | Share |
| --- | ---: | ---: |
| setup | 705.8 | 39% |
| call | 639.7 | 35% |
| teardown | 486.4 | 27% |

| Slowest files | Tests | Seconds | Mostly |
| --- | ---: | ---: | --- |
| tests/events/test_records_value_kind.py | 134 | 114.4 | setup |
| tests/events/test_records.py | 122 | 95.9 | setup |
| tests/predictions/test_seed_dev_predictions.py | 30 | 73.9 | call |
| tests/events/test_nba_history.py | 58 | 59.8 | setup |
| tests/events/test_records_queries.py | 19 | 54.7 | call |
| tests/events/test_schedule_load.py | 47 | 44.4 | setup |
| tests/test_seed_perf.py | 18 | 43.0 | call |
| tests/test_seed_perf_season.py | 25 | 42.0 | call |
| tests/feed/test_home_sequence.py | 59 | 40.0 | call |
| tests/predictions/test_models.py | 66 | 32.2 | setup |
| tests/posts/test_feed_pool.py | 58 | 23.7 | teardown |
| tests/search/test_routes.py | 28 | 23.4 | setup |
| tests/predictions/test_measure_predictions_boards.py | 14 | 23.2 | call |
| tests/posts/test_data_link.py | 65 | 22.7 | setup |
| tests/events/test_load_handler_event.py | 17 | 21.4 | setup |
| tests/ratings/test_scale.py | 1 | 20.4 | call |
| tests/events/test_eras_statements.py | 17 | 19.5 | setup |
| tests/events/test_load_handler.py | 40 | 18.2 | setup |
| tests/events/test_refresh_handler.py | 68 | 17.7 | setup |
| tests/test_generate_scale_fixture.py | 17 | 17.5 | call |

| Slowest tests | Seconds |
| --- | ---: |
| tests/ratings/test_scale.py::test_sixty_thousand_games_replay_under_thirty_seconds | 20.4 |
| tests/feed/test_home_sequence.py::test_the_viewers_preferred_team_boosts_its_posts | 17.6 |
| tests/test_seed_perf.py::test_seed_finishes_in_bulk_time | 15.4 |
| tests/test_seed_perf_season.py::test_this_seed_runs_after_the_scale_fixture | 14.9 |
| tests/test_seed_perf.py::test_runs_in_development_too | 14.3 |
| tests/test_seed_perf_season.py::test_adds_60_finished_games_in_the_last_30_days | 14.1 |
| tests/predictions/test_seed_dev_predictions.py::test_a_later_run_refeatures_dev_fixture_when_no_other_model_is | 6.6 |
| tests/events/test_records.py::test_the_catalog_lists_the_registry_with_the_twelve_among_it | 6.5 |
| tests/predictions/test_seed_dev_predictions.py::test_a_later_run_leaves_another_featured_model_alone | 6.3 |
| tests/test_export_openapi.py::test_export_writes_backend_openapi_json_identically_on_a_second_run | 5.8 |
| tests/predictions/test_measure_predictions_boards.py::test_prints_p50_and_p95_for_every_board | 5.5 |
| tests/events/test_records_value_kind.py::test_both_routes_return_each_records_value_kind | 5.4 |
| tests/test_perf_tracing.py::test_a_trace_directory_outside_perf_stops_the_import[unset] | 5.3 |
| tests/posts/test_data_link.py::test_a_post_stores_each_kind_of_link_directly | 5.3 |
| tests/predictions/test_models.py::test_server_defaults | 5.2 |
| tests/predictions/test_measure_predictions_boards.py::test_a_second_run_adds_no_rows | 4.8 |
| tests/events/test_schedule_route.py::test_no_existing_route_changes_when_a_schedule_is_loaded | 4.7 |
| tests/predictions/test_seed_dev_predictions.py::test_a_row_past_its_stored_tipoff_is_never_written | 4.7 |
| tests/predictions/test_seed_dev_predictions.py::test_a_second_run_with_the_same_data_writes_nothing | 4.6 |
| tests/predictions/test_seed_dev_predictions.py::test_unfeature_retires_dev_fixture_and_writes_no_prediction | 4.4 |

## frontend: 4.1 min

5134 tests in 309 files.
685 s of work in 246 s, so about 2.8 at a time.

| Phase | Seconds | Share |
| --- | ---: | ---: |
| tests | 306.5 | 45% |
| environment | 231.7 | 34% |
| setup | 75.5 | 11% |
| import | 70.9 | 10% |

| Slowest files | Tests | Seconds | Mostly |
| --- | ---: | ---: | --- |
| src/features/stats/RecordsHome.test.tsx | 61 | 13.3 | tests |
| src/routes/AppLayout.test.tsx | 174 | 13.0 | tests |
| src/routes/sidebar-nav.test.tsx | 135 | 10.5 | tests |
| src/features/compose/AttachmentPicker.test.tsx | 31 | 9.2 | tests |
| src/routes/compose-modal.test.tsx | 44 | 8.3 | tests |
| src/features/schedule/schedule-picks.test.tsx | 63 | 7.9 | tests |
| src/features/compose/ComposePage.test.tsx | 25 | 7.0 | tests |
| src/features/stats/stats-requests.test.tsx | 8 | 6.6 | tests |
| src/routes/home-rail.test.tsx | 46 | 6.1 | tests |
| src/routes/routes.test.tsx | 24 | 6.1 | tests |
| src/features/stats/RecordsTab.test.tsx | 50 | 5.9 | tests |
| src/routes/modal-flow.test.tsx | 28 | 5.8 | tests |
| src/features/stats/records-requests.test.tsx | 6 | 5.6 | tests |
| src/features/stats/RecordLevel.test.tsx | 45 | 5.5 | tests |
| src/routes/detail-flow.test.tsx | 24 | 5.3 | tests |
| src/features/compose/stats-picker-requests.test.tsx | 8 | 5.3 | tests |
| src/features/feed/post-menu.test.tsx | 32 | 5.2 | tests |
| src/auth/ForgotPasswordPage.test.tsx | 29 | 4.9 | tests |
| src/features/predictions/RankingsPage.test.tsx | 62 | 4.8 | tests |
| src/features/thread/ThreadModal.test.tsx | 28 | 4.6 | tests |

| Slowest tests | Seconds |
| --- | ---: |
| src/features/stats/RecordsHome.test.tsx > Team and Player: the group's whole library, 24 at a time > asks once per page, with that page's ids sorted, and nothing for a page already read | 2.0 |
| src/features/stats/RecordsHome.test.tsx > the search: where it looks > filters in the browser: typing asks for the catalog never again, and makes at most one holders read | 1.4 |
| src/features/compose/ComposePage.test.tsx > a refused data_link keeps the draft and says why (criterion 7) > gives each of the six codes a different message | 1.2 |
| src/features/stats/records-requests.test.tsx > requests per screen on Records (Baseline c; FRONTEND-030's counts) > switching to Team and to Player makes 1 each, its first page; back to either, or to Top records, makes 0 | 1.1 |
| src/features/stats/RecordsHome.test.tsx > the count, announced > is debounced: a ten-character query changes what it says at most twice | 1.1 |
| src/features/stats/stats-requests.test.tsx > requests per screen (Baseline c) > /stats/players makes 1, the ratings page, until a query is typed, and one debounced query makes 1 more | 1.1 |
| src/features/compose/MediaWidget.test.tsx > only processed media is attached > polls GET /media/{id} until it is processed, then attaches it by itself | 1.0 |
| src/features/stats/detail-modal.test.tsx > a team level's game card > opens the game in the modal over the team level, its href (with ?season=) unchanged | 1.0 |
| src/features/compose/stats-picker-requests.test.tsx > picker API request counts and private navigation > Back does not refetch search after its freshness window expires on a player | 1.0 |
| src/features/stats/team-chart-labels.test.tsx > the team chart's labels never scale (F5) > fixes the chart's height in rem and gives the axis labels a 4rem column | 1.0 |
| src/features/stats/RecordsHome.test.tsx > no match > shows an empty state naming the query, with a button that clears it, and asks for no holders | 1.0 |
| src/features/stats/records-requests.test.tsx > requests per screen on Records (Baseline c; FRONTEND-030's counts) > opening a card makes exactly 1, its list at limit=100; Back makes 0; the same card again makes 0 | 0.9 |
| src/features/search/search-previews.test.tsx > a search result's data-link preview > shows the game and opens it in the modal over the search page | 0.8 |
| src/routes/deletion-finish.test.tsx > finishing an account deletion > ends at home, and the next page is shown, not the finishing line | 0.8 |
| src/features/games/post-about-overlay.test.tsx > the game result opens compose over the game page > as a dialog titled Compose, the page underneath unchanged, reading only the summary | 0.8 |
| src/features/stats/stats-requests.test.tsx > the same counts with predictions on (FRONTEND-080) > East, West and back to All make 0; opening a team makes 1 (its season); Back makes 0 | 0.8 |
| src/features/notifications/notifications-dropdown.test.tsx > opening and closing > is closed until the bell is pressed, and the bell says so | 0.8 |
| src/features/players/post-about-overlay.test.tsx > the Career row's link opens compose over the player page > as a dialog titled Compose, the page underneath unchanged | 0.8 |
| src/auth/predictions-cache.test.tsx > prediction viewer data across account changes > forgets A's game, boards and own picks before the same cache serves guests and B | 0.7 |
| src/features/compose/stats-picker-requests.test.tsx > picker API request counts and private navigation > uses shared paging, debounce, minimum length and API order for player search | 0.7 |
