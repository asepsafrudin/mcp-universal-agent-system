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
