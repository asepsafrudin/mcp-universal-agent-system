#!/usr/bin/env python3
"""Indeksasi korpus knowledge malam + laporan WhatsApp (TASK-344 Fase 1).

Dijalankan cron 20:00 WIB. Alur:
1. Kunci proses (lock file) agar tidak ada dua eksekusi paralel.
2. Jalankan ``scripts/ops/index_knowledge_corpora.py`` untuk korpus yang belum
   terindeks (incremental: berkas tak berubah dilewati via file_hash).
3. Baca laporan JSON terbaru, susun pesan ringkas, kirim via gateway Baileys
   (``/api/send``) lewat ``scripts/satria_notifier.py`` (kanal resmi repo).
4. Bila gateway mati, pesan tetap disimpan ke ``storage/reports/`` dan status
   ditandai ``WA_GAGAL`` (tidak menutupi kegagalan).

Pemakaian:
    python3 scripts/ops/nightly_knowledge_index_wa.py --dry-run
    python3 scripts/ops/nightly_knowledge_index_wa.py --skip-index --test-wa
    python3 scripts/ops/nightly_knowledge_index_wa.py
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

PYTHON = str(BASE / ".venv" / "bin" / "python")
RUNNER = str(BASE / "scripts" / "ops" / "index_knowledge_corpora.py")
REPORT_DIR = BASE / "storage" / "reports"
LOG_DIR = BASE / "logs"
LOCK_PATH = BASE / "storage" / "state" / "knowledge-index-nightly.lock"

# Fallback bila manifest `config/knowledge-namespaces.json` tidak dapat dibaca.
DEFAULT_CORPORA = (
    "shared_docs_platform",
    "shared_tech_servers",
    "shared_tech_shared",
    "shared_tech_scripts",
    "shared_skills_agents",
    "shared_tasks_registry",
    "shared_infra_platform",
    "puu:dashtu:app",
    "puu:sipdades:app",
    "puu:evaluasi-uu23:toolkit",
    "ghs:keuangan:app",
    "puu:korespondensi:app",
    "puu:satria:bot",
)

EXCLUDED_NIGHTLY_CORPORA = frozenset({"shared_config_contracts", "shared_archive_legacy"})
ACTIVE_NIGHTLY_STATUSES = frozenset({"aktif-kanonik", "aktif-terintegrasi-eksternal"})


def _corpus_root_exists(item: dict) -> bool:
    """True bila root korpus tidak disetel atau direktorinya benar-benar ada di disk."""
    root = str(item.get("root") or "").strip()
    if not root:
        return True
    root_path = Path(root)
    if not root_path.is_absolute():
        root_path = BASE / root_path
    return root_path.is_dir()


def select_nightly_corpora() -> list[str]:
    """Ambil daftar korpus aktif dari SSOT config/knowledge-namespaces.json."""
    try:
        from shared import knowledge_namespace as kb_namespace

        registered = kb_namespace.registry(force=True)
        selected: list[str] = []
        for name, item in registered.items():
            if (
                name in EXCLUDED_NIGHTLY_CORPORA
                or item.get("scope") == "archive"
                or item.get("status") not in ACTIVE_NIGHTLY_STATUSES
            ):
                continue
            if not _corpus_root_exists(item):
                _log(
                    f"lewati korpus {name}: direktori root tidak ditemukan "
                    f"({item.get('root')})"
                )
                continue
            selected.append(name)
        if selected:
            return selected
    except Exception as exc:  # noqa: BLE001 - fallback aman ke DEFAULT_CORPORA
        _log(f"gagal memuat manifest korpus ({exc}); memakai DEFAULT_CORPORA")
    return list(DEFAULT_CORPORA)

DEFAULT_RECIPIENT = os.getenv("MCP_ALERT_PHONE", "+6285717223889")
MAX_WA_CHARS = 4000
PENDING_PATH = BASE / "storage" / "state" / "knowledge-index-wa-pending.json"
DEFAULT_WINDOW = os.getenv("WA_SEND_WINDOW", "07:00-21:00")


def _now_wib() -> datetime:
    return datetime.now(timezone(timedelta(hours=7)))


def _log(message: str) -> None:
    print(f"[{_now_wib():%Y-%m-%d %H:%M:%S}] {message}", flush=True)


def _jid(phone: str) -> str:
    """Normalisasi nomor Indonesia ke JID WhatsApp (validasi E.164 lokal).

    Nomor Indonesia: ``62`` + nomor seluler berawalan ``8`` dengan total
    11–13 digit (mis. 6285717223889). Nomor di luar rentang itu ditolak agar
    laporan tidak terkirim ke penerima yang salah.
    """
    digits = "".join(ch for ch in phone if ch.isdigit())
    if digits.startswith("0"):
        digits = "62" + digits[1:]
    elif not digits.startswith("62"):
        digits = "62" + digits
    if not digits.startswith("628") or not 11 <= len(digits) <= 13:
        raise ValueError(
            f"nomor '{phone}' tidak valid untuk Indonesia "
            f"(harus 62 + 8xx, total 11-13 digit; hasil normalisasi: {digits} [{len(digits)} digit])"
        )
    return f"{digits}@s.whatsapp.net"


class _Lock:
    """Lock sederhana berbasis berkas (fail-closed bila masih dipegang)."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def __enter__(self) -> bool:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists():
            try:
                pid = int(self.path.read_text(encoding="utf-8").strip() or "0")
            except (OSError, ValueError):
                pid = 0
            if pid and Path(f"/proc/{pid}").exists():
                return False
        self.path.write_text(str(os.getpid()), encoding="utf-8")
        return True

    def __exit__(self, *exc) -> None:
        try:
            self.path.unlink()
        except OSError:
            pass


