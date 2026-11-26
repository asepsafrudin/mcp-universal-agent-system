#!/usr/bin/env python3
"""
Skrip Ekstraksi & Distilasi Memori Naskah Dinas Gemini (Cross-Session Memory Harvester).

Menyisir:
1. Seluruh transkrip sesi percakapan Gemini di ~/.gemini/antigravity/brain/*/transcript.jsonl
2. Tabel memories PostgreSQL (namespace puu:*, korespondensi*, shared_legal*, setditjen_bangda*)

Menghasilkan basis data preseden dan preferensi terpelajari di:
storage/admin_data/korpus_preseden/
  ├── preferensi_redaksional_terpelajari.json
  ├── preseden_naskah_dinas.json
  └── ringkasan_ekstraksi_memori.md
"""
from __future__ import annotations

import datetime
import json
import logging
import os
import pathlib
import re
from typing import Any, Dict, List

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("memory-harvester")

ROOT = pathlib.Path(__file__).resolve().parents[1]
BRAIN_DIR = pathlib.Path.home() / ".gemini" / "antigravity" / "brain"
OUTPUT_DIR = ROOT / "storage" / "admin_data" / "korpus_preseden"


def _clean_user_prompt(text: str) -> str:
    """Membersihkan tag XML seperti <USER_REQUEST> dan metadata dari input pengguna."""
    if not text:
        return ""
    # Ekstrak isi dalam USER_REQUEST bila ada
    m = re.search(r"<USER_REQUEST>(.*?)</USER_REQUEST>", text, re.DOTALL)
    raw = m.group(1) if m else text
    # Hapus tag xml lain
    clean = re.sub(r"<[^>]+>", "", raw).strip()
    return clean


# Kata kunci pemicu koreksi atau instruksi tata naskah dinas
_KEYWORDS_NASKAH = [
    "nota dinas", "surat dinas", "naskah dinas", "sk kpa", "keputusan", "kepmen",
    "permendagri", "srikandi", "register puu", "tanda tangan", "redaksional",
    "koreksi", "inkonsistensi", "konsep akhir", "rancangan akhir", "net konsep",
    "koordinasi", "bagian keuangan", "halaman", "paragraf", "butir", "lampiran",
    "blok 501", "nomor ganda", "markdown", "pratinjau", "preview"
]


