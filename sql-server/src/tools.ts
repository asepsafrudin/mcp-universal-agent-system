export const tools = [
  // ─────────────────────────────────────────────
  // READ TOOLS
  // ─────────────────────────────────────────────
  {
    name: "query_db",
    description: "Execute SQL SELECT query on Postgres DB. Use params ($1, $2...) for safety. Returns JSON rows.",
    inputSchema: {
      type: "object",
      properties: {
        query: {
          type: "string",
          description: "SQL SELECT query, e.g. 'SELECT * FROM table WHERE id = $1'"
        },
        params: {
          type: "array",
          description: "Params array matching $1, $2, etc.",
          items: {}
        }
      },
      required: ["query"]
    }
  },
  {
    name: "list_tables",
    description: "List all tables and views in public schema with their type (BASE TABLE or VIEW).",
    inputSchema: {
      type: "object",
      properties: {}
    }
  },
  {
    name: "describe_table",
    description: "Get table schema: column names, data types, nullable, and default values.",
    inputSchema: {
      type: "object",
      properties: {
        table: {
          type: "string",
          description: "Table name (alphanumeric and underscore only)"
        }
      },
      required: ["table"]
    }
  },
  {
    name: "count_rows",
    description: "Count total rows in a table. Returns integer count.",
    inputSchema: {
      type: "object",
      properties: {
        table: {
          type: "string",
          description: "Table name (alphanumeric and underscore only)"
        }
      },
      required: ["table"]
    }
  },
  {
    name: "search_table_data",
    description: "Search rows in a table using ILIKE (case-insensitive) on a specified text column. Returns matching rows as JSON.",
    inputSchema: {
      type: "object",
      properties: {
        table: {
          type: "string",
          description: "Table name to search in"
        },
        column: {
          type: "string",
          description: "Column name to search on (must be a text/varchar column)"
        },
        keyword: {
          type: "string",
          description: "Search keyword (will be wrapped in %keyword%)"
        },
        limit: {
          type: "number",
          description: "Max rows to return (default: 20, max: 100)"
        }
      },
      required: ["table", "column", "keyword"]
    }
  },
  {
    name: "explain_query",
    description: "Run EXPLAIN ANALYZE on a SELECT query to see query plan, cost, and timing. Useful for query optimization.",
    inputSchema: {
      type: "object",
      properties: {
        query: {
          type: "string",
          description: "SQL SELECT query to analyze"
        },
        params: {
          type: "array",
          description: "Params array matching $1, $2, etc.",
          items: {}
        }
      },
      required: ["query"]
    }
  },

  // ─────────────────────────────────────────────
  // WRITE / DML TOOLS
  // ─────────────────────────────────────────────
  {
    name: "execute_sql",
    description: "Execute DML statements: INSERT, UPDATE, or DELETE. Returns rowCount and command. REQUIRES confirm: true as safeguard.",
    inputSchema: {
      type: "object",
      properties: {
        sql: {
          type: "string",
          description: "SQL DML statement (INSERT/UPDATE/DELETE). Use $1, $2 params for safety."
        },
        params: {
          type: "array",
          description: "Params array matching $1, $2, etc.",
          items: {}
        },
        confirm: {
          type: "boolean",
          description: "Must be true to execute. Safety guard to prevent accidental writes."
        }
      },
      required: ["sql", "confirm"]
    }
  },
  {
    name: "execute_transaction",
    description: "Execute multiple SQL statements atomically in a single BEGIN..COMMIT transaction. If any statement fails, ALL are rolled back. REQUIRES confirm: true.",
    inputSchema: {
      type: "object",
      properties: {
        statements: {
          type: "array",
          description: "Array of SQL statements to execute in sequence",
          items: {
            type: "object",
            properties: {
              sql: {
                type: "string",
                description: "SQL statement"
              },
              params: {
                type: "array",
                description: "Params array for this statement",
                items: {}
              }
            },
            required: ["sql"]
          }
        },
        confirm: {
          type: "boolean",
          description: "Must be true to execute. Safety guard."
        }
      },
      required: ["statements", "confirm"]
    }
  },

  // ─────────────────────────────────────────────
  // DDL TOOLS
  // ─────────────────────────────────────────────
  {
    name: "create_table",
    description: "Execute CREATE TABLE DDL statement to create a new table. Supports IF NOT EXISTS. REQUIRES confirm: true.",
    inputSchema: {
      type: "object",
      properties: {
        sql: {
          type: "string",
          description: "Full CREATE TABLE statement, e.g. 'CREATE TABLE IF NOT EXISTS my_table (id SERIAL PRIMARY KEY, name TEXT NOT NULL)'"
        },
        confirm: {
          type: "boolean",
          description: "Must be true to execute DDL."
        }
      },
      required: ["sql", "confirm"]
    }
  },
  {
    name: "alter_table",
    description: "Execute ALTER TABLE DDL to modify table structure: add/drop/rename columns, change data types, add constraints. REQUIRES confirm: true.",
    inputSchema: {
      type: "object",
      properties: {
        sql: {
          type: "string",
          description: "Full ALTER TABLE statement, e.g. 'ALTER TABLE my_table ADD COLUMN age INTEGER DEFAULT 0'"
        },
        confirm: {
          type: "boolean",
          description: "Must be true to execute DDL."
        }
      },
      required: ["sql", "confirm"]
    }
  },

  // ─────────────────────────────────────────────
  // INTROSPECTION TOOLS
  // ─────────────────────────────────────────────
  {
    name: "get_table_stats",
    description: "Get table statistics: total size, table size, index size, live rows, dead rows, last vacuum and analyze timestamps.",
    inputSchema: {
      type: "object",
      properties: {
        table: {
          type: "string",
          description: "Table name"
        }
      },
      required: ["table"]
    }
  },
  {
    name: "get_table_indexes",
    description: "List all indexes on a table: index name, columns, type (btree/hash/gin/gist), and whether it's primary or unique.",
    inputSchema: {
      type: "object",
      properties: {
        table: {
          type: "string",
          description: "Table name"
        }
      },
      required: ["table"]
    }
  },
  {
    name: "get_table_constraints",
    description: "List all constraints on a table: PRIMARY KEY, FOREIGN KEY, UNIQUE, and CHECK constraints with their columns.",
    inputSchema: {
      type: "object",
      properties: {
        table: {
          type: "string",
          description: "Table name"
        }
      },
      required: ["table"]
    }
  },
  {
    name: "list_views",
    description: "List all views in public schema with their SQL definition.",
    inputSchema: {
      type: "object",
      properties: {}
    }
  },
  {
    name: "get_database_list",
    description: "List all databases on the PostgreSQL server with their size, collation, and ctype.",
    inputSchema: {
      type: "object",
      properties: {}
    }
  }
];

export type ToolName = (typeof tools)[number]["name"];
