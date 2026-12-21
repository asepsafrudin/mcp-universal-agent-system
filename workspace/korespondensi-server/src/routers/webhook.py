from fastapi import APIRouter, Request, HTTPException, Depends
from typing import Dict, Any, List
import hmac
import os
import logging
from datetime import datetime
from ..security import require_admin_access

logger = logging.getLogger("webhook")
router = APIRouter(prefix="/api/webhook", tags=["Webhook"])

# Global state for in-memory logging and control
WEBHOOK_STATUS = {"enabled": True}
WEBHOOK_LOGS: List[Dict[str, Any]] = []
MAX_LOGS = 50


async def verify_token(request: Request):
    auth_header = request.headers.get("Authorization", "")
    expected_token = os.getenv("WEBHOOK_SECRET", "").strip()
    if not expected_token:
        logger.error("WEBHOOK_SECRET belum dikonfigurasi; permintaan webhook ditolak (fail-closed)")
        raise HTTPException(status_code=503, detail="Webhook belum dikonfigurasi")

    if not auth_header or not hmac.compare_digest(auth_header, expected_token):
        client_host = request.client.host if request.client else "unknown"
        logger.warning("Unauthorized webhook attempt from %s", client_host)
        raise HTTPException(status_code=401, detail="Unauthorized")
    return True


@router.get("/status")
async def get_webhook_status(_authorized: bool = Depends(require_admin_access)):
    """Mengembalikan status webhook dan histori log."""
    return {
        "status": WEBHOOK_STATUS,
        "logs": WEBHOOK_LOGS
    }


@router.post("/toggle")
async def toggle_webhook_status(_authorized: bool = Depends(require_admin_access)):
    """Menghidupkan atau mematikan pemrosesan webhook."""
    WEBHOOK_STATUS["enabled"] = not WEBHOOK_STATUS["enabled"]
    state_str = "Aktif" if WEBHOOK_STATUS["enabled"] else "Nonaktif"
    
    # Tambahkan log sistem tentang perubahan ini
    WEBHOOK_LOGS.insert(0, {
        "sheetName": "SISTEM",
        "timestamp": datetime.now().isoformat(),
        "newValue": f"Webhook diubah menjadi {state_str}",
        "user": "Admin",
        "isSystem": True
    })
    
    if len(WEBHOOK_LOGS) > MAX_LOGS:
        WEBHOOK_LOGS.pop()
        
    return {"message": f"Webhook processing is now {state_str}", "status": WEBHOOK_STATUS}

@router.post("/sheets-sync")
async def receive_sheets_update(payload: dict, authorized: bool = Depends(verify_token)):
    """Endpoint untuk menerima payload perubahan dari Google Apps Script."""
    logger.info(f"Received sheet update webhook: {payload}")
    
    # Simpan log ke memori (di urutan teratas)
    payload["receivedAt"] = datetime.now().isoformat()
    
    if not WEBHOOK_STATUS.get("enabled", True):
        payload["ignored"] = True
        WEBHOOK_LOGS.insert(0, payload)
        if len(WEBHOOK_LOGS) > MAX_LOGS:
            WEBHOOK_LOGS.pop()
        return {"status": "ignored", "message": "Webhook is currently disabled"}

    WEBHOOK_LOGS.insert(0, payload)
    if len(WEBHOOK_LOGS) > MAX_LOGS:
        WEBHOOK_LOGS.pop()
    
    sheet_name = payload.get("sheetName")
    row = payload.get("row")
    
    # TODO: Logika penyimpanan database nyata (PostgreSQL) dilakukan di sini
    
    return {"status": "success", "message": f"Update for {sheet_name} row {row} processed"}
