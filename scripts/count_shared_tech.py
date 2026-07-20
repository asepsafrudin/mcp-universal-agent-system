import asyncio
import sys
import os

MCP_DIR = "/home/aseps/MCP"
sys.path.insert(0, f"{MCP_DIR}/core/mcp-unified")
sys.path.insert(0, MCP_DIR)

from dotenv import load_dotenv
load_dotenv(f"{MCP_DIR}/.env")

from knowledge.stores.pgvector import PGVectorStore

async def count_shared_tech():
    store = PGVectorStore()
    await store.initialize()
    async with store._pool.acquire() as conn:
        count = await conn.fetchval("SELECT count(*) FROM knowledge_documents WHERE namespace = 'shared_tech'")
        print(f"Total documents in shared_tech namespace: {count}")
    await store.close()

if __name__ == "__main__":
    asyncio.run(count_shared_tech())
