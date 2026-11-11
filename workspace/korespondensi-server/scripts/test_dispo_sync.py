#!/usr/bin/env python3
import sys
sys.path.insert(0, '/home/aseps/MCP/workspace/korespondensi-server')
import asyncio
from src.routers.disposisi import sync_lembar_disposisi

async def main():
    try:
        res = await sync_lembar_disposisi()
        print("SYNC RESULT:", res)
    except Exception as e:
        import traceback
        traceback.print_exc()

asyncio.run(main())
