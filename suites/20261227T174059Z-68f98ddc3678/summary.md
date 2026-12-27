# Where the test time goes

## backend: 6.0 min

5093 tests in 292 files.
1263 s of work in 360 s, so about 3.5 at a time.

| Phase | Seconds | Share |
| --- | ---: | ---: |
| call | 658.4 | 52% |
| setup | 463.7 | 37% |
| teardown | 140.8 | 11% |

| Slowest files | Tests | Seconds | Mostly |
| --- | ---: | ---: | --- |
| tests/predictions/test_seed_dev_predictions.py | 30 | 80.3 | call |
| tests/events/test_records_queries.py | 19 | 55.0 | call |
| tests/test_seed_perf.py | 18 | 42.5 | call |
| tests/test_seed_perf_season.py | 25 | 42.0 | call |
| tests/feed/test_home_sequence.py | 59 | 37.8 | call |
| tests/events/test_records_value_kind.py | 134 | 37.6 | setup |
| tests/events/test_records.py | 122 | 35.5 | setup |
| tests/ratings/test_scale.py | 1 | 22.7 | call |
| tests/predictions/test_measure_predictions_boards.py | 14 | 22.1 | call |
| tests/events/test_refresh_handler.py | 68 | 20.0 | setup |
| tests/test_generate_scale_fixture.py | 17 | 17.8 | call |
| tests/posts/test_feed_pool.py | 58 | 17.6 | call |
| tests/test_perf_tracing.py | 21 | 17.2 | setup |
| tests/events/test_nba_history.py | 58 | 16.4 | setup |
| tests/events/test_load_handler.py | 40 | 15.0 | setup |
| tests/test_mint_perf_tokens.py | 13 | 14.4 | call |
| tests/test_migrations_drop_api_sports.py | 10 | 13.9 | setup |
| tests/test_export_openapi.py | 5 | 12.1 | call |
| tests/events/test_schedule_route.py | 28 | 12.0 | call |
| tests/test_cold_start.py | 18 | 11.8 | call |

| Slowest tests | Seconds |
| --- | ---: |
| tests/ratings/test_scale.py::test_sixty_thousand_games_replay_under_thirty_seconds | 22.7 |
| tests/feed/test_home_sequence.py::test_the_viewers_preferred_team_boosts_its_posts | 19.2 |
| tests/test_seed_perf_season.py::test_this_seed_runs_after_the_scale_fixture | 14.7 |
| tests/test_seed_perf.py::test_runs_in_development_too | 14.3 |
| tests/test_seed_perf_season.py::test_adds_60_finished_games_in_the_last_30_days | 14.3 |
| tests/test_seed_perf.py::test_seed_finishes_in_bulk_time | 13.6 |
| tests/predictions/test_seed_dev_predictions.py::test_a_later_run_refeatures_dev_fixture_when_no_other_model_is | 10.5 |
| tests/predictions/test_seed_dev_predictions.py::test_a_later_run_leaves_another_featured_model_alone | 6.8 |
| tests/test_export_openapi.py::test_export_writes_backend_openapi_json_identically_on_a_second_run | 6.1 |
| tests/events/test_records.py::test_the_catalog_lists_the_registry_with_the_twelve_among_it | 6.0 |
| tests/events/test_records_value_kind.py::test_both_routes_return_each_records_value_kind | 5.5 |
| tests/predictions/test_measure_predictions_boards.py::test_prints_p50_and_p95_for_every_board | 5.2 |
| tests/predictions/test_models.py::test_server_defaults | 5.2 |
| tests/feed/test_home_sequence.py::test_a_guest_gets_a_home_feed_page | 5.2 |
| tests/test_perf_tracing.py::test_a_trace_directory_outside_perf_stops_the_import[unset] | 5.1 |
| tests/events/test_schedule_route.py::test_no_existing_route_changes_when_a_schedule_is_loaded | 4.9 |
| tests/predictions/test_seed_dev_predictions.py::test_a_rerun_keeps_one_dev_fixture_row | 4.7 |
| tests/predictions/test_seed_dev_predictions.py::test_after_unfeature_another_model_can_be_featured | 4.7 |
| tests/predictions/test_seed_dev_predictions.py::test_unfeature_retires_dev_fixture_and_writes_no_prediction | 4.6 |
| tests/events/test_records_queries.py::test_each_holders_query_fetches_at_most_three_rows | 4.6 |

## frontend: 5.5 min

5148 tests in 310 files.
920 s of work in 330 s, so about 2.8 at a time.

| Phase | Seconds | Share |
| --- | ---: | ---: |
| tests | 395.0 | 43% |
| environment | 321.3 | 35% |
| setup | 106.2 | 12% |
| import | 97.5 | 11% |

