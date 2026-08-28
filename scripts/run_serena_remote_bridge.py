#!/usr/bin/env python3
"""
Lightweight Remote Bridge for Serena MCP Server on Google Colab (SSE Transport).
Proxies standard IO from Antigravity IDE / Cline to https://serena.supd2.net/sse.
Consumes <15 MB RAM, offloading all heavy Language Servers to Colab GPU.
"""
import asyncio
import os
import sys
from mcp.client.sse import sse_client
from mcp.server.stdio import stdio_server

SERENA_REMOTE_URL = os.getenv("SERENA_REMOTE_URL", "https://serena.supd2.net/sse")


async def main():
    headers = {
        "User-Agent": "Antigravity-Serena-Bridge/1.0",
        "Accept": "text/event-stream",
    }

    try:
        async with sse_client(SERENA_REMOTE_URL, headers=headers) as (read_sse, write_sse):
            async with stdio_server() as (read_stdio, write_stdio):

                async def forward_to_sse(reader, writer):
                    try:
                        async for message in reader:
                            await writer.send(message)
                    except Exception as e:
                        print(f"[Bridge Error Stdio->SSE]: {e}", file=sys.stderr)

                async def forward_to_stdio(reader, writer):
                    try:
                        async for message in reader:
                            await writer.send(message)
                    except Exception as e:
                        print(f"[Bridge Error SSE->Stdio]: {e}", file=sys.stderr)

                await asyncio.gather(
                    forward_to_sse(read_stdio, write_sse),
                    forward_to_stdio(read_sse, write_stdio),
                )
    except Exception as e:
        print(f"Failed to connect to remote Serena MCP ({SERENA_REMOTE_URL}): {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
