# Where the test time goes

## frontend: 4.6 min

5148 tests in 310 files.
775 s of work in 278 s, so about 2.8 at a time.

| Phase | Seconds | Share |
| --- | ---: | ---: |
| tests | 339.5 | 44% |
| environment | 264.3 | 34% |
| setup | 85.9 | 11% |
| import | 85.4 | 11% |

| Slowest files | Tests | Seconds | Mostly |
| --- | ---: | ---: | --- |
| src/features/stats/RecordsHome.test.tsx | 61 | 15.5 | tests |
| src/routes/AppLayout.test.tsx | 174 | 12.4 | tests |
| src/routes/sidebar-nav.test.tsx | 135 | 11.3 | tests |
| src/features/compose/AttachmentPicker.test.tsx | 31 | 10.1 | tests |
| src/features/schedule/schedule-picks.test.tsx | 64 | 10.0 | tests |
| src/routes/compose-modal.test.tsx | 44 | 8.6 | tests |
| src/features/compose/ComposePage.test.tsx | 25 | 8.0 | tests |
| src/features/stats/RecordsTab.test.tsx | 50 | 6.9 | tests |
| src/routes/modal-flow.test.tsx | 28 | 6.9 | tests |
| src/features/stats/stats-requests.test.tsx | 8 | 6.8 | tests |
| src/routes/detail-flow.test.tsx | 24 | 6.6 | tests |
| src/routes/home-rail.test.tsx | 46 | 6.6 | tests |
| src/features/stats/RecordLevel.test.tsx | 45 | 6.5 | tests |
| src/features/stats/records-requests.test.tsx | 6 | 6.2 | tests |
| src/features/predictions/RankingsPage.test.tsx | 62 | 6.1 | tests |
| src/features/feed/post-menu.test.tsx | 32 | 6.0 | tests |
| src/features/compose/stats-picker-requests.test.tsx | 8 | 5.8 | tests |
| src/auth/ForgotPasswordPage.test.tsx | 29 | 5.6 | tests |
| src/routes/routes.test.tsx | 24 | 5.5 | tests |
| src/features/thread/ThreadModal.test.tsx | 28 | 5.4 | tests |

