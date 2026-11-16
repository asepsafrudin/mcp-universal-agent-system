"""{{PROJECT_TITLE}} — Backend Service Daemon

Diproduksi secara otomatis oleh The Factory Architecture.
"""
from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(
    title="{{PROJECT_TITLE}}",
    description="Backend Service Daemon Ditjen Bina Bangda Kemendagri",
    version="1.0.0"
)

# Shared storage path via local symlink
STORAGE_DIR = Path(__file__).resolve().parent / "storage"
DB_PATH = STORAGE_DIR / "{{PROJECT_NAME}}.db"


def init_db():
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_name TEXT NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()


@app.on_event("startup")
def on_startup():
    init_db()


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "{{PROJECT_NAME}}",
        "port": {{PORT}},
        "storage_connected": STORAGE_DIR.exists()
    }


@app.get("/api/info")
def get_service_info():
    return {
        "project": "{{PROJECT_NAME}}",
        "title": "{{PROJECT_TITLE}}",
        "archetype": "service-fastapi-py",
        "port": {{PORT}},
        "version": "1.0.0"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port={{PORT}}, reload=False)
