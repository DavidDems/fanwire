# Where the test time goes

## backend: 6.0 min

5112 tests in 295 files.
1254 s of work in 357 s, so about 3.5 at a time.

| Phase | Seconds | Share |
| --- | ---: | ---: |
| call | 664.7 | 53% |
| setup | 451.4 | 36% |
| teardown | 138.2 | 11% |

| Slowest files | Tests | Seconds | Mostly |
| --- | ---: | ---: | --- |
| tests/predictions/test_seed_dev_predictions.py | 30 | 79.3 | call |
| tests/events/test_records_queries.py | 19 | 55.2 | call |
| tests/test_seed_perf_season.py | 25 | 43.5 | call |
| tests/test_seed_perf.py | 18 | 42.4 | call |
| tests/events/test_records_value_kind.py | 134 | 37.9 | setup |
| tests/events/test_records.py | 122 | 35.8 | setup |
| tests/feed/test_home_sequence.py | 59 | 32.7 | call |
| tests/posts/test_feed_pool.py | 60 | 21.6 | setup |
| tests/predictions/test_measure_predictions_boards.py | 14 | 21.4 | call |
| tests/ratings/test_scale.py | 1 | 21.2 | call |
| tests/events/test_refresh_handler.py | 68 | 19.4 | setup |
| tests/test_generate_scale_fixture.py | 17 | 17.7 | call |
| tests/test_perf_tracing.py | 21 | 16.8 | setup |
| tests/events/test_nba_history.py | 58 | 16.8 | setup |
| tests/events/test_load_handler.py | 40 | 14.5 | setup |
| tests/test_migrations_drop_api_sports.py | 10 | 13.7 | setup |
| tests/test_mint_perf_tokens.py | 13 | 13.2 | call |
| tests/events/test_schedule_route.py | 28 | 12.3 | call |
| tests/test_export_openapi.py | 5 | 11.7 | call |
| tests/posts/test_repost_routes.py | 21 | 11.5 | call |

| Slowest tests | Seconds |
| --- | ---: |
| tests/ratings/test_scale.py::test_sixty_thousand_games_replay_under_thirty_seconds | 21.2 |
| tests/feed/test_home_sequence.py::test_the_viewers_preferred_team_boosts_its_posts | 18.0 |
| tests/test_seed_perf_season.py::test_this_seed_runs_after_the_scale_fixture | 15.1 |
| tests/test_seed_perf.py::test_runs_in_development_too | 14.7 |
| tests/test_seed_perf.py::test_seed_finishes_in_bulk_time | 14.3 |
| tests/test_seed_perf_season.py::test_adds_60_finished_games_in_the_last_30_days | 13.9 |
| tests/predictions/test_seed_dev_predictions.py::test_a_later_run_refeatures_dev_fixture_when_no_other_model_is | 11.1 |
| tests/events/test_records_value_kind.py::test_both_routes_return_each_records_value_kind | 7.2 |
| tests/events/test_records.py::test_the_catalog_lists_the_registry_with_the_twelve_among_it | 6.7 |
| tests/predictions/test_seed_dev_predictions.py::test_a_later_run_leaves_another_featured_model_alone | 6.5 |
| tests/test_export_openapi.py::test_export_writes_backend_openapi_json_identically_on_a_second_run | 5.7 |
| tests/events/test_schedule_route.py::test_no_existing_route_changes_when_a_schedule_is_loaded | 5.2 |
| tests/predictions/test_measure_predictions_boards.py::test_prints_p50_and_p95_for_every_board | 5.1 |
| tests/posts/test_feed_pool.py::test_hashtextextended_is_the_pinned_function[1:1--3452849985614690916] | 5.0 |
| tests/predictions/test_models.py::test_server_defaults | 5.0 |
| tests/predictions/test_seed_dev_predictions.py::test_after_unfeature_another_model_can_be_featured | 4.7 |
| tests/predictions/test_seed_dev_predictions.py::test_a_changed_team_or_tipoff_refreshes_the_open_row | 4.6 |
| tests/test_perf_tracing.py::test_a_trace_directory_outside_perf_stops_the_import[unset] | 4.4 |
| tests/events/test_records_queries.py::test_each_holders_query_fetches_at_most_three_rows | 4.4 |
| tests/predictions/test_seed_dev_predictions.py::test_a_rerun_keeps_one_dev_fixture_row | 4.3 |

## frontend: 5.4 min

5173 tests in 311 files.
895 s of work in 322 s, so about 2.8 at a time.

| Phase | Seconds | Share |
| --- | ---: | ---: |
| tests | 383.5 | 43% |
| environment | 312.7 | 35% |
| setup | 102.8 | 11% |
| import | 96.4 | 11% |

