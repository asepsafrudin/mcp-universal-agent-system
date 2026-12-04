# SOP Mutu Atomisasi Saran & Masukan (md → butir `SARM-KL/DAERAH-xx-yyy`)

> **Berlaku untuk:** proses atomisasi berkas hasil ekstraksi (`storage/reports/{kategori}_extracted/*.md`)
> menjadi rekaman butir usulan (`storage/processed/saran_masukan_atomik/`).
> **Kaitan:** Hukum ke-7 *Zero Entity Loss* pada [`SKILL.md`](../SKILL.md) dan gerbang
> `ForensicQualityGate` (§5) untuk lapisan ekstraksi.

## 1. Mengapa SOP Ini Ada

Kasus nyata: dokumen `03_ANRI_...md` memuat **3 Sub Urusan** pada matriks lampiran
(1. Kebijakan/Pembinaan/Pengawasan, 2. Pengelolaan Arsip, 3. Pengembangan Sumber Daya
Kearsipan), namun output atomisasi hanya memuat **2 butir** (`SARM-KL-03-001/002`).
Sub Urusan ke-3 hilang total. Penyebab: builder `build_anri()` di
`scripts/batch_extract_infra_digital.py` **menuliskan butir secara hard-code manual**,
bukan menurunkan dari berkas sumber — sehingga tidak ada mekanisme yang mendeteksi
baris yang terlewat.

## 2. Aturan Wajib

1. **Larangan Builder Hard-Code.** Atomisasi DILARANG menuliskan butir secara manual/
   hard-code tanpa rujukan deterministik ke berkas sumber. Builder wajib menurunkan
   butir dari `.md` sumber (seperti `atomize_saran_kl_squad2.py`) **atau**, bila terpaksa
   manual, WAJIB lolos *entity guard* (butir 3) sebelum dianggap selesai.
2. **Satu Entitas Sumber = Minimal Satu Unit Output.** Setiap baris bernomor pada kolom
   `No.` matriks usulan (mis. `1.`, `2.`, `3.`) wajib menghasilkan minimal satu butir
   output. Pemadatan sah (mis. restrukturisasi yang menyarikan 10 sub-urusan ke satu butir)
   tetap harus memuat **semua label entitas** di dalam butir tersebut (di badan, matriks,
   atau daftar norma baru) — jika tidak, itu kehilangan entitas.
3. **Guard Kelengkapan Entitas (Zero Entity Loss).** Jalankan validator sebelum ingest:
   ```bash
   /home/aseps/MCP/.venv/bin/python scripts/lint_sarmak_atomik.py \
       storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.jsonl
   ```
   Guard mengekstrak label entitas (kolom Sub Urusan/Pasal/Substansi) dari tabel matriks
   usulan sumber, lalu memastikan setiap label muncul di rekaman output. Label yang hilang
   dilaporkan sebagai `[ZERO ENTITY LOSS]`. Gunakan `--lenient` untuk menjadikannya
   peringatan (tinjau manual) dan `--no-entity-guard` untuk mematikan.
4. **Provenans (reproduktibilitas).** Catat `sha256_sumber` berkas sumber pada frontmatter
   agar audit dapat diulang pada artefak yang identik, dan tidak tertukar dengan salinan
   GDrive duplikat.

## 3. Alur Kerja Baku (Definition of Done Atomisasi)

```
[1] Ekstraksi md (universal-document-extractor)  →  lolos ForensicQualityGate
[2] Atomisasi md → butir                         →  builder deterministik (bukan hard-code)
[3] Guard entitas: lint_sarmak_atomik.py         →  0 temuan [ZERO ENTITY LOSS]
[4] Ingest ke storage/processed/... + manifest    →  sha256_sumber tercatat
```

Dokumen hanya boleh dinyatakan **SELESAI** jika langkah [3] bersih (atau setiap temuan
telah ditinjau dan dijustifikasi secara eksplisit).

## 4. Hasil Audit Korpus Awal (Baseline)

Diterapkan pada korpus atomisasi, guard menemukan 2 cacat — keduanya **SUDAH DIPERBAIKI**:
- `03_ANRI_...` → Sub Urusan #3 ("Pengembangan Sumber Daya Kearsipan") hilang. Diperbaiki dengan
  menambah butir `SARM-KL-03-003`.
- `33_Kementerian_PU_...` → daftar butir keliru (memuat "Permukiman"/"Penataan Bangunan" yang tidak
  ada di sumber). Sumber sebenarnya: Sumber Daya Air, Air Minum, Persampahan, **Air Limbah Domestik**,
  Drainase, **Kawasan Strategis**, Bangunan Gedung, Jalan, **Prasarana Strategis**, Jasa Konstruksi.
  Diperbaiki pada `build_pu()`.

Delapan batch lain (daerah squad 1/5, KL squad 2/3/4, pilot, dsb.) bersih.

### Penegakan Otomatis (Fail-Fast)
Builder `scripts/batch_extract_infra_digital.py` dan `scripts/batch_extract_pu_perumahan.py` kini
memanggil `find_entity_loss()` **sebelum menulis berkas**: bila ada entitas sumber yang tidak
terwakili, build **dibatalkan** (`SystemExit`) sehingga kehilangan baris tidak lagi bisa lolos diam-diam.
