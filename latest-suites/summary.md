# Where the test time goes

## backend: 5.8 min

5095 tests in 292 files.
1224 s of work in 348 s, so about 3.5 at a time.

| Phase | Seconds | Share |
| --- | ---: | ---: |
| call | 642.4 | 53% |
| setup | 442.7 | 36% |
| teardown | 138.6 | 11% |

| Slowest files | Tests | Seconds | Mostly |
| --- | ---: | ---: | --- |
| tests/predictions/test_seed_dev_predictions.py | 30 | 75.6 | call |
| tests/events/test_records_queries.py | 19 | 52.6 | call |
| tests/test_seed_perf_season.py | 25 | 42.5 | call |
| tests/test_seed_perf.py | 18 | 42.1 | call |
| tests/events/test_records_value_kind.py | 134 | 37.0 | setup |
| tests/events/test_records.py | 122 | 35.0 | setup |
| tests/feed/test_home_sequence.py | 59 | 31.7 | call |
| tests/posts/test_feed_pool.py | 60 | 22.0 | setup |
| tests/predictions/test_measure_predictions_boards.py | 14 | 21.4 | call |
| tests/ratings/test_scale.py | 1 | 21.4 | call |
| tests/events/test_refresh_handler.py | 68 | 18.4 | setup |
| tests/test_generate_scale_fixture.py | 17 | 17.5 | call |
| tests/events/test_nba_history.py | 58 | 16.5 | setup |
| tests/test_perf_tracing.py | 21 | 16.5 | setup |
| tests/events/test_load_handler.py | 40 | 13.7 | setup |
| tests/test_mint_perf_tokens.py | 13 | 13.1 | call |
| tests/test_migrations_drop_api_sports.py | 10 | 13.0 | setup |
| tests/events/test_schedule_route.py | 28 | 11.9 | call |
| tests/test_export_openapi.py | 5 | 11.6 | call |
| tests/test_cold_start.py | 18 | 10.9 | call |

| Slowest tests | Seconds |
| --- | ---: |
| tests/ratings/test_scale.py::test_sixty_thousand_games_replay_under_thirty_seconds | 21.4 |
| tests/feed/test_home_sequence.py::test_the_viewers_preferred_team_boosts_its_posts | 17.5 |
| tests/test_seed_perf_season.py::test_this_seed_runs_after_the_scale_fixture | 15.3 |
| tests/test_seed_perf.py::test_runs_in_development_too | 14.6 |
| tests/test_seed_perf.py::test_seed_finishes_in_bulk_time | 14.4 |
| tests/test_seed_perf_season.py::test_adds_60_finished_games_in_the_last_30_days | 14.1 |
| tests/predictions/test_seed_dev_predictions.py::test_a_later_run_refeatures_dev_fixture_when_no_other_model_is | 9.5 |
| tests/predictions/test_seed_dev_predictions.py::test_a_later_run_leaves_another_featured_model_alone | 7.7 |
| tests/events/test_records.py::test_the_catalog_lists_the_registry_with_the_twelve_among_it | 6.4 |
| tests/test_export_openapi.py::test_export_writes_backend_openapi_json_identically_on_a_second_run | 5.8 |
| tests/events/test_records_value_kind.py::test_both_routes_return_each_records_value_kind | 5.6 |
| tests/predictions/test_measure_predictions_boards.py::test_prints_p50_and_p95_for_every_board | 5.1 |
| tests/events/test_schedule_route.py::test_no_existing_route_changes_when_a_schedule_is_loaded | 5.1 |
| tests/posts/test_feed_pool.py::test_hashtextextended_is_the_pinned_function[1:1--3452849985614690916] | 5.1 |
| tests/predictions/test_models.py::test_server_defaults | 5.0 |
| tests/test_perf_tracing.py::test_a_trace_directory_outside_perf_stops_the_import[unset] | 4.8 |
| tests/predictions/test_seed_dev_predictions.py::test_unfeature_retires_dev_fixture_and_writes_no_prediction | 4.3 |
| tests/predictions/test_seed_dev_predictions.py::test_a_second_run_with_the_same_data_writes_nothing | 4.3 |
| tests/predictions/test_seed_dev_predictions.py::test_a_changed_team_or_tipoff_refreshes_the_open_row | 4.2 |
| tests/predictions/test_seed_dev_predictions.py::test_after_unfeature_another_model_can_be_featured | 4.2 |

## frontend: 4.0 min

5148 tests in 310 files.
667 s of work in 240 s, so about 2.8 at a time.

| Phase | Seconds | Share |
| --- | ---: | ---: |
| tests | 288.9 | 43% |
| environment | 232.5 | 35% |
| setup | 74.3 | 11% |
| import | 71.7 | 11% |

