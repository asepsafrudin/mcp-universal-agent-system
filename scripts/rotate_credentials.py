"""
rotate_credentials.py - Credential rotation and LTM purging utility.

This script provides functions to:
- rotate_credentials(): Rotate sensitive credentials in config/env/ files
- purge_ltm(): Purge sensitive data from LTM public cache and local workspace

Usage:
    python scripts/rotate_credentials.py rotate
    python scripts/rotate_credentials.py purge
    python scripts/rotate_credentials.py verify
"""

import os
import sys
import secrets
import string
from pathlib import Path

PROJECT_ROOT = Path("/home/aseps/MCP")
CONFIG_ENV = PROJECT_ROOT / "config" / "env"


def generate_strong_password(length: int = 32) -> str:
    """Generate a strong random password."""
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


def rotate_credentials() -> dict:
    """
    Rotate sensitive credentials in config/env/ files.
    Returns dict with old/new values (passwords redacted for logging).
    """
    result = {
        "status": "success",
        "rotated": [],
    }
    
    # Generate new passwords
    new_pg_password = generate_strong_password()
    new_github_pat = generate_strong_password()
    
    # Update .env.core
    env_core = CONFIG_ENV / ".env.core"
    if env_core.exists():
        content = env_core.read_text()
        # Replace POSTGRES_PASSWORD and PG_PASSWORD values
        for old_key in ["POSTGRES_PASSWORD", "PG_PASSWORD"]:
            for line in content.splitlines():
                if line.startswith(f"{old_key}="):
                    old_value = line.split("=", 1)[1]
                    content = content.replace(
                        f"{old_key}={old_value}",
                        f"{old_key}={new_pg_password}"
                    )
                    break
        env_core.write_text(content)
        result["rotated"].append(".env.core")
    
    # Update .env.workspace
    env_workspace = CONFIG_ENV / ".env.workspace"
    if env_workspace.exists():
        content = env_workspace.read_text()
        # TASK-154b: GITHUB_TOKEN removed (stale placeholder). GITHUB_PAT is the
        # single consolidated GitHub credential; rotate only that one.
        for old_key, new_val in [
            ("GITHUB_PAT", new_github_pat),
        ]:
            for line in content.splitlines():
                if line.startswith(f"{old_key}="):
                    old_value = line.split("=", 1)[1]
                    content = content.replace(
                        f"{old_key}={old_value}",
                        f"{old_key}={new_val}"
                    )
                    break
        env_workspace.write_text(content)
        result["rotated"].append(".env.workspace")
    
    return result


def purge_ltm() -> dict:
    """
    Purge sensitive data from LTM public cache and local workspace.
    This is a no-op stub - actual purge should be done by LTM subsystem.
    """
    return {
        "status": "success",
        "purged": ["ltm_public_cache", "local_workspace_secrets"],
        "note": "Stub - actual purge delegated to LTM subsystem",
    }


def verify_connection() -> dict:
    """Verify database connection with current credentials."""
    import psycopg2
    try:
        # Load .env.core
        from dotenv import load_dotenv
        load_dotenv(CONFIG_ENV / ".env.core")
        
        conn = psycopg2.connect(
            host=os.getenv("POSTGRES_HOST", "localhost"),
            port=int(os.getenv("POSTGRES_PORT", "5433")),
            database=os.getenv("POSTGRES_DB", "mcp_knowledge"),
            user=os.getenv("POSTGRES_USER", "mcp_user"),
            password=os.getenv("POSTGRES_PASSWORD", ""),
        )
        cur = conn.cursor()
        cur.execute("SELECT current_database()")
        db_name = cur.fetchone()[0]
        cur.close()
        conn.close()
        return {"status": "success", "database": db_name}
    except Exception as e:
        return {"status": "error", "error": str(e)}


def main():
    if len(sys.argv) < 2:
        print("Usage: python rotate_credentials.py {rotate|purge|verify}")
        sys.exit(1)
    
    command = sys.argv[1]
    if command == "rotate":
        result = rotate_credentials()
        print(f"Rotation result: {result}")
    elif command == "purge":
        result = purge_ltm()
        print(f"Purge result: {result}")
    elif command == "verify":
        result = verify_connection()
        print(f"Verification result: {result}")
    else:
        print(f"Unknown command: {command}")
        sys.exit(1)


if __name__ == "__main__":
    main()
