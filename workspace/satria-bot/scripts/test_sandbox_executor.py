#!/usr/bin/env python3
"""
scripts/test_sandbox_executor.py — Unit Test Terisolasi Satria Sandbox Executor

Memverifikasi kepatuhan terhadap RFC-004:
1. Uji RBAC: Verifikasi Superadmin Asep vs penolakan identitas asing.
2. Uji Pola Keselamatan: Penolakan mutlak 'sudo' dan pola perusak.
3. Uji Human-in-the-Loop (HITL): Deteksi operasi berisiko tinggi.
4. Uji Eksekusi Skrip Python Tier 1 via SandboxRunner.
5. Uji Streaming Output Asinkron (SSE Chunks).
6. Uji Penanganan Batas Waktu (Timeout 1s).
"""

import asyncio
import sys
from pathlib import Path

import pytest

# Setup path ke src
WORKSPACE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WORKSPACE_DIR / "src"))

from sandbox_executor import SatriaSandboxExecutor  # noqa: E402


@pytest.mark.unit
def test_rbac_verification():
    print("🧪 [Test 1] Pengujian RBAC Superadmin Asep...")
    assert SatriaSandboxExecutor.verify_rbac("191022999048285@lid") is True, "Gagal mengenali WhatsApp LID Asep PUU"
    # S1-7: klaim string literal tidak lagi diterima sebagai Superadmin.
    assert SatriaSandboxExecutor.verify_rbac("superadmin") is False, "Klaim literal harus ditolak"
    assert SatriaSandboxExecutor.verify_rbac("admin_asep") is False, "Klaim literal harus ditolak"
    assert SatriaSandboxExecutor.verify_rbac("628123456789@s.whatsapp.net") is False, "Salah mengizinkan pengguna umum"
    assert SatriaSandboxExecutor.verify_rbac("") is False, "Salah mengizinkan ID kosong"
    print("   ✅ RBAC Verification: LULUS (Isolasi hak akses Superadmin valid)")


@pytest.mark.unit
def test_safety_validation():
    print("🧪 [Test 2] Pengujian Pola Keselamatan & Larangan Sudo...")
    # Safe command
    safe_res = SatriaSandboxExecutor.validate_command("python3 --version")
    assert safe_res.is_valid is True and safe_res.risk_level == "safe", "Perintah aman salah ditandai"

    # Forbidden: Sudo
    sudo_res = SatriaSandboxExecutor.validate_command("sudo systemctl restart satria")
    assert sudo_res.is_valid is False and sudo_res.risk_level == "blocked", "Gagal memblokir perintah sudo!"

    # Forbidden: rm -rf root
    rm_res = SatriaSandboxExecutor.validate_command("rm -rf /")
    assert rm_res.is_valid is False and rm_res.risk_level == "blocked", "Gagal memblokir rm -rf /"

    # Forbidden: Fork bomb
    fork_res = SatriaSandboxExecutor.validate_command(":(){ :|:& };:")
    assert fork_res.is_valid is False and fork_res.risk_level == "blocked", "Gagal memblokir fork bomb"

    # HITL: Systemctl restart
    hitl_res = SatriaSandboxExecutor.validate_command("systemctl restart satria-cognitive-webhook")
    assert hitl_res.is_valid is True and hitl_res.needs_hitl is True, "Gagal mendeteksi perintah HITL systemctl"

    # HITL: Kill -9
    kill_res = SatriaSandboxExecutor.validate_command("kill -9 99999")
    assert kill_res.is_valid is True and kill_res.needs_hitl is True, "Gagal mendeteksi perintah HITL kill -9"

    print("   ✅ Safety & HITL Validation: LULUS (Pencegahan 'sudo' & deteksi HITL aktif)")


