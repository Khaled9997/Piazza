# Requirement-to-test matrix

Run everything with `python -m pytest`. Unit tests: `python -m pytest -m unit`. API tests: `python -m pytest -m api`.
Test names below are pytest node IDs relative to `tests/`. Parametrised tests run once per case.

## Required scenario (TC01–TC20)

| ID | Required behaviour | Test(s) |
|----|--------------------|---------|
| TC01 | Olga, Nick, Mary and Nestor register | `api/test_scenario.py::test_tc01_four_users_register` |
| TC02 | All four log in and receive tokens | `api/test_scenario.py::test_tc02_four_users_log_in_and_receive_tokens` |
| TC03 | Request without token rejected | `api/test_scenario.py::test_tc03_request_without_token_rejected` |
| TC04 | Olga creates Tech post with expiry | `api/test_scenario.py::test_tc04_olga_creates_tech_post_with_expiry` |
| TC05 | Nick creates Tech post | `api/test_scenario.py::test_tc05_nick_creates_tech_post` |
| TC06 | Mary creates Tech post | `api/test_scenario.py::test_tc06_mary_creates_tech_post` |
| TC07 | Tech browsing: three posts, no reactions/comments | `api/test_scenario.py::test_tc07_tech_browsing_returns_three_posts_without_activity` |
| TC08 | Nick and Olga like Mary's post | `api/test_scenario.py::test_tc08_nick_and_olga_like_marys_post` |
| TC09 | Nestor likes Nick's, dislikes Mary's | `api/test_scenario.py::test_tc09_nestor_likes_nicks_post_and_dislikes_marys` |
| TC10 | Mary 2 likes / 1 dislike; Nick 1 like | `api/test_scenario.py::test_tc10_counts_after_reactions` |
| TC11 | Mary cannot like own post | `api/test_scenario.py::test_tc11_mary_cannot_like_own_post` |
| TC12 | Nick and Olga each comment twice on Mary's post | `api/test_scenario.py::test_tc12_nick_and_olga_comment_twice_on_marys_post` |
| TC13 | Browsing shows correct counts and comments | `api/test_scenario.py::test_tc13_browsing_shows_counts_and_comments` |
| TC14 | Nestor creates Health post | `api/test_scenario.py::test_tc14_nestor_creates_health_post` |
| TC15 | Health browsing returns the Health post | `api/test_scenario.py::test_tc15_health_browsing_returns_only_health_post` |
| TC16 | Mary comments on live Health post | `api/test_scenario.py::test_tc16_mary_comments_on_nestors_live_health_post` |
| TC17 | Mary's reaction after expiry rejected | `api/test_scenario.py::test_tc17_mary_reaction_after_expiry_rejected`, `test_tc17b_comment_after_expiry_rejected` |
| TC18 | Expired Health post readable with comment | `api/test_scenario.py::test_tc18_expired_health_post_readable_with_comment` |
| TC19 | Expired Sport browsing returns [] | `api/test_scenario.py::test_tc19_expired_sport_browsing_returns_empty_list` |
| TC20 | Mary's post is most-active Tech post (Tech still live) | `api/test_scenario.py::test_tc20_marys_post_is_most_active_tech_post` |

## Additional required cases

