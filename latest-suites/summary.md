# Where the test time goes

## backend: 3.6 min

5093 tests in 292 files.
747 s of work in 219 s, so about 3.4 at a time.

| Phase | Seconds | Share |
| --- | ---: | ---: |
| call | 405.7 | 54% |
| setup | 263.2 | 35% |
| teardown | 78.4 | 10% |

| Slowest files | Tests | Seconds | Mostly |
| --- | ---: | ---: | --- |
| tests/predictions/test_seed_dev_predictions.py | 30 | 46.2 | call |
| tests/events/test_records_queries.py | 19 | 34.9 | call |
| tests/feed/test_home_sequence.py | 59 | 25.6 | call |
| tests/events/test_records_value_kind.py | 134 | 23.8 | setup |
| tests/test_seed_perf.py | 18 | 23.4 | call |
| tests/test_seed_perf_season.py | 25 | 22.6 | call |
| tests/events/test_records.py | 122 | 22.2 | setup |
| tests/ratings/test_scale.py | 1 | 15.7 | call |
| tests/predictions/test_measure_predictions_boards.py | 14 | 13.0 | call |
| tests/events/test_refresh_handler.py | 68 | 11.1 | setup |
| tests/posts/test_feed_pool.py | 58 | 10.7 | call |
| tests/test_generate_scale_fixture.py | 17 | 9.8 | call |
| tests/events/test_nba_history.py | 58 | 9.7 | setup |
| tests/test_perf_tracing.py | 21 | 9.5 | setup |
| tests/events/test_load_handler.py | 40 | 8.6 | setup |
| tests/events/test_schedule_route.py | 28 | 7.9 | call |
| tests/test_mint_perf_tokens.py | 13 | 7.8 | call |
| tests/test_migrations_drop_api_sports.py | 10 | 7.5 | setup |
| tests/test_export_openapi.py | 5 | 7.4 | call |
| tests/events/test_load_handler_event.py | 17 | 6.8 | setup |

| Slowest tests | Seconds |
| --- | ---: |
| tests/ratings/test_scale.py::test_sixty_thousand_games_replay_under_thirty_seconds | 15.7 |
| tests/feed/test_home_sequence.py::test_the_viewers_preferred_team_boosts_its_posts | 12.1 |
| tests/test_seed_perf.py::test_runs_in_development_too | 7.9 |
| tests/test_seed_perf_season.py::test_this_seed_runs_after_the_scale_fixture | 7.7 |
| tests/test_seed_perf.py::test_seed_finishes_in_bulk_time | 7.4 |
| tests/test_seed_perf_season.py::test_adds_60_finished_games_in_the_last_30_days | 7.2 |
| tests/feed/test_home_sequence.py::test_a_guest_gets_a_home_feed_page | 5.3 |
| tests/events/test_records.py::test_the_catalog_lists_the_registry_with_the_twelve_among_it | 5.0 |
| tests/predictions/test_seed_dev_predictions.py::test_a_later_run_refeatures_dev_fixture_when_no_other_model_is | 4.9 |
| tests/events/test_records_value_kind.py::test_both_routes_return_each_records_value_kind | 4.5 |
| tests/predictions/test_seed_dev_predictions.py::test_a_later_run_leaves_another_featured_model_alone | 4.5 |
| tests/predictions/test_models.py::test_server_defaults | 4.3 |
| tests/test_export_openapi.py::test_export_writes_backend_openapi_json_identically_on_a_second_run | 3.5 |
| tests/events/test_schedule_route.py::test_no_existing_route_changes_when_a_schedule_is_loaded | 3.2 |
| tests/posts/test_repost_routes.py::test_two_concurrent_reposts_by_the_same_user_create_one | 3.2 |
| tests/predictions/test_measure_predictions_boards.py::test_prints_p50_and_p95_for_every_board | 3.0 |
| tests/predictions/test_seed_dev_predictions.py::test_unfeature_retires_dev_fixture_and_writes_no_prediction | 2.7 |
| tests/predictions/test_seed_dev_predictions.py::test_a_rerun_keeps_one_dev_fixture_row | 2.7 |
| tests/predictions/test_measure_predictions_boards.py::test_a_second_run_adds_no_rows | 2.6 |
| tests/test_perf_tracing.py::test_a_trace_directory_outside_perf_stops_the_import[unset] | 2.6 |

## frontend: 3.3 min

5139 tests in 310 files.
559 s of work in 201 s, so about 2.8 at a time.

| Phase | Seconds | Share |
| --- | ---: | ---: |
| tests | 259.9 | 46% |
| environment | 179.9 | 32% |
| import | 60.9 | 11% |
| setup | 58.7 | 10% |

