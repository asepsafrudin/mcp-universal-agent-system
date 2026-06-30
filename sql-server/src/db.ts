#!/usr/bin/env node
import { Pool, PoolClient, QueryResult } from 'pg';

const pool = new Pool({
  host: process.env.PG_HOST || 'localhost',
  port: parseInt(process.env.PG_PORT || '5432'),
  database: process.env.PG_DB || 'rag_knowledge',
  user: process.env.PG_USER || '',
  password: process.env.PG_PASS || '',
  max: 20,
  idleTimeoutMillis: 30000,
  connectionTimeoutMillis: 2000,
});

pool.on('error', (err: Error) => {
  console.error('Unexpected Postgres pool error:', err.stack);
});

/**
 * Sanitize identifier (table/column name) untuk mencegah SQL injection.
 * Hanya izinkan alfanumerik, underscore, dan titik (untuk schema.table).
 */
export function safeIdentifier(name: string): string {
  if (!/^[a-zA-Z0-9_]+(\.[a-zA-Z0-9_]+)?$/.test(name)) {
    throw new Error(`Invalid identifier: "${name}". Only alphanumeric and underscore allowed.`);
  }
  return name;
}

export async function query(text: string, params?: any[]): Promise<QueryResult<any>> {
  const client: PoolClient = await pool.connect();
  try {
    const result = await client.query(text, params);
    return result;
  } finally {
    client.release();
  }
}

export async function getPool() {
  return pool;
}

export async function listTables(): Promise<any[]> {
  const res = await query(`
    SELECT 
      table_name,
      table_type
    FROM information_schema.tables
    WHERE table_schema = 'public'
    ORDER BY table_type, table_name
  `);
  return res.rows;
}

export async function describeTable(tableName: string): Promise<any> {
  const safe = safeIdentifier(tableName);
  const res = await query(`
    SELECT column_name, data_type, is_nullable, column_default
    FROM information_schema.columns
    WHERE table_name = $1
    ORDER BY ordinal_position
  `, [safe]);
  return res.rows;
}

/**
 * Count rows — menggunakan identifier quoting aman.
 */
export async function countRows(tableName: string): Promise<number> {
  const safe = safeIdentifier(tableName);
  const res = await query(`SELECT COUNT(*) AS count FROM "${safe}"`);
  return parseInt(res.rows[0].count, 10);
}

/**
 * Statistik tabel: ukuran disk, row count live, last vacuum & analyze.
 */
export async function getTableStats(tableName: string): Promise<any> {
  const safe = safeIdentifier(tableName);
  const res = await query(`
    SELECT
      relname                                      AS table_name,
      pg_size_pretty(pg_total_relation_size(c.oid)) AS total_size,
      pg_size_pretty(pg_relation_size(c.oid))       AS table_size,
      pg_size_pretty(pg_indexes_size(c.oid))        AS indexes_size,
      n_live_tup                                    AS live_rows,
      n_dead_tup                                    AS dead_rows,
      last_vacuum,
      last_autovacuum,
      last_analyze,
      last_autoanalyze
    FROM pg_class c
    JOIN pg_stat_user_tables s ON s.relname = c.relname
    WHERE c.relname = $1
  `, [safe]);
  return res.rows[0] || null;
}

/**
 * List semua index pada tabel beserta kolom dan tipe unik/PK.
 */
export async function getTableIndexes(tableName: string): Promise<any[]> {
  const safe = safeIdentifier(tableName);
  const res = await query(`
    SELECT
      i.relname                         AS index_name,
      ix.indisprimary                   AS is_primary,
      ix.indisunique                    AS is_unique,
      array_to_string(
        array_agg(a.attname ORDER BY k.ordinality), ', '
      )                                 AS columns,
      am.amname                         AS index_type
    FROM pg_class t
    JOIN pg_index ix ON t.oid = ix.indrelid
    JOIN pg_class i  ON i.oid = ix.indexrelid
    JOIN pg_am am    ON i.relam = am.oid
    JOIN LATERAL unnest(ix.indkey) WITH ORDINALITY AS k(attnum, ordinality)
      ON TRUE
    JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = k.attnum
    WHERE t.relname = $1
      AND t.relkind = 'r'
    GROUP BY i.relname, ix.indisprimary, ix.indisunique, am.amname
    ORDER BY ix.indisprimary DESC, i.relname
  `, [safe]);
  return res.rows;
}

