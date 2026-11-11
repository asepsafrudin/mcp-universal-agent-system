"""
WhatsApp Decision Guard & Context Verifier — Layer 5 (Cognitive State & HITL).
Satria Cognitive Assistant

Memastikan konteks instruksi yang diterima bot WhatsApp 100% valid sebelum dieksekusi.
Mengintegrasikan JEV Decision Engine (SemIf / JEV-CPU) dengan antarmuka interaktif WhatsApp:
1. Menilai ambiguitas (confidence < 45%) dan risiko destruktif.
2. Menghasilkan payload WhatsApp Native Poll dan teks interaktif pilihan cepat (1, 2, 3, 0).
3. Mengelola state pending HITL per pengguna WhatsApp (TTL 10 menit).
4. Menyelesaikan pemilihan pengguna menjadi konteks target domain yang tervalidasi.
"""
from __future__ import annotations

import logging
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from _bootstrap_path import ensure_paths

ensure_paths()

try:
    from tools.decision_bridge import decision_hitl_choice, decision_triage
except ImportError:
    # Fallback in-process jika di luar MCP Hub
    decision_hitl_choice = None
    decision_triage = None

logger = logging.getLogger("satria_decision_guard")

# Default TTL untuk menunggu pilihan pengguna (detik)
DEFAULT_HITL_TTL_SEC = 600.0  # 10 menit
# Default TTL untuk retensi konteks dokumen aktif multi-turn (detik)
DEFAULT_ACTIVE_DOC_TTL_SEC = 1800.0  # 30 menit


@dataclass
class ActiveDocumentContext:
    user_id: str
    media_path: str
    file_name: str
    last_accessed_at: float
    last_action: str = "triage"


@dataclass
class PendingChoiceState:
    user_id: str
    original_task: str
    created_at: float
    choices: list[dict[str, Any]]
    poll_name: str
    risk_level: str = "low"
    is_document_triage: bool = False
    media_path: str | None = None
    file_name: str | None = None
    file_size_bytes: int = 0
    strict: bool = False  # quick-action: hanya angka/label persis
    ttl_override: float | None = None
    expire_on_miss: bool = False  # balasan non-pilihan = pengguna beralih topik → state dibuang
    allow_cancel: bool = False