| Slowest files | Tests | Seconds | Mostly |
| --- | ---: | ---: | --- |
| src/features/stats/RecordsHome.test.tsx | 61 | 13.8 | tests |
| src/routes/AppLayout.test.tsx | 174 | 10.1 | tests |
| src/routes/sidebar-nav.test.tsx | 135 | 9.3 | tests |
| src/features/compose/AttachmentPicker.test.tsx | 31 | 8.8 | tests |
| src/features/schedule/schedule-picks.test.tsx | 64 | 8.8 | tests |
| src/routes/compose-modal.test.tsx | 44 | 7.3 | tests |
| src/features/compose/ComposePage.test.tsx | 25 | 6.8 | tests |
| src/features/stats/stats-requests.test.tsx | 8 | 6.1 | tests |
| src/features/stats/RecordsTab.test.tsx | 50 | 5.9 | tests |
| src/routes/modal-flow.test.tsx | 28 | 5.9 | tests |
| src/features/stats/records-requests.test.tsx | 6 | 5.5 | tests |
| src/routes/detail-flow.test.tsx | 24 | 5.4 | tests |
| src/features/stats/RecordLevel.test.tsx | 45 | 5.4 | tests |
| src/routes/home-rail.test.tsx | 46 | 5.4 | tests |
| src/features/compose/stats-picker-requests.test.tsx | 8 | 5.1 | tests |
| src/features/predictions/RankingsPage.test.tsx | 62 | 5.0 | tests |
| src/features/feed/post-menu.test.tsx | 32 | 5.0 | tests |
| src/auth/ForgotPasswordPage.test.tsx | 29 | 4.9 | tests |
| src/features/thread/ThreadModal.test.tsx | 28 | 4.8 | tests |
| src/routes/routes.test.tsx | 24 | 4.5 | tests |

| Slowest tests | Seconds |
| --- | ---: |
| src/features/stats/RecordsHome.test.tsx > Team and Player: the group's whole library, 24 at a time > asks once per page, with that page's ids sorted, and nothing for a page already read | 2.0 |
| src/features/stats/RecordsHome.test.tsx > the search: where it looks > filters in the browser: typing asks for the catalog never again, and makes at most one holders read | 1.3 |
| src/features/stats/RecordsHome.test.tsx > the count, announced > is debounced: a ten-character query changes what it says at most twice | 1.1 |
| src/features/compose/ComposePage.test.tsx > a refused data_link keeps the draft and says why (criterion 7) > gives each of the six codes a different message | 1.1 |
| src/features/stats/records-requests.test.tsx > requests per screen on Records (Baseline c; FRONTEND-030's counts) > switching to Team and to Player makes 1 each, its first page; back to either, or to Top records, makes 0 | 1.1 |
| src/features/compose/MediaWidget.test.tsx > only processed media is attached > polls GET /media/{id} until it is processed, then attaches it by itself | 1.0 |
| src/features/compose/stats-picker-requests.test.tsx > picker API request counts and private navigation > Back does not refetch search after its freshness window expires on a player | 1.0 |
| src/features/stats/RecordsHome.test.tsx > no match > shows an empty state naming the query, with a button that clears it, and asks for no holders | 1.0 |
| src/routes/deletion-finish.test.tsx > finishing an account deletion > ends at home, and the next page is shown, not the finishing line | 0.9 |
| src/features/stats/records-requests.test.tsx > requests per screen on Records (Baseline c; FRONTEND-030's counts) > opening a card makes exactly 1, its list at limit=100; Back makes 0; the same card again makes 0 | 0.9 |
| src/features/stats/detail-modal.test.tsx > a team level's game card > opens the game in the modal over the team level, its href (with ?season=) unchanged | 0.8 |
| src/features/stats/stats-requests.test.tsx > the same counts with predictions on (FRONTEND-080) > East, West and back to All make 0; opening a team makes 1 (its season); Back makes 0 | 0.8 |
| src/features/stats/stats-requests.test.tsx > requests per screen (Baseline c) > /stats/players makes 1, the ratings page, until a query is typed, and one debounced query makes 1 more | 0.8 |
| src/features/search/search-previews.test.tsx > a search result's data-link preview > shows the game and opens it in the modal over the search page | 0.8 |
| src/features/compose/stats-picker-requests.test.tsx > picker API request counts and private navigation > uses shared paging, debounce, minimum length and API order for player search | 0.8 |
| src/features/stats/team-chart-labels.test.tsx > the team chart's labels never scale (F5) > fixes the chart's height in rem and gives the axis labels a 4rem column | 0.8 |
| src/routes/detail-flow.test.tsx > thread, then game, then player: one flow in one modal > has exactly one dialog, the same element, at every step, with the feed underneath | 0.7 |
| src/routes/home-rail.test.tsx > recent games in the mounted home rail > makes no read below R and mounts the section when crossing R | 0.7 |
| src/features/schedule/schedule-picks.test.tsx > an open game's card, signed in > holds a radio group named Pick the winner, under the Our prediction line | 0.7 |
| src/features/predictions/picks-this-week.test.tsx > the card > is a section in the rail named by its h2 Your picks this week | 0.7 |
