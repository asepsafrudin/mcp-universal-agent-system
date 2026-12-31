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
            "regulation": {
                "type": "string",
                "description": "Regulasi fokus atau dasar hukum acuan (contoh: 'UU 23/2014', 'UU 1/2022', 'PP 12/2017').",
                "default": "UU 23/2014",
            },
            "top_k": {
                "type": "integer",
                "default": 8,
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
                "description": (
                    "Pertanyaan riset kebijakan/informasi publik, atau URL langsung (https://...) "
                    "untuk diekstrak cepat ke Markdown bersih menggunakan Lightpanda V8."
                ),
            },
            "mode": {
                "type": "string",
                "enum": ["speed", "balanced", "quality"],
                "default": "speed",
                "description": "Mode Vane v1.12.2: 'speed' (cepat), 'balanced' (multi-sumber + Lightpanda), 'quality' (deep research).",
            },
            "url": {
                "type": "string",
                "description": "Opsional: URL spesifik untuk langsung di-scrape dengan Lightpanda V8 reader-mode.",
            },
        },
        "required": ["query"],
    },
    "baca_halaman_web": {
        "type": "object",
        "properties": {
            "url": {
                "type": "string",
                "description": (
                    "URL publik (http:// atau https://) yang akan dibaca/di-scrape."
                ),
            },
            "timeout_secs": {
                "type": "integer",
                "minimum": 1,
                "maximum": 30,
                "default": 15,
                "description": "Batas waktu permintaan dalam detik (1-30).",
            },
            "max_chars": {
                "type": "integer",
                "minimum": 100,
                "maximum": 200000,
                "default": 16000,
                "description": "Panjang maksimum keluaran Markdown dalam karakter.",
            },
        },
        "required": ["url"],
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
                "enum": ["privat", "internal_kedinasan", "srikandi", "semua"],
                "default": "privat",
                "description": (
                    "Lingkup pencarian ('privat', 'internal_kedinasan', 'srikandi', 'semua'). "
                    "Gunakan 'srikandi' atau 'semua' untuk menelusuri database hasil scraping SRIKANDI "
                    "(srikandi_surat & lampiran srikandi_vector_index). "
                    "Akses kedinasan & SRIKANDI hanya diizinkan untuk Administrator."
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
                "enum": ["auto", "track_a", "track_b", "bphn_6d", "7_pillars"],
                "default": "auto",
                "description": (
                    "Jalur analisis: 'bphn_6d' (Standar Baku 6 Dimensi BPHN No. PHN-HN.01.03-07), "
                    "'7_pillars' (Evaluasi 7 Pilar DIM v2.0 & Matriks Disposisi 6 Kode Resmi), "
                    "'track_a' (Harmonisasi & Batang Tubuh PUU), 'track_b' (Pendapat Hukum IRAC), atau 'auto'."
                ),
            },
            "jenis_peraturan": {"type": "string", "default": "PERDA"},
            "title": {
                "type": "string",
                "description": "Judul regulasi atau perihal naskah untuk evaluasi BPHN / 7 Pilar DIM.",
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
            "sub_queries": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Opsional: daftar sub-kueri turunan untuk riset multi-tahap Vane.",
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
    "buat_visualisasi": {
        "type": "object",
        "properties": {
            "kind": {
                "type": "string",
                "enum": ["chart", "table", "diagram"],
                "description": "Jenis visualisasi: 'chart' (grafik), 'table' (tabel interaktif), atau 'diagram' (Mermaid).",
            },
            "title": {
                "type": "string",
                "default": "Visualisasi Satria AI",
                "description": "Judul grafik, tabel, atau diagram.",
            },
            "chart_type": {
                "type": "string",
                "enum": ["bar", "line", "pie", "doughnut"],
                "default": "bar",
                "description": "Tipe grafik saat kind='chart'.",
            },
            "diagram_type": {
                "type": "string",
                "enum": ["flowchart", "sequence", "hierarchy"],
                "default": "flowchart",
                "description": "Tipe diagram saat kind='diagram'.",
            },
            "direction": {
                "type": "string",
                "enum": ["TD", "LR"],
                "default": "TD",
                "description": "Arah tata letak flowchart/hierarchy ('TD' atau 'LR').",
            },
            "labels": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Label kategori sumbu X (untuk chart) atau header kolom (untuk table).",
            },
            "series": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "values": {"type": "array", "items": {"type": "number"}},
                    },
                    "required": ["values"],
                },
                "description": "Daftar seri data [{name, values}] untuk kind='chart'.",
            },
            "rows": {
                "type": "array",
                "items": {"type": "array"},
                "description": "Baris data untuk kind='table'.",
            },
            "nodes": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "label": {"type": "string"},
                    },
                    "required": ["id", "label"],
                },
                "description": "Daftar simpul [{id, label}] untuk kind='diagram'.",
            },
            "edges": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "from": {"type": "string"},
                        "to": {"type": "string"},
                        "label": {"type": "string"},
                    },
                    "required": ["from", "to"],
                },
                "description": "Daftar relasi [{from, to, label?}] untuk kind='diagram'.",
            },
            "artifact_id": {
                "type": "string",
                "default": "satria-visual-output",
                "description": "Identifier tetap untuk pembaruan in-place di panel Artifacts.",
            },
        },
        "required": ["kind"],
    },
    "kueri_korpus_terstruktur": {
        "type": "object",
        "properties": {
            "domain": {
                "type": "string",
                "enum": [
                    "knowledge",
                    "korespondensi_privat",
                    "produk_hukum",
                    "struktur_tim",
                    "peraturan_scraped",
                ],
                "default": "knowledge",
                "description": (
                    "Target korpus: 'peraturan_scraped' (indeks 3.100+ peraturan BPK & peraturan.go.id hasil scraping cronjob), "
                    "'produk_hukum' (indeks peraturan, produk kebijakan & Surat Menteri "
                    "GDrive + teks OCR), 'struktur_tim' (master struktur organisasi & tim kerja Bangda "
                    "tanpa NIP), 'knowledge' (basis pengetahuan umum), atau 'korespondensi_privat'."
                ),
            },
            "agregasi": {
                "type": "string",
                "enum": ["daftar", "hitung_per_kategori", "ringkasan_periode"],
                "default": "daftar",
                "description": "Jenis keluaran: daftar item ter-rerank, hitungan per kategori, atau ringkasan per tanggal.",
            },
            "kata_kunci": {
                "type": "string",
                "default": "",
                "description": "Kata kunci filter opsional.",
            },
            "filter": {
                "type": "object",
                "properties": {
                    "project": {
                        "type": "string",
                        "description": (
                            "Filter project/sumber/jenis. Untuk domain='peraturan_scraped', isi jenis/sumber: "
                            "'uu', 'pp', 'perpres', 'permendagri', 'permen', 'peraturan_bpk', atau 'peraturan_goid'."
                        ),
                    },
                    "status": {"type": "string"},
                    "arah": {"type": "string", "enum": ["masuk", "keluar"]},
                    "tanggal_dari": {"type": "string", "description": "Format YYYY-MM-DD"},
                    "tanggal_sampai": {"type": "string", "description": "Format YYYY-MM-DD"},
                },
                "additionalProperties": False,
            },
            "limit": {
                "type": "integer",
                "minimum": 1,
                "maximum": 20,
                "default": 8,
            },
            "offset": {
                "type": "integer",
                "minimum": 0,
                "maximum": 5000,
                "default": 0,
                "description": "Offset paginasi untuk mengambil halaman berikutnya (mis. 0, 20, 40).",
            },
        },
        "required": ["domain"],
    },
}

