// Asks postgres-perf for its statement statistics and its row counts.

import { compose } from './command.mjs';

/** Runs SQL as the superuser, unseen by pg_stat_statements. Returns the unaligned output. */
async function sql(text) {
  const psql = ['psql', '-U', 'fanwire', '-qAt', '-v', 'ON_ERROR_STOP=1', '-f', '-'];
  const untracked = 'PGOPTIONS=-c pg_stat_statements.track=none';
  const output = await compose(['exec', '-T', '-e', untracked, 'postgres-perf', ...psql], {
    input: text,
  });
  return output.trim();
}

/**
 * Needed once after seeding. Until its tables are analysed Postgres guesses their sizes, and a
 * feed query can take over 30 s. Autovacuum gets to them up to a minute later, at any moment of
 * the run.
 */
export async function prepareDatabase() {
  // Utility statements are BEGIN, SET and such.
  await sql(`
    VACUUM ANALYZE;
    CREATE EXTENSION IF NOT EXISTS pg_stat_statements;
    ALTER SYSTEM SET pg_stat_statements.track_utility = off;
    SELECT pg_reload_conf();`);
}

export async function resetStatements() {
  await sql('SELECT pg_stat_statements_reset();');
}

/** Every statement since the last reset, the most expensive first. */
export async function readStatements() {
  return JSON.parse(
    await sql(`
      SELECT coalesce(json_agg(s ORDER BY s.total_ms DESC, s.query), '[]')
      FROM (
        SELECT query, calls, total_exec_time AS total_ms, mean_exec_time AS mean_ms, rows
        FROM pg_stat_statements
      ) s;`),
  );
}

export const readPostgresVersion = () => sql('SHOW server_version;');

/** The exact number of rows in each table that has any. */
export async function readSeedCounts() {
  const tables = JSON.parse(
    await sql(`
      SELECT json_agg(tablename ORDER BY tablename)
      FROM pg_tables WHERE schemaname = 'public' AND tablename <> 'alembic_version';`),
  );
  const counts = tables.map((table) => `SELECT '${table}' AS t, count(*) AS n FROM "${table}"`);
  return JSON.parse(
    await sql(`SELECT json_object_agg(t, n ORDER BY t) FROM (${counts.join(' UNION ALL ')}) c
      WHERE n > 0;`),
  );
}