def within_send_window(now: datetime | None = None) -> bool:
    """True bila waktu sekarang berada di jendela kirim WhatsApp (anti-blokir).

    Jendela dibaca dari ``WA_SEND_WINDOW`` (default ``07:00-21:00``).
    """
    current = (now or _now_wib()).time()
    try:
        start_text, end_text = DEFAULT_WINDOW.split("-", 1)
        start_h, start_m = (int(x) for x in start_text.strip().split(":"))
        end_h, end_m = (int(x) for x in end_text.strip().split(":"))
    except ValueError:
        return True
    start = current.replace(hour=start_h, minute=start_m, second=0, microsecond=0)
    end = current.replace(hour=end_h, minute=end_m, second=0, microsecond=0)
    return start <= current < end


def save_pending(message: str, recipient: str) -> Path:
    """Simpan laporan untuk dikirim saat jendela kirim berikutnya.

    Laporan yang belum terkirim **tidak ditimpa**: pesan baru digabung dan
    jumlah tertunda dicatat, sehingga kegagalan kirim beruntun tidak
    menghilangkan laporan lama.
    """
    PENDING_PATH.parent.mkdir(parents=True, exist_ok=True)

    existing: dict = {}
    if PENDING_PATH.exists():
        try:
            existing = json.loads(PENDING_PATH.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            existing = {}

    previous = [m for m in (existing.get("messages") or []) if isinstance(m, str) and m]
    if not previous and existing.get("message"):
        previous = [str(existing["message"])]
    messages = [*previous[-4:], message]

    body = messages[-1]
    if len(messages) > 1:
        body = (
            f"⚠️ {len(messages) - 1} laporan sebelumnya belum terkirim; "
            f"berikut laporan terbaru.\n\n{body}"
        )
    if len(body) > MAX_WA_CHARS:
        body = body[: MAX_WA_CHARS - 20] + "\n…(dipotong)"

    payload = {
        "created_at": existing.get("created_at") or _now_wib().isoformat(),
        "updated_at": _now_wib().isoformat(),
        "pending_count": len(messages),
        "recipient": recipient,
        "window": DEFAULT_WINDOW,
        "message": body,
        "messages": messages,
    }
    PENDING_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return PENDING_PATH


def send_pending(recipient: str) -> int:
    """Kirim laporan tertunda (dipanggil cron pagi)."""
    if not PENDING_PATH.exists():
        _log("tidak ada laporan tertunda")
        return 0
    if not within_send_window():
        _log(f"di luar jendela kirim {DEFAULT_WINDOW}; laporan tetap tertunda")
        return 1
    payload = json.loads(PENDING_PATH.read_text(encoding="utf-8"))
    message = payload.get("message", "")
    target = payload.get("recipient") or recipient
    if not message:
        _log("payload tertunda tanpa pesan; berkas dihapus")
        PENDING_PATH.unlink(missing_ok=True)
        return 0
    if not send_whatsapp(message, target):
        _log("pengiriman laporan tertunda gagal; berkas dipertahankan")
        return 1
    PENDING_PATH.unlink(missing_ok=True)
    _log("laporan tertunda terkirim dan antrean dibersihkan")
    return 0


def run_index(corpora: list[str], timeout_seconds: int) -> int:
    command = [PYTHON, RUNNER, *corpora]
    _log("menjalankan: " + " ".join(command))
    started = time.time()
    try:
        process = subprocess.run(command, cwd=str(BASE), timeout=timeout_seconds)
    except subprocess.TimeoutExpired:
        _log(f"TIMEOUT setelah {timeout_seconds}s; proses indeksasi dihentikan")
        return 124
    _log(f"indeksasi selesai exit={process.returncode} dalam {time.time() - started:.0f}s")
    return process.returncode


def latest_report(since: float) -> Path | None:
    candidates = [
        Path(path)
        for path in glob.glob(str(REPORT_DIR / "knowledge-index-fase1-*.json"))
        if Path(path).stat().st_mtime >= since - 5
    ]
    return max(candidates, key=lambda p: p.stat().st_mtime) if candidates else None


def _anomaly_labels(report: dict) -> list[str]:
    """Label anomali untuk pesan WA (menerima report v1 maupun v2)."""
    labels: list[str] = []
    items = report.get("anomalies")
    if isinstance(items, list):
        for item in items:
            if isinstance(item, dict) and item.get("namespace"):
                label = str(item["namespace"])
                delta = item.get("chunk_delta")
                if isinstance(delta, int):
                    label += f" ({delta:+d})"
                labels.append(label)
            elif isinstance(item, str):
                labels.append(item)
    if labels:
        return labels
    for item in report.get("results") or []:
        if isinstance(item, dict) and item.get("anomaly"):
            labels.append(str(item.get("namespace")))
    return labels


def build_message(report: dict) -> str:
    totals = report.get("totals", {})
    failed = report.get("failed") or []
    results = report.get("results", [])
    minutes = (totals.get("seconds") or 0) / 60
    status = "✅ PASS semua" if not failed else f"⚠️ GAGAL: {', '.join(failed)}"

    lines = [
        "🧠 *KNOWLEDGE INDEX — LAPORAN MALAM*",
        f"{_now_wib():%d %b %Y, %H:%M} WIB",
        "",
        f"Status: {status} ({len(results) - len(failed)}/{len(results)} korpus)",
        f"• Berkas terindeks: {totals.get('files_indexed', 0)}",
        f"• Chunk: {totals.get('chunks', 0)} · embedding {totals.get('embedded_chunks', 0)}",
        f"• Error berkas: {totals.get('files_errors', 0)}",
        f"• Durasi: {minutes:.0f} menit",
    ]

    # TASK-352 Fase A/D: metrik delta & penanda anomali (maks 2 baris tambahan).
    delta = totals.get("chunk_delta")
    if isinstance(delta, int):
        changed = totals.get("corpora_with_changes")
        suffix = f" ({changed} korpus berubah)" if isinstance(changed, int) else ""
        lines.append(f"• Δ chunk: {delta:+d}{suffix}")

    files_deleted = totals.get("files_deleted")
    if isinstance(files_deleted, int) and files_deleted > 0:
        lines.append(f"• Berkas terhapus terdeteksi: {files_deleted}")

    anomalies = _anomaly_labels(report)
    if anomalies:
        shown = ", ".join(anomalies[:3])
        extra = f" +{len(anomalies) - 3} lain" if len(anomalies) > 3 else ""
        lines.append(f"⚠️ Anomali chunk: {shown}{extra}")

    lines += ["", "Rincian:"]
    for item in results:
        gate = item.get("gate", "?")
        lines.append(
            f"• {item.get('namespace')} — {gate} · {item.get('chunk_count', 0)} chunk"
            f" · {item.get('files_errors', 0)} error"
        )
    lines += ["", "_Laporan JSON: storage/reports/_"]
    message = "\n".join(lines)
    if len(message) > MAX_WA_CHARS:
        message = message[: MAX_WA_CHARS - 20] + "\n…(dipotong)"
    return message


def send_whatsapp(message: str, recipient: str, attempts: int = 3) -> bool:
    try:
        from scripts.satria_notifier import send_satria_message
    except Exception as exc:  # noqa: BLE001 - klien WA opsional
        _log(f"notifier tidak tersedia: {exc}")
        return False

    jid = _jid(recipient)
    for attempt in range(1, attempts + 1):
        try:
            if send_satria_message(message, recipient_jid=jid):
                _log(f"WhatsApp terkirim ke {jid} (percobaan {attempt})")
                return True
            _log(f"WhatsApp gagal (percobaan {attempt}/{attempts})")
        except Exception as exc:  # noqa: BLE001 - gateway bisa mati
            _log(f"WhatsApp error (percobaan {attempt}/{attempts}): {exc}")
        time.sleep(min(30 * attempt, 60))
    return False


def save_unsent(message: str) -> Path:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    path = REPORT_DIR / f"knowledge-index-wa-unsent-{_now_wib():%Y%m%d-%H%M%S}.md"
    path.write_text(message + "\n", encoding="utf-8")
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpora", nargs="*", help="override daftar korpus")
    parser.add_argument("--dry-run", action="store_true", help="tampilkan rencana + pesan")
    parser.add_argument("--skip-index", action="store_true", help="pakai laporan terakhir, tanpa indeksasi")
    parser.add_argument("--test-wa", action="store_true", help="kirim pesan uji ke penerima")
    parser.add_argument("--send-pending", action="store_true", help="kirim laporan tertunda (cron pagi)")
    parser.add_argument("--recipient", default=DEFAULT_RECIPIENT, help="nomor tujuan (default MCP_ALERT_PHONE)")
    parser.add_argument("--timeout", type=int, default=9000, help="batas waktu indeksasi (detik)")
    args = parser.parse_args()

    corpora = list(args.corpora) if args.corpora else select_nightly_corpora()
    _log(f"korpus: {len(corpora)} -> {', '.join(corpora)}")
    try:
        recipient_jid = _jid(args.recipient)
    except ValueError as exc:
        _log(f"PENERIMA TIDAK VALID: {exc}")
        return 2
    _log(f"penerima WhatsApp: {recipient_jid}")

    if args.dry_run:
        for name in corpora:
            _log(f"  [rencana] {name}")
        _log(f"jendela kirim: {DEFAULT_WINDOW} (sekarang {'di dalam' if within_send_window() else 'di luar'} jendela)")
        _log("dry-run selesai (tidak ada indeksasi/pengiriman)")
        return 0

    if args.send_pending:
        return send_pending(args.recipient)

    started = time.time()
    with _Lock(LOCK_PATH) as acquired:
        if not acquired:
            _log(f"LOCK aktif ({LOCK_PATH}); eksekusi lain masih berjalan -> keluar")
            return 75

        if args.test_wa:
            if not within_send_window():
                _log(f"di luar jendela kirim {DEFAULT_WINDOW}; uji WA dibatalkan")
                return 1
            ok = send_whatsapp(
                f"🧪 *UJI KANAL* — {_now_wib():%d %b %Y %H:%M} WIB\n"
                "Job indeksasi knowledge malam berhasil terpasang dan kanal ini aktif.",
                args.recipient,
            )
            return 0 if ok else 1

        exit_code = 0 if args.skip_index else run_index(corpora, args.timeout)
        report_path = latest_report(started)

        if report_path is None:
            report = {
                "totals": {"files_indexed": 0, "chunks": 0, "embedded_chunks": 0, "files_errors": 0, "seconds": 0},
                "failed": ["tidak ada laporan dihasilkan"],
                "results": [],
            }
            _log("laporan JSON tidak ditemukan; pesan akan melaporkan kegagalan")
        else:
            report = json.loads(report_path.read_text(encoding="utf-8"))
            _log(f"laporan: {report_path}")

        message = build_message(report)
        status = "PASS" if (exit_code == 0 and not report.get("failed")) else "GAGAL"

        if not within_send_window():
            pending = save_pending(message, args.recipient)
            _log(
                f"selesai di luar jendela kirim {DEFAULT_WINDOW}; laporan diantrekan "
                f"ke {pending} (dikirim cron 07:05)"
            )
            _log(f"status akhir: {status} | wa=terantre")
            return 0 if status == "PASS" else 1

        sent = send_whatsapp(message, args.recipient)
        if not sent:
            fallback = save_unsent(message)
            _log(f"WA_GAGAL — pesan disimpan untuk kirim manual: {fallback}")

        _log(f"status akhir: {status} | wa={'terkirim' if sent else 'GAGAL'}")
        return 0 if status == "PASS" and sent else 1


if __name__ == "__main__":
    raise SystemExit(main())
