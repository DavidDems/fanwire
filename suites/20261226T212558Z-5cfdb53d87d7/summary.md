# Where the test time goes

## backend: 8.4 min

5075 tests in 288 files.
1851 s of work in 504 s, so about 3.7 at a time.

| Phase | Seconds | Share |
| --- | ---: | ---: |
| setup | 691.3 | 37% |
| call | 678.9 | 37% |
| teardown | 480.3 | 26% |

| Slowest files | Tests | Seconds | Mostly |
| --- | ---: | ---: | --- |
| tests/events/test_records_value_kind.py | 134 | 113.6 | setup |
| tests/events/test_records.py | 122 | 95.6 | setup |
| tests/predictions/test_seed_dev_predictions.py | 30 | 74.5 | call |
| tests/events/test_nba_history.py | 58 | 58.3 | setup |
| tests/posts/test_feed_pool.py | 55 | 54.8 | call |
| tests/events/test_records_queries.py | 19 | 54.1 | call |
| tests/feed/test_home_sequence.py | 58 | 48.6 | call |
| tests/events/test_schedule_load.py | 47 | 44.3 | setup |
| tests/test_seed_perf.py | 18 | 44.1 | call |
| tests/test_seed_perf_season.py | 25 | 42.4 | call |
| tests/predictions/test_models.py | 66 | 32.5 | setup |
| tests/search/test_routes.py | 28 | 24.7 | setup |
| tests/posts/test_data_link.py | 65 | 23.0 | setup |
| tests/predictions/test_measure_predictions_boards.py | 14 | 21.4 | call |
| tests/ratings/test_scale.py | 1 | 21.0 | call |
| tests/events/test_load_handler_event.py | 17 | 20.9 | setup |
| tests/events/test_eras_statements.py | 17 | 18.6 | setup |
| tests/events/test_load_handler.py | 40 | 18.4 | setup |
| tests/events/test_refresh_handler.py | 68 | 17.8 | setup |
| tests/test_generate_scale_fixture.py | 17 | 17.1 | call |

| Slowest tests | Seconds |
| --- | ---: |
| tests/feed/test_home_sequence.py::test_the_viewers_preferred_team_boosts_its_posts | 24.7 |
| tests/ratings/test_scale.py::test_sixty_thousand_games_replay_under_thirty_seconds | 21.0 |
| tests/test_seed_perf_season.py::test_this_seed_runs_after_the_scale_fixture | 15.0 |
| tests/test_seed_perf.py::test_seed_finishes_in_bulk_time | 14.7 |
| tests/test_seed_perf_season.py::test_adds_60_finished_games_in_the_last_30_days | 14.4 |
| tests/test_seed_perf.py::test_runs_in_development_too | 14.3 |
| tests/posts/test_feed_pool.py::test_a_weightier_post_reaches_position_0_more_often_than_its_plain_twin[team] | 13.2 |
| tests/posts/test_feed_pool.py::test_a_weightier_post_reaches_position_0_more_often_than_its_plain_twin[liked] | 12.6 |
| tests/posts/test_feed_pool.py::test_a_weightier_post_reaches_position_0_more_often_than_its_plain_twin[fresh] | 11.5 |
| tests/events/test_records.py::test_the_catalog_lists_the_registry_with_the_twelve_among_it | 6.4 |
| tests/predictions/test_seed_dev_predictions.py::test_a_later_run_leaves_another_featured_model_alone | 6.4 |
| tests/predictions/test_seed_dev_predictions.py::test_a_later_run_refeatures_dev_fixture_when_no_other_model_is | 6.2 |
| tests/events/test_records_value_kind.py::test_both_routes_return_each_records_value_kind | 5.8 |
| tests/test_export_openapi.py::test_export_writes_backend_openapi_json_identically_on_a_second_run | 5.5 |
| tests/posts/test_data_link.py::test_a_post_stores_each_kind_of_link_directly | 5.5 |
| tests/predictions/test_models.py::test_server_defaults | 5.3 |
| tests/events/test_schedule_route.py::test_no_existing_route_changes_when_a_schedule_is_loaded | 5.2 |
| tests/predictions/test_measure_predictions_boards.py::test_prints_p50_and_p95_for_every_board | 5.1 |
| tests/predictions/test_seed_dev_predictions.py::test_a_row_past_its_stored_tipoff_is_never_written | 4.7 |
| tests/predictions/test_seed_dev_predictions.py::test_unfeature_retires_dev_fixture_and_writes_no_prediction | 4.6 |

## frontend: 5.4 min

5118 tests in 307 files.
898 s of work in 322 s, so about 2.8 at a time.

| Phase | Seconds | Share |
| --- | ---: | ---: |
| tests | 392.5 | 44% |
| environment | 309.4 | 34% |
| setup | 101.5 | 11% |
| import | 95.1 | 11% |

