#!/usr/bin/env node

import { Server } from "@modelcontextprotocol/sdk/server/index.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import {
  CallToolRequestSchema,
  ListToolsRequestSchema,
  McpError,
  ErrorCode,
} from "@modelcontextprotocol/sdk/types.js";
import { tools } from "./tools.js";
import * as db from "./db.js";

const server = new Server(
  {
    name: "sql-mcp-server",
    version: "0.2.0",
  },
  {
    capabilities: {
      tools: {},
    },
  }
);

server.setRequestHandler(ListToolsRequestSchema, async () => ({
  tools,
}));

server.setRequestHandler(CallToolRequestSchema, async (request) => {
  const { name, arguments: args } = request.params;

  try {
    switch (name) {

      // ─────────────────────────────────────────
      // READ TOOLS
      // ─────────────────────────────────────────

      case "query_db": {
        const { query, params = [] } = args as any;
        if (typeof query !== 'string') {
          throw new Error('query must be a string');
        }
        const upper = query.trim().toUpperCase();
        if (!upper.startsWith('SELECT') && !upper.startsWith('WITH') && !upper.startsWith('EXPLAIN')) {
          throw new Error('query_db hanya untuk SELECT/WITH/EXPLAIN. Gunakan execute_sql untuk DML.');
        }
        const result = await db.query(query, params);
        return {
          content: [{
            type: "text",
            text: JSON.stringify({
              success: true,
              rows: result.rows,
              rowCount: result.rowCount,
              fields: result.fields?.map((f: any) => f.name),
            }, null, 2),
          }],
        };
      }

      case "list_tables": {
        const tables = await db.listTables();
        return {
          content: [{
            type: "text",
            text: JSON.stringify(tables, null, 2),
          }],
        };
      }

      case "describe_table": {
        const { table } = args as any;
        if (typeof table !== 'string') {
          throw new Error('table must be a string');
        }
        const schema = await db.describeTable(table);
        return {
          content: [{
            type: "text",
            text: JSON.stringify(schema, null, 2),
          }],
        };
      }

      case "count_rows": {
        const { table } = args as any;
        if (typeof table !== 'string') {
          throw new Error('table must be a string');
        }
        // FIX: gunakan countRows() yg sudah memakai safeIdentifier, bukan $1
        const count = await db.countRows(table);
        return {
          content: [{
            type: "text",
            text: JSON.stringify({ table, count }, null, 2),
          }],
        };
      }

      case "search_table_data": {
        const { table, column, keyword, limit = 20 } = args as any;
        if (typeof table !== 'string' || typeof column !== 'string' || typeof keyword !== 'string') {
          throw new Error('table, column, and keyword must be strings');
        }
        const safeTable  = db.safeIdentifier(table);
        const safeColumn = db.safeIdentifier(column);
        const cap        = Math.min(Number(limit) || 20, 100);
        const result = await db.query(
          `SELECT * FROM "${safeTable}" WHERE "${safeColumn}" ILIKE $1 LIMIT $2`,
          [`%${keyword}%`, cap]
        );
        return {
          content: [{
            type: "text",
            text: JSON.stringify({
              table,
              column,
              keyword,
              rows: result.rows,
              rowCount: result.rowCount,
            }, null, 2),
          }],
        };
      }

      case "explain_query": {
        const { query, params = [] } = args as any;
        if (typeof query !== 'string') {
          throw new Error('query must be a string');
        }
        const plan = await db.explainQuery(query, params);
        return {
          content: [{
            type: "text",
            text: JSON.stringify(plan, null, 2),
          }],
        };
      }

      // ─────────────────────────────────────────
      // WRITE / DML TOOLS
      // ─────────────────────────────────────────

      case "execute_sql": {
        const { sql, params = [], confirm } = args as any;
        if (!confirm) {
          throw new Error('Safety guard: set confirm: true to execute DML statements.');
        }
        if (typeof sql !== 'string') {
          throw new Error('sql must be a string');
        }
        const upper = sql.trim().toUpperCase();
        if (
          !upper.startsWith('INSERT') &&
          !upper.startsWith('UPDATE') &&
          !upper.startsWith('DELETE')
        ) {
          throw new Error(
            'execute_sql hanya untuk INSERT/UPDATE/DELETE. Gunakan query_db untuk SELECT, create_table/alter_table untuk DDL.'
          );
        }
        const result = await db.query(sql, params);
        return {
          content: [{
            type: "text",
            text: JSON.stringify({
              success: true,
              command: result.command,
              rowCount: result.rowCount,
              // Kembalikan rows jika ada (misalnya INSERT ... RETURNING)
              rows: result.rows?.length ? result.rows : undefined,
            }, null, 2),
          }],
        };
      }

      case "execute_transaction": {
        const { statements, confirm } = args as any;
        if (!confirm) {
          throw new Error('Safety guard: set confirm: true to execute transaction.');
        }
        if (!Array.isArray(statements) || statements.length === 0) {
          throw new Error('statements must be a non-empty array');
        }
        const results = await db.executeTransaction(statements);
        return {
          content: [{
            type: "text",
            text: JSON.stringify({
              success: true,
              transactionCommitted: true,
              results,
            }, null, 2),
          }],
        };
      }

      // ─────────────────────────────────────────
      // DDL TOOLS
      // ─────────────────────────────────────────

      case "create_table": {
        const { sql, confirm } = args as any;
        if (!confirm) {
          throw new Error('Safety guard: set confirm: true to execute DDL.');
        }
        if (typeof sql !== 'string') {
          throw new Error('sql must be a string');
        }
        const upper = sql.trim().toUpperCase();
        if (!upper.startsWith('CREATE TABLE')) {
          throw new Error('create_table hanya menerima statement yang diawali CREATE TABLE.');
        }
        const result = await db.executeDDL(sql);
        return {
          content: [{
            type: "text",
            text: JSON.stringify({
              success: true,
              command: result.command,
              message: 'DDL executed successfully',
            }, null, 2),
          }],
        };
      }

      case "alter_table": {
        const { sql, confirm } = args as any;
        if (!confirm) {
          throw new Error('Safety guard: set confirm: true to execute DDL.');
        }
        if (typeof sql !== 'string') {
          throw new Error('sql must be a string');
        }
        const upper = sql.trim().toUpperCase();
        if (!upper.startsWith('ALTER TABLE')) {
          throw new Error('alter_table hanya menerima statement yang diawali ALTER TABLE.');
        }
        const result = await db.executeDDL(sql);
        return {
          content: [{
            type: "text",
            text: JSON.stringify({
              success: true,
              command: result.command,
              message: 'DDL executed successfully',
            }, null, 2),
          }],
        };
      }

      // ─────────────────────────────────────────
      // INTROSPECTION TOOLS
      // ─────────────────────────────────────────

      case "get_table_stats": {
        const { table } = args as any;
        if (typeof table !== 'string') {
          throw new Error('table must be a string');
        }
        const stats = await db.getTableStats(table);
        return {
          content: [{
            type: "text",
            text: stats
              ? JSON.stringify(stats, null, 2)
              : `No stats found for table "${table}". Make sure the table exists and ANALYZE has been run.`,
          }],
        };
      }

      case "get_table_indexes": {
        const { table } = args as any;
        if (typeof table !== 'string') {
          throw new Error('table must be a string');
        }
        const indexes = await db.getTableIndexes(table);
        return {
          content: [{
            type: "text",
            text: JSON.stringify({
              table,
              indexes,
              total: indexes.length,
            }, null, 2),
          }],
        };
      }

      case "get_table_constraints": {
        const { table } = args as any;
        if (typeof table !== 'string') {
          throw new Error('table must be a string');
        }
        const constraints = await db.getTableConstraints(table);
        return {
          content: [{
            type: "text",
            text: JSON.stringify({
              table,
              constraints,
              total: constraints.length,
            }, null, 2),
          }],
        };
      }

      case "list_views": {
        const views = await db.listViews();
        return {
          content: [{
            type: "text",
            text: JSON.stringify(views, null, 2),
          }],
        };
      }

      case "get_database_list": {
        const databases = await db.getDatabaseList();
        return {
          content: [{
            type: "text",
            text: JSON.stringify(databases, null, 2),
          }],
        };
      }

      default:
        throw new McpError(
          ErrorCode.MethodNotFound,
          `Unknown tool: ${name}`
        );
    }
  } catch (error) {
    console.error('Tool error:', error);
    // Re-throw McpError langsung tanpa wrapping
    if (error instanceof McpError) throw error;
    throw new McpError(
      ErrorCode.InternalError,
      error instanceof Error ? error.message : 'Internal server error'
    );
  }
});

async function main() {
  // Test DB connection on start
  try {
    await db.query('SELECT 1 AS ping');
    console.error(`[sql-mcp-server v0.2.0] DB connected → ${process.env.PG_HOST || 'localhost'}:${process.env.PG_PORT || '5432'}/${process.env.PG_DB || 'rag_knowledge'}`);
  } catch (error) {
    console.error('[sql-mcp-server] DB connection failed:', error);
    // Jangan throw — server tetap start, tools akan fail saat dipanggil
  }

  const transport = new StdioServerTransport();
  await server.connect(transport);
  console.error('[sql-mcp-server v0.2.0] MCP server running on stdio. Tools: 15');
}

main().catch((error) => {
  console.error("Server error:", error);
  process.exit(1);
});
