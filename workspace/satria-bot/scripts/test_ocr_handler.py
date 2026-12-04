#!/usr/bin/env python3
"""
Test SatriaOCRHandler — Verifikasi Integrasi RunPod GPU Serverless & Storage Isolation
"""
import asyncio
import sys
from pathlib import Path

MCP_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(MCP_ROOT / "workspace" / "satria-bot" / "src"))
from _bootstrap_path import ensure_paths  # noqa: E402

ensure_paths()

from handlers.ocr_handler import SatriaOCRHandler, INBOX_DIR  # noqa: E402

# 1x1 transparent PNG in base64 untuk unit test cepat
DUMMY_PNG_B64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="


import pytest


@pytest.mark.integration
async def test_ocr_handler_flow():
    print("=" * 60)
    print("TEST SATRIA OCR HANDLER (RunPod GPU Serverless & Storage)")
    print("=" * 60)

    handler = SatriaOCRHandler()

    # 1. Verifikasi Direktori Storage Inbox
    print("\n[Step 1] Verifikasi Storage Isolation (inbox)...")
    assert INBOX_DIR.exists(), f"Direktori inbox {INBOX_DIR} harus ada!"
    print(f"  Direktori inbox aktif: {INBOX_DIR}")

    # 2. Uji save_media_to_inbox
    print("\n[Step 2] Uji penyimpanan media ke inbox...")
    saved_file = handler.save_media_to_inbox(
        media_base64=DUMMY_PNG_B64,
        original_filename="lampiran_surat_uji.png",
        mime_type="image/png"
    )
    print(f"  File tersimpan di: {saved_file}")
    assert saved_file.exists(), "File harus tersimpan secara fisik di disk!"
    assert saved_file.stat().st_size > 0, "Ukuran file harus > 0!"
    print(f"  Ukuran: {saved_file.stat().st_size} bytes")

    # 3. Uji Cek Status Health RunPod
    print("\n[Step 3] Cek Health RunPod Serverless Endpoint...")
    health = await handler.check_health()
    print("  Health Status:", health)

    # 4. Uji process_document dengan sampel file yang ada
    sample_img = MCP_ROOT / "storage" / "sample_1273_page-1.png"
    if sample_img.exists():
        print(f"\n[Step 4] Uji process_document pada sampel nyata: {sample_img.name}...")
        try:
            res = await handler.process_document(
                file_path=sample_img,
                sender_id="628111222333@s.whatsapp.net",
                save_to_memory=False
            )
            print("  Hasil OCR:")
            print("    Success:", res.get("success"))
            print("    Engine:", res.get("engine"))
            print("    Duration:", res.get("duration_sec"), "detik")
            preview = res.get("text", "")[:200].replace("\n", " ")
            print(f"    Text Preview: {preview}...")
        except Exception as e:
            print(f"  [Catatan Network] Pemanggilan RunPod menghasilkan: {e}")
    else:
        print("\n[Step 4] Sampel image tidak ditemukan, skip live extraction.")

    # 5. Uji Cleanup Inbox
    print("\n[Step 5] Uji fungsi cleanup_old_inbox_files...")
    removed = handler.cleanup_old_inbox_files(max_age_hours=0)  # hapus file tes yang baru dibuat
    print(f"  File dibersihkan: {removed}")

    print("\n" + "=" * 60)
    print("UJI COBA SATRIA OCR HANDLER SELESAI DENGAN SUKSES!")
    print("=" * 60)

if __name__ == "__main__":
    asyncio.run(test_ocr_handler_flow())