| Slowest files | Tests | Seconds | Mostly |
| --- | ---: | ---: | --- |
| src/features/stats/RecordsHome.test.tsx | 61 | 17.1 | tests |
| src/routes/AppLayout.test.tsx | 174 | 16.8 | tests |
| src/routes/sidebar-nav.test.tsx | 135 | 14.6 | tests |
| src/features/compose/AttachmentPicker.test.tsx | 31 | 11.0 | tests |
| src/routes/compose-modal.test.tsx | 44 | 10.2 | tests |
| src/features/schedule/schedule-picks.test.tsx | 63 | 10.2 | tests |
| src/features/compose/ComposePage.test.tsx | 25 | 8.6 | tests |
| src/routes/modal-flow.test.tsx | 28 | 8.3 | tests |
| src/routes/home-rail.test.tsx | 46 | 8.2 | tests |
| src/features/stats/RecordsTab.test.tsx | 50 | 7.8 | tests |
| src/routes/detail-flow.test.tsx | 24 | 7.7 | tests |
| src/routes/routes.test.tsx | 24 | 7.6 | tests |
| src/features/stats/stats-requests.test.tsx | 8 | 7.5 | tests |
| src/features/stats/RecordLevel.test.tsx | 45 | 6.8 | tests |
| src/features/feed/post-menu.test.tsx | 32 | 6.8 | tests |
| src/features/predictions/RankingsPage.test.tsx | 62 | 6.8 | tests |
| src/features/stats/records-requests.test.tsx | 6 | 6.5 | tests |
| src/features/compose/stats-picker-requests.test.tsx | 8 | 6.5 | tests |
| src/features/thread/ThreadModal.test.tsx | 28 | 6.4 | tests |
| src/features/stats/SeasonalCards.test.tsx | 20 | 6.0 | tests |

| Slowest tests | Seconds |
| --- | ---: |
| src/features/stats/RecordsHome.test.tsx > Team and Player: the group's whole library, 24 at a time > asks once per page, with that page's ids sorted, and nothing for a page already read | 2.1 |
| src/features/stats/RecordsHome.test.tsx > the search: where it looks > filters in the browser: typing asks for the catalog never again, and makes at most one holders read | 1.4 |
| src/features/compose/ComposePage.test.tsx > a refused data_link keeps the draft and says why (criterion 7) > gives each of the six codes a different message | 1.4 |
| src/features/stats/records-requests.test.tsx > requests per screen on Records (Baseline c; FRONTEND-030's counts) > switching to Team and to Player makes 1 each, its first page; back to either, or to Top records, makes 0 | 1.3 |
| src/features/stats/team-chart-labels.test.tsx > the team chart's labels never scale (F5) > fixes the chart's height in rem and gives the axis labels a 4rem column | 1.3 |
| src/features/stats/RecordsHome.test.tsx > the count, announced > is debounced: a ten-character query changes what it says at most twice | 1.2 |
| src/features/stats/detail-modal.test.tsx > a team level's game card > opens the game in the modal over the team level, its href (with ?season=) unchanged | 1.2 |
| src/features/compose/stats-picker-requests.test.tsx > picker API request counts and private navigation > Back does not refetch search after its freshness window expires on a player | 1.1 |
| src/features/stats/stats-requests.test.tsx > requests per screen (Baseline c) > /stats/players makes 1, the ratings page, until a query is typed, and one debounced query makes 1 more | 1.1 |
| src/routes/detail-flow.test.tsx > thread, then game, then player: one flow in one modal > has exactly one dialog, the same element, at every step, with the feed underneath | 1.1 |
| src/features/compose/MediaWidget.test.tsx > only processed media is attached > polls GET /media/{id} until it is processed, then attaches it by itself | 1.0 |
| src/features/search/search-previews.test.tsx > a search result's data-link preview > shows the game and opens it in the modal over the search page | 1.0 |
| src/features/stats/RecordsHome.test.tsx > no match > shows an empty state naming the query, with a button that clears it, and asks for no holders | 1.0 |
| src/features/thread/delete-focus.test.tsx > after deleting inside the thread modal, focus stays in it > a reply: the next reply's More options | 1.0 |
| src/routes/deletion-finish.test.tsx > finishing an account deletion > ends at home, and the next page is shown, not the finishing line | 1.0 |
| src/features/stats/records-requests.test.tsx > requests per screen on Records (Baseline c; FRONTEND-030's counts) > opening a card makes exactly 1, its list at limit=100; Back makes 0; the same card again makes 0 | 1.0 |
| src/routes/home-rail.test.tsx > recent games in the mounted home rail > makes no read below R and mounts the section when crossing R | 1.0 |
| src/features/games/post-about-overlay.test.tsx > the game result opens compose over the game page > as a dialog titled Compose, the page underneath unchanged, reading only the summary | 1.0 |
| src/routes/auth-flow.test.tsx > an anonymous visitor asking for a protected route > is sent to sign-in and then on to the route they asked for | 0.9 |
| src/routes/home-rail-skip.test.tsx > Skip to search > at 1280 px, the first Tab stop in main is Skip to search, before the feed | 0.9 |
