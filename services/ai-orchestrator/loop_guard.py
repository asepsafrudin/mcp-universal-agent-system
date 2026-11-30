"""
services/ai-orchestrator/loop_guard.py
Defense-in-Depth Loop Guard & Self-Echo Breaker untuk AI Orchestrator Backend.

Menangani proteksi loop pesan otomatis pada lapis backend bot:
1. Self-Sender Guard: Menolak pesan yang berasal dari nomor / identitas bot itu sendiri.
2. Bot System Marker Guard: Menolak pesan masuk yang memuat penanda status internal bot
   (contoh: '⏳ Sedang memproses...', '⚠️ Respons AI terlalu lama', footer bot).
3. Sliding Window Duplicate Debounce: Menolak banjir pesan teks persis yang berulang
   dalam rentang waktu singkat (< 10 detik).
4. Velocity Burst Guard: Membatasi frekuensi lonjakan request ekstrem (> 5 pesan / 3 detik)
   dari satu grup/user untuk mematikan eskalasi loop tak berhingga.
5. Outbound Echo Guard: Menolak pesan masuk yang teksnya identik dengan balasan bot
   yang baru dikirim (mencegah self-echo meski template/trigger berubah).
"""

import os
import time
import hashlib
from collections import deque
from typing import Dict, Tuple, Optional, Any, Set
from pydantic import BaseModel


class LoopGuardStats(BaseModel):
    total_inspected: int = 0
    total_blocked: int = 0
    blocked_by_self_sender: int = 0
    blocked_by_system_marker: int = 0
    blocked_by_duplicate: int = 0
    blocked_by_velocity: int = 0
    blocked_by_outbound_echo: int = 0
    last_blocked_reason: Optional[str] = None
    last_blocked_at: Optional[float] = None


