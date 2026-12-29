# Where the test time goes

## backend: 5.8 min

5101 tests in 293 files.
1216 s of work in 347 s, so about 3.5 at a time.

| Phase | Seconds | Share |
| --- | ---: | ---: |
| call | 636.6 | 52% |
| setup | 440.4 | 36% |
| teardown | 138.9 | 11% |

| Slowest files | Tests | Seconds | Mostly |
| --- | ---: | ---: | --- |
| tests/predictions/test_seed_dev_predictions.py | 30 | 75.4 | call |
| tests/events/test_records_queries.py | 19 | 51.4 | call |
| tests/test_seed_perf.py | 18 | 42.6 | call |
| tests/test_seed_perf_season.py | 25 | 42.2 | call |
| tests/events/test_records_value_kind.py | 134 | 36.6 | setup |
| tests/events/test_records.py | 122 | 35.2 | setup |
| tests/feed/test_home_sequence.py | 59 | 31.1 | call |
| tests/ratings/test_scale.py | 1 | 22.6 | call |
| tests/posts/test_feed_pool.py | 60 | 22.1 | setup |
| tests/predictions/test_measure_predictions_boards.py | 14 | 20.7 | call |
| tests/events/test_refresh_handler.py | 68 | 18.3 | setup |
| tests/test_generate_scale_fixture.py | 17 | 17.5 | call |
| tests/events/test_nba_history.py | 58 | 17.2 | setup |
| tests/test_perf_tracing.py | 21 | 16.6 | setup |
| tests/events/test_load_handler.py | 40 | 13.6 | setup |
| tests/test_mint_perf_tokens.py | 13 | 13.1 | call |
| tests/test_migrations_drop_api_sports.py | 10 | 12.5 | setup |
| tests/events/test_schedule_route.py | 28 | 12.2 | call |
| tests/test_export_openapi.py | 5 | 11.3 | call |
| tests/test_cold_start.py | 18 | 10.6 | call |

| Slowest tests | Seconds |
| --- | ---: |
| tests/ratings/test_scale.py::test_sixty_thousand_games_replay_under_thirty_seconds | 22.6 |
| tests/feed/test_home_sequence.py::test_the_viewers_preferred_team_boosts_its_posts | 17.7 |
| tests/test_seed_perf_season.py::test_this_seed_runs_after_the_scale_fixture | 15.4 |
| tests/test_seed_perf.py::test_runs_in_development_too | 15.2 |
| tests/test_seed_perf.py::test_seed_finishes_in_bulk_time | 14.3 |
| tests/test_seed_perf_season.py::test_adds_60_finished_games_in_the_last_30_days | 13.7 |
| tests/predictions/test_seed_dev_predictions.py::test_a_later_run_refeatures_dev_fixture_when_no_other_model_is | 9.3 |
| tests/predictions/test_seed_dev_predictions.py::test_a_later_run_leaves_another_featured_model_alone | 7.5 |
| tests/events/test_records.py::test_the_catalog_lists_the_registry_with_the_twelve_among_it | 6.5 |
| tests/events/test_records_value_kind.py::test_both_routes_return_each_records_value_kind | 5.7 |
| tests/test_export_openapi.py::test_export_writes_backend_openapi_json_identically_on_a_second_run | 5.6 |
| tests/events/test_schedule_route.py::test_no_existing_route_changes_when_a_schedule_is_loaded | 5.4 |
| tests/posts/test_feed_pool.py::test_hashtextextended_is_the_pinned_function[1:1--3452849985614690916] | 5.0 |
| tests/predictions/test_models.py::test_server_defaults | 5.0 |
| tests/predictions/test_measure_predictions_boards.py::test_prints_p50_and_p95_for_every_board | 4.8 |
| tests/test_perf_tracing.py::test_a_trace_directory_outside_perf_stops_the_import[unset] | 4.7 |
| tests/predictions/test_transactional_pick_limit.py::test_twenty_same_user_requests_cannot_exceed_five_recent_rows[empty-window] | 4.7 |
| tests/predictions/test_seed_dev_predictions.py::test_after_unfeature_another_model_can_be_featured | 4.5 |
| tests/predictions/test_seed_dev_predictions.py::test_a_second_run_with_the_same_data_writes_nothing | 4.5 |
| tests/predictions/test_seed_dev_predictions.py::test_a_changed_team_or_tipoff_refreshes_the_open_row | 4.3 |

## frontend: 4.6 min

5148 tests in 310 files.
769 s of work in 276 s, so about 2.8 at a time.

| Phase | Seconds | Share |
| --- | ---: | ---: |
| tests | 333.4 | 43% |
| environment | 264.2 | 34% |
| setup | 85.7 | 11% |
| import | 85.2 | 11% |

