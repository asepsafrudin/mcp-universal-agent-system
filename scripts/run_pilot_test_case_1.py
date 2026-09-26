import asyncio
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

mcp_unified_path = REPO_ROOT / "core" / "mcp-unified"
if str(mcp_unified_path) not in sys.path:
    sys.path.append(str(mcp_unified_path))

from core.agent_framework.channel_router import MultiChannelRouter, ChannelMessage, LegalWhitelistRegistry
from agents.profiles.legal.drafting.deontic_logic_verifier import DeonticLogicVerifier
from agents.profiles.legal.drafting.harmonization_gatekeeper import HarmonizationGatekeeper
from agents.profiles.legal.drafting.legislative_drafter import LegislativeDrafter

async def main():
    print("=" * 70)
    print("PILOT TEST KASUS 1: AUDIT E-HARMONISASI & DEONTIK RAPERBUP 2026 (MAF HUB)")
    print("=" * 70)

    # 1. Baca Naskah Draf Raperbup Riil
    draf_path = REPO_ROOT / "storage" / "raw_documents" / "Draf_Perbup_Pajak_Air_Tanah_2026.txt"
    with open(draf_path, "r", encoding="utf-8") as f:
        draf_text = f.read()

    print(f"\n[1] Berkas Draf Dimuat: {draf_path.name} ({len(draf_text)} karakter)")

    # 2. Pengujian Resolusi Identitas Pengirim (Pak Faisal Baharuddin - Whitelist Lead)
    sender_phone = "+6281343733332"
    user_info = LegalWhitelistRegistry.resolve_user(sender_phone)
    print(f"[2] Pengirim Teridentifikasi: {user_info['full_name']} | NIP: {user_info['nip']} | Peran: {user_info['role']}")

    # 3. Uji Langsung Track A Sub-Engines:
    print("\n[3] Eksekusi Sub-Engine Track A:")
    
    # a. Deontic Logic Verifier pada Pasal 5 ayat (3)
    pasal_5_3 = "Bupati berwenang mengubah formula NPA sewaktu-waktu melalui Keputusan Bupati tanpa persetujuan DPRD."
    res_deontic_5 = DeonticLogicVerifier.verify_clause(pasal_5_3)
    print(f"  • Pasal 5 ayat (3) Modalitas: {res_deontic_5.primary_modality.value}")
    print(f"    - Apakah Sah: {res_deontic_5.is_valid}")
    print(f"    - Temuan Kritis: {res_deontic_5.findings}")
    print(f"    - Rekomendasi Solusi: {res_deontic_5.recommendation}")

    # b. Anatomi 236 Kaidah
    anatomy_result = LegislativeDrafter.validate_anatomy(draf_text)
    print(f"\n  • Skor Kepatuhan Anatomi 236 Kaidah: {anatomy_result.get('anatomy_score')}/100")
    print(f"    - Status: {anatomy_result.get('status')}")
    print(f"    - Siap Harmonisasi: {anatomy_result.get('is_ready_for_harmonisasi')}")
    for finding in anatomy_result.get("findings", [])[:3]:
        print(f"    - Catatan: {finding}")

    # c. Matriks 5 Kolom E-Harmonisasi
    articles_data = [
        {"ref": "Pasal 1", "text": "Ketentuan Umum"},
        {"ref": "Pasal 5", "text": "(1) Dasar pengenaan PAT adalah NPA.\n(2) Besaran tarif PAT 20%.\n(3) Bupati berwenang mengubah formula NPA sewaktu-waktu melalui Keputusan Bupati tanpa persetujuan DPRD."},
        {"ref": "Pasal 12", "text": "(1) Wajib Pajak yang tidak menyampaikan SPTPD dikenakan denda administratif sebesar 5% setiap bulan.\n(2) Penghentian sementara izin operasional dilakukan apabila menunggak pembayaran selama 3 bulan berturut-turut."}
    ]
    harm_report = HarmonizationGatekeeper.audit_and_generate_matrix(
        title="Rancangan Peraturan Bupati tentang Pajak Air Tanah 2026",
        pemrakarsa="Pemerintah Kabupaten Solutif",
        articles=articles_data
    )
    print(f"\n  • Hasil Matriks E-Harmonisasi 5 Kolom:")
    print(f"    - Status Selesai Harmonisasi: {harm_report.status_label}")
    print(f"    - Kesiapan Indeks: {harm_report.readiness_index:.1f}%")
    print(f"    - Status Izin Terbit (Cleared): {harm_report.is_cleared}")

    # 4. Simulasi Pesan Inbound via MultiChannelRouter (WhatsApp Message dengan Dual-Output)
    print("\n[4] Menguji Router MAF (WhatsApp MultiChannel Dispatch + Dual-Output):")
    router = MultiChannelRouter()
    inbound_msg = ChannelMessage(
        channel="whatsapp",
        user_id=sender_phone,
        text=f"Mohon audit harmonisasi draf Raperbup berikut:\n{draf_text}",
    )
    response = await router.dispatch(inbound_msg, dual_output=True)
    print(f"  • Unified Session ID: {response.unified_session_id}")
    print(f"  • Track Terdeteksi: {response.track}")
    print(f"  • Persona Digunakan: {response.persona_used}")
    print(f"  • Mode Dual-Output Aktif: {response.dual_output}")
    print("\n" + "=" * 70)
    print("OUTPUT FINAL KEPADA PENGGUNA (WHATSAPP READY):")
    print("=" * 70)
    print(response.formatted_text[:1200] + "\n... [Dipotong untuk kerapihan log terminal]")
    print("=" * 70)
    print("✅ PILOT TEST KASUS 1 BERHASIL DILAKSANAKAN DENGAN SEMPURNA!")

if __name__ == "__main__":
    asyncio.run(main())
