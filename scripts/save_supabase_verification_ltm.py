import asyncio
import json
import os
import sys
from datetime import datetime

PROJECT_ROOT = "/home/aseps/MCP/mcp-unified"
sys.path.insert(0, PROJECT_ROOT)

from memory.longterm import memory_save, pool

async def main():
    try:
        await pool.open()
        
        experience = {
            "task": "Supabase Connection Verification and yolo_datasets Schema Validation",
            "accomplishments": [
                "Configured a new Supabase project variant 'anotasi-dataset-yolo' in .env using the project ID 'gjrvpaxjjomngwddqutj'.",
                "Created and validated /home/aseps/MCP/scratch/test_supabase_conn.py to test both HTTPS REST API and direct PostgreSQL database connections.",
                "Diagnosed that direct PostgreSQL connection (port 5432) to 'db.gjrvpaxjjomngwddqutj.supabase.co' is IPv6-only, which failed with 'Network is unreachable' in WSL.",
                "Resolved the connection issue by routing through Supabase AWS Connection Pooler 'aws-1-ap-northeast-1.pooler.supabase.com' on port 6543 using the username format 'postgres.gjrvpaxjjomngwddqutj'.",
                "Verified that the table 'yolo_datasets' exists in the public schema and successfully retrieved 11 newly inserted dataset rows via the connection pooler.",
                "Completed TASK-046 in tasks_manifest.json and tasks/active/TASK-046-verify-supabase-yolo-datasets.md."
            ],
            "status": "Supabase connection and yolo_datasets table fully verified and functional",
            "timestamp": datetime.now().isoformat()
        }
        
        from typing import Any
        mem_save: Any = memory_save
        
        result = await mem_save(
            key="experience_supabase_yolo_verification_20260525",
            content=json.dumps(experience, indent=2),
            namespace="mcp-unified",
            metadata={
                "type": "operational_report",
                "tags": ["supabase", "yolo_datasets", "ltm", "database", "connection_pooler", "verification"],
                "author": "Antigravity AI (Lead Agent)"
            }
        )
        print(f"✅ Supabase verification progress successfully saved to LTM: {result}")
        
    except Exception as e:
        print(f"❌ Error saving progress: {e}")
    finally:
        await pool.close()

if __name__ == "__main__":
    asyncio.run(main())
