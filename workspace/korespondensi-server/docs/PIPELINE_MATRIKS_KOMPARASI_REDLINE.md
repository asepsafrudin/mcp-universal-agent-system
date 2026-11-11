# Pipeline Matriks Komparasi Perubahan UU No. 23 Tahun 2014 — Sanding Redline v4

> **Tujuan dokumen ini:** jejak dokumentasi lengkap agar agen lain dapat menelusuri
> **rute** dan **asal-usul** setiap artefak Matriks Komparasi Perubahan UU 23/2014,
> dari data mentah hingga berkas publik yang disajikan.
>
> **Pemilik:** `evaluasi-uu23` · **Diperbarui:** 2026-10-16

---

## 1. Ringkasan

Dokumen matriks mempersandingkan (**redline**) naskah asli UU 23/2014 dengan **837 butir
usulan perubahan** dari Kementerian/Lembaga dan Pemerintah Daerah. Sumber usulan adalah
**Golden Dataset atomik** (`sarmak_master_atomik.json`) — bukan lagi `master_dim_*` lama.

Struktur dokumen:
| Bagian | Isi | Butir |
| :--- | :--- | :---: |
| **I** | Batang Tubuh (pasal per pasal) | 209 |
| **II** | Lampiran — pembagian 32 urusan konkuren (A–FF) | 297 |
| **II-C** | Kajian Permasalahan Lampiran (bukan usulan sub-urusan) | 86 |
| **III** | Apendiks residu (terkait BAB / belum terpetakan ke pasal) | 245 |
| | **TOTAL (zero-entity-loss)** | **837** |

### Klasifikasi record lampiran (`kelas_lampiran`)
| Kelas | Jumlah | Perlakuan |
| :--- | :---: | :--- |
| `LAMPIRAN_VALID` | 181 | sub cocok nomenklatur resmi UU 23/2014 |
| `USULAN_SUB_BARU` | 44 | usulan sub baru dari tabel — tetap Bagian II, ditandai ⚠ |
| `KAJIAN_NARATIF` | 86 | **direklasifikasi** → Bagian II-C (bukan usulan sub-urusan) |
| `REVIEW` | 72 | perlu telaah manual (lihat `storage/reports/kandidat_reklasifikasi_lampiran_v4.md`) |

---

## 2. Diagram Alur (rute lengkap)

```
[Batch atomisasi JSONL]                      storage/processed/saran_masukan_atomik/json/*.jsonl
         │
         │  (1) python3 scripts/compile_master_dataset.py
         ▼
sarmak_master_atomik.json (837 butir)        storage/processed/saran_masukan_atomik/json/
         │
         │  (2) python3 scripts/enrich_sarmak_bidang.py     ← IDEMPOTEN, dipanggil otomatis oleh (1)
         ▼
sarmak_master_atomik.json (+ bidang_urusan terderivasi)
         │
         │  (2b) python3 scripts/audit_reklasifikasi_lampiran.py --apply   ← pindahkan KAJIAN_NARATIF
         ▼
sarmak_master_atomik.json (target_uu23 disetel ulang + kelas_lampiran)
         │
         │  (3) python3 workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py
         ▼
matriks-komparasi-perubahan-uu23-redline.md  workspace/korespondensi-server/docs/
         │
         │  (4) .venv/bin/python scripts/render_matriks_html.py
         ▼
matriks-komparasi-perubahan-uu23-redline.html   storage/reports/
         │
         │  (5) python3 scripts/publish_public.py         (manifest → assets + index + PII scan)
         ▼
public/assets/matriks-komparasi-perubahan-uu23-redline.html   (kanal publik)
```

**Rute baca publik:** `public/index.html` → `assets/matriks-komparasi-perubahan-uu23-redline.html`.

---

## 3. Sumber Data (input)

| Peran | Path |
| :--- | :--- |
| Batch usulan atomik (hulu) | `storage/processed/saran_masukan_atomik/json/*.jsonl` |
| Master usulan atomik | `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json` |
| Skema atomik | `config/schemas/sarmak_atomik.schema.json` (+ linter `scripts/lint_sarmak_atomik.py`) |
| Baseline batang tubuh (naskah asli UU 23/2014) | `storage/reports/uu23_2014_naskah_asli.json` |
| Baseline lampiran (sub-urusan & kewenangan eksisting) | `storage/reports/matriks_komparasi_lampiran_uu23.json` |
| Metadata surat K/L | `storage/reports/saran_masukan_kl_extracted/manifest_ekstraksi.json` |
| Metadata surat Daerah | `storage/reports/saran_masukan_daerah_extracted/manifest_ekstraksi.json` |
| Berkas sumber bersih (heading BIDANG/X) | `storage/reports/saran_masukan_{kl,daerah}_extracted/*.md` |

---

## 4. Tahapan & Perintah

```bash
# (1) Kompilasi master atomik dari batch  (+ (2) enrichment otomatis di akhir)
python3 scripts/compile_master_dataset.py

# (2) Enrichment bidang_urusan (jalankan manual bila tidak lewat langkah 1)
python3 scripts/enrich_sarmak_bidang.py            # tambahkan --dry-run untuk uji tanpa tulis

# (2b) Reklasifikasi lampiran: geser KAJIAN_NARATIF ke dataset atomik (opsi a, idempoten)
python3 scripts/audit_reklasifikasi_lampiran.py --apply   # tanpa --apply = hanya audit

# (3) Generator Markdown sanding redline
python3 workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py

# (4) Renderer HTML ber-navigasi (footer memuat jejak pipeline ini)
/home/aseps/MCP/.venv/bin/python scripts/render_matriks_html.py

# (5) Publikasi ke kanal publik (salin aset + render index + PII scan)
python3 scripts/publish_public.py
```