/**
 * List constraint (PK, FK, UNIQUE, CHECK) pada tabel.
 */
export async function getTableConstraints(tableName: string): Promise<any[]> {
  const safe = safeIdentifier(tableName);
  const res = await query(`
    SELECT
      tc.constraint_name,
      tc.constraint_type,
      kcu.column_name,
      ccu.table_name  AS foreign_table,
      ccu.column_name AS foreign_column,
      cc.check_clause
    FROM information_schema.table_constraints tc
    LEFT JOIN information_schema.key_column_usage kcu
      ON tc.constraint_name = kcu.constraint_name
      AND tc.table_schema   = kcu.table_schema
    LEFT JOIN information_schema.referential_constraints rc
      ON tc.constraint_name = rc.constraint_name
    LEFT JOIN information_schema.constraint_column_usage ccu
      ON rc.unique_constraint_name = ccu.constraint_name
    LEFT JOIN information_schema.check_constraints cc
      ON tc.constraint_name = cc.constraint_name
    WHERE tc.table_name = $1
      AND tc.table_schema = 'public'
    ORDER BY tc.constraint_type, tc.constraint_name
  `, [safe]);
  return res.rows;
}

/**
 * List semua views di schema public.
 */
export async function listViews(): Promise<any[]> {
  const res = await query(`
    SELECT
      table_name  AS view_name,
      view_definition
    FROM information_schema.views
    WHERE table_schema = 'public'
    ORDER BY table_name
  `);
  return res.rows;
}

/**
 * List semua database di server PostgreSQL.
 */
export async function getDatabaseList(): Promise<any[]> {
  const res = await query(`
    SELECT
      datname   AS database_name,
      pg_size_pretty(pg_database_size(datname)) AS size,
      datcollate AS collation,
      datctype   AS ctype
    FROM pg_database
    WHERE datistemplate = false
    ORDER BY datname
  `);
  return res.rows;
}

/**
 * EXPLAIN ANALYZE untuk mendapatkan query plan & cost.
 */
export async function explainQuery(sql: string, params?: any[]): Promise<any> {
  const res = await query(`EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) ${sql}`, params);
  return res.rows[0]['QUERY PLAN'];
}

/**
 * Jalankan multiple SQL statements dalam satu transaksi atomik.
 * Jika salah satu gagal, semua di-rollback.
 */
export async function executeTransaction(
  statements: { sql: string; params?: any[] }[]
): Promise<{ index: number; rowCount: number | null; command: string }[]> {
  const client: PoolClient = await pool.connect();
  const results: { index: number; rowCount: number | null; command: string }[] = [];
  try {
    await client.query('BEGIN');
    for (let i = 0; i < statements.length; i++) {
      const { sql, params = [] } = statements[i];
      const res = await client.query(sql, params);
      results.push({ index: i, rowCount: res.rowCount, command: res.command });
    }
    await client.query('COMMIT');
    return results;
  } catch (err) {
    await client.query('ROLLBACK');
    throw err;
  } finally {
    client.release();
  }
}

/**
 * Eksekusi DDL statement (CREATE TABLE, ALTER TABLE, DROP, CREATE INDEX, dll).
 * Hanya menerima statement yang diawali kata DDL yang diizinkan.
 */
const ALLOWED_DDL_PREFIXES = ['CREATE TABLE', 'ALTER TABLE', 'DROP TABLE', 'CREATE INDEX', 'DROP INDEX', 'TRUNCATE'];

export async function executeDDL(sql: string): Promise<{ command: string }> {
  const upper = sql.trim().toUpperCase();
  const allowed = ALLOWED_DDL_PREFIXES.some(p => upper.startsWith(p));
  if (!allowed) {
    throw new Error(
      `DDL not allowed. Permitted prefixes: ${ALLOWED_DDL_PREFIXES.join(', ')}.`
    );
  }
  const res = await query(sql);
  return { command: res.command };
}
