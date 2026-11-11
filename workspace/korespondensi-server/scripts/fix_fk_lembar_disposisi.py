#!/usr/bin/env python3
import os
import psycopg

dsn = os.getenv("DATABASE_URL", "postgresql://mcp_user:mcp_password_2024@localhost:5433/mcp_knowledge")

with psycopg.connect(dsn) as conn:
    with conn.cursor() as cur:
        print("Dropping restrictive foreign key constraint...")
        cur.execute("""
            ALTER TABLE lembar_disposisi 
            DROP CONSTRAINT IF EXISTS lembar_disposisi_surat_id_fkey;
            
            ALTER TABLE lembar_disposisi 
            ALTER COLUMN surat_id DROP NOT NULL;
        """)
        conn.commit()
        print("Constraint dropped and surat_id set to nullable successfully!")
