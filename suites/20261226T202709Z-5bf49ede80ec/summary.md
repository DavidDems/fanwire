# Where the test time goes

## backend: 23.8 min

5069 tests in 286 files.
1419 s of work in 1430 s, so about 1.0 at a time.

| Phase | Seconds | Share |
| --- | ---: | ---: |
| setup | 682.3 | 48% |
| teardown | 376.8 | 27% |
| call | 359.9 | 25% |

| Slowest files | Tests | Seconds | Mostly |
| --- | ---: | ---: | --- |
| tests/events/test_records_value_kind.py | 134 | 89.7 | setup |
| tests/events/test_records.py | 122 | 79.5 | setup |
| tests/feed/test_home_sequence.py | 58 | 41.8 | call |
| tests/posts/test_feed_pool.py | 55 | 39.6 | call |
| tests/predictions/test_seed_dev_predictions.py | 30 | 37.5 | call |
| tests/events/test_records_queries.py | 19 | 34.3 | call |
| tests/events/test_nba_history.py | 58 | 25.3 | setup |
| tests/posts/test_data_link.py | 65 | 23.8 | setup |
| tests/ratings/test_scale.py | 1 | 20.0 | call |
| tests/test_seed_perf_season.py | 25 | 19.8 | call |
| tests/users/test_avatar_profile.py | 50 | 19.1 | setup |
| tests/events/test_load_handler.py | 40 | 18.7 | setup |
| tests/events/test_schedule_load.py | 47 | 18.3 | setup |
| tests/test_seed_perf.py | 18 | 18.2 | call |
| tests/events/test_eras_api.py | 39 | 16.8 | setup |
| tests/ratings/test_routes.py | 42 | 16.4 | setup |
| tests/events/test_leader_boards.py | 37 | 15.7 | setup |
| tests/posts/test_soft_delete.py | 37 | 15.6 | setup |
| tests/events/test_players.py | 39 | 15.1 | setup |
| tests/events/test_schedule_route.py | 28 | 14.8 | setup |

| Slowest tests | Seconds |
| --- | ---: |
| tests/ratings/test_scale.py::test_sixty_thousand_games_replay_under_thirty_seconds | 20.0 |
| tests/feed/test_home_sequence.py::test_the_viewers_preferred_team_boosts_its_posts | 13.3 |
| tests/test_seed_perf_season.py::test_this_seed_runs_after_the_scale_fixture | 7.0 |
| tests/posts/test_feed_pool.py::test_a_weightier_post_reaches_position_0_more_often_than_its_plain_twin[team] | 6.4 |
| tests/posts/test_feed_pool.py::test_a_weightier_post_reaches_position_0_more_often_than_its_plain_twin[fresh] | 6.2 |
| tests/posts/test_feed_pool.py::test_a_weightier_post_reaches_position_0_more_often_than_its_plain_twin[liked] | 6.1 |
| tests/test_seed_perf_season.py::test_adds_60_finished_games_in_the_last_30_days | 6.0 |
| tests/test_seed_perf.py::test_runs_in_development_too | 5.8 |
| tests/test_seed_perf.py::test_seed_finishes_in_bulk_time | 5.4 |
| tests/test_users_data_deletion_route.py::test_tombstoned_identity_can_only_reach_status_and_delete_retry | 5.4 |
| tests/events/test_attachment_previews.py::test_game_final_preview_carries_the_game_and_both_teams | 5.0 |
| tests/results/test_results_sweep_cli.py::test_a_game_still_not_final_a_day_later_exits_1 | 4.2 |
| tests/notifications/test_lambda_handler.py::test_user_followed_record_sends_email_when_from_address_configured | 3.8 |
| tests/posts/test_rate_limiter.py::test_a_post_3599_seconds_old_counts_against_the_hour | 3.6 |
| tests/posts/test_repost_routes.py::test_two_concurrent_reposts_by_the_same_user_create_one | 3.4 |
| tests/predictions/test_seed_dev_predictions.py::test_a_later_run_refeatures_dev_fixture_when_no_other_model_is | 3.2 |
| tests/predictions/test_seed_dev_predictions.py::test_a_later_run_leaves_another_featured_model_alone | 3.2 |
| tests/events/test_schedule_route.py::test_no_existing_route_changes_when_a_schedule_is_loaded | 3.1 |
| tests/events/test_records_queries.py::test_each_list_is_at_most_3_queries_for_any_page_at_both_sizes[player-career-points] | 3.0 |
| tests/test_export_openapi.py::test_export_writes_backend_openapi_json_identically_on_a_second_run | 2.8 |

## frontend: 4.1 min

5118 tests in 307 files.
693 s of work in 248 s, so about 2.8 at a time.

| Phase | Seconds | Share |
| --- | ---: | ---: |
| tests | 312.4 | 45% |
| environment | 233.2 | 34% |
| setup | 75.4 | 11% |
| import | 71.9 | 10% |