def harvest_transcripts(brain_root: pathlib.Path) -> Dict[str, Any]:
    """Menyisir seluruh folder brain untuk mengekstrak masukan pengguna dan pemanggilan tool."""
    user_feedback_list: List[Dict[str, Any]] = []
    generated_precedents: List[Dict[str, Any]] = []
    total_brains_scanned = 0
    total_steps_scanned = 0

    if not brain_root.exists():
        logger.warning("Brain directory %s tidak ditemukan.", brain_root)
        return {
            "user_feedback": [],
            "precedents": [],
            "stats": {"brains": 0, "steps": 0},
        }

    for brain_subdir in brain_root.iterdir():
        if not brain_subdir.is_dir():
            continue
        transcript_path = brain_subdir / ".system_generated" / "logs" / "transcript.jsonl"
        if not transcript_path.exists():
            continue

        total_brains_scanned += 1
        session_id = brain_subdir.name

        try:
            with open(transcript_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    total_steps_scanned += 1
                    try:
                        record = json.loads(line)
                    except Exception:
                        continue

                    step_type = record.get("type")
                    created_at = record.get("created_at", "")

                    # 1. Ekstraksi Koreksi & Preferensi Pengguna
                    if step_type == "USER_INPUT":
                        content = record.get("content", "")
                        clean_text = _clean_user_prompt(content)
                        if not clean_text:
                            continue
                        lower_text = clean_text.lower()
                        matched_kw = [kw for kw in _KEYWORDS_NASKAH if kw in lower_text]
                        if matched_kw:
                            # Klasifikasikan kategori pembelajaran
                            kategori = "umum"
                            if any(k in lower_text for k in ["rancangan", "konsep", "net", "istilah", "inkonsistensi"]):
                                kategori = "tata_istilah"
                            elif any(k in lower_text for k in ["koordinasi", "kerja sama", "pihak terkait", "bagian keuangan"]):
                                kategori = "koordinasi_unit"
                            elif any(k in lower_text for k in ["halaman", "tanda tangan", "spasi", "layout", "format"]):
                                kategori = "tata_letak"
                            elif any(k in lower_text for k in ["nomor", "register", "blok", "ganda", "puu"]):
                                kategori = "penomoran_register"
                            elif any(k in lower_text for k in ["markdown", "preview", "pratinjau", "pilihan"]):
                                kategori = "pratinjau_interaktif"

                            user_feedback_list.append({
                                "session_id": session_id,
                                "created_at": created_at,
                                "kategori": kategori,
                                "kata_kunci": matched_kw,
                                "pesan_pengguna": clean_text,
                            })

                    # 2. Ekstraksi Eksekusi Tool Naskah Dinas (Preseden Resmi)
                    elif step_type == "PLANNER_RESPONSE":
                        tool_calls = record.get("tool_calls", [])
                        for tc in tool_calls:
                            tname = tc.get("name", "")
                            args = tc.get("args", {})

                            actual_tool = tname
                            actual_args = args

                            # A. Antigravity lazy call_mcp_tool
                            if tname == "call_mcp_tool":
                                actual_tool = str(args.get("ToolName", ""))
                                actual_args = args.get("Arguments", {})

                            # B. Shell execution (curl atau python script ke port 8017)
                            elif tname == "run_command":
                                cmd = str(args.get("CommandLine", ""))
                                if "8017/tools/call" in cmd or "generate_nota_dinas" in cmd or "allocate_nomor_puu" in cmd:
                                    m_t = re.search(r'["\'](?:tool|name)["\']\s*:\s*["\'](\w+)["\']', cmd)
                                    m_h = re.search(r'["\']hal["\']\s*:\s*["\'](.*?)["\']', cmd)
                                    m_n = re.search(r'["\']nomor["\']\s*:\s*["\'](.*?)["\']', cmd)
                                    m_tier = re.search(r'["\']tier["\']\s*:\s*(\d+)', cmd)
                                    if m_t:
                                        actual_tool = m_t.group(1)
                                        actual_args = {
                                            "hal": m_h.group(1) if m_h else "",
                                            "nomor": m_n.group(1) if m_n else "",
                                            "tier": int(m_tier.group(1)) if m_tier else 1,
                                        }

                            if actual_tool in ("generate_nota_dinas", "preview_nota_dinas_markdown", "generate_surat_dinas", "allocate_nomor_puu"):
                                hal = str(actual_args.get("hal", "")).strip()
                                if hal:
                                    generated_precedents.append({
                                        "session_id": session_id,
                                        "created_at": created_at,
                                        "tool": actual_tool,
                                        "tier": actual_args.get("tier"),
                                        "nomor": actual_args.get("nomor"),
                                        "hal": hal,
                                        "tanggal": actual_args.get("tanggal"),
                                        "opening": actual_args.get("opening"),
                                        "points": actual_args.get("points"),
                                        "closing_request": actual_args.get("closing_request"),
                                        "closing": actual_args.get("closing"),
                                        "output_path": actual_args.get("output_path"),
                                    })
        except Exception as e:
            logger.debug("Gagal membaca transcript %s: %s", transcript_path, e)

    return {
        "user_feedback": user_feedback_list,
        "precedents": generated_precedents,
        "stats": {
            "brains_scanned": total_brains_scanned,
            "steps_scanned": total_steps_scanned,
        },
    }


def query_postgres_memories() -> List[Dict[str, Any]]:
    """Mengambil ingatan terstruktur domain PUU dan naskah dinas dari PostgreSQL."""
    memories: List[Dict[str, Any]] = []
    try:
        from dotenv import load_dotenv
        import psycopg2

        load_dotenv(ROOT / "config" / "env" / ".env.core")
        load_dotenv(ROOT / "config" / "env" / ".env.workspace")

        conn = psycopg2.connect(
            host=os.getenv("POSTGRES_HOST", "127.0.0.1"),
            port=int(os.getenv("POSTGRES_PORT", "5432")),
            user=os.getenv("POSTGRES_USER", "aseps"),
            password=os.getenv("POSTGRES_PASSWORD", ""),
            dbname=os.getenv("POSTGRES_DB", "mcp"),
            connect_timeout=3,
        )
        cur = conn.cursor()
        # S3-1: harvest membaca lintas namespace (audit).
        cur.execute("SET app.namespace_all = 'on'")
        cur.execute(
            """
            SELECT namespace, key, content, metadata, created_at
            FROM memories
            WHERE namespace LIKE 'puu:%' 
               OR namespace LIKE 'korespondensi%'
               OR namespace LIKE 'shared_legal%'
               OR namespace LIKE 'setditjen_bangda%'
               OR namespace = 'puu:antigravity:brain'
            ORDER BY created_at DESC;
            """
        )
        for row in cur.fetchall():
            memories.append({
                "namespace": row[0],
                "key": row[1],
                "content": row[2],
                "metadata": row[3],
                "created_at": str(row[4]) if row[4] else None,
            })
        conn.close()
    except Exception as e:
        logger.warning("Gagal query PostgreSQL memories: %s", e)

    return memories


def consolidate_learned_rules(feedback_list: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Mengkonsolidasikan dan merangkum preferensi terpelajari menjadi rulebook operasional."""
    grouped_by_cat: Dict[str, List[Dict[str, Any]]] = {}
    for item in feedback_list:
        cat = item["kategori"]
        grouped_by_cat.setdefault(cat, []).append(item)

    # Aturan emas hasil konsolidasi feedback berulang
    golden_rules = [
        {
            "id": "RULE-TERM-01",
            "kategori": "Tata Istilah",
            "aturan": "Untuk produk hukum penetapan/SK (seperti SK KPA / Keputusan Menteri), gunakan istilah baku 'Konsep Keputusan' atau 'Net Konsep'. Dilarang memakai 'Rancangan Akhir' yang lazimnya diperuntukkan bagi peraturan perundang-undangan (regeling).",
            "dasar_pembelajaran": "Koreksi inkonsistensi antara rancangan akhir vs konsep akhir merujuk pengantar Bagian Keuangan.",
        },
        {
            "id": "RULE-COORD-01",
            "kategori": "Koordinasi Lintas Unit",
            "aturan": "Pencermatan naskah keputusan oleh Substansi Perundang-Undangan WAJIB mencantumkan klausul koordinasi bersama unit pengusul (misal: Bagian Keuangan / Subdit Teknis) karena substansi materiil merupakan hasil kerja sama.",
            "dasar_pembelajaran": "Instruksi eksplisit bahwa naskah SK akhir adalah produk hasil kerja sama.",
        },
        {
            "id": "RULE-LAYOUT-01",
            "kategori": "Tata Letak & Tipografi",
            "aturan": "Nota Dinas 1 Halaman harus terkunci pas (Skenario A). DILARANG membiarkan tanda tangan yatim (nama, pangkat, NIP) tumpah sendirian ke Halaman 2. Jika muat 1 halaman, ruang tanda tangan dan margin paragraf disesuaikan efisien.",
            "dasar_pembelajaran": "Prinsip anti-tanda tangan yatim dan kebutuhan cetak PDF 1 lembar utuh.",
        },
        {
            "id": "RULE-REG-01",
            "kategori": "Register Digital PUU",
            "aturan": "Nomor korespondensi resmi PUU yang diterbitkan mesin AI menggunakan blok rentang khusus mulai dari 501 (misal 100.4.3/501/PUU) untuk membedakan dari register manual dan mencegah nomor ganda di arsip.",
            "dasar_pembelajaran": "Pemilihan Opsi 3 Register PUU dan alokasi blok 501+ di database.",
        },
        {
            "id": "RULE-PREVIEW-01",
            "kategori": "Pratinjau Interaktif",
            "aturan": "Wajib memberikan pratinjau teks lengkap dalam format Markdown di chat sebelum mencetak ke DOCX/PDF, serta memberikan opsi variasi paragraf alternatif jika formula kalimat belum disetujui pengguna.",
            "dasar_pembelajaran": "Permintaan pratinjau markdown dan pemilihan variasi redaksional.",
        },
    ]

    return {
        "tanggal_konsolidasi": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "total_masukan_terekam": len(feedback_list),
        "aturan_emas_terpelajari": golden_rules,
        "koleksi_masukan_per_kategori": grouped_by_cat,
    }


def main():
    logger.info("Memulai ekstraksi memori lintas sesi Gemini...")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Ekstrak dari seluruh Transkrip Brain
    harvest_data = harvest_transcripts(BRAIN_DIR)
    feedback_list = harvest_data["user_feedback"]
    precedents_list = harvest_data["precedents"]
    stats = harvest_data["stats"]
    logger.info(
        "Selesai menyisir %d brain (%d step). Ditemukan %d feedback relevan dan %d eksekusi naskah.",
        stats["brains_scanned"],
        stats["steps_scanned"],
        len(feedback_list),
        len(precedents_list),
    )

    # 2. Ekstrak dari PostgreSQL Memories
    pg_memories = query_postgres_memories()
    logger.info("Berhasil mengambil %d entri memori dari PostgreSQL.", len(pg_memories))

    # 3. Konsolidasi Aturan Emas
    learned_rules = consolidate_learned_rules(feedback_list)

    # 4. Simpan ke File JSON
    rules_path = OUTPUT_DIR / "preferensi_redaksional_terpelajari.json"
    with open(rules_path, "w", encoding="utf-8") as f:
        json.dump(learned_rules, f, ensure_ascii=False, indent=2)
    logger.info("Tersimpan: %s", rules_path)

    precedents_payload = {
        "tanggal_pembaruan": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "total_preseden_naskah": len(precedents_list),
        "total_memori_database": len(pg_memories),
        "preseden_naskah_dinas": precedents_list,
        "memori_terstruktur_db": pg_memories[:50],  # Ambil sampel teratas
    }
    precedents_path = OUTPUT_DIR / "preseden_naskah_dinas.json"
    with open(precedents_path, "w", encoding="utf-8") as f:
        json.dump(precedents_payload, f, ensure_ascii=False, indent=2)
    logger.info("Tersimpan: %s", precedents_path)

    # 5. Buat Laporan Markdown
    report_path = OUTPUT_DIR / "ringkasan_ekstraksi_memori.md"
    md_content = [
        "# 🧠 Ringkasan Ekstraksi & Distilasi Memori Naskah Dinas Gemini",
        "",
        f"- **Tanggal Ekstraksi**: {datetime.datetime.now().strftime('%d %B %Y %H:%M:%S')}",
        f"- **Jumlah Sesi Brain Disisir**: {stats['brains_scanned']} sesi",
        f"- **Jumlah Langkah Percakapan (Steps)**: {stats['steps_scanned']:,} steps",
        f"- **Jumlah Masukan/Koreksi Pengguna Terdeteksi**: {len(feedback_list)} masukan",
        f"- **Jumlah Preseden Naskah Dinas Ditemukan**: {len(precedents_list)} naskah",
        f"- **Jumlah Memori Terstruktur PostgreSQL**: {len(pg_memories)} baris",
        "",
        "---",
        "",
        "## 🏆 Aturan Emas & Preferensi Terpelajari (Golden Rules)",
        "",
    ]
    for r in learned_rules["aturan_emas_terpelajari"]:
        md_content.append(f"### {r['id']}: {r['kategori']}")
        md_content.append(f"> **Aturan**: {r['aturan']}")
        md_content.append(f"> *Dasar Pembelajaran*: {r['dasar_pembelajaran']}")
        md_content.append("")

    md_content.extend([
        "---",
        "",
        "## 📂 Berkas Output Korpus",
        f"1. `{rules_path}` (Aturan Terpelajari & Kategori Masukan)",
        f"2. `{precedents_path}` (Preseden Naskah Riil & Memori Database)",
        "",
        "> [!TIP] Berkas korpus ini dapat dimuat langsung oleh tool `mcp-office-server` agar agen tidak mengulang kesalahan masa lalu.",
    ])

    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md_content) + "\n")
    logger.info("Laporan tersimpan: %s", report_path)

    print("\n" + "=" * 60)
    print("✅ EKSTRAKSI MEMORI SUKSES")
    print(f"  • Sesi Disisir: {stats['brains_scanned']}")
    print(f"  • Masukan Pengguna: {len(feedback_list)}")
    print(f"  • Preseden Naskah: {len(precedents_list)}")
    print(f"  • Memori DB: {len(pg_memories)}")
    print(f"  • Output: {OUTPUT_DIR}")
    print("=" * 60)


if __name__ == "__main__":
    main()
