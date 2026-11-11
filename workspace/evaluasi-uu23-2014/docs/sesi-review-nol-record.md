# Sesi Review — Berkas Klaster Nol-Record (Titik Mulai)

> **Baca berkas ini lebih dulu.** Ini titik serah terima untuk sesi yang fokus **menyamakan
> persepsi atas rumusan data** dari **dua berkas klaster yang ada di klaster markdown tetapi
> nol record** di dataset kanonik. Dibuat: **2026-10-17**.
>
> **STATUS (2026-10-17):** **SELESAI.** Fase A + `KL-02` (dipromosikan ke produksi, #23) + `KL-14`
> (didaftarkan **nol-butir sah** via registry `NOL_BUTIR`, #24). Master 837→**839**, manifest **44 dok**;
> kanal publik redline terbit (839). **Sisa (di luar scope):** isolasi output harness uji + arsip task.

## 1. Tujuan sesi

Review manual **satu per satu** dua dokumen sumber, membandingkan **rumusan data yang kita bangun**
(dataset atomik) dengan **fakta di dokumen sumber**, lalu memutuskan tindakan yang benar untuk tiap
berkas. Prinsip: **ekstraksi harus sesuai fakta**; jangan mengubah sumber (`inputs/`), jangan mengetik
ulang isi — keputusan dicatat sebagai **atestasi** yang dapat diaudit.

## 2. Dua berkas sasaran (fakta awal — belum diverifikasi manusia)

| Berkas klaster | Kode | Klaim header | Record di master | Catatan |
| :--- | :--- | :--- | ---: | :--- |
| `inputs/markdown/kl/SARM_KL_02_Kemhan_clean.md` | `SARM-KL-02` | **2 butir** | **0** | Bagian II memuat `[SARM-KL-02-001] …` → **usulan ada tapi tak ter-ingest** |
| `inputs/markdown/kl/SARM_KL_14_Kemenhub_Suplemen_clean.md` | `SARM-KL-14` | **0 butir** | **0** | Hanya surat pengantar; matriks usulan ada di berkas 15 (`SARM_KL_15`, 3 record) |

Bukti awal: `grep "SARM-KL-02-\|SARM-KL-14-"` pada `inputs/master/` → **0 kecocokan**.

**Kedua berkas tidak ada di `manifests/dokumen_sumber.json`** (manifest berbasis record; berkas tanpa
record tak masuk). Karena itu keduanya "tak terpetakan" — persis sisa kasus setelah Fase 1b.

## 3. Pertanyaan yang harus dijawab per berkas

1. **Isi fakta:** apakah benar ada usulan atomik? Berapa butir? (bandingkan klaim header vs isi)
2. **Kenapa nol record:** (a) usulan memang tidak ada (pengantar saja), (b) usulan ada tetapi
   atomizer melewatkannya, atau (c) sengaja dikonsolidasi ke berkas lain?
3. **Tindakan:**
   - Jika **ada usulan yang terlewat** (dugaan untuk `KL-02`): susun rencana **atomize + ingest**
     (regenerasi dataset kanonik bergerbang: `.bak` + dry-run + `--apply` + persetujuan pemilik),
     lalu segarkan snapshot `inputs/SOURCES.json`.
   - Jika **memang 0 butir** (dugaan untuk `KL-14`): dokumentasikan sebagai **nol-butir final**
     (mis. tambahkan entri manifest bertanda `nol_butir: true` / catatan `konsolidasi`), tanpa mengarang data.

## 4. Alat & di mana datanya

- **Sumber verbatim (beku):** `inputs/markdown/kl/SARM_KL_02_Kemhan_clean.md`, `…KL_14_…_clean.md`
  (jangan disunting).
- **Dataset kanonik:** `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.{json,jsonl}`;
  snapshot beku `inputs/master/`.
- **Manifest:** `manifests/dokumen_sumber.json`.
- **Skema + linter:** `config/schemas/sarmak_atomik.schema.json` · `scripts/lint_sarmak_atomik.py`.
- **Atomizer (deterministik):** `scripts/atomize_saran_kl_squad2.py`.
- **Harness review** `review/build_review_page.py` **tidak berlaku** untuk berkas nol-record
  (butuh record). Untuk 0-record, review = **manual vs sumber**, dicatat sebagai atestasi/naskah keputusan.
- **Kanal baca** `:8085/dokumen/` (read-only) hanya memuat 43 halaman klaster ber-record.

## 5. Protokol kerja (per berkas)

1. Buka sumber verbatim; hitung butir usulan nyata (heading `📌 [SARM-…-NNN]`).
2. Bandingkan dengan header ("Total Butir Usulan Teratomisasi") dan dengan dataset kanonik.
3. Klasifikasikan: **ada-terlewat** / **nol-butir sah** / **konsolidasi**.
4. Tulis temuan + rekomendasi (boleh di `docs/keputusan.md` sebagai keputusan baru bila pemilik setuju).
5. Bila perlu mutasi dataset: ikuti gerbang (backup `.bak` + dry-run default + `--apply` + persetujuan).
6. Segarkan snapshot: `.venv/bin/python scripts/stage_inputs.py` (idempoten).

## 6. Definisi "selesai" berkas ini

- Status tiap berkas **terkonfirmasi manusia**: `ada-terlewat` (dengan rencana ingest) atau `nol-butir sah`.
- Bila ingest dijalankan: lint kanonik **hijau**, baseline PG terjaga, snapshot tersegarkan, bukti disertakan.
- Tidak ada perubahan pada `inputs/` selain via `stage_inputs.py`.

## 7. Bacaan wajib sebelum mulai

1. `docs/lanjutan.md` — status & konvensi proyek.
2. `docs/keputusan.md` — keputusan #16/#18 (konsolidasi & "tak terpetakan") + #20.
3. `README.md` §4 (taksonomi) & §6 (temuan terbuka).
4. Berkas task: **TASK-210** — review manual berkas klaster nol-record.

## 8. Angka/rujukan cepat

- Klaster: **43 berkas Markdown** (26 K/L + 17 Daerah); manifest **44 dokumen sumber** ber-record
  (`KL-02` masuk via #23). **0 berkas klaster sisa nol-record** — `KL-14` kini terdaftar eksplisit
  sebagai **nol-butir** (`dokumen_nol_butir`, `merujuk_ke: KL_15`).
- Dataset: **839 record** · target **456/297/86** · `asal_instansi` kosong 0.
- Interpreter: `/home/aseps/MCP/.venv/bin/python` (tanpa `sudo`). Proyek **tidak dilacak git**.
