"""Definisi inputSchema JSON untuk seluruh tool pada Satria MCP."""

from __future__ import annotations

from typing import Any

TOOL_INPUT_SCHEMAS: dict[str, dict[str, Any]] = {
    "cari_regulasi": {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Kata kunci peraturan, pasal, atau topik hukum Indonesia.",
            },
            "top_k": {
                "type": "integer",
                "default": 5,
                "minimum": 1,
                "maximum": 20,
            },
        },
        "required": ["query"],
    },
    "riset_cepat": {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Pertanyaan riset kebijakan atau informasi publik.",
            },
            "mode": {
                "type": "string",
                "enum": ["speed", "balanced"],
                "default": "speed",
            },
        },
        "required": ["query"],
    },
    "cek_kewenangan_daerah": {
        "type": "object",
        "properties": {
            "text": {
                "type": "string",
                "description": "Teks norma, rancangan pasal, atau topik urusan pemerintahan.",
            },
            "tingkat_pemerintahan": {
                "type": "string",
                "enum": ["pusat", "provinsi", "kabupaten_kota"],
                "default": "kabupaten_kota",
            },
            "jenis_peraturan": {
                "type": "string",
                "default": "PERDA",
            },
        },
        "required": ["text"],
    },
    "lacak_korespondensi": {
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "enum": ["create", "search", "update_status"],
                "default": "search",
            },
            "scope": {
                "type": "string",
                "enum": ["privat", "internal_kedinasan", "semua"],
                "default": "privat",
                "description": (
                    "Lingkup pencarian ('privat', 'internal_kedinasan', 'semua'). "
                    "Akses kedinasan hanya diizinkan untuk Administrator."
                ),
            },
            "target_user_id": {
                "type": "string",
                "description": "ID pengguna target untuk audit korespondensi privat (khusus Administrator).",
            },
            "all_users": {
                "type": "boolean",
                "default": False,
                "description": "Cari korespondensi lintas seluruh pengguna privat dalam tenant (khusus Administrator).",
            },
            "query": {"type": "string", "default": ""},
            "nomor_surat": {"type": "string"},
            "perihal": {"type": "string"},
            "pihak_terkait": {"type": "string", "default": "-"},
            "arah": {"type": "string", "enum": ["masuk", "keluar"], "default": "masuk"},
            "status": {
                "type": "string",
                "enum": ["baru", "diproses", "menunggu_tanda_tangan", "selesai"],
            },
            "record_id": {"type": "string"},
            "catatan_progres": {"type": "string"},
        },
        "required": ["action"],
    },
    "kelola_profil_saya": {
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "enum": ["view", "update", "reset"],
                "default": "view",
            },
            "patch": {
                "type": "object",
                "description": "Atribut kerja non-PII yang ingin diperbarui.",
            },
        },
        "required": ["action"],
    },
    "cek_status_job": {
        "type": "object",
        "properties": {
            "job_id": {
                "type": "string",
                "description": "ID antrean tugas berat dari ekstrak_dokumen atau riset_mendalam.",
            },
        },
        "required": ["job_id"],
    },
    "analisis_naskah_hukum": {
        "type": "object",
        "properties": {
            "text": {
                "type": "string",
                "description": (
                    "Naskah rancangan peraturan, pasal, kasus hukum, atau isi 'latest' / 'verified' "
                    "untuk otomatis mengambil naskah terverifikasi terakhir dari folder upload Anda."
                ),
            },
            "track": {
                "type": "string",
                "enum": ["auto", "track_a", "track_b", "bphn_6d"],
                "default": "auto",
                "description": (
                    "Jalur analisis: 'bphn_6d' (Standar Baku 6 Dimensi BPHN No. PHN-HN.01.03-07), "
                    "'track_a' (Harmonisasi & Batang Tubuh PUU), 'track_b' (Pendapat Hukum IRAC), atau 'auto'."
                ),
            },
            "jenis_peraturan": {"type": "string", "default": "PERDA"},
            "title": {
                "type": "string",
                "description": "Judul regulasi atau perihal naskah untuk evaluasi BPHN.",
                "default": "Evaluasi Naskah Regulasi",
            },
            "context_notes": {
                "type": "string",
                "description": "Catatan isu krusial atau konteks tambahan.",
            },
        },
        "required": ["text"],
    },
    "riset_mendalam": {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Topik riset regulasi mendalam multi-sumber.",
            },
            "save_to_private_kb": {
                "type": "boolean",
                "default": False,
                "description": "Simpan ringkasan ke ruang privat pengguna (bukan KB global).",
            },
        },
        "required": ["query"],
    },
    "ekstrak_dokumen": {
        "type": "object",
        "properties": {
            "file_path": {
                "type": "string",
                "default": "latest",
                "description": (
                    "Path relatif file dokumen di folder upload, atau isi 'latest' untuk otomatis "
                    "mengambil berkas terbaru (PDF/DOCX/XLSX) yang baru diunggah pengguna."
                ),
            },
            "mode": {
                "type": "string",
                "enum": ["auto", "verbatim", "diagram", "table"],
                "default": "auto",
                "description": (
                    "Mode ekstraksi/rekonstruksi: 'auto' (otomatis deteksi teks, tabel & diagram/gambar), "
                    "'diagram' (fokus konversi bagan ke Mermaid), 'table' (fokus Tabel Markdown), "
                    "atau 'verbatim' (hanya transkripsi teks)."
                ),
            },
            "async_mode": {
                "type": "boolean",
                "default": False,
                "description": "Jalankan sinkron (False, default) agar hasil langsung kembali, atau True untuk antrean asinkron.",
            },
        },
        "required": ["file_path"],
    },
}

