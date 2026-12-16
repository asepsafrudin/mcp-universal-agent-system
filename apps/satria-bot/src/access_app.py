"""Service akses web UU 23 (TASK-273) — FastAPI terpisah di 8106.

Menjalankan router `/api/v1/access/*` tanpa menyentuh service Satria produksi
(8105) yang dikelola system-level.
"""

from fastapi import FastAPI

from routers.access import router

app = FastAPI(
    title="Evaluasi UU 23 — Access API",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)
app.include_router(router)


@app.get("/health")
def health():
    return {"status": "ok"}
