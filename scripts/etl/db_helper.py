import os
import psycopg2
from dotenv import load_dotenv
from scripts.load_env import load_env

load_env()

def get_connection():
    """Membuka koneksi PostgreSQL dengan fallback port 5433 / 5432."""
    candidates = []
    
    # URL 1: Standard .env params
    host = os.getenv("POSTGRES_HOST", "127.0.0.1")
    port = os.getenv("POSTGRES_PORT", "5433")
    dbname = os.getenv("POSTGRES_DB", "mcp_knowledge")
    user = os.getenv("POSTGRES_USER", "mcp_user")
    password = os.getenv("POSTGRES_PASSWORD", "")
    
    candidates.append({
        "host": "127.0.0.1" if host == "localhost" else host,
        "port": port,
        "dbname": dbname,
        "user": user,
        "password": password
    })
    
    # URL 2: Fallback to 5432
    candidates.append({
        "host": "127.0.0.1",
        "port": "5432",
        "dbname": "mcp_knowledge",
        "user": "postgres",
        "password": password
    })

    for c in candidates:
        try:
            conn = psycopg2.connect(
                host=c["host"],
                port=c["port"],
                dbname=c["dbname"],
                user=c["user"],
                password=c["password"],
                connect_timeout=3
            )
            return conn
        except Exception:
            continue

    raise ConnectionError("Gagal membuka koneksi PostgreSQL ke semua kandidat port (5433, 5432).")
