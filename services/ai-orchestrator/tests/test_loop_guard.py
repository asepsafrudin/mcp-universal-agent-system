"""
services/ai-orchestrator/tests/test_loop_guard.py
Unit test untuk BackendLoopGuard (Self-Sender, System Markers, Duplicate, Velocity).
"""

import time
import pytest
from loop_guard import BackendLoopGuard


def test_self_sender_detection():
    guard = BackendLoopGuard()
    
    # 1. Bot sender_id langsung
    blocked, reason = guard.inspect(
        platform="whatsapp",
        user_id="120363426109888899@g.us",
        message="!hasanah info ronda",
        sender_id="6285217973038:9@s.whatsapp.net"
    )
    assert blocked is True
    assert "SELF_SENDER_BLOCKED" in reason

    # 2. Bot LID
    blocked, reason = guard.inspect(
        platform="whatsapp",
        user_id="120363426109888899@g.us",
        message="Halo",
        sender_id="68050166489298@lid"
    )
    assert blocked is True
    assert "SELF_SENDER_BLOCKED" in reason

    # 3. Pengirim warga normal
    blocked, reason = guard.inspect(
        platform="whatsapp",
        user_id="120363426109888899@g.us",
        message="!hasanah jadwal ronda",
        sender_id="6281234567890@s.whatsapp.net"
    )
    assert blocked is False
    assert reason == "OK"


def test_bot_system_marker_detection():
    guard = BackendLoopGuard()

    # Pesan status ack bot
    blocked, reason = guard.inspect(
        platform="whatsapp",
        user_id="120363426109888899@g.us",
        message="⏳ Sedang memproses...",
        sender_id="6281234567890@s.whatsapp.net"
    )
    assert blocked is True
    assert "SYSTEM_MARKER_BLOCKED" in reason

    # Pesan timeout watchdog
    blocked, reason = guard.inspect(
        platform="whatsapp",
        user_id="120363426109888899@g.us",
        message="⚠️ Respons AI terlalu lama. Kemungkinan server sedang sibuk — silakan coba lagi.",
        sender_id="6281234567890@s.whatsapp.net"
    )
    assert blocked is True
    assert "SYSTEM_MARKER_BLOCKED" in reason

    # Pesan dengan footer hasanahbot
    blocked, reason = guard.inspect(
        platform="whatsapp",
        user_id="120363426109888899@g.us",
        message="Pengingat ronda malam ini...\n_HasanahBot — Pos Keamanan RT Griya Hasanah Sukaasih_",
        sender_id="6281234567890@s.whatsapp.net"
    )
    assert blocked is True
    assert "SYSTEM_MARKER_BLOCKED" in reason


def test_duplicate_flood_detection():
    guard = BackendLoopGuard(duplicate_window_sec=5.0, duplicate_max_count=2)
    guard.reset_history()

    # Kirim 1x -> OK
    b1, _ = guard.inspect("whatsapp", "group_123@g.us", "!hasanah info", "user_1")
    assert b1 is False

    # Kirim 2x -> OK
    b2, _ = guard.inspect("whatsapp", "group_123@g.us", "!hasanah info", "user_1")
    assert b2 is False

    # Kirim 3x dalam 5s -> BLOCKED
    b3, r3 = guard.inspect("whatsapp", "group_123@g.us", "!hasanah info", "user_1")
    assert b3 is True
    assert "DUPLICATE_FLOOD_BLOCKED" in r3


def test_velocity_burst_detection():
    guard = BackendLoopGuard(velocity_window_sec=2.0, velocity_max_count=3)
    guard.reset_history()

    # 3 pesan cepat dari group yang sama dengan teks berbeda
    b1, _ = guard.inspect("whatsapp", "group_xyz@g.us", "pesan 1", "user_a")
    b2, _ = guard.inspect("whatsapp", "group_xyz@g.us", "pesan 2", "user_b")
    b3, _ = guard.inspect("whatsapp", "group_xyz@g.us", "pesan 3", "user_c")
    assert not (b1 or b2 or b3)

    # Pesan ke-4 meledak dalam 2s -> BLOCKED
    b4, r4 = guard.inspect("whatsapp", "group_xyz@g.us", "pesan 4", "user_d")
    assert b4 is True
    assert "VELOCITY_BURST_BLOCKED" in r4


def test_explicit_self_command_allowed_but_markers_still_blocked():
    guard = BackendLoopGuard()
    guard.reset_history()
    bot = "6285217973038:9@s.whatsapp.net"
    # Perintah eksplisit admin dari nomor bot sendiri lolos
    blocked, _ = guard.inspect("whatsapp", "g1@g.us", "!satria cek surat masuk", bot)
    assert blocked is False
    # Footer/ACK/timeout dari bot sendiri tetap diblokir
    blocked, reason = guard.inspect("whatsapp", "g1@g.us", "⏳ Sedang memproses...", bot)
    assert blocked is True
    # Pesan bot biasa (bukan perintah) tetap diblokir sebagai self-sender
    blocked, reason = guard.inspect("whatsapp", "g1@g.us", "Halo semua", bot)
    assert blocked is True and "SELF_SENDER" in reason


def test_duplicate_window_is_per_sender():
    guard = BackendLoopGuard(duplicate_window_sec=5.0, duplicate_max_count=2, velocity_max_count=50)
    guard.reset_history()
    # 5 warga berbeda mengetik perintah identik -> tidak boleh diblokir
    for i in range(5):
        blocked, _ = guard.inspect("whatsapp", "g2@g.us", "!hadir A", f"62812000000{i}@s.whatsapp.net")
        assert blocked is False


def test_outbound_echo_blocked():
    guard = BackendLoopGuard()
    reply = "Halo! Saya HasanahBot (GHS). Layanan administrasi & kas via Japri atau portal warga."
    guard.register_outbound(reply)

    blocked, reason = guard.inspect(
        platform="whatsapp",
        user_id="120363426109888899@g.us",
        message=reply,
        sender_id="6281234567890@s.whatsapp.net",
    )
    assert blocked is True
    assert "OUTBOUND_ECHO_BLOCKED" in reason

    blocked_other, reason_other = guard.inspect(
        platform="whatsapp",
        user_id="120363426109888899@g.us",
        message="Pertanyaan lain yang berbeda",
        sender_id="6281234567890@s.whatsapp.net",
    )
    assert blocked_other is False
    assert reason_other == "OK"

    guard.reset_history()
    blocked_after_reset, _ = guard.inspect(
        platform="whatsapp",
        user_id="120363426109888899@g.us",
        message=reply,
        sender_id="6281234567890@s.whatsapp.net",
    )
    assert blocked_after_reset is False
