# Where the test time goes

## backend: 3.7 min

5090 tests in 291 files.
765 s of work in 220 s, so about 3.5 at a time.

| Phase | Seconds | Share |
| --- | ---: | ---: |
| call | 394.2 | 52% |
| setup | 285.4 | 37% |
| teardown | 85.4 | 11% |

| Slowest files | Tests | Seconds | Mostly |
| --- | ---: | ---: | --- |
| tests/predictions/test_seed_dev_predictions.py | 30 | 49.6 | call |
| tests/events/test_records_queries.py | 19 | 30.5 | call |
| tests/feed/test_home_sequence.py | 59 | 25.7 | call |
| tests/events/test_records_value_kind.py | 134 | 25.0 | setup |
| tests/test_seed_perf.py | 18 | 23.4 | call |
| tests/events/test_records.py | 122 | 23.0 | setup |
| tests/test_seed_perf_season.py | 25 | 22.8 | call |
| tests/ratings/test_scale.py | 1 | 14.4 | call |
| tests/predictions/test_measure_predictions_boards.py | 14 | 13.0 | call |
| tests/events/test_refresh_handler.py | 68 | 11.9 | setup |
| tests/posts/test_feed_pool.py | 58 | 10.7 | call |
| tests/test_generate_scale_fixture.py | 17 | 9.9 | call |
| tests/events/test_nba_history.py | 58 | 9.6 | setup |
| tests/test_perf_tracing.py | 21 | 9.5 | setup |
| tests/events/test_load_handler.py | 40 | 8.8 | setup |
| tests/test_mint_perf_tokens.py | 13 | 8.4 | call |
| tests/events/test_schedule_route.py | 28 | 7.8 | call |
| tests/test_migrations_drop_api_sports.py | 10 | 7.8 | setup |
| tests/test_cold_start.py | 18 | 7.0 | call |
| tests/test_export_openapi.py | 5 | 7.0 | call |

| Slowest tests | Seconds |
| --- | ---: |
| tests/ratings/test_scale.py::test_sixty_thousand_games_replay_under_thirty_seconds | 14.4 |
| tests/feed/test_home_sequence.py::test_the_viewers_preferred_team_boosts_its_posts | 11.5 |
| tests/test_seed_perf.py::test_seed_finishes_in_bulk_time | 8.4 |
| tests/test_seed_perf_season.py::test_this_seed_runs_after_the_scale_fixture | 7.8 |
| tests/test_seed_perf_season.py::test_adds_60_finished_games_in_the_last_30_days | 7.2 |
| tests/test_seed_perf.py::test_runs_in_development_too | 6.7 |
| tests/predictions/test_seed_dev_predictions.py::test_a_later_run_refeatures_dev_fixture_when_no_other_model_is | 6.7 |
| tests/feed/test_home_sequence.py::test_a_guest_gets_a_home_feed_page | 5.3 |
| tests/events/test_records.py::test_the_catalog_lists_the_registry_with_the_twelve_among_it | 5.3 |
| tests/events/test_records_value_kind.py::test_both_routes_return_each_records_value_kind | 5.0 |
| tests/predictions/test_models.py::test_server_defaults | 4.6 |
| tests/predictions/test_seed_dev_predictions.py::test_a_later_run_leaves_another_featured_model_alone | 4.3 |
| tests/test_export_openapi.py::test_export_writes_backend_openapi_json_identically_on_a_second_run | 3.4 |
| tests/posts/test_repost_routes.py::test_two_concurrent_reposts_by_the_same_user_create_one | 3.2 |
| tests/predictions/test_measure_predictions_boards.py::test_prints_p50_and_p95_for_every_board | 3.2 |
| tests/events/test_schedule_route.py::test_no_existing_route_changes_when_a_schedule_is_loaded | 3.0 |
| tests/predictions/test_seed_dev_predictions.py::test_a_rerun_keeps_one_dev_fixture_row | 2.9 |
| tests/predictions/test_seed_dev_predictions.py::test_unfeature_retires_dev_fixture_and_writes_no_prediction | 2.9 |
| tests/predictions/test_seed_dev_predictions.py::test_a_second_run_with_the_same_data_writes_nothing | 2.9 |
| tests/predictions/test_seed_dev_predictions.py::test_a_row_past_its_stored_tipoff_is_never_written | 2.8 |

## frontend: 3.3 min

5139 tests in 310 files.
544 s of work in 195 s, so about 2.8 at a time.

| Phase | Seconds | Share |
| --- | ---: | ---: |
| tests | 251.3 | 46% |
| environment | 176.0 | 32% |
| import | 59.5 | 11% |
| setup | 57.1 | 11% |

