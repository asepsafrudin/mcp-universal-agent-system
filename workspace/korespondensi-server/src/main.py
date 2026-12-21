import os
import sys
import argparse
import uvicorn
import asyncio
import logging

# Add parent directory to path for package imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.logging_config import setup_logging
logger = setup_logging("main")

from src.web_app import app as web_app
import src
logger.debug("src module location: %s", src.__file__)
from src.mcp_server import KorespondensiMCP

def run_web():
    """Run the FastAPI Web Application."""
    host = os.getenv("WEB_HOST", "0.0.0.0")
    port = int(os.getenv("WEB_PORT", "8082"))
    reload_env = os.getenv("UVICORN_RELOAD", "false").lower() in ("true", "1", "yes")
    logger.info("Starting PUU Universal Web Hub on http://%s:%s (reload=%s)", host, port, reload_env)
    
    src_dir = os.path.dirname(os.path.abspath(__file__))
    if reload_env:
        uvicorn.run("src.web_app:app", host=host, port=port, reload=True, reload_dirs=[src_dir])
    else:
        uvicorn.run("src.web_app:app", host=host, port=port, reload=False)

def run_mcp():
    """Run the MCP Server (stdio)."""
    mcp = KorespondensiMCP()
    asyncio.run(mcp.run())

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="PUU Universal Server & Web Hub")
    parser.add_argument("--mode", choices=["web", "mcp"], default="web", help="Mode to run (default: web)")
    
    args = parser.parse_args()
    
    if args.mode == "web":
        run_web()
    elif args.mode == "mcp":
        run_mcp()
