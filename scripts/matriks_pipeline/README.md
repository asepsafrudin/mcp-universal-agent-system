# Matriks Komparasi UU23 — Pipeline Registry (F-7)

Direktori terpusat untuk script mutasi `matriks_komparasi_lampiran_uu23.json`
(sebelumnya tersebar di `scripts/` dan `storage/reports/`).

## Tahapan (urutan eksekusi)

| # | Tahap | Script | Sifat |
|---|---|---|---|
| 1 | generate | `../build_matriks_komparasi_uu23.py` | builder utama: eksisting (DB `static.uu23_lampiran_*`) + K/L (GDrive JSON) + Daerah |
| 2 | inject_natuna | `inject_natuna.py` | inject usulan Natuna |
| 3 | inject_kalbar | `inject_kalbar_perumahan.py` | inject usulan Kalbar Bidang D — payload di `configs/inject_payloads/kalbar_*.json` |
| 4 | enrich_bpom | `enrich_bpom_matriks.py` | enrich matriks BPOM |
| 5 | enrich_ocr | `enrich_ocr_metadata.py` | enrich metadata OCR |
| 6 | update_perumahan_kl | `update_perumahan_kl.py` | update usulan perumahan K/L |
| 7 | audit_sampling | `audit_sampling_ocr.py` | audit sampling OCR (read-only) |
| 8 | recount | `recount_metadata.py` | hitung ulang `metadata.total_usulan_kl`/`total_usulan_daerah` dari array (sinkronisasi counter — remediasi audit §4c) |
| — | mapping | `map_all_sarmak_to_database.py` | util sinkronisasi sarmak ke DB (manual, bukan tahap rutin) |

## Menjalankan

```bash
# Lihat urutan tanpa eksekusi:
python3 scripts/matriks_pipeline/run_pipeline.py --dry-run

# Eksekusi penuh:
python3 scripts/matriks_pipeline/run_pipeline.py

# Eksekusi tahap tertentu saja:
python3 scripts/matriks_pipeline/run_pipeline.py inject_kalbar enrich_bpom
```

## Aturan

1. Payload data ad-hoc WAJIB disimpan di `configs/inject_payloads/*.json` — DILARANG literal data dalam kode.
2. Script baru yang memutasi master JSON didaftarkan di `run_pipeline.py` + tabel di atas.
3. Master JSON di-track git (`storage/reports/matriks_komparasi_lampiran_uu23.json`) — setiap run bermakna harus diikuti commit.

## Inventory Payload (`configs/inject_payloads/`)

| Payload File | Konsumen | Konten |
|---|---|---|
| `kalbar_meta.json` | `inject_kalbar_perumahan.py` | Meta 9 field dokumen Kalbar |
| `kalbar_usulan_D.json` | `inject_kalbar_perumahan.py` | 4 butir usulan Bidang D |
| `natuna_meta.json` | `inject_natuna.py` | Meta 9 field dokumen Natuna |
| `natuna_usulan_multi.json` | `inject_natuna.py` | 6 butir dalam 4 domain (kelautan 1, pangan 1, naker 1, lintas 3) |
| `bpom_meta.json` | `enrich_bpom_matriks.py` | Meta dokumen BPOM (instansi, GDrive ID/URL, format) |
| `bpom_usulan.json` | `enrich_bpom_matriks.py` | 3 butir usulan + 1 sub-level summary |
| `pkp_usulan_D.json` | `update_perumahan_kl.py` | 1 butir usulan Kementerian PKP (Bidang D) |

**Status (2026-10-12):** Keempat script ber-payload sudah 100% logika-murni (F-7 tahap 1 + tahap 2 selesai). `enrich_ocr_metadata.py` memang tanpa payload (transformasi murni atas `index_sarmak_pemda_gdrive.json`) — path-nya dikonstantakan di header script.

## Script Legacy / Out-of-Band (DEPRECATED)

Mutator di luar `run_pipeline.py` yang ditinggalkan pasca audit §4b/§4c. Semuanya
kini menolak jalan kecuali `MCP_ALLOW_LEGACY=1` diset (untuk migrasi darurat).

| Script | Alasan deprecate |
|---|---|
| `../fix_json_matriks_komparasi.py` | Hand-patch `kewenangan_eksisting` D2 — penyebab drift butir eksisting (§4b). Sumber eksisting = DB. |
| `../dedup_and_enrich_lampiran.py` | Mutasi sumber K/L out-of-band (tidak tercatat pipeline). |
| `../sync_pemda_to_matriks_komparasi.py` | Mapping DIM pemda out-of-band. |

## Utilitas (di luar STAGES, manual)

| Script | Fungsi | Sifat |
|---|---|---|
| `migrate_reconcile_section4.py` | Rekonsiliasi sekali §4b (reset B3/D2 dari DB) + §4c (N→B). Idempoten. | butuh DB |
| `audit_reproducibility.py` | Guard READ-ONLY: bandingkan entri K/L vs sumber (MISROUTE / LABEL-MISMATCH). | read-only |

## Riwayat Remediasi (traceability)

| Tanggal | Temuan | Perubahan | Referensi |
|---|---|---|---|
| 2026-10-12 | §4c — usulan BPOM Perlindungan Konsumen mendarat di Bidang **T (STATISTIK)** karena `enrich_bpom_matriks.py` masih cek `kode == "T"` (skema lama), padahal PERDAGANGAN kini **"DD"** | Cek `kode == "DD"`; dedup berbasis `substansi`; tambah cleanup salinan salah tempat dari bidang non-perdagangan | `enrich_bpom_matriks.py` docstring; audit §4c/§4d |
| 2026-10-12 | §4c — `metadata.total_usulan_kl`/`total_usulan_daerah` stale (ditulis sekali oleh generator, tidak diperbarui mutator hilir) | Tahap **recount** baru (`recount_metadata.py`) di akhir pipeline menghitung ulang counter dari array | `recount_metadata.py`; audit §4c/§4d |
| 2026-10-12 | §4b — drift butir eksisting (JSON 568 vs DB/MD 565): B3 +3 butir fiktif, D2 relokasi | Migrasi bedah reset B3/D2 dari DB; `fix_json_matriks_komparasi.py` di-deprecate | `migrate_reconcile_section4.py`; audit §4b/§4e |
| 2026-10-12 | §4c — +2 anomali usulan K/L Bidang N | Migrasi bedah mengembalikan 2 entri N→B + koreksi `bidang_nama_asli`; guard anti-berulang | `migrate_reconcile_section4.py`, `audit_reproducibility.py`; audit §4c/§4e |
| 2026-10-12 | Bug laten terpicu clean re-run | `enrich_ocr_metadata.py`: akses field index robust (index tak punya key `size`) | `enrich_ocr_metadata.py`; audit §4e |

