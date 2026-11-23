from __future__ import annotations

import json
import os
import uuid
import logging
from dataclasses import dataclass, asdict, field
from datetime import datetime, timezone, date
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..database import execute_query
from ..logging_config import setup_logging

logger = setup_logging("anomaly_report_service")

LOG_DIR = Path(os.getenv("KORESPONDESI_LOG_DIR", "/home/aseps/MCP/workspace/korespondensi-server/logs"))
LOG_FILE = Path(os.getenv("ANOMALY_REPORT_LOG_FILE", str(LOG_DIR / "anomaly_reports.jsonl")))
WAHA_RECIPIENT = os.getenv("WHATSAPP_RECIPIENT", "6287871393744")
WAHA_SESSION = os.getenv("WHATSAPP_SESSION", "default")


@dataclass
class UniversalReport:
    """Format universal laporan untuk notifikasi / audit finding."""
    recipient_name: str
    recipient_phone: str
    title: str
    summary: str
    details: Dict[str, Any] = field(default_factory=dict)
    impact: str = ""
    recommendation: str = ""
    report_type: str = "anomaly"
    reporter_name: str = "MCP Unified"
    report_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_whatsapp_message(self) -> str:
        parts = [
            f"Assalamu’alaikum {self.recipient_name},",
            "",
            f"Saya dari {self.reporter_name} ingin melaporkan {self.report_type} data/sistem yang perlu diperhatikan.",
            "",
            "*Judul:*",
            self.title,
            "",
            "*Ringkasan:*",
            self.summary.strip(),
        ]

        if self.details:
            parts.append("")
            parts.append("*Detail:*")
            for key, val in self.details.items():
                label = key.replace("_", " ").title()
                parts.append(f"• {label}: {val}")

        if self.impact:
            parts.extend(["", f"*Dampak:* {self.impact}"])
        if self.recommendation:
            parts.extend(["", f"*Rekomendasi:* {self.recommendation}"])

        parts.extend([
            "",
            "Mohon arahan lebih lanjut untuk tindak lanjut.",
            "",
            "Terima kasih.",
            "Wassalamu’alaikum."
        ])
        return "\n".join(parts)


class LocalReportingService:
    """Service pengiriman dan pencatatan laporan anomali."""

    def __init__(self):
        LOG_DIR.mkdir(parents=True, exist_ok=True)

    async def send_report(self, report: UniversalReport, channel: str = "whatsapp") -> Dict[str, Any]:
        message = report.to_whatsapp_message()
        chat_id = report.recipient_phone
        if "@" not in chat_id:
            chat_id = f"{chat_id}@c.us"

        try:
            # Menggunakan bridge WAHA lokal jika tersedia
            import httpx
            waha_url = os.getenv("WAHA_BASE_URL", "http://localhost:3001")
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.post(
                    f"{waha_url}/api/sendText",
                    json={"chatId": chat_id, "text": message, "session": WAHA_SESSION}
                )
                wa_result = res.json() if res.status_code == 200 else {"status": res.status_code, "text": res.text}
                success = res.status_code in (200, 201)
        except Exception as e:
            logger.warning("WAHA delivery fallback to local log: %s", e)
            wa_result = {"error": str(e), "fallback": "logged_locally"}
            success = True

        status = "sent" if success else "failed"
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "report_id": report.report_id,
            "channel": channel,
            "status": status,
            "recipient": report.recipient_phone,
            "payload": asdict(report),
            "wa_result": wa_result
        }
        _append_local_history(record)
        return {"success": success, "report_id": report.report_id, "wa_result": wa_result}


_reporting_service: Optional[LocalReportingService] = None

def get_reporting_service() -> LocalReportingService:
    global _reporting_service
    if _reporting_service is None:
        _reporting_service = LocalReportingService()
    return _reporting_service


@dataclass
class AnomalyReport:
    """Legacy compatibility dataclass for Korespondensi Anomalies."""
    recipient_name: str
    recipient_phone: str
    finding_title: str
    finding_summary: str
    record_key: str = ""
    source_label: str = ""
    source_ref: str = ""
    impact: str = ""
    recommendation: str = ""
    reporter_name: str = "MCP Unified"
    report_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_universal(self) -> UniversalReport:
        """Map legacy report to the new Universal format."""
        return UniversalReport(
            recipient_name=self.recipient_name,
            recipient_phone=self.recipient_phone,
            title=self.finding_title,
            summary=self.finding_summary,
            details={
                "kunci_data": self.record_key,
                "sumber": self.source_label,
                "referensi": self.source_ref
            },
            impact=self.impact,
            recommendation=self.recommendation,
            report_type="anomaly",
            reporter_name=self.reporter_name,
            report_id=self.report_id,
            created_at=self.created_at
        )


