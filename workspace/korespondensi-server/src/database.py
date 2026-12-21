import logging
import os
import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from dotenv import load_dotenv
from .security import load_workspace_env, scrub_sensitive

logger = logging.getLogger("database")

load_workspace_env()
load_dotenv(override=False)

_pg_password = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")
if not _pg_password:
    raise RuntimeError("PG_PASSWORD or POSTGRES_PASSWORD environment variable is required")

# Database connection parameters
DB_CONFIG = {
    "host": os.getenv("PG_HOST", "localhost"),
    "port": int(os.getenv("PG_PORT", "5433")),
    "dbname": os.getenv("PG_DATABASE", "mcp_knowledge"),
    "user": os.getenv("PG_USER", "mcp_user"),
    "password": _pg_password,
    "row_factory": dict_row
}
logger.debug("Connecting to DB: %s at %s:%s", DB_CONFIG["dbname"], DB_CONFIG["host"], DB_CONFIG["port"])

# Initialize global connection pool
# We use min_size=1, max_size=10 to handle concurrent requests from Web and MCP
# We strip row_factory from DB_CONFIG as it's not a valid connection parameter string
conn_params = {k: v for k, v in DB_CONFIG.items() if k != "row_factory"}
conn_str = " ".join([f"{k}={v}" for k, v in conn_params.items()])

pool = ConnectionPool(
    conn_str,
    min_size=1,
    max_size=10,
    open=True,
    kwargs={"row_factory": dict_row}
)

def get_db_connection():
    """Get a connection from the pool."""
    return pool.connection()

def check_db_health() -> dict:
    """Check database connection latency and pool status."""
    import time
    start = time.time()
    try:
        with pool.connection(timeout=3.0) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1;")
                cur.fetchone()
        latency_ms = round((time.time() - start) * 1000, 2)
        return {
            "ok": True,
            "status": "connected",
            "latency_ms": latency_ms,
            "database": DB_CONFIG["dbname"],
            "host": f"{DB_CONFIG['host']}:{DB_CONFIG['port']}"
        }
    except Exception as e:
        return {
            "ok": False,
            "status": "disconnected",
            "error": str(e),
            "latency_ms": round((time.time() - start) * 1000, 2),
            "database": DB_CONFIG["dbname"],
            "host": f"{DB_CONFIG['host']}:{DB_CONFIG['port']}"
        }

def execute_query(query, params=None, fetch=True):
    """Utility to execute a query safely using the connection pool."""
    with pool.connection() as conn:
        try:
            with conn.cursor() as cur:
                cur.execute(query, params or [])
                if fetch:
                    rows = cur.fetchall()
                    if not rows:
                        return []
                    # Manual conversion to ensure dicts regardless of driver behavior
                    colnames = [desc[0] for desc in cur.description]
                    results = []
                    for row in rows:
                        if isinstance(row, dict):
                            results.append(row)
                        else:
                            results.append(dict(zip(colnames, row)))
                    return results
                conn.commit()
                return None
        except Exception as e:
            conn.rollback()
            raise e