| Slowest files | Tests | Seconds | Mostly |
| --- | ---: | ---: | --- |
| src/features/stats/RecordsHome.test.tsx | 61 | 13.9 | tests |
| src/routes/AppLayout.test.tsx | 174 | 13.3 | tests |
| src/routes/sidebar-nav.test.tsx | 135 | 11.2 | tests |
| src/features/compose/AttachmentPicker.test.tsx | 31 | 9.3 | tests |
| src/routes/compose-modal.test.tsx | 44 | 8.4 | tests |
| src/features/schedule/schedule-picks.test.tsx | 63 | 7.7 | tests |
| src/features/compose/ComposePage.test.tsx | 25 | 7.2 | tests |
| src/routes/routes.test.tsx | 24 | 6.8 | tests |
| src/features/stats/stats-requests.test.tsx | 8 | 6.6 | tests |
| src/routes/home-rail.test.tsx | 46 | 6.2 | tests |
| src/features/stats/RecordsTab.test.tsx | 50 | 6.1 | tests |
| src/routes/modal-flow.test.tsx | 28 | 6.0 | tests |
| src/routes/detail-flow.test.tsx | 24 | 5.8 | tests |
| src/features/stats/records-requests.test.tsx | 6 | 5.7 | tests |
| src/features/stats/RecordLevel.test.tsx | 45 | 5.6 | tests |
| src/features/compose/stats-picker-requests.test.tsx | 8 | 5.4 | tests |
| src/features/feed/post-menu.test.tsx | 32 | 5.3 | tests |
| src/features/predictions/RankingsPage.test.tsx | 62 | 5.2 | tests |
| src/auth/ForgotPasswordPage.test.tsx | 29 | 5.1 | tests |
| src/features/thread/ThreadModal.test.tsx | 28 | 4.8 | tests |

| Slowest tests | Seconds |
| --- | ---: |
| src/features/stats/RecordsHome.test.tsx > Team and Player: the group's whole library, 24 at a time > asks once per page, with that page's ids sorted, and nothing for a page already read | 2.0 |
| src/features/stats/RecordsHome.test.tsx > the search: where it looks > filters in the browser: typing asks for the catalog never again, and makes at most one holders read | 1.4 |
| src/features/compose/ComposePage.test.tsx > a refused data_link keeps the draft and says why (criterion 7) > gives each of the six codes a different message | 1.2 |
| src/features/stats/records-requests.test.tsx > requests per screen on Records (Baseline c; FRONTEND-030's counts) > switching to Team and to Player makes 1 each, its first page; back to either, or to Top records, makes 0 | 1.2 |
| src/features/stats/detail-modal.test.tsx > a team level's game card > opens the game in the modal over the team level, its href (with ?season=) unchanged | 1.1 |
| src/features/stats/stats-requests.test.tsx > requests per screen (Baseline c) > /stats/players makes 1, the ratings page, until a query is typed, and one debounced query makes 1 more | 1.1 |
| src/features/stats/RecordsHome.test.tsx > the count, announced > is debounced: a ten-character query changes what it says at most twice | 1.1 |
| src/features/compose/MediaWidget.test.tsx > only processed media is attached > polls GET /media/{id} until it is processed, then attaches it by itself | 1.0 |
| src/features/compose/stats-picker-requests.test.tsx > picker API request counts and private navigation > Back does not refetch search after its freshness window expires on a player | 1.0 |
| src/features/stats/RecordsHome.test.tsx > no match > shows an empty state naming the query, with a button that clears it, and asks for no holders | 1.0 |
| src/features/stats/records-requests.test.tsx > requests per screen on Records (Baseline c; FRONTEND-030's counts) > opening a card makes exactly 1, its list at limit=100; Back makes 0; the same card again makes 0 | 0.9 |
| src/features/search/search-previews.test.tsx > a search result's data-link preview > shows the game and opens it in the modal over the search page | 0.9 |
| src/routes/deletion-finish.test.tsx > finishing an account deletion > ends at home, and the next page is shown, not the finishing line | 0.8 |
| src/features/games/post-about-overlay.test.tsx > the game result opens compose over the game page > as a dialog titled Compose, the page underneath unchanged, reading only the summary | 0.8 |
| src/features/compose/stats-picker-requests.test.tsx > picker API request counts and private navigation > uses shared paging, debounce, minimum length and API order for player search | 0.8 |
| src/features/stats/stats-requests.test.tsx > the same counts with predictions on (FRONTEND-080) > East, West and back to All make 0; opening a team makes 1 (its season); Back makes 0 | 0.8 |
| src/features/stats/team-chart-labels.test.tsx > the team chart's labels never scale (F5) > fixes the chart's height in rem and gives the axis labels a 4rem column | 0.8 |
| src/features/players/post-about-overlay.test.tsx > the Career row's link opens compose over the player page > as a dialog titled Compose, the page underneath unchanged | 0.8 |
| src/features/notifications/notifications-dropdown.test.tsx > opening and closing > is closed until the bell is pressed, and the bell says so | 0.7 |
| src/features/predictions/picks-this-week.test.tsx > the card > is a section in the rail named by its h2 Your picks this week | 0.7 |