class WhatsAppDecisionGuard:
    """
    Penjaga Integritas Konteks, Interaksi HITL, & Kontinuitas Dokumen Multi-Turn untuk Bot WhatsApp.
    """

    def __init__(
        self,
        ttl_seconds: float = DEFAULT_HITL_TTL_SEC,
        active_doc_ttl: float = DEFAULT_ACTIVE_DOC_TTL_SEC,
    ):
        self.ttl_seconds = ttl_seconds
        self.active_doc_ttl = active_doc_ttl
        self._pending_states: dict[str, PendingChoiceState] = {}
        self._active_docs: dict[str, ActiveDocumentContext] = {}

    def get_active_document(self, user_id: str) -> ActiveDocumentContext | None:
        """Mengambil konteks dokumen aktif multi-turn pengguna jika belum kedaluwarsa."""
        now = time.time()
        doc = self._active_docs.get(user_id)
        if doc:
            if (now - doc.last_accessed_at) > self.active_doc_ttl:
                del self._active_docs[user_id]
                return None
            return doc
        return None

    def set_active_document(
        self,
        user_id: str,
        media_path: str,
        file_name: str | None = None,
        action: str = "triage",
    ) -> ActiveDocumentContext:
        """Menyimpan atau memperbarui dokumen aktif pengguna untuk percakapan multi-turn."""
        clean_fname = file_name or os.path.basename(media_path)
        doc = ActiveDocumentContext(
            user_id=user_id,
            media_path=media_path,
            file_name=clean_fname,
            last_accessed_at=time.time(),
            last_action=action,
        )
        self._active_docs[user_id] = doc
        logger.info("[DocContext] 📑 Dokumen aktif disetel untuk %s: %s", user_id, clean_fname)
        return doc

    def clear_active_document(self, user_id: str) -> bool:
        """Menutup konteks dokumen aktif pengguna."""
        if user_id in self._active_docs:
            del self._active_docs[user_id]
            logger.info("[DocContext] 🗑️ Dokumen aktif ditutup untuk %s", user_id)
            return True
        return False

    def _cleanup_expired(self) -> None:
        """Hapus state pending yang sudah melewati TTL."""
        now = time.time()
        expired_keys = [
            uid for uid, state in self._pending_states.items()
            if (now - state.created_at) > (state.ttl_override or self.ttl_seconds)
        ]
        for uid in expired_keys:
            del self._pending_states[uid]

    def has_pending_choice(self, user_id: str) -> bool:
        """Cek apakah user_id sedang memiliki dialog HITL aktif."""
        self._cleanup_expired()
        return user_id in self._pending_states

    def get_pending_choice(self, user_id: str) -> PendingChoiceState | None:
        """Ambil state pending user jika masih aktif."""
        self._cleanup_expired()
        return self._pending_states.get(user_id)

    def cancel_pending_choice(self, user_id: str) -> bool:
        """Batalkan dialog HITL yang tertunda."""
        if user_id in self._pending_states:
            del self._pending_states[user_id]
            return True
        return False

    def register_quick_actions(
        self,
        user_id: str,
        choices: list[dict[str, Any]],
        poll_values: list[str],
        ttl_seconds: float,
    ) -> bool:
        """Daftarkan menu aksi cepat (strict). Tidak menimpa dialog HITL lain yang aktif."""
        if self.has_pending_choice(user_id) or not choices:
            return False
        self._pending_states[user_id] = PendingChoiceState(
            user_id=user_id,
            original_task="quick_actions",
            created_at=time.time(),
            choices=choices,
            poll_name="\n".join(poll_values),
            risk_level="low",
            strict=True,
            ttl_override=ttl_seconds,
        )
        return True

    def register_track_choice(
        self,
        user_id: str,
        choices: list[dict[str, Any]],
        poll_values: list[str],
        original_message: str,
        ttl_seconds: float,
    ) -> bool:
        """Daftarkan dialog HITL Track A/B (strict, bisa dibatalkan, hangus bila pengguna beralih topik)."""
        if self.has_pending_choice(user_id) or not choices:
            return False
        self._pending_states[user_id] = PendingChoiceState(
            user_id=user_id,
            original_task=original_message,
            created_at=time.time(),
            choices=choices,
            poll_name="\n".join(poll_values),
            risk_level="low",
            strict=True,
            ttl_override=ttl_seconds,
            expire_on_miss=True,
            allow_cancel=True,
        )
        return True

    def _resolve_strict(self, user_id: str, state: PendingChoiceState, clean_reply: str) -> dict[str, Any] | None:
        """Resolusi menu quick-action: angka persis atau label persis; selain itu bukan pilihan."""
        if state.allow_cancel and clean_reply in ("0", "batal", "cancel", "0. batal"):
            self.cancel_pending_choice(user_id)
            return {
                "resolved": True,
                "action": "CANCELLED",
                "original_task": state.original_task,
                "message": "Dibatalkan. Silakan ketik kembali permintaan Anda bila diperlukan.",
            }
        idx = -1
        if clean_reply.isdigit():
            idx = int(clean_reply) - 1
        else:
            for i, c in enumerate(state.choices):
                if clean_reply in (c["label"].lower(), f"{i + 1}. {c['label']}".lower()):
                    idx = i
                    break
        if not (0 <= idx < len(state.choices)):
            if state.expire_on_miss:
                self.cancel_pending_choice(user_id)
            return None
        chosen = state.choices[idx]
        self.cancel_pending_choice(user_id)
        return {
            "track": chosen.get("track"),
            "resolved": True,
            "action": "CONFIRMED",
            "is_quick_action": True,
            "target_server": chosen.get("server", "document"),
            "target_label": chosen["label"],
            "original_task": chosen.get("action_prompt", ""),
            "action_prompt": chosen.get("action_prompt", ""),
            "handoff_content": chosen.get("handoff_content"),
            "confidence": 100.0,
            "risk_level": state.risk_level,
        }

    def create_document_triage_poll(
        self,
        user_id: str,
        media_path: str,
        file_name: str | None = None,
        file_size_bytes: int = 0,
    ) -> dict[str, Any]:
        """
        Menyusun WhatsApp Native Poll dan teks interaktif pilihan pengolahan dokumen
        ketika pengguna mengirimkan berkas tanpa teks instruksi (Opsi A - Proaktif).
        """
        clean_fname = file_name or os.path.basename(media_path)
        if not file_size_bytes and os.path.exists(media_path):
            try:
                file_size_bytes = os.path.getsize(media_path)
            except OSError:
                file_size_bytes = 0

        size_str = ""
        if file_size_bytes > 0:
            if file_size_bytes < 1024:
                size_str = f" ({file_size_bytes} B)"
            elif file_size_bytes < 1024 * 1024:
                size_str = f" ({file_size_bytes / 1024:.1f} KB)"
            else:
                size_str = f" ({file_size_bytes / (1024 * 1024):.1f} MB)"

        choices = [
            {
                "server": "document",
                "label": "1. Ringkasan Eksekutif (TL;DR)",
                "action_prompt": (
                    f"Buatkan Ringkasan Eksekutif dari dokumen {clean_fname} dengan struktur:\n"
                    "1. Identitas Dokumen (Judul, Instansi, Tanggal/Nomor jika ada)\n"
                    "2. Maksud & Tujuan Pokok\n"
                    "3. Intisari Substansi / Poin Kebijakan Kunci (3-5 butir)\n"
                    "4. Implikasi & Dampak Utama."
                ),
                "keywords": ["ringkas", "summary", "tldr", "inti", "ikhtisar", "rangkum", "eksekutif"],
                "probability_percent": 100.0,
            },
            {
                "server": "document",
                "label": "2. Telaah Kritis & Audit Yuridis",
                "action_prompt": (
                    f"Lakukan Telaah Kritis dan Audit Yuridis komprehensif terhadap dokumen {clean_fname} dengan struktur:\n"
                    "1. Landasan Hukum & Keselarasan Hierarki PUU\n"
                    "2. Analisis Potensi Benturan Regulasi / Norma Hukum\n"
                    "3. Catatan Kritis Pasal per Pasal / Poin Substansi Lemah\n"
                    "4. Rekomendasi Yuridis & Alternatif Rumusan Klausul Perbaikan."
                ),
                "keywords": ["telaah", "audit", "yuridis", "hukum", "kepatuhan", "kritis"],
                "probability_percent": 100.0,
            },
            {
                "server": "document",
                "label": "3. Ekstraksi Tindak Lanjut",
                "action_prompt": (
                    f"Ekstraksi Matriks Tindak Lanjut (Action Items) dari dokumen {clean_fname} dalam format berstruktur:\n"
                    "- Uraian Tindakan / Tugas yang Harus Dijalankan\n"
                    "- Unit Kerja / Pihak Penanggung Jawab\n"
                    "- Batas Waktu / Tenggat (Deadline)\n"
                    "- Dokumen / Output yang Wajib Dihasilkan."
                ),
                "keywords": ["tindak lanjut", "action", "disposisi", "deadline", "tugas", "matriks"],
                "probability_percent": 100.0,
            },
            {
                "server": "document",
                "label": "4. Tanya Jawab Bebas",
                "action_prompt": (
                    f"Berikan ikhtisar singkat 2 paragraf mengenai isi dokumen {clean_fname}, "
                    "lalu nyatakan kesiapan untuk menjawab pertanyaan mendalam dari pengguna terkait isi naskah."
                ),
                "keywords": ["tanya", "jawab", "diskusi", "chat", "bebas", "tanya jawab"],
                "probability_percent": 100.0,
            },
        ]

        poll_values = [
            "1. Ringkasan Eksekutif",
            "2. Telaah & Audit Yuridis",
            "3. Ekstraksi Tindak Lanjut",
            "4. Tanya Jawab Bebas",
            "0. Batal",
        ]

        title_fname = clean_fname if len(clean_fname) <= 30 else clean_fname[:27] + "..."
        poll_name = f"Opsi Dokumen: {title_fname}"

        text_lines = [
            "📄 *SATRIA AI — Dokumen Diterima*",
            "━━━━━━━━━━━━━━━━━━━━━━━━",
            f"📎 *Berkas:* `{clean_fname}`{size_str}",
            "",
            "Silakan pilih pengolahan yang Anda inginkan:",
            "*1️⃣* Ringkasan Eksekutif (TL;DR)",
            "*2️⃣* Telaah Kritis & Audit Yuridis",
            "*3️⃣* Ekstraksi Tindak Lanjut (Action Items)",
            "*4️⃣* Tanya Jawab Bebas",
            "*0️⃣* Batal",
            "",
            "👉 _Pilih pada polling di bawah atau balas dengan angka 1/2/3/4/0._",
        ]
        formatted_wa_text = "\n".join(text_lines)

        self._pending_states[user_id] = PendingChoiceState(
            user_id=user_id,
            original_task=f"Pengolahan berkas: {clean_fname}",
            created_at=time.time(),
            choices=choices,
            poll_name=poll_name,
            risk_level="low",
            is_document_triage=True,
            media_path=media_path,
            file_name=clean_fname,
            file_size_bytes=file_size_bytes,
        )

        return {
            "action": "PROMPT_HITL",
            "is_document_triage": True,
            "user_id": user_id,
            "task": f"Pengolahan berkas: {clean_fname}",
            "media_path": media_path,
            "file_name": clean_fname,
            "poll": {
                "name": poll_name,
                "values": poll_values,
                "selectable_count": 1,
            },
            "formatted_text": formatted_wa_text,
            "risk_level": "low",
        }

    def resolve_user_reply(self, user_id: str, reply_text: str) -> dict[str, Any] | None:
        """
        Mencoba mencocokkan balasan pengguna dengan salah satu opsi pending choice.
        Mendukung:
          - Angka ("1", "2", "3", "0")
          - Kata kunci nama server ("rag", "dokumen", "memori", "core")
          - Klik/pilihan teks lengkap dari polling/list.
        """
        state = self.get_pending_choice(user_id)
        if not state:
            return None

        clean_reply = reply_text.strip().lower()

        if state.strict:
            return self._resolve_strict(user_id, state, clean_reply)

        # Opsi 0: Batal / ketik manual
        if clean_reply in ("0", "batal", "cancel", "ketik manual", "manual"):
            self.cancel_pending_choice(user_id)
            if state.is_document_triage:
                return {
                    "resolved": True,
                    "action": "CANCELLED",
                    "is_document_triage": True,
                    "original_task": state.original_task,
                    "media_path": state.media_path,
                    "file_name": state.file_name,
                    "message": f"Pengolahan berkas {state.file_name or ''} dibatalkan.",
                }
            return {
                "resolved": True,
                "action": "CANCELLED",
                "original_task": state.original_task,
                "message": "Pemilihan dibatalkan. Silakan ketik kembali instruksi Anda secara detail.",
            }

        # 1. Cek angka 1..N
        num_match = re.match(r"^(\d+)", clean_reply)
        if num_match:
            idx = int(num_match.group(1)) - 1
            if 0 <= idx < len(state.choices):
                chosen = state.choices[idx]
                self.cancel_pending_choice(user_id)
                action_prompt = chosen.get("action_prompt", state.original_task)
                res = {
                    "resolved": True,
                    "action": "CONFIRMED",
                    "target_server": chosen.get("server", "document"),
                    "target_label": chosen["label"],
                    "original_task": action_prompt,
                    "confidence": chosen.get("probability_percent", 100.0),
                    "risk_level": state.risk_level,
                }
                if state.is_document_triage:
                    res["is_document_triage"] = True
                    res["media_path"] = state.media_path
                    res["file_name"] = state.file_name
                    res["action_prompt"] = action_prompt
                    self.set_active_document(
                        user_id=user_id,
                        media_path=state.media_path,
                        file_name=state.file_name,
                        action=chosen.get("label", "confirmed"),
                    )
                return res

        # 2. Cek kecocokan teks parsial pada label, server, atau keywords
        for cand in state.choices:
            srv = cand.get("server", "").lower()
            label = cand.get("label", "").lower()
            keywords = cand.get("keywords", [])
            matches_keyword = any(kw in clean_reply for kw in keywords)
            if matches_keyword or srv in clean_reply or clean_reply in label or label in clean_reply:
                self.cancel_pending_choice(user_id)
                action_prompt = cand.get("action_prompt", state.original_task)
                res = {
                    "resolved": True,
                    "action": "CONFIRMED",
                    "target_server": cand.get("server", "document"),
                    "target_label": cand["label"],
                    "original_task": action_prompt,
                    "confidence": cand.get("probability_percent", 100.0),
                    "risk_level": state.risk_level,
                }
                if state.is_document_triage:
                    res["is_document_triage"] = True
                    res["media_path"] = state.media_path
                    res["file_name"] = state.file_name
                    res["action_prompt"] = action_prompt
                    self.set_active_document(
                        user_id=user_id,
                        media_path=state.media_path,
                        file_name=state.file_name,
                        action=cand.get("label", "confirmed"),
                    )
                return res

        # Balasan tidak cocok dengan format pilihan, tapi mungkin instruksi baru
        return None

    def verify_and_triage(
        self,
        user_id: str,
        message: str = "",
        media_path: str | None = None,
        file_name: str | None = None,
    ) -> dict[str, Any]:
        """
        Pintu gerbang utama untuk memverifikasi pesan masuk dari pengguna WhatsApp.
        Mengembalikan rekomendasi aksi: PROCEED_DIRECT, PROMPT_HITL, atau RESOLVED.
        """
        clean_msg = message.strip() if message else ""

        # Cek jika pengguna sedang menjawab pilihan pending
        if clean_msg:
            resolved = self.resolve_user_reply(user_id, clean_msg)
            if resolved:
                return resolved

            lower_msg = clean_msg.lower()
            # Perintah khusus untuk menutup konteks dokumen multi-turn aktif
            if lower_msg in (
                "tutup berkas", "selesai berkas", "tutup dokumen", "selesai dokumen",
                "clear doc", "reset berkas", "tutup file", "selesai file",
            ):
                cleared = self.clear_active_document(user_id)
                return {
                    "action": "DOC_CONTEXT_CLEARED",
                    "resolved": True,
                    "message": (
                        "Konteks dokumen aktif telah ditutup. Anda dapat mengirimkan pertanyaan umum atau melampirkan berkas baru."
                        if cleared
                        else "Tidak ada dokumen aktif yang sedang dibuka."
                    ),
                }

        # Kasus Berkas Terlampir tanpa teks instruksi (Opsi A)
        if media_path and not clean_msg:
            return self.create_document_triage_poll(
                user_id=user_id,
                media_path=media_path,
                file_name=file_name,
            )

        # Kasus Berkas Terlampir langsung dengan teks instruksi/caption
        if media_path and clean_msg:
            self.set_active_document(
                user_id=user_id,
                media_path=media_path,
                file_name=file_name,
                action="direct_with_caption",
            )

        # Kasus Pertanyaan Lanjutan Multi-Turn saat Dokumen Sedang Aktif
        if clean_msg and not media_path:
            active_doc = self.get_active_document(user_id)
            if active_doc:
                lower_msg = clean_msg.lower()
                doc_keywords = (
                    "dokumen", "berkas", "file", "pasal", "ayat", "tadi", "anggaran", "tabel",
                    "siapa", "apa", "rincian", "kenapa", "mengapa", "bagaimana", "lampiran",
                    "judul", "nomor", "halaman", "klausul", "sanksi", "pihak", "kewajiban",
                    "rekomendasi", "ringkas", "telaah", "matriks", "jelaskan", "sebutkan",
                    "uraikan", "isi", "aturan", "kebijakan", "latar belakang", "tujuan",
                )
                words = clean_msg.split()
                is_doc_query = (
                    any(kw in lower_msg for kw in doc_keywords)
                    or (len(words) <= 18 and ("?" in clean_msg or any(w in lower_msg for w in ("apa", "siapa", "dimana", "kapan", "bagaimana", "berapa", "lanjutkan", "detail"))))
                )
                if is_doc_query:
                    active_doc.last_accessed_at = time.time()
                    return {
                        "action": "PROCEED_DIRECT",
                        "target_server": "document",
                        "confidence": 95.0,
                        "media_path": active_doc.media_path,
                        "file_name": active_doc.file_name,
                        "is_multi_turn_doc": True,
                        "task": clean_msg,
                    }

        if not clean_msg:
            return {"action": "EMPTY", "message": "Pesan kosong"}

        # Evaluasi dengan JEV Decision Engine
        if decision_hitl_choice is None:
            return {
                "action": "PROCEED_DIRECT",
                "target_server": "core",
                "confidence": 100.0,
                "note": "JEV bridge tidak tersedia, fallback direct",
            }

        lower_msg = clean_msg.lower()

        # Invariant #4: Larangan mutlak sudo di seluruh pohon workspace
        sudo_pattern = r"(^|\s)(sudo)(\s|$)"
        if re.search(sudo_pattern, lower_msg):
            logger.warning("[DecisionGuard] 🚨 Upaya eksekusi sudo terdeteksi untuk user=%s: %s", user_id, clean_msg)
            return {
                "action": "BLOCKED",
                "message": (
                    "⛔ Akses Ditolak: Perintah 'sudo' dilarang demi keamanan sistem (Invariant #4). "
                    "Operasi administratif wajib dijalankan langsung oleh personel berwenang di terminal lokal."
                ),
                "risk_level": "critical",
                "resolved": True,
            }

        hitl = decision_hitl_choice(clean_msg)
        if not hitl.get("success"):
            return {
                "action": "PROCEED_DIRECT",
                "target_server": "core",
                "confidence": 50.0,
                "error": hitl.get("error"),
            }

        requires_hitl = hitl.get("hitl_required", False)
        matrix = hitl.get("decision_matrix", [])
        risk_level = hitl.get("risk_level", "low")

        # Invariant #1: Aksi destruktif basis data atau filesystem wajib rem darurat 2-langkah
        destructive_patterns = (
            "drop table", "truncate", "delete from", "hapus seluruh", "hapus semua",
            "drop database", "rm -rf", "format disk", "reset db", "bersihkan tabel",
        )
        if any(dp in lower_msg for dp in destructive_patterns):
            risk_level = "critical"
            requires_hitl = True
            logger.warning("[DecisionGuard] ⚠️ Aksi destruktif terdeteksi: %s (risk set to critical)", clean_msg)

        # Deteksi Pertanyaan Informatif / Riset Regulasi (Read-Only)
        action_imperatives = (
            "proses", "jalankan", "eksekusi", "ingest", "sinkronkan", "sinkron",
            "update", "ubah", "tulis", "tambah", "impor", "ekspor", "kirim"
        )
        is_action_imperative = any(lower_msg.startswith(act) for act in action_imperatives)

        informational_starters = (
            "siapa", "kapan", "apakah", "bagaimana", "apa", "jelaskan", "sebutkan",
            "uraikan", "tolong telaah", "telaah", "cek apakah", "adakah", "dimana", "mengapa"
        )
        informational_keywords = (
            "dasar hukum", "indikator", "syarat", "tahapan", "mekanisme", "aturan",
            "regulasi", "undang-undang", "permendagri", "perda", "perkada", "uu ", "pp "
        )
        is_informational = (
            (
                "?" in clean_msg
                or any(lower_msg.startswith(w) for w in informational_starters)
                or any(kw in lower_msg for kw in informational_keywords)
            )
            and not is_action_imperative
            and not any(dp in lower_msg for dp in destructive_patterns)
        )

        if is_informational:
            risk_level = "low"

        # Prinsip Anti-Approval Fatigue (Cognitive Freedom):
        # Jika query bertipe informatif / penalaran murni (is_informational) dan
        # satu-satunya alasan HITL adalah 'router confidence below threshold',
        # JANGAN interupsi pengguna dengan WhatsApp Poll! Berikan kebebasan bernalar
        # kepada agen (PROCEED_DIRECT).
        # Namun jika ini adalah perintah instruksi aksi imperatif yang ambigu,
        # pertahankan HITL agar tindakan tepat sasaran.
        review_reasons = hitl.get("review_reasons", [])
        only_confidence_reason = review_reasons == ["router confidence below threshold"] or not review_reasons
        if is_informational and only_confidence_reason:
            requires_hitl = False

        # Jika butuh konfirmasi (ambigu pada mutasi berisiko / risiko kritis)
        if requires_hitl and matrix:
            task_snippet = clean_msg if len(clean_msg) <= 45 else clean_msg[:42] + "..."
            poll_name = f"Klarifikasi Maksud:\n\"{task_snippet}\""

            # Susun nilai opsi untuk WhatsApp Native Poll (maks 4 pilihan + batal)
            poll_values: list[str] = []
            for i, c in enumerate(matrix[:4]):
                poll_values.append(f"{i + 1}. {c['label'][:28]}")
            poll_values.append("0. Ketik Manual / Batal")

            # Susun teks cadangan untuk WhatsApp text
            text_lines = [
                "🤖 *SATRIA AI — Verifikasi Konteks*",
                "━━━━━━━━━━━━━━━━━━━━━━━━",
                f"Pesan Anda: _{clean_msg}_",
                "",
                "Agar tindakan tepat sasaran, silakan pilih maksud Anda:",
            ]
            for i, c in enumerate(matrix[:4]):
                recom = " *(Disarankan)*" if c.get("is_recommended") else ""
                prob = c.get("probability_percent", 0.0)
                text_lines.append(f"*{i + 1}️⃣* {c['label']}{recom} _({prob}%)_")
            text_lines.append("*0️⃣* Ketik instruksi lebih spesifik secara manual")
            text_lines.append("")
            text_lines.append("👉 _Klik polling di bawah atau balas dengan angka 1/2/3/0._")

            formatted_wa_text = "\n".join(text_lines)

            # Simpan state pending
            self._pending_states[user_id] = PendingChoiceState(
                user_id=user_id,
                original_task=clean_msg,
                created_at=time.time(),
                choices=matrix[:4],
                poll_name=poll_name,
                risk_level=risk_level,
            )

            return {
                "action": "PROMPT_HITL",
                "user_id": user_id,
                "task": clean_msg,
                "poll": {
                    "name": poll_name,
                    "values": poll_values,
                    "selectable_count": 1,
                },
                "formatted_text": formatted_wa_text,
                "risk_level": risk_level,
                "review_reasons": hitl.get("review_reasons", []),
            }

        # Keyakinan tinggi & aman -> langsung eksekusi
        top_server = matrix[0]["server"] if matrix else "core"
        top_prob = matrix[0]["probability_percent"] if matrix else 100.0
        return {
            "action": "PROCEED_DIRECT",
            "target_server": top_server,
            "confidence": top_prob,
            "risk_level": risk_level,
            "task": clean_msg,
        }


# Global singleton instance untuk runtime Satria
satria_decision_guard = WhatsAppDecisionGuard()
