#!/usr/bin/env python3
import psycopg, os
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
        cur.execute("SELECT id, vector_dims(embedding) FROM knowledge_documents WHERE namespace = 'legal_regulations' LIMIT 3;")
        print("legal_regulations embedding dims:", cur.fetchall())