class BackendLoopGuard:
    def __init__(
        self,
        bot_numbers: Optional[Set[str]] = None,
        duplicate_window_sec: float = 10.0,
        duplicate_max_count: int = 2,
        velocity_window_sec: float = 3.0,
        velocity_max_count: int = 5,
    ):
        # 1. Nomor / ID bot yang diketahui
        self.bot_numbers: Set[str] = set()
        if bot_numbers:
            self.bot_numbers.update(bot_numbers)

        # Muat dari env jika ada
        env_bot_num = os.getenv("WHATSAPP_BOT_NUMBER", "6285217973038")
        for num in env_bot_num.split(","):
            cleaned = self._clean_jid_or_phone(num)
            if cleaned:
                self.bot_numbers.add(cleaned)
        
        # Tambahkan default LID / Bot ID kanonik
        self.bot_numbers.add("6285217973038")
        self.bot_numbers.add("68050166489298")

        # 2. Penanda sistem internal / balasan bot otomatis
        self.system_markers = [
            "⏳ sedang memproses",
            "⚠️ respons ai terlalu lama",
            "⚠️ maaf, permintaan anda memakan waktu terlalu lama",
            "⚠️ maaf, terjadi gangguan saat memproses pesan anda",
            "⚠️ akses ditolak: webhook secret tidak valid",
            "pesan diterima, sedang diproses di dapur ai",
            "halo! untuk layanan warga rt griya hasanah sukaasih (ghs)",
            "halo! saya hasanahbot, bot informasi warga rt griya hasanah sukaasih",
            "_hasanahbot — pos keamanan rt griya hasanah sukaasih_",
            "_hasanahbot — sahabat komunitas green garden ghs_",
            "_hasanahbot — pos keamanan ghs_",
            "_hasanahbot — asisten digital warga ghs_",
            "_pengurus rt ghs_",
            "_bendahara rt ghs_",
            "_satria — asisten ai ditjen bina bangda_",
            "🤖 *satria assistant*",
            "[paused-by-hasanahbot]",
        ]

        # 3. Parameter sliding window
        self.duplicate_window_sec = duplicate_window_sec
        self.duplicate_max_count = duplicate_max_count
        self.velocity_window_sec = velocity_window_sec
        self.velocity_max_count = velocity_max_count

        # In-memory storage dengan limit kapasitas
        # scope_key -> deque of timestamps
        self._velocity_history: Dict[str, deque] = {}
        # hash_key -> deque of timestamps
        self._duplicate_history: Dict[str, deque] = {}
        # hash teks balasan bot -> deque of timestamps (anti self-echo)
        self._outbound_history: Dict[str, deque] = {}
        self.outbound_echo_window_sec = float(
            os.getenv("LOOP_OUTBOUND_ECHO_WINDOW_SEC", "300")
        )

        # Statistik observability
        self.stats = LoopGuardStats()

    @staticmethod
    def _clean_jid_or_phone(raw: Optional[str]) -> str:
        if not raw:
            return ""
        val = str(raw).strip()
        # Bersihkan device suffix seperti :9@s.whatsapp.net
        if ":" in val:
            val = val.split(":")[0]
        # Bersihkan domain whatsapp
        for suffix in ["@s.whatsapp.net", "@lid", "@c.us", "@g.us"]:
            if val.endswith(suffix):
                val = val[:-len(suffix)]
        return val.replace("+", "").strip()

    def is_bot_sender(self, sender_id: Optional[str], user_id: Optional[str] = None) -> bool:
        """Mengecek apakah pengirim adalah bot itu sendiri."""
        clean_s = self._clean_jid_or_phone(sender_id)
        if clean_s and clean_s in self.bot_numbers:
            return True
        # Pada chat pribadi (non-grup), user_id bisa merupakan bot jika terjadi loop japri
        if user_id and not user_id.endswith("@g.us"):
            clean_u = self._clean_jid_or_phone(user_id)
            if clean_u and clean_u in self.bot_numbers:
                return True
        return False

    EXPLICIT_SELF_COMMANDS = ("!ai", "!satria", "!telaah", "!kaji")

    @classmethod
    def is_explicit_self_command(cls, text: Optional[str]) -> bool:
        """Perintah eksplisit admin yang diketik dari nomor bot sendiri (bukan output bot)."""
        t = (text or "").strip().lower()
        return any(t == c or t.startswith(c + " ") for c in cls.EXPLICIT_SELF_COMMANDS)

    def is_system_marker_present(self, text: Optional[str]) -> Tuple[bool, Optional[str]]:
        """Mengecek apakah teks mengandung penanda pesan otomatis / bot output."""
        if not text:
            return False, None
        lower_txt = text.lower().strip()
        for marker in self.system_markers:
            if marker in lower_txt:
                return True, marker
        return False, None

    def check_duplicate_flood(self, scope_id: str, text: Optional[str]) -> bool:
        """Mencegah banjir teks persis dalam rentang duplicate_window_sec."""
        if not text:
            return False
        norm_text = " ".join(text.lower().strip().split())
        text_hash = hashlib.sha256(norm_text.encode("utf-8")).hexdigest()[:16]
        key = f"{scope_id}:{text_hash}"
        now = time.time()

        history = self._duplicate_history.setdefault(key, deque())
        # Buang timestamp yang sudah kadaluwarsa
        while history and (now - history[0] > self.duplicate_window_sec):
            history.popleft()

        history.append(now)
        return len(history) > self.duplicate_max_count

    @staticmethod
    def _hash_text(text: str) -> str:
        norm = " ".join((text or "").lower().strip().split())
        return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]

    def register_outbound(self, text: str) -> None:
        """Catat teks balasan bot agar echo-nya dapat diblokir bila masuk kembali."""
        if not text or not str(text).strip():
            return
        now = time.time()
        key = self._hash_text(text)
        history = self._outbound_history.setdefault(key, deque())
        history.append(now)
        while history and now - history[0] > self.outbound_echo_window_sec:
            history.popleft()
        if len(self._outbound_history) > 500:
            for stale_key in list(self._outbound_history):
                dq = self._outbound_history[stale_key]
                while dq and now - dq[0] > self.outbound_echo_window_sec:
                    dq.popleft()
                if not dq:
                    self._outbound_history.pop(stale_key, None)

    def is_outbound_echo(self, text: str) -> bool:
        """True bila teks identik dengan balasan bot yang baru dikirim."""
        if not text or not str(text).strip():
            return False
        now = time.time()
        history = self._outbound_history.get(self._hash_text(text))
        if not history:
            return False
        while history and now - history[0] > self.outbound_echo_window_sec:
            history.popleft()
        return bool(history)

    def check_velocity_burst(self, scope_id: str) -> bool:
        """Mencegah ledakan frekuensi pesan cepat dari satu scope dalam velocity_window_sec."""
        now = time.time()
        history = self._velocity_history.setdefault(scope_id, deque())
        # Buang timestamp yang sudah kadaluwarsa
        while history and (now - history[0] > self.velocity_window_sec):
            history.popleft()

        history.append(now)
        return len(history) > self.velocity_max_count

    def inspect(
        self,
        platform: str,
        user_id: str,
        message: Optional[str],
        sender_id: Optional[str] = None,
        is_group: Optional[bool] = None,
    ) -> Tuple[bool, str]:
        """
        Inspeksi utama untuk setiap request masuk ke backend bot.
        Mengembalikan: (is_blocked: bool, reason: str)
        """
        self.stats.total_inspected += 1
        now = time.time()

        # Deteksi grup dari user_id atau flag
        in_group = is_group if is_group is not None else (user_id and user_id.endswith("@g.us"))

        # 1. Self-Sender Guard (perintah eksplisit admin dari nomor bot sendiri dikecualikan;
        #    penanda sistem tetap diperiksa di langkah 2)
        if self.is_bot_sender(sender_id, user_id) and not self.is_explicit_self_command(message):
            self.stats.total_blocked += 1
            self.stats.blocked_by_self_sender += 1
            reason = f"SELF_SENDER_BLOCKED: sender_id '{sender_id}' adalah identitas bot sendiri"
            self._record_block(reason, now)
            return True, reason

        # 2. Bot System / Self-Echo Marker Guard
        has_marker, marker = self.is_system_marker_present(message)
        if has_marker:
            self.stats.total_blocked += 1
            self.stats.blocked_by_system_marker += 1
            reason = f"SYSTEM_MARKER_BLOCKED: terdeteksi penanda pesan internal bot ('{marker}')"
            self._record_block(reason, now)
            return True, reason

        # 2b. Outbound Echo Guard: teks identik dengan balasan bot yang baru dikirim
        if self.is_outbound_echo(message):
            self.stats.total_blocked += 1
            self.stats.blocked_by_outbound_echo += 1
            reason = "OUTBOUND_ECHO_BLOCKED: pesan identik dengan balasan bot yang baru dikirim"
            self._record_block(reason, now)
            return True, reason

        # 3. Duplicate Flood Guard (Terutama di grup atau broadcast loop)
        scope_key = f"{platform}:{user_id}"
        if self.check_duplicate_flood(f"{scope_key}:{self._clean_jid_or_phone(sender_id)}", message):
            self.stats.total_blocked += 1
            self.stats.blocked_by_duplicate += 1
            reason = f"DUPLICATE_FLOOD_BLOCKED: duplikasi pesan berulang melebihi batas {self.duplicate_max_count}x per {self.duplicate_window_sec}s"
            self._record_block(reason, now)
            return True, reason

        # 4. Velocity Burst Guard (Circuit Breaker)
        if self.check_velocity_burst(scope_key):
            self.stats.total_blocked += 1
            self.stats.blocked_by_velocity += 1
            reason = f"VELOCITY_BURST_BLOCKED: lonjakan frekuensi melebihi {self.velocity_max_count} pesan per {self.velocity_window_sec}s"
            self._record_block(reason, now)
            return True, reason

        return False, "OK"

    def _record_block(self, reason: str, ts: float) -> None:
        self.stats.last_blocked_reason = reason
        self.stats.last_blocked_at = ts

    def get_stats(self) -> Dict[str, Any]:
        return self.stats.model_dump()

    def reset_history(self) -> None:
        """Reset antrean cache (berguna untuk unit test)."""
        self._velocity_history.clear()
        self._duplicate_history.clear()
        self._outbound_history.clear()


# Global Singleton Instance
backend_loop_guard = BackendLoopGuard()