---

## 5. Output & Rute

| Artefak | Path | Keterangan |
| :--- | :--- | :--- |
| Markdown (internal) | `workspace/korespondensi-server/docs/matriks-komparasi-perubahan-uu23-redline.md` | Sumber render |
| HTML ber-navigasi | `storage/reports/matriks-komparasi-perubahan-uu23-redline.html` | Sidebar TOC + pencarian baris |
| **Publik** | `public/assets/matriks-komparasi-perubahan-uu23-redline.html` | Disalin oleh `publish_public.py` |
| Residu (bahan bangun ulang Bagian BAB) | `storage/reports/matriks_komparasi_residu_v4.json` | 245 butir |
| Laporan derivasi bidang | `storage/reports/audit_derivasi_bidang_v4.md` | Provenance tiap record |
| Kandidat & hasil reklasifikasi lampiran | `storage/reports/kandidat_reklasifikasi_lampiran_v4.{json,md}` | 383 record + kelas & alasan |
| Backup pra-reklasifikasi (dataset) | `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json.reklas.bak` | Rollback satu langkah |

Entri manifest kanal publik: `public/manifest.json` → `id: matriks-komparasi-perubahan-uu23-redline`.

**Disajikan oleh korespondensi-server (agar dapat dibaca dari luar WSL):** `src/web_app.py`
me-mount folder `public/` (read-only) di rute **`/public`**. Akses:

| Tujuan | URL |
| :--- | :--- |
| Hub kanal publik (registry) | `http://localhost:8082/public/` |
| Matriks redline (berkas ini) | `http://localhost:8082/public/assets/matriks-komparasi-perubahan-uu23-redline.html` |

Port default `8082` (env `WEB_PORT`).

---

## 6. Gerbang Verifikasi (harus hijau sebelum dipublikasikan)

1. **Rekonsiliasi zero-entity-loss:** `Bagian I + II + II-B + III == 837` (assert di generator).
2. **Skema:** `python3 scripts/lint_sarmak_atomik.py storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.jsonl` → 837 lolos.
3. **Integritas tabel Markdown:** tidak ada baris dengan jumlah kolom tak konsisten.
4. **Anchor TOC:** setiap tautan `#huruf-*` punya target.
5. **PII (kanal publik):** `publish_public.py` melaporkan "PII scan bersih".

---

## 7. Catatan Kualitas & Keterbatasan

- **Derivasi bidang bertingkat** (`enrich_sarmak_bidang.py`): 46 `sub-baseline`, 24 `sub-section`,
  17 `doc-single`, 83 `keyword`, 13 `instansi`, 1 `unresolved`. Field `bidang_derivation` pada
  setiap record mencatat metodenya. Tier `keyword`/`instansi` bersifat heuristik.
- **Anchoring sub-urusan (generator):** `resolve_bidang` memvalidasi `bidang_urusan` terhadap
  `sub_bidang_urusan`: cocok **di dalam bidang** (`bidang+sub`), atau dicari ke seluruh 32 urusan
  (`sub-global`) untuk mengoreksi bidang yang keliru. Pencocokan sub memakai exact → *word-contain*
  → fuzzy (≥0.85). Ini mencegah dua jenis cacat visual: (a) baris nyasar ke bidang salah, dan
  (b) kolom *Naskah Asli Eksisting* menampilkan "—" padahal baseline memuat datanya.
- **Bagian Arsitektur BAB** sengaja belum disertakan (akan dibangun ulang dari sumber);
  usulan terkait BAB diparkir di **Bagian III**.
- **Reklasifikasi lampiran (opsi a):** record bersumber dari *catatan permasalahan* (bukan tabel
  sub-urusan) dipindah ke `KAJIAN_NARATIF` (`scripts/audit_reklasifikasi_lampiran.py --apply`).
  Reklasifikasi disimpan **di dataset atomik** (`target_uu23`), disertai field `kelas_lampiran`
  untuk jejak. Sisa `REVIEW` (72) menunggu telaah manual.
- **Override instansi (bidang di luar UU 23):** bila sebuah instansi mengusulkan bidang yang tidak
  ada di 32 urusan UU 23/2014, record-nya disauhkan ke bidang terdekat secara otoritatif.
  Contoh: **KP2MI** mengusulkan bidang *"Pekerja Migran Indonesia"* → disauhkan ke **G (Tenaga Kerja)**
  (`INSTANSI_BIDANG_OVERRIDE` di generator & enrichment, metode `doc-override`, 7 record).
- **PII:** HTML publik meredaksi NIP/NIK (16+ digit), email, & telepon. Markdown internal tetap verbatim.
- **Baseline naskah asli** (`uu23_2014_naskah_asli.json`) memiliki sisa artefak ekstraksi
  (mis. catchword/typo) yang berada di luar cakupan pipeline ini.

---

*Dokumen ini bagian dari jejak dokumentasi pipeline; sinkron dengan footer pada berkas HTML.*
