#!/usr/bin/env python3
"""
Generate Static Vectors for UU 23/2014 (Optimasi Token)
=======================================================
Script ini mengambil data statis dari Redis (via StaticDataCache),
menyusunnya ulang menjadi struktur berhirarki (Pasal + Ayat + Butir)
agar konteksnya utuh, lalu melakukan embedding dan menyimpannya 
ke dalam Vector Database menggunakan AgentKnowledgeBridge.

Strategi Penghematan Token:
- 1 Dokumen Vektor = 1 Pasal lengkap dengan semua ayat dan butirnya.
- Menghindari pengulangan kata "Undang-Undang..." di setiap ayat.
- Teks yang kosong/null diabaikan.
"""

import asyncio
import os
import sys

# Setup environment & paths
sys.path.insert(0, "/home/aseps/MCP/core/mcp-unified")
sys.path.insert(0, "/home/aseps/MCP")

from dotenv import load_dotenv
load_env()

from core.static_cache import static_cache
from agents.profiles.legal.connectors.agent_knowledge_bridge import get_knowledge_bridge
from observability.logger import logger
from scripts.load_env import load_env

async def main():
    print("=== Memulai Vektorisasi Data Statis (UU 23/2014) ===")
    
    # 1. Pastikan cache siap
    print("1. Memuat data dari StaticDataCache (Redis)...")
    await static_cache.warm_up()
    
    bab_list = await static_cache.get_table("uu23_bab")
    pasal_list = await static_cache.get_table("uu23_pasal")
    ayat_list = await static_cache.get_table("uu23_ayat")
    butir_list = await static_cache.get_table("uu23_butir")
    
    print(f"   Ditemukan: {len(bab_list)} Bab, {len(pasal_list)} Pasal, {len(ayat_list)} Ayat, {len(butir_list)} Butir.")

    # 2. Re-struktur data di memori (Grouping)
    print("2. Menyusun hierarki teks untuk efisiensi token...")
    
    # Buat lookup untuk Bab (bab_id -> label)
    bab_lookup = {b["id"]: b.get("label", "") for b in bab_list}
    
    # Grouping Butir -> Ayat
    butir_by_ayat = {}
    for b in butir_list:
        aid = b.get("ayat_id")
        if aid:
            butir_by_ayat.setdefault(aid, []).append(b)
            
    # Sort butir berdasarkan id agar urut (huruf a, b, c...)
    for aid in butir_by_ayat:
        butir_by_ayat[aid].sort(key=lambda x: x["id"])

    # Grouping Ayat -> Pasal
    ayat_by_pasal = {}
    for a in ayat_list:
        pid = a.get("pasal_id")
        if pid:
            ayat_by_pasal.setdefault(pid, []).append(a)
            
    for pid in ayat_by_pasal:
        ayat_by_pasal[pid].sort(key=lambda x: x.get("nomor", 0))

    # 3. Inisialisasi Bridge
    print("3. Inisialisasi AgentKnowledgeBridge (koneksi ke pgvector)...")
    bridge = get_knowledge_bridge()
    success = await bridge.initialize()
    if not success:
        print("❌ Gagal menginisialisasi Knowledge Bridge. Periksa koneksi DB.")
        sys.exit(1)

    print("4. Mulai proses embedding (Proses ini menggunakan OpenAI API)...")
    
    total_pasal = len(pasal_list)
    success_count = 0
    error_count = 0
    
    # Optional: Batasi jumlah untuk testing. Hilangkan slice [:N] untuk full run.
    # Kita akan jalankan semua karena user setuju.
    for i, pasal in enumerate(pasal_list):
        pasal_id = pasal["id"]
        bab_id = pasal.get("bab_id")
        bab_label = bab_lookup.get(bab_id, "BAB ?")
        
        pasal_nomor = pasal.get("nomor", "")
        pasal_teks = pasal.get("teks", "")
        
        # Susun teks utama (Context)
        context_parts = [f"UU 23 Tahun 2014 - {bab_label} Pasal {pasal_nomor}"]
        if pasal_teks and str(pasal_teks).strip() != "None" and len(str(pasal_teks).strip()) > 0:
            context_parts.append(str(pasal_teks).strip())
            
        # Tambahkan Ayat dan Butir-nya
        ayats = ayat_by_pasal.get(pasal_id, [])
        for ayat in ayats:
            a_nomor = ayat.get("nomor", "")
            a_teks = str(ayat.get("teks", "")).strip()
            
            if a_teks and a_teks != "None":
                context_parts.append(f"Ayat ({a_nomor}): {a_teks}")
                
            # Tambahkan Butir jika ada
            butirs = butir_by_ayat.get(ayat["id"], [])
            for butir in butirs:
                b_huruf = butir.get("huruf", "")
                b_teks = str(butir.get("teks", "")).strip()
                if b_teks and b_teks != "None":
                    context_parts.append(f"  {b_huruf}. {b_teks}")
        
        full_content = "\n".join(context_parts)
        doc_id = f"uu_23_2014_pasal_{pasal_nomor}"
        
        # Kirim ke pgvector
***REMOVED***
            ok = await bridge.add_regulation(
                regulation_id="uu_23_2014",
                title="Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah",
                content=full_content,
                regulation_type="uu",
                year=2014,
                pasal=str(pasal_nomor),
                namespace="legal_regulations"
            )
            
            if ok:
                success_count += 1
            else:
                error_count += 1
                
        except Exception as e:
            print(f"   ❌ Error saat embed {doc_id}: {e}")
            error_count += 1
            
        # Progress indicator
        if (i + 1) % 50 == 0 or (i + 1) == total_pasal:
            print(f"   ➜ Progress: {i + 1}/{total_pasal} pasal diproses (Berhasil: {success_count}, Gagal: {error_count})")

    print("\n=== Proses Selesai ===")
    print(f"✅ Berhasil di-embed: {success_count} Pasal")
    print(f"❌ Gagal: {error_count} Pasal")
    
    await bridge.close()

if __name__ == "__main__":
    asyncio.run(main())