| Slowest tests | Seconds |
| --- | ---: |
| src/features/stats/RecordsHome.test.tsx > Team and Player: the group's whole library, 24 at a time > asks once per page, with that page's ids sorted, and nothing for a page already read | 2.1 |
| src/features/stats/RecordsHome.test.tsx > the search: where it looks > filters in the browser: typing asks for the catalog never again, and makes at most one holders read | 1.4 |
| src/features/compose/ComposePage.test.tsx > a refused data_link keeps the draft and says why (criterion 7) > gives each of the six codes a different message | 1.3 |
| src/features/stats/records-requests.test.tsx > requests per screen on Records (Baseline c; FRONTEND-030's counts) > switching to Team and to Player makes 1 each, its first page; back to either, or to Top records, makes 0 | 1.2 |
| src/features/stats/RecordsHome.test.tsx > the count, announced > is debounced: a ten-character query changes what it says at most twice | 1.1 |
| src/features/compose/stats-picker-requests.test.tsx > picker API request counts and private navigation > Back does not refetch search after its freshness window expires on a player | 1.1 |
| src/features/compose/MediaWidget.test.tsx > only processed media is attached > polls GET /media/{id} until it is processed, then attaches it by itself | 1.0 |
| src/routes/deletion-finish.test.tsx > finishing an account deletion > ends at home, and the next page is shown, not the finishing line | 1.0 |
| src/features/stats/team-chart-labels.test.tsx > the team chart's labels never scale (F5) > fixes the chart's height in rem and gives the axis labels a 4rem column | 1.0 |
| src/features/stats/records-requests.test.tsx > requests per screen on Records (Baseline c; FRONTEND-030's counts) > opening a card makes exactly 1, its list at limit=100; Back makes 0; the same card again makes 0 | 1.0 |
| src/features/stats/RecordsHome.test.tsx > no match > shows an empty state naming the query, with a button that clears it, and asks for no holders | 1.0 |
| src/features/search/search-previews.test.tsx > a search result's data-link preview > shows the game and opens it in the modal over the search page | 0.9 |
| src/features/stats/detail-modal.test.tsx > a team level's game card > opens the game in the modal over the team level, its href (with ?season=) unchanged | 0.9 |
| src/features/stats/stats-requests.test.tsx > the same counts with predictions on (FRONTEND-080) > East, West and back to All make 0; opening a team makes 1 (its season); Back makes 0 | 0.9 |
| src/routes/detail-flow.test.tsx > thread, then game, then player: one flow in one modal > has exactly one dialog, the same element, at every step, with the feed underneath | 0.9 |
| src/routes/home-rail.test.tsx > recent games in the mounted home rail > makes no read below R and mounts the section when crossing R | 0.9 |
| src/routes/home-rail-picks.test.tsx > the rail with the card, from 76.0625em > holds the search box, then the card, then Recent games, in the DOM | 0.8 |
| src/auth/predictions-cache.test.tsx > prediction viewer data across account changes > forgets A's game, boards and own picks before the same cache serves guests and B | 0.8 |
| src/features/stats/stats-requests.test.tsx > requests per screen (Baseline c) > /stats/players makes 1, the ratings page, until a query is typed, and one debounced query makes 1 more | 0.8 |
| src/features/thread/delete-focus.test.tsx > after deleting inside the thread modal, focus stays in it > a reply: the next reply's More options | 0.8 |

## backend: 4.0 min

5095 tests in 292 files.
833 s of work in 241 s, so about 3.5 at a time.

| Phase | Seconds | Share |
| --- | ---: | ---: |
| call | 439.6 | 53% |
| setup | 303.8 | 36% |
| teardown | 90.0 | 11% |

| Slowest files | Tests | Seconds | Mostly |
| --- | ---: | ---: | --- |
| tests/predictions/test_seed_dev_predictions.py | 30 | 56.0 | call |
| tests/events/test_records_queries.py | 19 | 33.9 | call |
| tests/events/test_records_value_kind.py | 134 | 28.2 | setup |
| tests/events/test_records.py | 122 | 26.2 | setup |
| tests/test_seed_perf.py | 18 | 25.0 | call |
| tests/test_seed_perf_season.py | 25 | 24.4 | call |
| tests/feed/test_home_sequence.py | 59 | 23.8 | call |
| tests/posts/test_feed_pool.py | 60 | 17.5 | setup |
| tests/ratings/test_scale.py | 1 | 15.1 | call |
| tests/events/test_refresh_handler.py | 68 | 15.0 | setup |
| tests/predictions/test_measure_predictions_boards.py | 14 | 14.3 | call |
| tests/events/test_nba_history.py | 58 | 11.2 | setup |
| tests/test_generate_scale_fixture.py | 17 | 11.0 | call |
| tests/events/test_load_handler.py | 40 | 10.6 | setup |
| tests/test_perf_tracing.py | 21 | 10.3 | setup |
| tests/test_mint_perf_tokens.py | 13 | 9.2 | call |
| tests/events/test_schedule_route.py | 28 | 8.1 | call |
| tests/test_migrations_drop_api_sports.py | 10 | 7.8 | setup |
| tests/posts/test_data_link.py | 65 | 7.8 | setup |
| tests/test_cold_start.py | 18 | 7.8 | call |

| Slowest tests | Seconds |
| --- | ---: |
| tests/ratings/test_scale.py::test_sixty_thousand_games_replay_under_thirty_seconds | 15.1 |
| tests/feed/test_home_sequence.py::test_the_viewers_preferred_team_boosts_its_posts | 13.8 |
| tests/test_seed_perf_season.py::test_this_seed_runs_after_the_scale_fixture | 8.1 |
| tests/test_seed_perf.py::test_seed_finishes_in_bulk_time | 7.8 |
| tests/test_seed_perf_season.py::test_adds_60_finished_games_in_the_last_30_days | 7.7 |
| tests/test_seed_perf.py::test_runs_in_development_too | 7.5 |
| tests/predictions/test_seed_dev_predictions.py::test_a_later_run_refeatures_dev_fixture_when_no_other_model_is | 6.0 |
| tests/posts/test_feed_pool.py::test_hashtextextended_is_the_pinned_function[1:1--3452849985614690916] | 5.5 |
| tests/events/test_records.py::test_the_catalog_lists_the_registry_with_the_twelve_among_it | 5.4 |
| tests/events/test_records_value_kind.py::test_both_routes_return_each_records_value_kind | 5.0 |
| tests/predictions/test_seed_dev_predictions.py::test_a_later_run_leaves_another_featured_model_alone | 4.8 |
| tests/predictions/test_models.py::test_server_defaults | 4.7 |
| tests/predictions/test_seed_dev_predictions.py::test_after_unfeature_another_model_can_be_featured | 4.3 |
| tests/test_export_openapi.py::test_export_writes_backend_openapi_json_identically_on_a_second_run | 4.0 |
| tests/events/test_records_queries.py::test_holders_are_at_most_one_plus_len_ids_queries_at_both_sizes[24 with the featured 16] | 3.8 |
| tests/events/test_schedule_route.py::test_no_existing_route_changes_when_a_schedule_is_loaded | 3.7 |
| tests/predictions/test_seed_dev_predictions.py::test_unfeature_retires_dev_fixture_and_writes_no_prediction | 3.3 |
| tests/predictions/test_seed_dev_predictions.py::test_a_rerun_keeps_one_dev_fixture_row | 3.3 |
| tests/predictions/test_seed_dev_predictions.py::test_a_row_past_its_stored_tipoff_is_never_written | 3.2 |
| tests/predictions/test_measure_predictions_boards.py::test_prints_p50_and_p95_for_every_board | 3.2 |
