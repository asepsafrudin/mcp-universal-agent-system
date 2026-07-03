import asyncio
import sys
import os
from dotenv import load_dotenv
from mcp.client.sse import sse_client
from mcp.server.stdio import stdio_server

async def main():
    # Load .env file automatically
    env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env')
    load_dotenv(dotenv_path=env_path)
    
    # Ambil API token dari environment variable atau hardcode di sini
    api_token = os.environ.get("CLOUDFLARE_API_TOKEN")
    
    if not api_token or api_token == "YOUR_CLOUDFLARE_API_TOKEN_HERE":
        print("Error: CLOUDFLARE_API_TOKEN belum di-set!", file=sys.stderr)
        sys.exit(1)

    headers = {
        "Authorization": f"Bearer {api_token}"
    }

    url = "https://mcp.cloudflare.com/mcp?codemode=false"
    
    try:
        async with sse_client(url, headers=headers) as (read_sse, write_sse):
            async with stdio_server() as (read_stdio, write_stdio):
                
                async def forward(reader, writer):
            ***REMOVED***
                        async for message in reader:
                            await writer.send(message)
                    except Exception as e:
                        # Log error ke stderr agar tidak mengganggu stdout (JSON-RPC)
                        print(f"Proxy forwarding error: {e}", file=sys.stderr)

                # Jalankan dua arah (stdio -> sse, sse -> stdio) secara paralel
                await asyncio.gather(
                    forward(read_stdio, write_sse),
                    forward(read_sse, write_stdio)
                )
    except Exception as e:
        print(f"Failed to connect to Cloudflare MCP: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())
