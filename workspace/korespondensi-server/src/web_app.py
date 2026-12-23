import asyncio
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from .database import check_db_health
from .logging_config import setup_logging
from .routers import dashboard, surat, arsip, admin, webhook, master_istilah, disposisi, clusters, srikandi, produk_hukum

logger = setup_logging("web_app")
app = FastAPI(title="PUU Universal Web Hub API")

_default_origins = "http://localhost:3005,http://127.0.0.1:3005,http://localhost:8082,http://127.0.0.1:8082"
_cors_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ALLOWED_ORIGINS", _default_origins).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Admin-Key"],
)

# Setup static files for backend assets or built frontend
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")

# Kanal publik (materi "keluar") — disajikan read-only agar dapat dibaca dari luar WSL.
PUBLIC_DIR = os.environ.get("MCP_PUBLIC_DIR", "/home/aseps/MCP/public")
if os.path.isdir(PUBLIC_DIR):
    app.mount("/public", StaticFiles(directory=PUBLIC_DIR, html=True), name="public")
    logger.info("Kanal publik disajikan di /public -> %s", PUBLIC_DIR)

# Include Routers
app.include_router(dashboard.router)
app.include_router(surat.router)
app.include_router(disposisi.router)
app.include_router(arsip.router)
app.include_router(admin.router)
app.include_router(webhook.router)
app.include_router(master_istilah.router)
app.include_router(clusters.router)
app.include_router(srikandi.router)
app.include_router(produk_hukum.router)

@app.get("/api/health")
async def api_health():
    db_status = await asyncio.to_thread(check_db_health)
    return {
        "status": "online" if db_status.get("ok") else "degraded",
        "database": db_status,
    }
