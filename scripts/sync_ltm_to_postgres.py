#!/usr/bin/env python3
"""
Sync LTM Memory from .ltm_memory.json to PostgreSQL
"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path

import psycopg2
from psycopg2.extras import Json

# Database config
DB_CONFIG = {
    "host": os.getenv("POSTGRES_SERVER", "localhost"),
    "port": os.getenv("POSTGRES_PORT", "5433"),
    "database": os.getenv("POSTGRES_DB", "mcp_knowledge"),
    "user": os.getenv("POSTGRES_USER", "mcp_user"),
    "password": os.getenv("POSTGRES_PASSWORD", "")
}

LTM_DIR = Path("/home/aseps/MCP/storage/admin_data/ltm_snapshots")


def sync_ltm_to_postgres():
***REMOVED***Sync LTM data to PostgreSQL"""
    if not LTM_DIR.exists():
        print(f"❌ LTM directory not found: {LTM_DIR}")
        return False
    
    json_files = list(LTM_DIR.glob("*.json"))
    if not json_files:
        print(f"⚠️ No JSON files found in {LTM_DIR}")
        return True
    
    # Connect to database
    conn = psycopg2.connect(**DB_CONFIG)
    cursor = conn.cursor()
    
    success_count = 0
    try:
        for file_path in json_files:
    ***REMOVED***
                with open(file_path, 'r') as f:
                    ltm_data = json.load(f)
                
                # Extract main session data
                session_id = ltm_data.get('session_id', 'default_session')
                project = ltm_data.get('project', 'MCP Unified')
                status = ltm_data.get('status', 'ACTIVE')
                timestamp = ltm_data.get('timestamp', datetime.now().isoformat())
                
                # Insert or update
                cursor.execute("""
                    INSERT INTO ltm_memory (session_id, project, status, timestamp, data)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (session_id) DO UPDATE SET
                        project = EXCLUDED.project,
                        status = EXCLUDED.status,
                        timestamp = EXCLUDED.timestamp,
                        data = EXCLUDED.data,
                        updated_at = CURRENT_TIMESTAMP
            ***REMOVED***, (session_id, project, status, timestamp, Json(ltm_data)))
                
                print(f"✅ Synced: {file_path.name} (Session: {session_id})")
                
                # Also insert telegram bot activation as separate entry
                if 'telegram_bot_activation_2026_03_03' in ltm_data:
                    telegram_data = ltm_data['telegram_bot_activation_2026_03_03']
                    cursor.execute("""
                        INSERT INTO ltm_memory (session_id, project, status, timestamp, data)
                        VALUES (%s, %s, %s, %s, %s)
                        ON CONFLICT (session_id) DO UPDATE SET
                            project = EXCLUDED.project,
                            status = EXCLUDED.status,
                            timestamp = EXCLUDED.timestamp,
                            data = EXCLUDED.data,
                            updated_at = CURRENT_TIMESTAMP
                ***REMOVED***, (
                        'telegram_bot_activation_2026_03_03',
                        'Telegram Bot MCP',
                        telegram_data.get('status', 'ACTIVE'),
                        telegram_data.get('timestamp', datetime.now().isoformat()),
                        Json(telegram_data)
                    ))
                    print(f"✅ Telegram bot activation synced separately for {file_path.name}")
                    
                success_count += 1
            except Exception as fe:
                print(f"❌ Error processing file {file_path.name}: {fe}")
                
        conn.commit()
        return success_count > 0
        
    except Exception as e:
        print(f"❌ Database Error syncing LTM: {e}")
        conn.rollback()
        return False
    finally:
        cursor.close()
        conn.close()


def verify_sync():
***REMOVED***Verify LTM data in database"""
    conn = psycopg2.connect(**DB_CONFIG)
    cursor = conn.cursor()
    
    try:
        cursor.execute("""
            SELECT session_id, project, status, timestamp, updated_at
            FROM ltm_memory
            ORDER BY timestamp DESC
            LIMIT 5
    ***REMOVED***)
        
        rows = cursor.fetchall()
        print("\n📊 LTM Database Contents:")
        print("-" * 80)
        for row in rows:
            print(f"Session: {row[0]}")
            print(f"  Project: {row[1]}")
            print(f"  Status: {row[2]}")
            print(f"  Timestamp: {row[3]}")
            print(f"  Updated: {row[4]}")
            print("-" * 80)
        
        return len(rows) > 0
        
    except Exception as e:
        print(f"❌ Error verifying: {e}")
        return False
    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    print("🔄 Syncing LTM to PostgreSQL...")
    print("=" * 50)
    
    if sync_ltm_to_postgres():
        print("\n🔍 Verifying sync...")
        verify_sync()
        print("\n✅ LTM Sync completed successfully!")
    else:
        print("\n❌ LTM Sync failed!")
        sys.exit(1)