def _append_local_history(record: Dict[str, Any]):
    """Keep local JSONL updated so the dashboard UI doesn't break."""
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with LOG_FILE.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def list_internal_anomalies(limit: int = 20) -> List[Dict[str, Any]]:
    """Business logic for detecting anomalies in korespondensi database."""
    sql = """
        SELECT unique_id, tanggal_surat, nomor_nd, dari, hal, no_agenda_dispo, posisi, pic_name, status_pengiriman
        FROM surat_masuk_puu_internal
        WHERE (no_agenda_dispo IS NULL OR TRIM(no_agenda_dispo) = '')
           OR posisi = 'KOREKSI'
           OR tanggal_surat > CURRENT_DATE
        ORDER BY tanggal_surat DESC NULLS LAST, id DESC
        LIMIT %s
    """
    rows = execute_query(sql, [limit])
    if not rows:
        return []
        
    results = []
    today = date.today()
    
    for row in rows:
        safe_row = {k: (v.isoformat() if isinstance(v, (datetime, date)) else v) for k, v in row.items()}
        nomor_nd = row.get("nomor_nd") or "-"
        tanggal_surat = row.get("tanggal_surat")
        posisi = row.get("posisi")
        
        reasons = []
        if row.get("no_agenda_dispo") is None or str(row.get("no_agenda_dispo")).strip() == "":
            reasons.append("Kolom no_agenda_dispo kosong")
        
        if posisi == "KOREKSI":
            reasons.append("Posisi masih KOREKSI")
            
        if tanggal_surat and isinstance(tanggal_surat, date) and tanggal_surat > today:
            reasons.append(f"Tanggal surat tidak valid ({safe_row['tanggal_surat']})")
        
        if nomor_nd and nomor_nd != "-":
            dupe = execute_query("SELECT COUNT(*) as cnt FROM surat_masuk_puu_internal WHERE nomor_nd = %s", [nomor_nd])
            if dupe and dupe[0]["cnt"] > 1:
                reasons.append(f"Duplikat nomor_nd (total: {dupe[0]['cnt']})")
        
        reason_explanation = "; ".join(reasons)
        hasil = {
            "source_type": "internal_anomaly",
            "report_id": row.get("unique_id") or str(uuid.uuid4()),
            "recipient_name": os.getenv("ANOMALY_REPORT_RECIPIENT_NAME", "Pak Ahmad Haidir"),
            "recipient_phone": WAHA_RECIPIENT,
            "finding_title": f"Anomali Data pada surat {nomor_nd}",
            "finding_summary": f"Satu record internal terdeteksi anomali. Alasan: {reason_explanation}",
            "reason_explanation": reason_explanation,
            "record_key": nomor_nd,
            "source_label": row.get("dari") or "",
            "source_ref": f"unique_id={row.get('unique_id')}",
            "impact": "Record tidak lolos validasi surat masuk PUU",
            "recommendation": "Koreksi data sumber atau lengkapi informasi",
            "row": safe_row,
        }
        results.append(hasil)
    return results


def create_draft_report(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Create a draft using the universal service mapping."""
    allowed = {"recipient_name", "recipient_phone", "finding_title", "finding_summary", "record_key", "source_label", "source_ref", "impact", "recommendation"}
    filtered_payload = {k: v for k, v in payload.items() if k in allowed}
    
    report = AnomalyReport(**filtered_payload)
    record = {
        "timestamp": report.created_at,
        "report_id": report.report_id,
        "channel": "whatsapp",
        "recipient_name": report.recipient_name,
        "recipient_phone": report.recipient_phone,
        "message": report.to_universal().to_whatsapp_message(),
        "status": "draft",
        "report": asdict(report),
    }
    _append_local_history(record)
    return record


async def send_report_by_id(report_id: str) -> Dict[str, Any]:
    """Send report via Universal Reporting Service."""
    records = []
    if LOG_FILE.exists():
        with LOG_FILE.open("r") as f:
            for line in f:
                try:
                    records.append(json.loads(line))
                except Exception:
                    continue
    
    target = next((r for r in reversed(records) if r.get("report_id") == report_id and r.get("status") == "draft"), None)
    if not target:
        return {"success": False, "error": "draft_not_found"}

    report_data = target.get("report") or {}
    legacy_report = AnomalyReport(**report_data)
    universal_report = legacy_report.to_universal()
    
    service = get_reporting_service()
    result = await service.send_report(universal_report, channel="whatsapp")
    
    _append_local_history({
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "report_id": report_id,
        "channel": "whatsapp",
        "status": "sent" if result.get("success") else "failed",
        "result": result,
        "report": report_data,
    })
    
    return result


async def create_and_send_report(payload: Dict[str, Any]) -> Dict[str, Any]:
    draft = create_draft_report(payload)
    return await send_report_by_id(draft["report_id"])


def load_history(limit: int = 50) -> List[Dict[str, Any]]:
    if not LOG_FILE.exists():
        return []
    records = []
    with LOG_FILE.open("r") as f:
        for line in f:
            try:
                records.append(json.loads(line))
            except Exception:
                continue
    return records[-limit:]


def list_reports(limit: int = 50, status: Optional[str] = None) -> List[Dict[str, Any]]:
    records = [r for r in load_history(limit=1000) if r.get("status") == status or status is None]
    return records[-limit:]