| Slowest files | Tests | Seconds | Mostly |
| --- | ---: | ---: | --- |
| src/features/stats/RecordsHome.test.tsx | 61 | 18.3 | tests |
| src/routes/AppLayout.test.tsx | 174 | 14.3 | tests |
| src/routes/sidebar-nav.test.tsx | 135 | 13.0 | tests |
| src/features/compose/AttachmentPicker.test.tsx | 31 | 11.0 | tests |
| src/features/schedule/schedule-picks.test.tsx | 64 | 10.7 | tests |
| src/routes/compose-modal.test.tsx | 44 | 9.6 | tests |
| src/features/compose/ComposePage.test.tsx | 25 | 9.0 | tests |
| src/features/stats/RecordsTab.test.tsx | 50 | 8.4 | tests |
| src/routes/modal-flow.test.tsx | 28 | 8.1 | tests |
| src/features/stats/RecordLevel.test.tsx | 45 | 8.1 | tests |
| src/routes/home-rail.test.tsx | 46 | 8.1 | tests |
| src/routes/detail-flow.test.tsx | 24 | 7.9 | tests |
| src/features/predictions/RankingsPage.test.tsx | 62 | 7.4 | tests |
| src/features/stats/stats-requests.test.tsx | 8 | 7.2 | tests |
| src/features/feed/post-menu.test.tsx | 32 | 7.0 | tests |
| src/features/stats/records-requests.test.tsx | 6 | 6.8 | tests |
| src/features/compose/stats-picker-requests.test.tsx | 8 | 6.5 | tests |
| src/features/schedule/SchedulePage.test.tsx | 54 | 6.2 | tests |
| src/features/stats/SeasonalCards.test.tsx | 20 | 6.2 | tests |
| src/auth/ForgotPasswordPage.test.tsx | 29 | 6.2 | tests |

| Slowest tests | Seconds |
| --- | ---: |
| src/features/stats/RecordsHome.test.tsx > Team and Player: the group's whole library, 24 at a time > asks once per page, with that page's ids sorted, and nothing for a page already read | 2.2 |
| src/features/compose/ComposePage.test.tsx > a refused data_link keeps the draft and says why (criterion 7) > gives each of the six codes a different message | 1.5 |
| src/features/stats/RecordsHome.test.tsx > the search: where it looks > filters in the browser: typing asks for the catalog never again, and makes at most one holders read | 1.4 |
| src/features/stats/records-requests.test.tsx > requests per screen on Records (Baseline c; FRONTEND-030's counts) > switching to Team and to Player makes 1 each, its first page; back to either, or to Top records, makes 0 | 1.3 |
| src/features/compose/stats-picker-requests.test.tsx > picker API request counts and private navigation > Back does not refetch search after its freshness window expires on a player | 1.3 |
| src/features/stats/RecordsHome.test.tsx > the count, announced > is debounced: a ten-character query changes what it says at most twice | 1.2 |
| src/features/stats/team-chart-labels.test.tsx > the team chart's labels never scale (F5) > fixes the chart's height in rem and gives the axis labels a 4rem column | 1.2 |
| src/routes/detail-flow.test.tsx > thread, then game, then player: one flow in one modal > has exactly one dialog, the same element, at every step, with the feed underneath | 1.2 |
| src/routes/deletion-finish.test.tsx > finishing an account deletion > ends at home, and the next page is shown, not the finishing line | 1.1 |
| src/features/search/search-previews.test.tsx > a search result's data-link preview > shows the game and opens it in the modal over the search page | 1.1 |
| src/features/stats/detail-modal.test.tsx > a team level's game card > opens the game in the modal over the team level, its href (with ?season=) unchanged | 1.1 |
| src/features/compose/MediaWidget.test.tsx > only processed media is attached > polls GET /media/{id} until it is processed, then attaches it by itself | 1.0 |
| src/features/thread/delete-focus.test.tsx > after deleting inside the thread modal, focus stays in it > a reply: the next reply's More options | 1.0 |
| src/features/stats/records-requests.test.tsx > requests per screen on Records (Baseline c; FRONTEND-030's counts) > opening a card makes exactly 1, its list at limit=100; Back makes 0; the same card again makes 0 | 1.0 |
| src/features/stats/RecordsHome.test.tsx > no match > shows an empty state naming the query, with a button that clears it, and asks for no holders | 1.0 |
| src/routes/home-rail-picks.test.tsx > the rail with the card, from 76.0625em > holds the search box, then the card, then Recent games, in the DOM | 1.0 |
| src/features/games/post-about-overlay.test.tsx > the game result opens compose over the game page > as a dialog titled Compose, the page underneath unchanged, reading only the summary | 1.0 |
| src/auth/predictions-cache.test.tsx > prediction viewer data across account changes > forgets A's game, boards and own picks before the same cache serves guests and B | 0.9 |
| src/routes/home-rail.test.tsx > recent games in the mounted home rail > makes no read below R and mounts the section when crossing R | 0.9 |
| src/routes/auth-flow.test.tsx > an anonymous visitor asking for a protected route > is sent to sign-in and then on to the route they asked for | 0.9 |