| Slowest files | Tests | Seconds | Mostly |
| --- | ---: | ---: | --- |
| src/features/stats/RecordsHome.test.tsx | 61 | 15.5 | tests |
| src/routes/AppLayout.test.tsx | 174 | 12.2 | tests |
| src/routes/sidebar-nav.test.tsx | 135 | 11.1 | tests |
| src/features/schedule/schedule-picks.test.tsx | 64 | 10.3 | tests |
| src/features/compose/AttachmentPicker.test.tsx | 31 | 10.1 | tests |
| src/routes/compose-modal.test.tsx | 44 | 8.3 | tests |
| src/features/compose/ComposePage.test.tsx | 25 | 8.0 | tests |
| src/features/stats/RecordsTab.test.tsx | 50 | 6.6 | tests |
| src/routes/modal-flow.test.tsx | 28 | 6.6 | tests |
| src/features/stats/stats-requests.test.tsx | 8 | 6.6 | tests |
| src/routes/detail-flow.test.tsx | 24 | 6.3 | tests |
| src/features/stats/RecordLevel.test.tsx | 45 | 6.2 | tests |
| src/routes/home-rail.test.tsx | 46 | 6.2 | tests |
| src/features/stats/records-requests.test.tsx | 6 | 6.1 | tests |
| src/features/feed/post-menu.test.tsx | 32 | 6.0 | tests |
| src/features/predictions/RankingsPage.test.tsx | 62 | 5.9 | tests |
| src/auth/ForgotPasswordPage.test.tsx | 29 | 5.7 | tests |
| src/features/compose/stats-picker-requests.test.tsx | 8 | 5.6 | tests |
| src/routes/routes.test.tsx | 24 | 5.2 | tests |
| src/features/thread/ThreadModal.test.tsx | 28 | 5.2 | tests |

| Slowest tests | Seconds |
| --- | ---: |
| src/features/stats/RecordsHome.test.tsx > Team and Player: the group's whole library, 24 at a time > asks once per page, with that page's ids sorted, and nothing for a page already read | 2.1 |
| src/features/stats/RecordsHome.test.tsx > the search: where it looks > filters in the browser: typing asks for the catalog never again, and makes at most one holders read | 1.4 |
| src/features/compose/ComposePage.test.tsx > a refused data_link keeps the draft and says why (criterion 7) > gives each of the six codes a different message | 1.3 |
| src/features/stats/records-requests.test.tsx > requests per screen on Records (Baseline c; FRONTEND-030's counts) > switching to Team and to Player makes 1 each, its first page; back to either, or to Top records, makes 0 | 1.2 |
| src/features/stats/RecordsHome.test.tsx > the count, announced > is debounced: a ten-character query changes what it says at most twice | 1.2 |
| src/features/compose/stats-picker-requests.test.tsx > picker API request counts and private navigation > Back does not refetch search after its freshness window expires on a player | 1.1 |
| src/features/stats/team-chart-labels.test.tsx > the team chart's labels never scale (F5) > fixes the chart's height in rem and gives the axis labels a 4rem column | 1.1 |
| src/features/stats/detail-modal.test.tsx > a team level's game card > opens the game in the modal over the team level, its href (with ?season=) unchanged | 1.0 |
| src/features/compose/MediaWidget.test.tsx > only processed media is attached > polls GET /media/{id} until it is processed, then attaches it by itself | 1.0 |
| src/features/stats/RecordsHome.test.tsx > no match > shows an empty state naming the query, with a button that clears it, and asks for no holders | 1.0 |
| src/routes/deletion-finish.test.tsx > finishing an account deletion > ends at home, and the next page is shown, not the finishing line | 1.0 |
| src/features/stats/records-requests.test.tsx > requests per screen on Records (Baseline c; FRONTEND-030's counts) > opening a card makes exactly 1, its list at limit=100; Back makes 0; the same card again makes 0 | 1.0 |
| src/features/search/search-previews.test.tsx > a search result's data-link preview > shows the game and opens it in the modal over the search page | 0.9 |
| src/features/stats/stats-requests.test.tsx > the same counts with predictions on (FRONTEND-080) > East, West and back to All make 0; opening a team makes 1 (its season); Back makes 0 | 0.9 |
| src/features/stats/stats-requests.test.tsx > requests per screen (Baseline c) > /stats/players makes 1, the ratings page, until a query is typed, and one debounced query makes 1 more | 0.8 |
| src/routes/detail-flow.test.tsx > thread, then game, then player: one flow in one modal > has exactly one dialog, the same element, at every step, with the feed underneath | 0.8 |
| src/features/compose/stats-picker-requests.test.tsx > picker API request counts and private navigation > uses shared paging, debounce, minimum length and API order for player search | 0.8 |
| src/routes/auth-flow.test.tsx > an anonymous visitor asking for a protected route > is sent to sign-in and then on to the route they asked for | 0.8 |
| src/features/schedule/schedule-picks.test.tsx > an open game's card, signed in > holds a radio group named Pick the winner, under the Our prediction line | 0.8 |
| src/features/predictions/picks-this-week.test.tsx > the card > is a section in the rail named by its h2 Your picks this week | 0.8 |