| Slowest files | Tests | Seconds | Mostly |
| --- | ---: | ---: | --- |
| src/features/stats/RecordsHome.test.tsx | 61 | 17.8 | tests |
| src/routes/AppLayout.test.tsx | 174 | 14.0 | tests |
| src/routes/sidebar-nav.test.tsx | 135 | 12.9 | tests |
| src/features/schedule/schedule-picks.test.tsx | 64 | 11.3 | tests |
| src/features/compose/AttachmentPicker.test.tsx | 31 | 11.0 | tests |
| src/routes/compose-modal.test.tsx | 44 | 9.3 | tests |
| src/features/compose/ComposePage.test.tsx | 25 | 8.8 | tests |
| src/features/stats/RecordsTab.test.tsx | 50 | 8.0 | tests |
| src/routes/modal-flow.test.tsx | 28 | 7.9 | tests |
| src/routes/detail-flow.test.tsx | 24 | 7.6 | tests |
| src/features/stats/RecordLevel.test.tsx | 45 | 7.4 | tests |
| src/features/stats/stats-requests.test.tsx | 8 | 7.3 | tests |
| src/routes/home-rail.test.tsx | 46 | 7.2 | tests |
| src/features/stats/records-requests.test.tsx | 6 | 6.9 | tests |
| src/features/predictions/RankingsPage.test.tsx | 62 | 6.7 | tests |
| src/features/feed/post-menu.test.tsx | 32 | 6.7 | tests |
| src/features/compose/stats-picker-requests.test.tsx | 8 | 6.3 | tests |
| src/features/thread/ThreadModal.test.tsx | 28 | 6.1 | tests |
| src/auth/ForgotPasswordPage.test.tsx | 29 | 6.0 | tests |
| src/features/notifications/notifications-dropdown.test.tsx | 26 | 5.9 | tests |

| Slowest tests | Seconds |
| --- | ---: |
| src/features/stats/RecordsHome.test.tsx > Team and Player: the group's whole library, 24 at a time > asks once per page, with that page's ids sorted, and nothing for a page already read | 2.2 |
| src/features/stats/records-requests.test.tsx > requests per screen on Records (Baseline c; FRONTEND-030's counts) > switching to Team and to Player makes 1 each, its first page; back to either, or to Top records, makes 0 | 1.5 |
| src/features/stats/RecordsHome.test.tsx > the search: where it looks > filters in the browser: typing asks for the catalog never again, and makes at most one holders read | 1.4 |
| src/features/compose/ComposePage.test.tsx > a refused data_link keeps the draft and says why (criterion 7) > gives each of the six codes a different message | 1.4 |
| src/features/stats/detail-modal.test.tsx > a team level's game card > opens the game in the modal over the team level, its href (with ?season=) unchanged | 1.2 |
| src/features/stats/RecordsHome.test.tsx > the count, announced > is debounced: a ten-character query changes what it says at most twice | 1.2 |
| src/features/compose/stats-picker-requests.test.tsx > picker API request counts and private navigation > Back does not refetch search after its freshness window expires on a player | 1.1 |
| src/routes/detail-flow.test.tsx > thread, then game, then player: one flow in one modal > has exactly one dialog, the same element, at every step, with the feed underneath | 1.1 |
| src/features/search/search-previews.test.tsx > a search result's data-link preview > shows the game and opens it in the modal over the search page | 1.1 |
| src/features/compose/MediaWidget.test.tsx > only processed media is attached > polls GET /media/{id} until it is processed, then attaches it by itself | 1.0 |
| src/routes/deletion-finish.test.tsx > finishing an account deletion > ends at home, and the next page is shown, not the finishing line | 1.0 |
| src/features/stats/RecordsHome.test.tsx > no match > shows an empty state naming the query, with a button that clears it, and asks for no holders | 1.0 |
| src/features/stats/team-chart-labels.test.tsx > the team chart's labels never scale (F5) > fixes the chart's height in rem and gives the axis labels a 4rem column | 1.0 |
| src/features/thread/delete-focus.test.tsx > after deleting inside the thread modal, focus stays in it > a reply: the next reply's More options | 0.9 |
| src/features/stats/records-requests.test.tsx > requests per screen on Records (Baseline c; FRONTEND-030's counts) > opening a card makes exactly 1, its list at limit=100; Back makes 0; the same card again makes 0 | 0.9 |
| src/features/games/post-about-overlay.test.tsx > the game result opens compose over the game page > as a dialog titled Compose, the page underneath unchanged, reading only the summary | 0.9 |
| src/features/feed/no-reshuffle.test.tsx > an action on a card does not reshuffle the home feed > a like | 0.9 |
| src/features/notifications/notifications-dropdown.test.tsx > opening and closing > is closed until the bell is pressed, and the bell says so | 0.9 |
| src/features/stats/stats-requests.test.tsx > the same counts with predictions on (FRONTEND-080) > East, West and back to All make 0; opening a team makes 1 (its season); Back makes 0 | 0.9 |
| src/features/stats/stats-requests.test.tsx > requests per screen (Baseline c) > a cold /stats/seasons as a guest makes 5 (before: 4, without the ratings read) | 0.9 |