| Slowest files | Tests | Seconds | Mostly |
| --- | ---: | ---: | --- |
| src/features/stats/RecordsHome.test.tsx | 61 | 12.7 | tests |
| src/routes/AppLayout.test.tsx | 174 | 9.1 | tests |
| src/features/compose/AttachmentPicker.test.tsx | 31 | 8.2 | tests |
| src/routes/sidebar-nav.test.tsx | 135 | 8.2 | tests |
| src/features/schedule/schedule-picks.test.tsx | 63 | 7.2 | tests |
| src/routes/compose-modal.test.tsx | 44 | 6.4 | tests |
| src/features/compose/ComposePage.test.tsx | 25 | 6.1 | tests |
| src/features/stats/stats-requests.test.tsx | 8 | 5.8 | tests |
| src/routes/home-rail.test.tsx | 46 | 5.2 | tests |
| src/features/stats/records-requests.test.tsx | 6 | 5.0 | tests |
| src/routes/modal-flow.test.tsx | 28 | 5.0 | tests |
| src/features/predictions/RankingsPage.test.tsx | 62 | 4.6 | tests |
| src/features/stats/RecordLevel.test.tsx | 45 | 4.6 | tests |
| src/routes/detail-flow.test.tsx | 24 | 4.6 | tests |
| src/features/stats/RecordsTab.test.tsx | 50 | 4.5 | tests |
| src/features/compose/stats-picker-requests.test.tsx | 8 | 4.4 | tests |
| src/features/feed/post-menu.test.tsx | 32 | 4.4 | tests |
| src/auth/ForgotPasswordPage.test.tsx | 29 | 4.3 | tests |
| src/routes/routes.test.tsx | 24 | 4.0 | tests |
| src/features/thread/ThreadModal.test.tsx | 28 | 3.9 | tests |

| Slowest tests | Seconds |
| --- | ---: |
| src/features/stats/RecordsHome.test.tsx > Team and Player: the group's whole library, 24 at a time > asks once per page, with that page's ids sorted, and nothing for a page already read | 1.9 |
| src/features/stats/RecordsHome.test.tsx > the search: where it looks > filters in the browser: typing asks for the catalog never again, and makes at most one holders read | 1.4 |
| src/features/stats/RecordsHome.test.tsx > the count, announced > is debounced: a ten-character query changes what it says at most twice | 1.1 |
| src/features/stats/records-requests.test.tsx > requests per screen on Records (Baseline c; FRONTEND-030's counts) > switching to Team and to Player makes 1 each, its first page; back to either, or to Top records, makes 0 | 1.1 |
| src/features/compose/ComposePage.test.tsx > a refused data_link keeps the draft and says why (criterion 7) > gives each of the six codes a different message | 1.0 |
| src/features/compose/MediaWidget.test.tsx > only processed media is attached > polls GET /media/{id} until it is processed, then attaches it by itself | 1.0 |
| src/features/stats/RecordsHome.test.tsx > no match > shows an empty state naming the query, with a button that clears it, and asks for no holders | 0.9 |
| src/features/stats/records-requests.test.tsx > requests per screen on Records (Baseline c; FRONTEND-030's counts) > opening a card makes exactly 1, its list at limit=100; Back makes 0; the same card again makes 0 | 0.8 |
| src/features/stats/stats-requests.test.tsx > requests per screen (Baseline c) > /stats/players makes 1, the ratings page, until a query is typed, and one debounced query makes 1 more | 0.8 |
| src/features/compose/stats-picker-requests.test.tsx > picker API request counts and private navigation > Back does not refetch search after its freshness window expires on a player | 0.8 |
| src/features/stats/stats-requests.test.tsx > the same counts with predictions on (FRONTEND-080) > East, West and back to All make 0; opening a team makes 1 (its season); Back makes 0 | 0.8 |
| src/routes/deletion-finish.test.tsx > finishing an account deletion > ends at home, and the next page is shown, not the finishing line | 0.7 |
| src/features/compose/stats-picker-requests.test.tsx > picker API request counts and private navigation > uses shared paging, debounce, minimum length and API order for player search | 0.7 |
| src/features/stats/detail-modal.test.tsx > a team level's game card > opens the game in the modal over the team level, its href (with ?season=) unchanged | 0.7 |
| src/routes/home-rail.test.tsx > recent games in the mounted home rail > makes no read below R and mounts the section when crossing R | 0.7 |
| src/features/search/search-previews.test.tsx > a search result's data-link preview > shows the game and opens it in the modal over the search page | 0.7 |
| src/features/predictions/picks-this-week.test.tsx > the card > is a section in the rail named by its h2 Your picks this week | 0.6 |
| src/features/notifications/notifications-dropdown.test.tsx > opening and closing > is closed until the bell is pressed, and the bell says so | 0.6 |
| src/routes/detail-flow.test.tsx > thread, then game, then player: one flow in one modal > has exactly one dialog, the same element, at every step, with the feed underneath | 0.6 |
| src/routes/home-rail-picks.test.tsx > the rail with the card, from 76.0625em > holds the search box, then the card, then Recent games, in the DOM | 0.6 |