| Requirement | Unit test(s) | API test(s) |
|-------------|--------------|-------------|
| Duplicate registration → 409 | – | `api/test_auth.py::test_duplicate_registration_rejected`, `test_duplicate_registration_is_case_insensitive` |
| Incorrect login → 401 | – | `api/test_auth.py::test_login_wrong_password_rejected`, `test_login_unknown_email_rejected` |
| Invalid token → 401 | `unit/test_security.py::test_garbage_token_rejected`, `test_token_signed_with_other_secret_rejected`, `test_token_without_expiry_rejected` | `api/test_auth.py::test_invalid_token_rejected`, `test_token_with_wrong_signature_rejected`, `test_non_bearer_scheme_rejected`, `test_token_for_unknown_user_rejected` |
| Expired token → 401 | `unit/test_security.py::test_token_rejected_exactly_at_expiry` | `api/test_auth.py::test_expired_token_rejected` |
| All business endpoints need a token | – | `api/test_auth.py::test_all_business_endpoints_require_token` |
| Password hashes stored, not exposed | `unit/test_security.py::test_password_hash_is_not_plaintext_and_verifies` | `api/test_auth.py::test_password_hash_stored_not_plaintext`, `api/test_posts.py::test_post_response_has_no_password_hash`, `api/test_scenario.py::test_tc01_four_users_register` |
| Invalid input → 422 | `unit/test_schemas.py` (all) | `api/test_auth.py::test_invalid_registration_data_rejected`, `api/test_posts.py::test_invalid_post_data_rejected`, `test_missing_post_field_rejected`, `test_expiry_equal_to_creation_time_rejected`, `test_expiry_in_past_rejected`, `test_invalid_filters_rejected`, `api/test_interactions.py::test_invalid_reaction_value_rejected`, `api/test_most_active.py::test_invalid_topic_rejected` |
| Timestamps without timezone → 422 | `unit/test_schemas.py::test_expiry_without_timezone_rejected` | `api/test_posts.py::test_invalid_post_data_rejected[override5]` |
| Timezone conversion to UTC | `unit/test_rules.py::test_expiry_compares_instants_across_timezones` | `api/test_posts.py::test_expiry_in_other_timezone_is_stored_in_utc` |
| Author from token, server ids/timestamps | – | `api/test_posts.py::test_author_comes_from_token_not_request`, `test_new_post_has_server_generated_fields` |
| Missing resources → 404 | – | `api/test_posts.py::test_get_missing_post_returns_404`, `api/test_interactions.py::test_reaction_on_missing_post_returns_404`, `test_comment_on_missing_post_returns_404` |
| Check order: 404 → 409 → 403 | `unit/test_rules.py::test_reaction_on_expired_post_is_rejected_before_self_reaction_rule` | `api/test_interactions.py::test_self_reaction_on_missing_post_returns_404_not_403`, `test_self_reaction_on_expired_post_returns_409_not_403` |
| Repeated reaction | `unit/test_rules.py::test_repeated_like_does_not_change_counts`, `test_reaction_change` | `api/test_interactions.py::test_repeated_like_does_not_increase_count` |
| Switched reaction | `unit/test_rules.py::test_switch_like_to_dislike_replaces_reaction`, `test_switch_dislike_to_like_replaces_reaction` | `api/test_interactions.py::test_switch_like_to_dislike_replaces_reaction`, `test_switch_dislike_to_like` |
| Repeated reaction on expired post → 409 | – | `api/test_interactions.py::test_repeated_reaction_on_expired_post_rejected` |
| Empty comments → 422 | `unit/test_schemas.py::test_blank_comment_rejected` | `api/test_interactions.py::test_empty_comment_rejected` |
| Authors may comment on own posts; multiple comments | – | `api/test_interactions.py::test_author_may_comment_on_own_live_post`, `test_user_may_add_multiple_comments`, `test_comment_records_author_content_and_time` |
| Multiple-topic posts | `unit/test_schemas.py::test_duplicate_topics_are_collapsed` | `api/test_posts.py::test_multi_topic_post_appears_under_each_topic`, `api/test_most_active.py::test_multi_topic_post_ranked_in_each_topic` |
| Browsing filters / no filter / [] | – | `api/test_posts.py::test_browse_without_filters_returns_all_posts`, `test_status_filter_without_topic`, `test_empty_result_is_200_with_empty_list` |
| Ranking ties | `unit/test_rules.py::test_tie_on_score_goes_to_newest_post`, `test_tie_on_score_and_time_goes_to_lowest_id` | `api/test_most_active.py::test_tie_goes_to_newest_post`, `test_tie_on_score_and_time_goes_to_lowest_id` |
| Empty ranking results | `unit/test_rules.py::test_no_candidates_returns_none` | `api/test_most_active.py::test_empty_topic_returns_empty_list`, `test_only_expired_posts_returns_empty_list` |
| Ranking: comments ignored, dislikes count, zero reactions, expired excluded | `unit/test_rules.py::test_activity_score_is_likes_plus_dislikes`, `test_zero_reaction_post_can_be_most_active` | `api/test_most_active.py::test_comments_do_not_count`, `test_dislikes_count_as_activity`, `test_zero_reaction_post_can_be_most_active`, `test_expired_post_excluded_even_with_more_activity` |
| Expiry boundary: before / at / after | `unit/test_rules.py::test_post_is_live_immediately_before_expiry`, `test_post_is_expired_exactly_at_expiry`, `test_post_is_expired_after_expiry` | `api/test_interactions.py::test_interactions_allowed_immediately_before_expiry`, `test_interactions_rejected_exactly_at_expiry`, `test_interactions_rejected_after_expiry` |
| Expired posts readable by everyone | – | `api/test_posts.py::test_any_user_can_read_expired_posts`, `api/test_scenario.py::test_tc18_expired_health_post_readable_with_comment` |
| Data survives closing and reopening | – | `api/test_persistence.py::test_data_survives_application_restart`, `test_token_still_valid_after_restart_with_same_secret` |
| Test isolation | – | `api/test_persistence.py::test_each_test_gets_a_fresh_database` |
| Health check public | – | `api/test_health.py::test_health_reports_ok_and_version`, `api/test_auth.py::test_public_endpoints_need_no_token` |