@pytest.mark.unit
def test_python_script_execution():
    print("🧪 [Test 3] Pengujian Eksekusi Skrip Python Tier 1 (SandboxRunner & Path Allowlist)...")
    # 1. Uji skrip yang berada dalam allowlist (scratch/) dibuat secara dinamis (Audit Fase 3)
    # Direktori scratch diturunkan dari root repo (portabel), bukan literal host.
    scratch_dir = WORKSPACE_DIR.parents[1] / "scratch"
    scratch_dir.mkdir(parents=True, exist_ok=True)
    temp_script = scratch_dir / "_test_tier1_dummy.py"
    temp_script.write_text("print('TIER1_SANDBOX_OK')\n", encoding="utf-8")
    try:
        res = SatriaSandboxExecutor.execute_python_script(str(temp_script), timeout_seconds=15)
        assert res["success"] is True, f"Eksekusi skrip dalam allowlist gagal: {res['stderr']}"
        assert res["exit_code"] == 0, f"Exit code tidak nol: {res['exit_code']}"
        assert "TIER1_SANDBOX_OK" in res["stdout"], "Output skrip tidak sesuai ekspektasi"
    finally:
        if temp_script.exists():
            temp_script.unlink()

    # 2. Uji pencegatan skrip di luar allowlist (harus diblokir oleh EnforcementMiddleware)
    forbidden_script = "/tmp/unauthorized_test.py"
    res_block = SatriaSandboxExecutor.execute_python_script(forbidden_script, timeout_seconds=15)
    assert res_block["success"] is False, "Gagal mencegat skrip di luar allowlist!"
    assert res_block["error_summary"] == "EnforcementError", "Error summary bukan EnforcementError"

    print(f"   ✅ Tier 1 Sandbox Script Execution: LULUS (Allowlist dipatuhi, durasi: {res['duration_ms']} ms)")


@pytest.mark.unit
async def test_streaming_execution():
    print("🧪 [Test 4] Pengujian Streaming Output Asinkron (SSE Chunking)...")
    cmd = "echo 'LINE_1: Inisialisasi' && echo 'LINE_2: Memeriksa Node' && echo 'LINE_3: Sukses'"
    events = []
    async for event in SatriaSandboxExecutor.execute_command_stream(cmd, timeout_seconds=5):
        events.append(event)

    types = [e["type"] for e in events]
    assert "start" in types, "Event start tidak ditemukan"
    assert "stdout" in types, "Event stdout tidak ditemukan"
    assert "done" in types, "Event done tidak ditemukan"

    stdout_texts = "".join([e.get("text", "") for e in events if e["type"] == "stdout"])
    assert "LINE_1" in stdout_texts and "LINE_3" in stdout_texts, "Potongan teks streaming hilang"
    print("   ✅ Async Streaming Execution: LULUS (Chunking stdout/stderr berjalan real-time)")


@pytest.mark.unit
async def test_timeout_handling():
    print("🧪 [Test 5] Pengujian Penanganan Timeout Deterministik (1 Detik)...")
    cmd = "sleep 5"
    events = []
    async for event in SatriaSandboxExecutor.execute_command_stream(cmd, timeout_seconds=1):
        events.append(event)

    error_events = [e for e in events if e["type"] == "error"]
    assert len(error_events) > 0, "Event timeout error tidak terpicu"
    assert error_events[0].get("exit_code") == 124, f"Exit code timeout salah: {error_events[0].get('exit_code')}"
    print("   ✅ Timeout Handling: LULUS (Proses hang berhasil dihentikan paksa)")


async def main():
    print("=" * 60)
    print("🚀 MEMULAI UJI TERISOLASI: SATRIA SANDBOX EXECUTOR (RFC-004)")
    print("=" * 60)

    test_rbac_verification()
    test_safety_validation()
    test_python_script_execution()
    await test_streaming_execution()
    await test_timeout_handling()

    print("=" * 60)
    print("🎉 SEMUA PENGUJIAN TAHAP 3 LULUS DENGAN SEMPURNA (100% OK)")
    print("=" * 60)
    await asyncio.sleep(0.1)


if __name__ == "__main__":
    asyncio.run(main())