| Slowest files | Tests | Seconds | Mostly |
| --- | ---: | ---: | --- |
| src/features/stats/RecordsHome.test.tsx | 61 | 12.6 | tests |
| src/routes/AppLayout.test.tsx | 174 | 9.5 | tests |
| src/routes/sidebar-nav.test.tsx | 135 | 8.7 | tests |
| src/features/compose/AttachmentPicker.test.tsx | 31 | 8.3 | tests |
| src/features/schedule/schedule-picks.test.tsx | 63 | 7.5 | tests |
| src/routes/compose-modal.test.tsx | 44 | 6.6 | tests |
| src/features/compose/ComposePage.test.tsx | 25 | 6.3 | tests |
| src/features/stats/stats-requests.test.tsx | 8 | 5.8 | tests |
| src/routes/modal-flow.test.tsx | 28 | 5.2 | tests |
| src/features/stats/records-requests.test.tsx | 6 | 5.1 | tests |
| src/routes/home-rail.test.tsx | 46 | 5.0 | tests |
| src/features/stats/RecordsTab.test.tsx | 50 | 4.8 | tests |
| src/routes/detail-flow.test.tsx | 24 | 4.7 | tests |
| src/features/compose/stats-picker-requests.test.tsx | 8 | 4.6 | tests |
| src/features/stats/RecordLevel.test.tsx | 45 | 4.6 | tests |
| src/features/feed/post-menu.test.tsx | 32 | 4.5 | tests |
| src/auth/ForgotPasswordPage.test.tsx | 29 | 4.5 | tests |
| src/features/predictions/RankingsPage.test.tsx | 62 | 4.5 | tests |
| src/routes/routes.test.tsx | 24 | 4.0 | tests |
| src/features/thread/ThreadModal.test.tsx | 28 | 4.0 | tests |

| Slowest tests | Seconds |
| --- | ---: |
| src/features/stats/RecordsHome.test.tsx > Team and Player: the group's whole library, 24 at a time > asks once per page, with that page's ids sorted, and nothing for a page already read | 2.0 |
| src/features/stats/RecordsHome.test.tsx > the search: where it looks > filters in the browser: typing asks for the catalog never again, and makes at most one holders read | 1.4 |
| src/features/stats/records-requests.test.tsx > requests per screen on Records (Baseline c; FRONTEND-030's counts) > switching to Team and to Player makes 1 each, its first page; back to either, or to Top records, makes 0 | 1.1 |
| src/features/stats/RecordsHome.test.tsx > the count, announced > is debounced: a ten-character query changes what it says at most twice | 1.1 |
| src/features/compose/MediaWidget.test.tsx > only processed media is attached > polls GET /media/{id} until it is processed, then attaches it by itself | 1.0 |
| src/features/compose/ComposePage.test.tsx > a refused data_link keeps the draft and says why (criterion 7) > gives each of the six codes a different message | 1.0 |
| src/features/stats/RecordsHome.test.tsx > no match > shows an empty state naming the query, with a button that clears it, and asks for no holders | 0.9 |
| src/features/stats/records-requests.test.tsx > requests per screen on Records (Baseline c; FRONTEND-030's counts) > opening a card makes exactly 1, its list at limit=100; Back makes 0; the same card again makes 0 | 0.8 |
| src/features/compose/stats-picker-requests.test.tsx > picker API request counts and private navigation > Back does not refetch search after its freshness window expires on a player | 0.8 |
| src/features/stats/stats-requests.test.tsx > the same counts with predictions on (FRONTEND-080) > East, West and back to All make 0; opening a team makes 1 (its season); Back makes 0 | 0.8 |
| src/features/stats/stats-requests.test.tsx > requests per screen (Baseline c) > /stats/players makes 1, the ratings page, until a query is typed, and one debounced query makes 1 more | 0.8 |
| src/features/search/search-previews.test.tsx > a search result's data-link preview > shows the game and opens it in the modal over the search page | 0.8 |
| src/routes/deletion-finish.test.tsx > finishing an account deletion > ends at home, and the next page is shown, not the finishing line | 0.8 |
| src/features/stats/detail-modal.test.tsx > a team level's game card > opens the game in the modal over the team level, its href (with ?season=) unchanged | 0.8 |
| src/features/compose/stats-picker-requests.test.tsx > picker API request counts and private navigation > uses shared paging, debounce, minimum length and API order for player search | 0.7 |
| src/routes/home-rail.test.tsx > recent games in the mounted home rail > makes no read below R and mounts the section when crossing R | 0.7 |
| src/features/predictions/picks-this-week.test.tsx > the card > is a section in the rail named by its h2 Your picks this week | 0.6 |
| src/auth/predictions-cache.test.tsx > prediction viewer data across account changes > forgets A's game, boards and own picks before the same cache serves guests and B | 0.6 |
| src/features/notifications/notifications-dropdown.test.tsx > opening and closing > is closed until the bell is pressed, and the bell says so | 0.6 |
| src/routes/home-rail-picks.test.tsx > the rail with the card, from 76.0625em > holds the search box, then the card, then Recent games, in the DOM | 0.6 |
