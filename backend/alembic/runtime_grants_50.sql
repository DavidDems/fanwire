-- Applied as the application object owner. The login is provisioned separately.
-- Freeze this revision's policy. Later migrations explicitly grant any new
-- UPDATE/DELETE rights or place non-application tables outside public.
DO $grants$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'fanwire_runtime') THEN
        RETURN;
    END IF;

    IF EXISTS (
        SELECT FROM pg_roles WHERE rolname = 'fanwire_runtime'
        AND (rolsuper OR rolcreaterole OR rolcreatedb OR rolreplication OR rolbypassrls)
    ) OR EXISTS (
        SELECT FROM pg_auth_members WHERE member = 'fanwire_runtime'::regrole
    ) OR EXISTS (
        SELECT FROM pg_shdepend
        WHERE refclassid = 'pg_authid'::regclass AND refobjid = 'fanwire_runtime'::regrole
        AND deptype = 'o'
    ) THEN
        RAISE EXCEPTION 'Runtime login must be an unprivileged non-owner with no role memberships';
    END IF;

    EXECUTE format('REVOKE CREATE, TEMPORARY ON DATABASE %I FROM PUBLIC, fanwire_runtime', current_database());
    REVOKE CREATE ON SCHEMA public FROM PUBLIC, fanwire_runtime;
    GRANT USAGE ON SCHEMA public TO fanwire_runtime;

    GRANT SELECT ON public.users, public.follows, public.account_authorities,
        public.account_operations, public.account_deletion_objects, public.posts,
        public.post_likes, public.event_mentions, public.reports, public.media,
        public.notifications, public.notification_preferences, public.teams, public.games,
        public.players, public.player_game_stats, public.player_season_totals,
        public.team_game_totals, public.scheduled_games, public.prediction_models,
        public.prediction_backtests, public.team_ratings, public.model_predictions,
        public.picks, public.points_ledger TO fanwire_runtime;
    GRANT INSERT ON public.users, public.follows, public.account_authorities,
        public.account_operations, public.account_deletion_objects, public.posts,
        public.post_likes, public.event_mentions, public.reports, public.media,
        public.notifications, public.notification_preferences, public.teams, public.games,
        public.players, public.player_game_stats, public.player_season_totals,
        public.team_game_totals, public.scheduled_games, public.picks, public.points_ledger
        TO fanwire_runtime;
    GRANT UPDATE ON public.users, public.account_authorities, public.account_operations,
        public.account_deletion_objects, public.posts, public.media, public.notifications,
        public.notification_preferences, public.games, public.scheduled_games,
        public.model_predictions, public.picks TO fanwire_runtime;
    GRANT DELETE ON public.users, public.follows, public.posts, public.post_likes,
        public.event_mentions, public.reports, public.media, public.notifications,
        public.notification_preferences, public.player_season_totals, public.team_game_totals,
        public.scheduled_games, public.picks, public.points_ledger TO fanwire_runtime;

    GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO fanwire_runtime;
    ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT ON TABLES TO fanwire_runtime;
    ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE ON SEQUENCES TO fanwire_runtime;
END
$grants$;
