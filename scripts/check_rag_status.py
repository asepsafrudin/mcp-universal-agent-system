#!/usr/bin/env python3
import psycopg, os, sqlite3
from dotenv import load_dotenv
from scripts.load_env import load_env

load_dotenv('/home/aseps/MCP/config/env/.env.core')
load_env()

DB_HOST = os.getenv('PG_HOST', 'localhost')
DB_PORT = int(os.getenv('PG_PORT', '5433'))
DB_NAME = os.getenv('PG_DATABASE', 'mcp_knowledge')
DB_USER = os.getenv('PG_USER', 'mcp_user')
DB_PASS = os.getenv('PG_PASSWORD') or os.getenv('POSTGRES_PASSWORD', '')

with psycopg.connect(host=DB_HOST, port=DB_PORT, dbname=DB_NAME, user=DB_USER, password=DB_PASS) as conn:
    with conn.cursor() as cur:
        cur.execute("SELECT column_name, data_type FROM information_schema.columns WHERE table_name = 'knowledge_documents';")
        print("Kolom knowledge_documents:", cur.fetchall())
        
        cur.execute("SELECT namespace, count(*) FROM knowledge_documents GROUP BY namespace ORDER BY count(*) DESC;")
        print("\nDistribusi baris per namespace:")
        for r in cur.fetchall():
            print(f"  - {r[0]}: {r[1]} chunks/docs")
            
        cur.execute("SELECT id, namespace, substring(content, 1, 120) FROM knowledge_documents WHERE namespace IN ('evaluasi_regulasi', 'legal_regulations', 'shared_legal') LIMIT 5;")
        print("\nSample content di namespace legal:")
        for r in cur.fetchall():
            print(f"  [{r[1]}] (ID: {r[0]}): {r[2]}...")
