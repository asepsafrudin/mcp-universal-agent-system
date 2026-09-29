#!/usr/bin/env python3
import os
import psycopg2
from dotenv import load_dotenv
from scripts.load_env import load_env

load_env()

def apply_schema():
    host = os.getenv('POSTGRES_HOST', 'localhost')
    port = os.getenv('POSTGRES_PORT', '5433')
    dbname = os.getenv('POSTGRES_DB', 'mcp_knowledge')
    user = os.getenv('POSTGRES_USER', 'mcp_user')
    password = os.getenv('POSTGRES_PASSWORD')

    print(f"Connecting to PostgreSQL at {host}:{port}/{dbname} as {user}...")
    conn = psycopg2.connect(
        host=host,
        port=port,
        dbname=dbname,
        user=user,
        password=password,
        connect_timeout=10
    )
    
    schema_path = '/home/aseps/MCP/scripts/db/schema_pertumbuhan_ekonomi.sql'
    with open(schema_path, 'r') as f:
        sql = f.read()

    cur = conn.cursor()
    cur.execute(sql)
    conn.commit()
    print("✅ Schema successfully applied to PostgreSQL!")
    
    # Verify tables
    cur.execute("""
        SELECT table_name 
        FROM information_schema.tables 
        WHERE table_schema = 'public' 
        AND table_name IN (
            'ref_pulau', 'ref_provinsi', 'ref_kabkota', 'users_verifikator',
            'fact_pdrb_lapangan_usaha', 'fact_pdrb_pengeluaran',
            'trx_kertas_kerja_submission', 'knowledge_rakor_documents'
        );
    """)
    tables = cur.fetchall()
    print(f"Verified {len(tables)} tables created: {[t[0] for t in tables]}")
    
    cur.close()
    conn.close()

if __name__ == '__main__':
    apply_schema()
