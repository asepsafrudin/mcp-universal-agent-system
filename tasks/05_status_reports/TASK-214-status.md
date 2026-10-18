# TASK-214 Status

**Task:** [TASK-214: HTML Matriks — Render Tabel per-Dokumen (Read-Only; Contoh: Kulon Progo)](../02_completed/TASK-214-html-matriks-render-tabel.md)  
**Last Updated:** 2026-10-17  
**Updated By:** agent

---

## Current Status: COMPLETED

## Progress Checklist
- [x] Persiapan: task + status report
- [x] Fase A — Recon dokumen matriks + periksa `build_doc_html.py` (read-only)
- [x] Fase B — Implementasi render tabel + contoh Kulon Progo

## Implementasi

`scripts/build_doc_html.py` (generator TASK-208) mendapat:

| Tambahan | Fungsi |
| :--- | :--- |
| `--source-tables` | Render seksi **“Matriks Sumber (Verbatim)”** dari tabel markdown **berkas sumber** (`dokumen_sumber` di manifest), bukan dari record |
| `extract_source_tables()` | Ambil blok tabel pipe + heading terdekat dari sumber (frontmatter dilewati) |
| `verify_source_tables()` | Uji verbatim **per sel** tabel sumber terhadap HTML; dipanggil otomatis oleh `--verify` bila seksi ada |

## Bukti (Kulon Progo)

| Item | Nilai |
| :--- | :--- |
| Berkas sumber | `storage/reports/saran_masukan_daerah_extracted/16_Kab_Kulon_Progo_Matriks_Usulan_Kewenangan.md` |
| Blok tabel dirender | **3** (semua 5 kolom: 36 + 3 + 3 baris) |
| Verifikasi verbatim | **116 sel OK** · 282 baris substantif · `LULUS 1/1` |
| Keluaran internal | `storage/reports/saran_masukan_html/SARM_DAERAH_16_Kulon_Progo.html` |
| Keluaran publik (teredaksi) | `storage/reports/saran_masukan_html_publik/SARM_DAERAH_16_Kulon_Progo.html` |
| Keterjangkauan | `GET http://127.0.0.1:8085/dokumen/SARM_DAERAH_16_Kulon_Progo.html` → **HTTP 200** (248.909 byte) |
| Jaringan | Tidak ada rujukan eksternal; tanpa port/layanan baru |

## Verification
| Aspek | Status | Detail |
|-------|--------|--------|
| Code | ✅ | `scripts/build_doc_html.py` — `ruff` bersih |
| Data | ✅ | Read-only; dataset/container tidak diubah |
| Kanal | ✅ | Server proyek :8085 menyajikan halaman teredaksi |
| Docs | ✅ | `README.md` §7 + `serve/README.md` |

## Blockers
None.
